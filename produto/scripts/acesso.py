"""Acesso às fontes: monta os pedidos do agente leitor e processa o que ele devolve.

O agente leitor não roda scripts: recebe um arquivo de pedido, grava o texto bruto das páginas em dados/brutos/
e devolve um resultado curto por tarefa. Este módulo faz o resto, para a skill nunca copiar dado à mão:
monta os pedidos (busca e leitura), converte o bruto em resposta do contrato, valida e grava pela captura.

Arquivos em dados/brutos/, por convenção:
  busca-<fonte>-pedido.json e busca-<fonte>-resposta.json
  leitura-<fonte>-pedido.json e leitura-<fonte>-resposta.json
  o texto bruto de cada tarefa, no caminho `bruto` do pedido

Uso:
  python produto/scripts/acesso.py plano-busca [--alvo NOME ...]
  python produto/scripts/acesso.py processar-busca --fonte F [--alvo NOME ...]
  python produto/scripts/acesso.py plano-leitura [--limite N] [--id ID ...]
  python produto/scripts/acesso.py processar-leitura --fonte F [--ultima-tentativa]
  python produto/scripts/acesso.py pendentes
  python produto/scripts/acesso.py plano-perfil
  python produto/scripts/acesso.py processar-perfil
  python produto/scripts/acesso.py plano-referencia --alvo NOME
  python produto/scripts/acesso.py processar-referencia --alvo NOME
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import captura  # noqa: E402
import contrato  # noqa: E402
import fontes  # noqa: E402
import gravar  # noqa: E402
import leitura  # noqa: E402
from armazem import ErroDados  # noqa: E402

LIMITE_DE_LEITURAS = 10
RESULTADOS_DO_AGENTE = ("gravado", "erro", "pulada")
ROTULO_MODALIDADE = {"remoto": "remoto", "hibrido": "híbrido", "presencial": "presencial"}


class ErroAcesso(ErroDados):
    pass


def caminho_bruto(nome):
    """Caminho de um arquivo de trabalho, do jeito que o agente o enxerga (a partir da raiz do projeto)."""
    return armazem._relativo(armazem.caminho("brutos", nome))


def _arquivo(nome):
    return armazem.caminho("brutos", nome)


def escrever_json(nome, dados):
    arquivo = _arquivo(nome)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return arquivo


def _ler_json(nome, o_que):
    arquivo = _arquivo(nome)
    if not arquivo.is_file():
        raise ErroAcesso(f"Falta o arquivo {caminho_bruto(nome)}: {o_que}")
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise ErroAcesso(f"O arquivo {caminho_bruto(nome)} não é um JSON válido. Peça ao agente para gravar de novo")


def _extensao(modo):
    return "json" if modo == "assistida" else "txt"


def url_da_busca(fonte, consulta, termo):
    """O endereço da busca, quando a fonte tem extrator que o monte. Sem ele, o agente monta pelo playbook."""
    try:
        montar = getattr(leitura.extrator(fonte), "url_busca", None)
    except leitura.ErroLeitura:
        return None
    return montar(consulta, termo, 1) if montar else None


def _descricao(consulta):
    return (f"{', '.join(consulta['termos'])} · {consulta['local']} · {ROTULO_MODALIDADE[consulta['modalidade']]} "
            f"· últimos {consulta['periodo_dias']} dias")


# ---- busca

def plano_busca(nomes_de_alvos=None):
    """Um pedido por fonte ativa, com uma tarefa por consulta e termo. Tarefas iguais entre alvos viram uma só."""
    config = armazem.ler_config()
    ativas = fontes.ativas()
    if not ativas:
        raise ErroAcesso("Não há fontes ativas. Ative alguma fonte antes de buscar")
    alvos = [a for a in armazem.listar_alvos(apenas_ativos=True) if not nomes_de_alvos or a["nome"] in nomes_de_alvos]
    if not alvos:
        raise ErroAcesso("Não há alvo ativo para buscar. Defina ou ative um alvo antes")
    pedidos, resumo = [], []
    for fonte in ativas:
        tarefas, vistos = [], {}
        for alvo in alvos:
            for c in contrato.montar_consultas(alvo, config, fonte):
                for termo in c["consulta"]["termos"]:
                    url = url_da_busca(fonte, c["consulta"], termo)
                    chave = url or json.dumps([termo, c["consulta"]["local"], c["consulta"]["modalidade"], c["consulta"]["periodo_dias"]])
                    if chave in vistos:
                        if alvo["nome"] not in vistos[chave]["alvos"]:
                            vistos[chave]["alvos"].append(alvo["nome"])
                        continue
                    modo = leitura.modo(fonte, "lista")
                    n = len(tarefas) + 1
                    tarefa = {"id": f"l{n}", "tipo": "lista", "termo": termo, "consulta": c["consulta"], "limite": c["limite"],
                              "alvos": [alvo["nome"]], "modo": modo, "bruto": caminho_bruto(f"busca-{fonte}-l{n}.{_extensao(modo)}")}
                    if url:
                        tarefa["url"] = url
                    vistos[chave] = tarefa
                    tarefas.append(tarefa)
                resumo.append(f"{fontes.nome(fonte)} · {alvo['nome']}: {_descricao(c['consulta'])}")
        arquivo = escrever_json(f"busca-{fonte}-pedido.json", {"fonte": fonte, "tarefas": tarefas})
        pedidos.append({"fonte": fonte, "nome": fontes.nome(fonte), "arquivo": armazem._relativo(arquivo), "tarefas": len(tarefas)})
    return {"pedidos": pedidos, "consultas": sorted(set(resumo)), "alvos": [a["nome"] for a in alvos]}


def _juntar_lista(fonte, tarefa, dados_ou_texto):
    if tarefa["modo"] == "assistida":
        return leitura.ler_assistida("buscar", dados_ou_texto)
    return leitura.ler_lista(fonte, dados_ou_texto, [tarefa["termo"]])


def _bruto_da_tarefa(tarefa):
    arquivo = armazem.resolver(tarefa["bruto"])
    if not arquivo.is_file():
        return None
    texto = arquivo.read_text(encoding="utf-8")
    return json.loads(texto) if tarefa["modo"] == "assistida" else texto


def _resultados_por_id(resposta):
    return {t["id"]: t for t in resposta.get("tarefas", [])}


def processar_busca(fonte, nomes_de_alvos=None):
    """Junta o que o agente gravou em uma só resposta de `buscar` e a registra pela captura."""
    pedido = _ler_json(f"busca-{fonte}-pedido.json", "monte o pedido com plano-busca")
    resposta = _ler_json(f"busca-{fonte}-resposta.json", "grave nele o JSON que o agente devolveu")
    por_id = _resultados_por_id(resposta)
    candidatas, vistas, erros, bloqueio, parcial = {}, 0, [], None, False
    for tarefa in pedido["tarefas"]:
        r = por_id.get(tarefa["id"])
        if not r or r.get("resultado") != "gravado":
            parcial = True
            erros.append(f"consulta {tarefa['id']} ({tarefa['termo']}): {(r or {}).get('detalhe') or 'sem resultado do agente'}")
            continue
        try:
            conteudo = _bruto_da_tarefa(tarefa)
            if conteudo is None:
                raise ErroAcesso("o agente disse que gravou, mas o arquivo não existe")
            lida = _juntar_lista(fonte, tarefa, conteudo)
        except (ErroDados, json.JSONDecodeError) as e:
            parcial = True
            erros.append(f"consulta {tarefa['id']} ({tarefa['termo']}): {e}")
            continue
        if lida.get("bloqueio") and not bloqueio:
            bloqueio = lida["bloqueio"]
        vistas += lida["vistas"]
        erros += lida["erros"]
        for c in lida["candidatas"]:
            candidatas.setdefault(c["id_fonte"], c)
    if resposta.get("parou") and not bloqueio:
        bloqueio = resposta["parou"]
    saida = {"fonte": fonte, "resultado": "bloqueio" if bloqueio else ("parcial" if parcial else "completo"),
             "candidatas": list(candidatas.values()), "vistas": max(vistas, len(candidatas)), "erros": erros}
    if bloqueio:
        saida["bloqueio"] = bloqueio
    return captura.receber_busca(saida, nomes_de_alvos)


# ---- leitura

def pendentes_de_leitura():
    """Vagas novas sem descrição, de fontes do catálogo. Vaga manual sem texto não tem fonte para ler."""
    vagas = [v for v in armazem.listar_vagas() if v["estado"] == "nova" and not v.get("lida_em") and fontes.nome(v["fonte"])]
    return sorted(vagas, key=lambda v: (v.get("capturada_em") or "", v["id"]))


def pendentes_de_avaliacao():
    vagas = [v for v in armazem.listar_vagas() if v["estado"] == "nova" and v.get("lida_em")]
    return sorted(vagas, key=lambda v: (v.get("lida_em") or "", v["id"]))


def pendentes():
    """O que espera cada etapa: leitura da descrição e avaliação."""
    resumir = lambda v: {"id": v["id"], "fonte": v["fonte"], "titulo": v["titulo"], "empresa": v["empresa"]}  # noqa: E731
    return {"a_ler": [resumir(v) for v in pendentes_de_leitura()], "a_avaliar": [resumir(v) for v in pendentes_de_avaliacao()]}


def plano_leitura(limite=LIMITE_DE_LEITURAS, ids=None):
    """Um pedido por fonte com vagas a ler, até `limite` por fonte. O resto fica para a próxima execução."""
    vagas = [v for v in pendentes_de_leitura() if not ids or v["id"] in ids]
    if ids:
        desconhecidas = sorted(set(ids) - {v["id"] for v in vagas})
        if desconhecidas:
            raise ErroAcesso(f"Estas vagas não esperam leitura: {', '.join(desconhecidas)}")
    por_fonte = {}
    for v in vagas:
        por_fonte.setdefault(v["fonte"], []).append(v)
    pedidos, adiadas = [], 0
    for fonte, lista in por_fonte.items():
        escolhidas, adiadas = lista[:limite], adiadas + max(0, len(lista) - limite)
        modo = leitura.modo(fonte, "vaga")
        tarefas = []
        for v in escolhidas:
            tarefa = {"id": v["id"], "tipo": "vaga", "id_fonte": v["id_fonte"], "modo": modo,
                      "bruto": caminho_bruto(f"leitura-{v['id']}.{_extensao(modo)}")}
            if v.get("url"):
                tarefa["url"] = v["url"]
            tarefas.append(tarefa)
        arquivo = escrever_json(f"leitura-{fonte}-pedido.json", {"fonte": fonte, "tarefas": tarefas})
        pedidos.append({"fonte": fonte, "nome": fontes.nome(fonte) or fonte, "arquivo": armazem._relativo(arquivo), "tarefas": len(tarefas)})
    return {"pedidos": pedidos, "adiadas": adiadas}


def processar_leitura(fonte, ultima_tentativa=False):
    """Converte o bruto de cada vaga, grava a descrição e aplica o filtro de depois da leitura."""
    pedido = _ler_json(f"leitura-{fonte}-pedido.json", "monte o pedido com plano-leitura")
    resposta = _ler_json(f"leitura-{fonte}-resposta.json", "grave nele o JSON que o agente devolveu")
    por_id = _resultados_por_id(resposta)
    saida = {"fonte": fonte, "lidas": 0, "incompletas": 0, "seguem": 0, "filtradas": [], "fora_do_ar": 0, "bloqueio": None,
             "tentar_de_novo": [], "sem_leitura": [], "erros": []}
    for tarefa in pedido["tarefas"]:
        id_ = tarefa["id"]
        r = por_id.get(id_)
        if not r or r.get("resultado") != "gravado":
            saida["sem_leitura"].append({"id": id_, "detalhe": (r or {}).get("detalhe") or "sem resultado do agente"})
            continue
        try:
            conteudo = _bruto_da_tarefa(tarefa)
            if conteudo is None:
                raise ErroAcesso("o agente disse que gravou, mas o arquivo não existe")
            arquivo_saida = captura.entrada_de_leitura(id_)["arquivo_saida"]
            if tarefa["modo"] == "assistida":
                lida = leitura.ler_assistida("ler_vaga", conteudo, arquivo_saida)
            else:
                lida = leitura.ler_vaga(fonte, tarefa["id_fonte"], conteudo, arquivo_saida, ultima_tentativa)
                if lida.get("tentar_de_novo"):
                    saida["tentar_de_novo"].append(id_)
                    continue
            recebida = captura.receber_leitura(id_, lida)
        except (ErroDados, json.JSONDecodeError) as e:
            saida["erros"].append({"id": id_, "erro": str(e)})
            continue
        if recebida["leitura"] == "bloqueio":
            saida["bloqueio"] = recebida["estado_da_fonte"]
        elif recebida["leitura"] == "fora_do_ar":
            saida["fora_do_ar"] += 1
        else:
            saida["incompletas" if recebida["leitura"] == "incompleta" else "lidas"] += 1
            filtro = recebida["filtro"] or {}
            if filtro.get("resultado") == "filtrada":
                saida["filtradas"].append({"id": id_, "motivo": filtro["motivo"]})
            else:
                saida["seguem"] += 1
    if resposta.get("parou") and not saida["bloqueio"]:
        saida["bloqueio"] = resposta["parou"]
        fontes.registrar_estado(fonte, resposta["parou"], "o agente parou a leitura")
    return saida


# ---- perfil do LinkedIn (fatos) e referência salarial (alvos)

def plano_perfil():
    """Pedido de leitura do perfil do LinkedIn. Vale mesmo com o LinkedIn fora das fontes de busca."""
    modo = leitura.modo("linkedin", "perfil")
    tarefa = {"id": "perfil", "tipo": "perfil", "modo": modo, "bruto": caminho_bruto("linkedin-perfil.txt")}
    arquivo = escrever_json("perfil-linkedin-pedido.json", {"fonte": "linkedin", "tarefas": [tarefa]})
    return {"pedidos": [{"fonte": "linkedin", "nome": fontes.nome("linkedin"), "arquivo": armazem._relativo(arquivo), "tarefas": 1}]}


def processar_perfil():
    """Converte o texto do perfil na resposta do contrato. Login ou verificação ficam no estado da fonte."""
    pedido = _ler_json("perfil-linkedin-pedido.json", "monte o pedido com plano-perfil")
    resposta = _ler_json("perfil-linkedin-resposta.json", "grave nele o JSON que o agente devolveu")
    r = _resultados_por_id(resposta).get("perfil")
    bloqueio = resposta.get("parou")
    conteudo = None if not r or r.get("resultado") != "gravado" else _bruto_da_tarefa(pedido["tarefas"][0])
    if conteudo is None and not bloqueio:
        raise ErroAcesso(f"O agente não leu o perfil: {(r or {}).get('detalhe') or 'sem resultado do agente'}")
    if conteudo is None:
        fontes.registrar_estado("linkedin", bloqueio, "o agente parou a leitura do perfil")
        return {"estado": bloqueio}
    lido = leitura.ler_perfil(conteudo)
    if lido["estado"] in ("login_necessario", "verificacao", "quebrada"):
        fontes.registrar_estado("linkedin", lido["estado"], "perfil")
    return lido


def _fonte_de_referencia():
    for f in fontes.catalogo():
        if "consultar_referencia_salarial" in f["operacoes"] and f["id"] in fontes.ativas():
            return f
    raise ErroAcesso("Nenhuma fonte de referência salarial está ativa (hoje, o Glassdoor). Ative-a em \"ajustar fontes\" ou digite os valores à mão")


def plano_referencia(nome_do_alvo, limite=6):
    """Um pedido com uma tarefa por cargo e local do alvo, até `limite` por execução."""
    alvo = armazem.ler_alvo(nome_do_alvo)
    if alvo is None:
        raise ErroAcesso(f"O alvo {nome_do_alvo} não existe")
    fonte = _fonte_de_referencia()
    locais = list(dict.fromkeys(f["local"] for f in alvo["formatos"]))
    todas = [(cargo, local) for cargo in alvo["cargos"] for local in locais]
    tarefas = []
    for n, (cargo, local) in enumerate(todas[:limite], 1):
        entrada = contrato.validar_entrada("consultar_referencia_salarial", {"fonte": fonte["id"], "cargo": cargo, "local": local})
        tarefas.append({"id": f"r{n}", "tipo": "referencia_salarial", "modo": "assistida", "cargo": entrada["cargo"], "local": entrada["local"],
                        "bruto": caminho_bruto(f"referencia-{armazem.slug(nome_do_alvo)}-r{n}.json")})
    arquivo = escrever_json(f"referencia-{armazem.slug(nome_do_alvo)}-pedido.json", {"fonte": fonte["id"], "tarefas": tarefas})
    return {"pedidos": [{"fonte": fonte["id"], "nome": fonte["nome"], "arquivo": armazem._relativo(arquivo), "tarefas": len(tarefas)}],
            "adiadas": max(0, len(todas) - limite)}


def processar_referencia(nome_do_alvo):
    """Valida cada consulta e grava as referências no alvo. Sem dados ou com bloqueio, só informa."""
    slug = armazem.slug(nome_do_alvo)
    pedido = _ler_json(f"referencia-{slug}-pedido.json", "monte o pedido com plano-referencia")
    resposta = _ler_json(f"referencia-{slug}-resposta.json", "grave nele o JSON que o agente devolveu")
    por_id = _resultados_por_id(resposta)
    nome_da_fonte = fontes.nome(pedido["fonte"])
    referencias, sem_dados, erros, bloqueio = [], [], [], resposta.get("parou")
    for tarefa in pedido["tarefas"]:
        r = por_id.get(tarefa["id"])
        rotulo = f"{tarefa['cargo']} · {tarefa['local']}"
        if not r or r.get("resultado") != "gravado":
            erros.append(f"{rotulo}: {(r or {}).get('detalhe') or 'sem resultado do agente'}")
            continue
        try:
            conteudo = _bruto_da_tarefa(tarefa)
            if conteudo is None:
                raise ErroAcesso("o agente disse que gravou, mas o arquivo não existe")
            lida = leitura.ler_assistida("consultar_referencia_salarial", conteudo)
        except (ErroDados, json.JSONDecodeError) as e:
            erros.append(f"{rotulo}: {e}")
            continue
        if lida["estado"] == "ok":
            referencias += [{**x, "fonte": nome_da_fonte} for x in lida["referencias"]]
        elif lida["estado"] == "sem_dados":
            sem_dados.append(rotulo)
        else:
            bloqueio = bloqueio or lida["estado"]
    if bloqueio:
        fontes.registrar_estado(pedido["fonte"], bloqueio, "referência salarial")
    gravadas = 0
    if referencias:
        atual = (armazem.ler_alvo(nome_do_alvo) or {}).get("referencia_salarial") or []
        chaves = {(x["cargo"], x["local"], x["regime"]) for x in referencias}
        mantidas = [x for x in atual if (x["cargo"], x["local"], x["regime"]) not in chaves]
        gravadas = gravar.gravar_referencia(nome_do_alvo, mantidas + referencias)["referencias"]
    return {"alvo": nome_do_alvo, "gravadas": len(referencias), "no_alvo": gravadas, "sem_dados": sem_dados, "erros": erros, "bloqueio": bloqueio}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    pb = sub.add_parser("plano-busca")
    pb.add_argument("--alvo", action="append", default=[])
    xb = sub.add_parser("processar-busca")
    xb.add_argument("--fonte", required=True)
    xb.add_argument("--alvo", action="append", default=[])
    pl = sub.add_parser("plano-leitura")
    pl.add_argument("--limite", type=int, default=LIMITE_DE_LEITURAS)
    pl.add_argument("--id", action="append", default=[])
    xl = sub.add_parser("processar-leitura")
    xl.add_argument("--fonte", required=True)
    xl.add_argument("--ultima-tentativa", action="store_true")
    sub.add_parser("pendentes")
    sub.add_parser("plano-perfil")
    sub.add_parser("processar-perfil")
    for nome in ("plano-referencia", "processar-referencia"):
        sub.add_parser(nome).add_argument("--alvo", required=True)
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "plano-busca":
            r = plano_busca(args.alvo)
        elif args.comando == "processar-busca":
            r = processar_busca(args.fonte, args.alvo)
        elif args.comando == "plano-leitura":
            r = plano_leitura(args.limite, args.id)
        elif args.comando == "processar-leitura":
            r = processar_leitura(args.fonte, args.ultima_tentativa)
        elif args.comando == "plano-perfil":
            r = plano_perfil()
        elif args.comando == "processar-perfil":
            r = processar_perfil()
        elif args.comando == "plano-referencia":
            r = plano_referencia(args.alvo)
        elif args.comando == "processar-referencia":
            r = processar_referencia(args.alvo)
        else:
            r = pendentes()
        print(json.dumps(r, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
