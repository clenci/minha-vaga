"""Fila de decisão: avaliação registrada, lotes de 4, decisão e expiração.

A fila é única e sem estado intermediário: a vaga avaliada espera até a pessoa candidatar ou
descartar. Ordem: maior nota primeiro e, em empate, a mais antiga primeiro (é a que expira antes).
O prazo de expiração é da fila, e não da vaga na fonte: conta da avaliação e vale `expiracao_dias`.
A vaga expira quando passa do prazo (dias na fila maiores que o prazo), sem aviso antes, e a pessoa
é avisada quando ela expira.

Uso:
  python produto/scripts/fila.py avaliar --id ID --alvo NOME --avaliacao arq.json|-
  python produto/scripts/fila.py avaliar-lote --resposta arq.json|-
  python produto/scripts/fila.py lote [--numero K] [--formato widget|texto|json]
  python produto/scripts/fila.py lote-ids [--numero K]
  python produto/scripts/fila.py decidir --decisoes arq.json|- [--formato widget|texto|json]
  python produto/scripts/fila.py expirar
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import estados  # noqa: E402
import telas  # noqa: E402
from armazem import ErroDados  # noqa: E402

TAMANHO_LOTE = 4
MOTIVOS_DESCARTE = {
    "fora_do_que_busco": "Fora do que busco",
    "salario_abaixo_do_piso": "Salário abaixo do piso",
    "local_ou_modalidade": "Local ou modalidade",
    "nivel_ou_escopo": "Nível ou escopo",
}
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ErroFila(ErroDados):
    pass


def _data(texto):
    return date.fromisoformat(texto)


def dias_na_fila(vaga, hoje=None):
    return ((hoje or armazem.hoje()) - _data(vaga["avaliada_em"])).days


def ordenar(vagas):
    return sorted(vagas, key=lambda v: (-v["avaliacao"]["nota"], v["avaliada_em"], v["id"]))


def fila():
    return ordenar([v for v in armazem.listar_vagas() if v["estado"] == "avaliada"])


def total_de_lotes(vagas=None):
    n = len(fila() if vagas is None else vagas)
    return math.ceil(n / TAMANHO_LOTE)


def lote(numero=1):
    vagas = fila()
    inicio = (numero - 1) * TAMANHO_LOTE
    return vagas[inicio:inicio + TAMANHO_LOTE]


# ---- avaliação (2.x): o Claude produz o JSON, o script valida e grava

def registrar_avaliacao(id_, alvo_nome, avaliacao):
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroFila(f"A vaga {id_} não foi encontrada")
    if not vaga.get("lida_em"):
        raise ErroFila(f"A vaga {id_} ainda não foi lida. A avaliação só vale depois da leitura da descrição")
    alvo = armazem.ler_alvo(alvo_nome)
    if alvo is None or not alvo["ativo"]:
        raise ErroFila(f"O alvo {alvo_nome} não existe ou está inativo")
    if "salario" in avaliacao.get("fatores", {}) and not vaga.get("salario"):
        raise ErroFila("O fator salário só existe quando a vaga informa salário. Remova esse fator da avaliação")
    campos = {"avaliacao": avaliacao, "alvo": alvo["nome"], "avaliada_em": armazem.hoje().isoformat()}
    return estados.mudar_vaga(id_, "avaliada", campos)


def avaliar_lote(resposta):
    """Registra a resposta do agente avaliador: uma entrada por vaga, com `arquivo` (avaliação gravada) ou `erro`.

    Uma falha não cancela as outras. A avaliação é lida do arquivo e só então validada e gravada.
    """
    registradas, erros = [], []
    for item in resposta:
        id_ = item.get("id")
        try:
            if item.get("erro"):
                raise ErroFila(f"O avaliador não conseguiu avaliar a vaga {id_}: {item['erro']}")
            arquivo = armazem.resolver(item["arquivo"])
            if not arquivo.is_file():
                raise ErroFila(f"O avaliador não gravou {item['arquivo']}")
            v = registrar_avaliacao(id_, item["alvo"], json.loads(arquivo.read_text(encoding="utf-8")))
            registradas.append({"id": id_, "estado": v["estado"], "nota": v["avaliacao"]["nota"], "alvo": v["alvo"]})
        except (ErroDados, KeyError, json.JSONDecodeError) as e:
            erros.append({"id": id_, "erro": str(e) if isinstance(e, ErroDados) else f"resposta incompleta: {e}"})
    return {"registradas": registradas, "erros": erros}


def ids_do_lote(numero=1):
    """Os ids das vagas do lote, na ordem em que a tela os numera. A decisão usa esses ids."""
    return {"numero": numero, "total_de_lotes": total_de_lotes(), "ids": [v["id"] for v in lote(numero)]}


# ---- decisão (3.x)

def decidir(id_, decisao, motivo=None, nota=None, alvo=None):
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroFila(f"A vaga {id_} não foi encontrada")
    if vaga["estado"] != "avaliada":
        raise ErroFila(f"A vaga {id_} não está na fila: está em '{vaga['estado']}'")
    campos = {"decidida_em": armazem.hoje().isoformat()}
    if alvo and alvo != vaga["alvo"]:
        novo = armazem.ler_alvo(alvo)
        if novo is None or not novo["ativo"]:
            raise ErroFila(f"O alvo {alvo} não existe ou está inativo")
        campos["alvo"] = novo["nome"]
    if decisao == "candidatar":
        return estados.mudar_vaga(id_, "candidatar", campos)
    if decisao == "descartar":
        if motivo not in MOTIVOS_DESCARTE:
            raise ErroFila(f"Motivo de descarte inválido: {motivo}. Use um destes: {', '.join(MOTIVOS_DESCARTE)}")
        campos.update({"motivo_descarte": motivo, "motivo_descarte_nota": nota})
        return estados.mudar_vaga(id_, "descartada", campos)
    raise ErroFila(f"Decisão desconhecida: {decisao}. Use candidatar ou descartar")


def decidir_lote(decisoes):
    """Aplica várias decisões. Uma falha não cancela as outras."""
    feitas, erros = [], []
    for d in decisoes:
        try:
            vaga = decidir(d["id"], d["decisao"], d.get("motivo"), d.get("nota"), d.get("alvo"))
            feitas.append({"id": d["id"], "decisao": d["decisao"], "motivo": d.get("motivo"), "titulo": vaga["titulo"], "empresa": vaga["empresa"]})
        except (ErroDados, KeyError) as e:
            erros.append({"id": d.get("id"), "erro": str(e) if isinstance(e, ErroDados) else f"campo ausente: {e}"})
    return {"decididas": feitas, "erros": erros}


# ---- expiração (3.4)

def expirar(hoje=None):
    """Expira as vagas da fila que passaram do prazo. Devolve as que expiraram, para avisar a pessoa."""
    prazo = armazem.ler_config()["expiracao_dias"]
    expiradas = []
    for v in fila():
        dias = dias_na_fila(v, hoje)
        if dias > prazo:
            estados.mudar_vaga(v["id"], "expirada", {"motivo": f"Sem decisão por mais de {prazo} dias na fila"})
            expiradas.append({"id": v["id"], "titulo": v["titulo"], "empresa": v["empresa"], "dias": dias})
    return expiradas


# ---- telas

def _fatores(av):
    f = av["fatores"]
    linhas = [{"rotulo": "Modalidade", "valor": f["modalidade"]}, {"rotulo": "Nível", "valor": f["nivel"]}]
    if f.get("salario"):
        linhas.append({"rotulo": "Salário", "valor": f["salario"]})
    linhas.append({"rotulo": "Encaixe", "valor": f["encaixe"]})
    return linhas


def montar_tela_lote(numero=1):
    vagas = lote(numero)
    if not vagas:
        raise ErroFila("Não há vagas neste lote")
    plural = telas.filtros()["plural"]
    tela = {"titulo": f"Lote {numero} de {total_de_lotes()} · {plural(len(vagas), 'vaga', 'vagas')}", "quadro": [], "vagas": []}
    for n, v in enumerate(vagas, 1):
        av = v["avaliacao"]
        base = {"numero": n, "titulo": v["titulo"], "empresa": v["empresa"], "alvo": v["alvo"]}
        nota = {"nota_rotulo": f"Nota {av['nota']}", "nota_papel": telas.papel_da_nota(av["nota"])}
        tela["quadro"].append({**base, **nota})
        card = {**base, **nota, "fonte": telas.nome_fonte(v["fonte"]), "resumo": av["resumo"], "fatores": _fatores(av)}
        if v.get("publicada") and _ISO.match(v["publicada"]):
            card["publicada"] = v["publicada"]
        if v.get("candidaturas_na_fonte") is not None:
            card["candidaturas_na_fonte"] = v["candidaturas_na_fonte"]
        for chave in ("encaixa", "atencao"):
            if av.get(chave):
                card[chave] = {"itens": av[chave]}
        if av.get("lacunas"):
            card["lacunas"] = {"itens": av["lacunas"]}
        if av.get("leitura"):
            card["leitura"] = av["leitura"]
        if v.get("url"):
            card["url"] = v["url"]
        tela["vagas"].append(card)
    return tela


def _titulo_da_vaga(d):
    return f"{d['titulo']} · {d['empresa']}"


def montar_tela_confirmacao_lote(resultado):
    """Molde de confirmação para as decisões do lote. A linha de um tipo sem decisões some."""
    f = telas.filtros()
    candidatar = [d for d in resultado["decididas"] if d["decisao"] == "candidatar"]
    descartar = [d for d in resultado["decididas"] if d["decisao"] == "descartar"]
    partes = []
    if candidatar:
        partes.append(f"{len(candidatar)} a candidatar")
    if descartar:
        partes.append(f"{f['plural'](len(descartar), 'descartada', 'descartadas')}")
    linhas = []
    if candidatar:
        linhas.append({"rotulo": "A candidatar", "valor": "; ".join(_titulo_da_vaga(d) for d in candidatar)})
    if descartar:
        linhas.append({"rotulo": "Descartadas", "valor": "; ".join(f"{_titulo_da_vaga(d)} ({MOTIVOS_DESCARTE[d['motivo']].lower()})" for d in descartar)})
    restantes = len(fila())
    linhas.append({"rotulo": "Na fila", "valor": f["plural"](restantes, "vaga", "vagas")})
    if candidatar:
        proximo = f"preparar o CV da {candidatar[0]['empresa']}."
    elif restantes:
        proximo = "decidir o próximo lote."
    else:
        proximo = "buscar vagas novas."
    return {"titulo": "Decisões do lote: " + ", ".join(partes), "linhas": linhas, "proximo": proximo}


def _ler_json_arg(valor):
    return json.loads(sys.stdin.read() if valor == "-" else Path(valor).read_text(encoding="utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    a = sub.add_parser("avaliar")
    a.add_argument("--id", required=True)
    a.add_argument("--alvo", required=True)
    a.add_argument("--avaliacao", required=True)
    al = sub.add_parser("avaliar-lote")
    al.add_argument("--resposta", required=True)
    li = sub.add_parser("lote-ids")
    li.add_argument("--numero", type=int, default=1)
    lo = sub.add_parser("lote")
    lo.add_argument("--numero", type=int, default=1)
    lo.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    d = sub.add_parser("decidir")
    d.add_argument("--decisoes", required=True)
    d.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    sub.add_parser("expirar")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "avaliar":
            v = registrar_avaliacao(args.id, args.alvo, _ler_json_arg(args.avaliacao))
            print(json.dumps({"id": v["id"], "estado": v["estado"], "nota": v["avaliacao"]["nota"]}, ensure_ascii=False))
        elif args.comando == "avaliar-lote":
            print(json.dumps(avaliar_lote(_ler_json_arg(args.resposta)), ensure_ascii=False))
        elif args.comando == "lote-ids":
            print(json.dumps(ids_do_lote(args.numero), ensure_ascii=False))
        elif args.comando == "lote":
            telas.imprimir("lote", montar_tela_lote(args.numero), args.formato)
        elif args.comando == "decidir":
            resultado = decidir_lote(_ler_json_arg(args.decisoes))
            if args.formato == "json" or not resultado["decididas"]:
                print(json.dumps({**resultado, "tela": montar_tela_confirmacao_lote(resultado) if resultado["decididas"] else None}, ensure_ascii=False))
            else:
                telas.imprimir("confirmacao", montar_tela_confirmacao_lote(resultado), args.formato)
        else:
            print(json.dumps(expirar(), ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
