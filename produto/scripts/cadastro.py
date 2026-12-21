"""Telas do cadastro: alvos (3.1), onboarding (3.9) e rascunho dos fatos (3.10), montadas dos arquivos de dados.

Uso:
  python produto/scripts/cadastro.py alvos [--formato widget|texto|json]
  python produto/scripts/cadastro.py onboarding [--formato widget|texto|json]
  python produto/scripts/cadastro.py fatos [--formato widget|texto|json]
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import pretensao  # noqa: E402
import telas  # noqa: E402
from armazem import ErroDados  # noqa: E402

MODALIDADES = {"remoto": "Remoto", "hibrido": "Híbrido", "presencial": "Presencial"}
PORTES = {"pequeno": "pequeno", "medio": "médio", "grande": "grande"}
FONTES_DOS_FATOS = {"linkedin": "Lido do LinkedIn", "arquivo": "Lido do arquivo", "manual": "Digitado à mão"}

ETAPAS = [
    ("Sobre você", "Idioma e fatos"),
    ("O que procura", "Alvos"),
    ("Quanto espera", "Referência, piso e alvo"),
    ("Seu CV", "CV base de cada alvo"),
    ("Como busca", "Prazos e fontes"),
    ("Confirmar", "Resumo dos alvos"),
]

PERGUNTA_DOS_FATOS = {
    "titulo": "De onde vêm os fatos da sua carreira?",
    "texto": "O produto monta um rascunho enxuto e você ajusta. O que você aprovar é o único conteúdo que pode entrar no CV.",
    "opcoes": [
        {"nome": "Perfil do LinkedIn", "detalhe": "Leio a sua página pelo Chrome. Exige o LinkedIn aberto e com a sua conta."},
        {"nome": "Arquivo de CV", "detalhe": "Você indica um arquivo da sua máquina.",
         "chips": [{"rotulo": "PDF", "papel": "ok"}, {"rotulo": "TXT", "papel": "ok"},
                   {"rotulo": "DOCX: indisponível neste ambiente", "papel": "atencao"}]},
        {"nome": "Preencher à mão", "detalhe": "Você digita os fatos, uma experiência por vez."},
    ],
    "nota": "DOCX depende do que o seu Claude já sabe ler. Se precisar, salve o arquivo como PDF.",
}


def _lista(itens, conector="e"):
    itens = list(itens)
    if len(itens) <= 1:
        return "".join(itens)
    return ", ".join(itens[:-1]) + f" {conector} " + itens[-1]


def _formato(f):
    texto = f"{MODALIDADES[f['modalidade']]}, {f['local']}"
    if f.get("dias_presenciais_max"):
        texto += f", até {telas.filtros()['plural'](f['dias_presenciais_max'], 'dia presencial', 'dias presenciais')}"
    return texto


def _dinheiro_regime(valor, regime):
    return f"{telas.filtros()['dinheiro'](valor)} {regime.upper()}"


def _par_de_valores(valor, regime_base, fator):
    eq = pretensao.equivalentes(valor, regime_base, fator)
    return f"{_dinheiro_regime(eq['clt'], 'clt')} · {_dinheiro_regime(eq['pj'], 'pj')}"


def _selo_do_cv(alvo):
    f = telas.filtros()
    base = armazem.ler_json(armazem.caminho(alvo["cv_base"])) if alvo.get("cv_base") else None
    if base is None:
        return {"rotulo": "CV base ainda não aprovado", "papel": "atencao"}
    return {"rotulo": f"CV base aprovado em {f['data'](base['gerado_em'])}", "papel": "ok"}


def _bloco_do_alvo(alvo, config):
    v = pretensao.valores_do_alvo(config, alvo)
    fator = config["fator_conversao"]
    linhas = [{"rotulo": "Cargos", "valor": ", ".join(alvo["cargos"])}]
    if alvo.get("nivel"):
        linhas.append({"rotulo": "Nível", "valor": alvo["nivel"]})
    linhas.append({"rotulo": "Formatos", "valor": " · ".join(_formato(f) for f in alvo["formatos"])})
    linhas.append({"rotulo": "Regimes", "valor": _lista(r.upper() for r in alvo["regimes"])})
    ex = alvo.get("exclusoes") or {}
    partes = list(ex.get("empresas") or [])
    if ex.get("termos_titulo"):
        partes.append("títulos com " + _lista((f'"{t}"' for t in ex["termos_titulo"]), "ou"))
    if partes:
        linhas.append({"rotulo": "Exclusões", "valor": " · ".join(partes)})
    if v["escopo_piso"] == "por_alvo" and v["piso"]:
        linhas.append({"rotulo": "Piso", "valor": _par_de_valores(v["piso"], v["regime"], fator)})
    if v["alvo_salarial"]:
        linhas.append({"rotulo": "Alvo salarial", "valor": _par_de_valores(v["alvo_salarial"], v["regime"], fator)})
    bloco = {"nome": alvo["nome"] if alvo["ativo"] else f"{alvo['nome']} (desativado)", "cv_base": _selo_do_cv(alvo), "linhas": linhas}
    pref = alvo.get("preferencias") or {}
    p = []
    if pref.get("termos"):
        p.append({"rotulo": "Termos de apoio", "valor": ", ".join(pref["termos"])})
    if pref.get("porte"):
        p.append({"rotulo": "Porte", "valor": _lista(PORTES[x] for x in pref["porte"])})
    if pref.get("setor"):
        p.append({"rotulo": "Setor", "valor": ", ".join(pref["setor"])})
    if p:
        bloco["preferencias"] = {"aviso": "só sinalizam, não filtram", "linhas": p}
    return bloco


def montar_tela_alvos(config=None, alvos=None):
    config = config or armazem.ler_config()
    alvos = alvos if alvos is not None else armazem.listar_alvos()
    if not alvos:
        raise ErroDados("Ainda não há alvos. Diga \"definir meus alvos\" para começar")
    f = telas.filtros()
    p = config["pretensao"]
    gerais = []
    if p["escopo_piso"] == "geral" and p["piso_mensal"]:
        gerais.append({"rotulo": "Piso geral", "valor": _dinheiro_regime(p["piso_mensal"], p["regime"])})
    gerais.append({"rotulo": "Período de publicação", "valor": f["plural"](config["periodo_publicacao_dias"], "dia", "dias")})
    gerais.append({"rotulo": "Expiração da fila", "valor": f["plural"](config["expiracao_dias"], "dia", "dias")})
    return {"titulo": "Meus alvos", "gerais": gerais, "alvos": [_bloco_do_alvo(a, config) for a in alvos]}


def montar_tela_onboarding(config=None, pergunta=None):
    """As seis etapas e a atual. A pergunta da etapa 1 é a padrão; as demais vêm de quem conduz a etapa."""
    config = config or armazem.ler_config()
    atual = config["onboarding"]["etapa"]
    concluido = config["onboarding"]["concluido_em"] is not None
    etapas = []
    for n, (nome, detalhe) in enumerate(ETAPAS, 1):
        if concluido or n < atual:
            estado, rotulo = "feita", "feita"
        elif n == atual:
            estado, rotulo = "atual", "etapa atual"
        else:
            estado, rotulo = "proxima", "a fazer"
        etapas.append({"numero": n, "nome": nome, "detalhe": detalhe, "estado": estado, "estado_rotulo": rotulo})
    tela = {"titulo": "Vamos definir o que você procura", "etapas": etapas,
            "progresso": f"Etapa {atual} de 6 · você pode parar a qualquer momento e continuar de onde parou."}
    if concluido:
        tela["progresso"] = "As seis etapas estão feitas. Diga \"ajustar meus alvos\" para mudar algo."
    elif pergunta is not None:
        tela["pergunta"] = pergunta
    elif atual == 1:
        tela["pergunta"] = PERGUNTA_DOS_FATOS
    return tela


def _periodo(exp):
    inicio = exp["inicio"][:4]
    if "fim" not in exp:
        return inicio + " a (término não encontrado)", "atencao"
    return f"{inicio} a {exp['fim'][:4] if exp['fim'] else 'atual'}", None


def _formacao(item):
    curso = f"{item['tipo']} em {item['curso']}" if item.get("tipo") else item["curso"]
    partes = [curso, item["instituicao"]]
    if item.get("conclusao"):
        partes.append(item["conclusao"][:4])
    return " · ".join(partes)


def montar_tela_fatos(fatos=None):
    f = telas.filtros()
    fatos = fatos or armazem.ler_fatos()
    if fatos is None:
        raise ErroDados("Ainda não há fatos. Diga \"definir meus alvos\" para começar")
    itens, conferir = [], []
    for n, exp in enumerate(fatos["experiencias"], 1):
        periodo, papel = _periodo(exp)
        item = {"numero": n, "cargo": exp["cargo"], "empresa": exp["empresa"], "periodo": periodo,
                "resumo": exp.get("resumo") or "Sem resumo registrado."}
        if papel:
            item["periodo_papel"] = papel
            conferir.append(f"Experiência {n}: data de término não encontrada.")
        if exp.get("resultados"):
            item["resultados"] = {"itens": exp["resultados"]}
        else:
            item["alerta"] = "Nenhum resultado listado"
            conferir.append(f"Experiência {n}: nenhum resultado listado.")
        itens.append(item)
    origem = fatos.get("origem")
    if fatos.get("confirmado_em"):
        selo = {"rotulo": f"Aprovado em {f['data'](fatos['confirmado_em'])}", "papel": "ok"}
    elif origem:
        selo = {"rotulo": f"{FONTES_DOS_FATOS[origem['fonte']]} em {f['data'](origem['lido_em'])}", "papel": "processo"}
    else:
        selo = {"rotulo": "Origem não registrada", "papel": "neutro"}
    tela = {"titulo": "Rascunho dos seus fatos" if not fatos.get("confirmado_em") else "Seus fatos",
            "subtitulo": "Confira e ajuste. O que você aprovar é o único conteúdo que pode entrar no CV. Campo que não encontrei fica marcado, sem chute.",
            "origem": selo}
    if conferir:
        tela["aviso"] = {"titulo": f["plural"](len(conferir), "item para conferir", "itens para conferir"), "papel": "atencao",
                         "linhas": [" ".join(conferir)]}
    p = fatos["pessoa"]
    pessoa = [{"rotulo": "Nome", "valor": p["nome"]}]
    if p.get("localidade"):
        pessoa.append({"rotulo": "Localidade", "valor": p["localidade"]})
    contatos = [p[c] for c in ("email", "telefone", "linkedin") if p.get(c)]
    if contatos:
        pessoa.append({"rotulo": "Contatos", "valor": " · ".join(contatos)})
    tela["pessoa"] = {"linhas": pessoa}
    tela["experiencias"] = {"rotulo": f"Experiências ({len(itens)})", "itens": itens}
    outros = []
    if fatos.get("formacao"):
        outros.append({"rotulo": "Formação", "valor": "; ".join(_formacao(x) for x in fatos["formacao"])})
    if fatos.get("certificacoes"):
        outros.append({"rotulo": "Certificações", "valor": "; ".join(f"{c['titulo']} · {c['emissor']}" for c in fatos["certificacoes"])})
    if fatos.get("idiomas"):
        outros.append({"rotulo": "Idiomas", "valor": " · ".join(f"{i['idioma']} ({i['nivel']})" for i in fatos["idiomas"])})
    if fatos.get("competencias"):
        outros.append({"rotulo": "Competências", "valor": " · ".join(fatos["competencias"])})
    if outros:
        tela["outros"] = {"linhas": outros}
    return tela


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tela", choices=["alvos", "onboarding", "fatos"])
    ap.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.tela == "alvos":
            telas.imprimir("alvos", montar_tela_alvos(), args.formato)
        elif args.tela == "onboarding":
            telas.imprimir("onboarding", montar_tela_onboarding(), args.formato)
        else:
            telas.imprimir("fatos", montar_tela_fatos(), args.formato)
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
