"""Captura: liga as respostas das operações de fonte aos dados do produto.

`receber_busca` registra as candidatas pela duplicidade e pelo filtro (descoberta.ingerir). `receber_leitura`
guarda o que a leitura trouxe da vaga e aplica o filtro de depois da leitura. Toda resposta é conferida pelo
contrato antes de qualquer gravação, e o estado da fonte (login, verificação, quebrada) é registrado.

Uso:
  python produto/scripts/captura.py busca --saida ARQ [--alvo NOME ...]
  python produto/scripts/captura.py entrada-leitura --id ID
  python produto/scripts/captura.py leitura --id ID --saida ARQ
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import contrato  # noqa: E402
import descoberta  # noqa: E402
import estados  # noqa: E402
import fontes  # noqa: E402
from armazem import ErroDados  # noqa: E402

CAMPOS_DA_LEITURA = ("local", "modalidade", "dias_presenciais", "publicada", "salario", "candidaturas_na_fonte")
MOTIVO_FORA_DO_AR = "Vaga fora do ar na fonte"


class ErroCaptura(ErroDados):
    pass


def _alvos(nomes):
    if not nomes:
        return armazem.listar_alvos(apenas_ativos=True)
    alvos = [armazem.ler_alvo(n) for n in nomes]
    for n, a in zip(nomes, alvos):
        if a is None:
            raise ErroCaptura(f"O alvo {n} não foi encontrado")
    return alvos


def _registrar_estado(operacao, saida, detalhe=None):
    estado = contrato.estado_da_fonte(operacao, saida)
    if estado and nome_valido(saida["fonte"]):
        fontes.registrar_estado(saida["fonte"], estado, detalhe)
    return estado


def nome_valido(id_):
    return fontes.nome(id_) is not None


def receber_busca(saida, nomes_de_alvos=None):
    """Registra a resposta de `buscar`. Um bloqueio guarda o que já tinha sido coletado e para só aquela fonte."""
    contrato.validar_saida("buscar", saida)
    if not nome_valido(saida["fonte"]):
        raise ErroCaptura(f"A fonte {saida['fonte']} não está no catálogo")
    alvos = _alvos(nomes_de_alvos)
    ingestao = descoberta.ingerir(saida["fonte"], saida["candidatas"], alvos, saida["vistas"])
    estado = _registrar_estado("buscar", saida, "; ".join(saida["erros"]) or None)
    return {"fonte": saida["fonte"], "resultado": saida["resultado"], "estado_da_fonte": estado, "novas": ingestao["novas"],
            "filtradas": ingestao["filtradas"], "ja_vistas": len(ingestao["ja_vistas"]), "duplicadas": ingestao["duplicadas"],
            "vistas": saida["vistas"], "erros": saida["erros"]}


def entrada_de_leitura(id_):
    """A entrada da operação `ler_vaga` para uma vaga capturada. A descrição será gravada em dados/vagas/<id>.md."""
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroCaptura(f"A vaga {id_} não foi encontrada")
    if vaga["estado"] != "nova":
        raise ErroCaptura(f"A vaga {id_} está em '{vaga['estado']}', e só vaga nova é lida")
    entrada = {"fonte": vaga["fonte"], "id_fonte": vaga["id_fonte"], "arquivo_saida": str(armazem.caminho("vagas", id_ + ".md"))}
    if vaga.get("url"):
        entrada["url"] = vaga["url"]
    return contrato.validar_entrada("ler_vaga", entrada)


def receber_leitura(id_, saida):
    """Registra a resposta de `ler_vaga`: dados da vaga, descrição guardada, filtro de depois da leitura."""
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroCaptura(f"A vaga {id_} não foi encontrada")
    contrato.validar_saida("ler_vaga", saida)
    if saida["fonte"] != vaga["fonte"] or saida["id_fonte"] != vaga["id_fonte"]:
        raise ErroCaptura(f"A resposta é da vaga {saida['fonte']}-{saida['id_fonte']}, e não da vaga {id_}")
    if vaga["estado"] != "nova":
        raise ErroCaptura(f"A vaga {id_} está em '{vaga['estado']}', e só vaga nova é lida")
    _registrar_estado("ler_vaga", saida)
    estado = saida["estado"]
    if estado == "bloqueio":
        return {"id": id_, "leitura": "bloqueio", "estado_da_fonte": saida["bloqueio"], "filtro": None}
    if estado == "fora_do_ar":
        armazem.anexar_evento("leitura", "vaga", id_, "nova", "nova", MOTIVO_FORA_DO_AR)
        estados.mudar_vaga(id_, "filtrada", {"motivo": MOTIVO_FORA_DO_AR, "lida_em": armazem.hoje().isoformat()}, MOTIVO_FORA_DO_AR)
        return {"id": id_, "leitura": "fora_do_ar", "estado_da_fonte": "ok", "filtro": {"resultado": "filtrada", "motivo": MOTIVO_FORA_DO_AR}}
    arquivo = armazem.caminho("vagas", id_ + ".md")
    if not arquivo.is_file() or not arquivo.read_text(encoding="utf-8").strip():
        raise ErroCaptura(f"A leitura da vaga {id_} diz que deu certo, mas dados/vagas/{id_}.md não existe ou está vazio. Nada foi gravado")
    meta = saida["metadados"]
    for campo in CAMPOS_DA_LEITURA:
        if meta.get(campo) is not None:
            vaga[campo] = meta[campo]
    if not vaga.get("url") and meta.get("url"):
        vaga["url"] = meta["url"]
    vaga["lida_em"] = armazem.hoje().isoformat()
    vaga["descricao_arquivo"] = f"vagas/{id_}.md"
    vaga["descricao_incompleta"] = estado == "incompleta"
    armazem.gravar_vaga(vaga)
    armazem.anexar_evento("leitura", "vaga", id_, "nova", "nova", "descrição incompleta" if estado == "incompleta" else None)
    return {"id": id_, "leitura": "incompleta" if estado == "incompleta" else "lida", "estado_da_fonte": "ok",
            "filtro": descoberta.filtrar_leitura(id_)}


def _carregar(arquivo):
    return json.loads(Path(arquivo).read_text(encoding="utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    b = sub.add_parser("busca")
    b.add_argument("--saida", required=True)
    b.add_argument("--alvo", action="append", default=[])
    e = sub.add_parser("entrada-leitura")
    e.add_argument("--id", required=True)
    le = sub.add_parser("leitura")
    le.add_argument("--id", required=True)
    le.add_argument("--saida", required=True)
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "busca":
            r = receber_busca(_carregar(args.saida), args.alvo)
        elif args.comando == "entrada-leitura":
            r = entrada_de_leitura(args.id)
        else:
            r = receber_leitura(args.id, _carregar(args.saida))
        print(json.dumps(r, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
