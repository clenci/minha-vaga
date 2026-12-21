"""CV do produto: monta o modelo a partir dos dados, renderiza o HTML e gera o PDF.

Uso:
  python produto/scripts/cv.py montar --fatos f.json --base b.json [--ajuste a.json] [--idioma pt-BR] [--saida modelo.json]
  python produto/scripts/cv.py html   --dados modelo.json
  python produto/scripts/cv.py pdf    --dados modelo.json --saida arquivo.pdf
  python produto/scripts/cv.py nome   --nome "Nome Sobrenome" [--empresa X] [--idioma pt-BR]

Saída em JSON, exceto `html`, que escreve o HTML. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import formatar  # noqa: E402
import validador  # noqa: E402
from motor import ErroTemplate, Motor  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
PAGINAS_IDEAL, PAGINAS_MAXIMO = 2, 3
LIMITE_NOME_ARQUIVO = 50

ROTULOS = {
    "pt-BR": {"concluido_em": "Concluído em", "concluido": "Concluído", "em_andamento": "Em andamento",
              "incompleto": "Incompleto", "emitida": "Emitida em", "validade": "Validade"},
    "en": {"concluido_em": "Completed in", "concluido": "Completed", "em_andamento": "In progress",
           "incompleto": "Incomplete", "emitida": "Issued", "validade": "Valid until"},
}


class ErroCV(Exception):
    pass


def _mes_ano(valor, idioma):
    return formatar.filtros(idioma)["mes_ano"](valor)


def _rotulos(idioma):
    if idioma not in ROTULOS:
        raise ErroCV(f"idioma sem rótulos de CV: {idioma}")
    return ROTULOS[idioma]


def montar(fatos, base, ajuste=None, idioma="pt-BR"):
    """Junta fatos, CV base e ajuste leve no modelo que o template recebe."""
    ajuste = ajuste or {}
    rot = _rotulos(idioma)
    pessoa = fatos["pessoa"]
    por_id = {e["id"]: e for e in fatos["experiencias"]}
    destaques_ajustados = ajuste.get("destaques", {})
    experiencias = []
    for item in base["experiencias"]:
        exp = por_id.get(item["experiencia_id"])
        if exp is None:
            raise ErroCV(f"experiência inexistente nos fatos: {item['experiencia_id']}")
        bloco = {"empresa": exp["empresa"], "cargo": exp["cargo"], "inicio": exp["inicio"], "fim": exp.get("fim")}
        if not item.get("compacta"):
            if exp.get("resumo"):
                bloco["escopo"] = exp["resumo"]
            permitidos = list(item.get("destaques") or exp.get("resultados") or [])
            escolhidos = destaques_ajustados.get(item["experiencia_id"], permitidos)
            novos = [d for d in escolhidos if d not in permitidos]
            if novos:
                raise ErroCV("o ajuste acrescentou destaque que não está nos fatos: " + novos[0])
            if escolhidos:
                bloco["destaques"] = {"itens": escolhidos}
        experiencias.append(bloco)
    experiencias.sort(key=lambda b: b["inicio"], reverse=True)

    modelo = {
        "idioma": idioma,
        "nome": pessoa["nome"],
        "titulo": ajuste.get("titulo") or base["titulo"],
        "contato": " · ".join(x for x in (pessoa.get("localidade"), pessoa.get("email"),
                                          pessoa.get("telefone"), pessoa.get("linkedin")) if x),
        "resumo": ajuste.get("resumo") or base["resumo"],
        "experiencias": experiencias,
    }
    grupos = ajuste.get("competencias_agrupadas") or base.get("competencias_agrupadas")
    if ajuste.get("competencias_agrupadas") and fatos.get("competencias"):
        conhecidas = set(fatos["competencias"])
        for g in grupos:
            for termo in g["itens"]:
                if termo not in conhecidas:
                    raise ErroCV("o ajuste acrescentou competência que não está nos fatos: " + termo)
    if base.get("qualificacoes"):
        modelo["qualificacoes"] = {"itens": base["qualificacoes"]}
    if grupos:
        modelo["competencias"] = {"linhas": [{"rotulo": g["grupo"], "valor": ", ".join(g["itens"])}
                                             for g in grupos]}
    formacao = []
    for f in fatos.get("formacao", []):
        linha = {"curso": f["curso"], "instituicao": f["instituicao"]}
        situacao = f.get("situacao", "concluido")
        if situacao == "concluido" and f.get("conclusao"):
            linha["situacao_rotulo"] = rot["concluido_em"]
            linha["conclusao"] = f["conclusao"]
        else:
            linha["situacao_rotulo"] = rot[situacao]
        formacao.append(linha)
    if formacao:
        modelo["formacao"] = {"itens": formacao}
    certificacoes = []
    for c in fatos.get("certificacoes", []):
        linha = {"titulo": c["titulo"], "emissor": c["emissor"]}
        partes = []
        if c.get("emitida_em"):
            partes.append(f"{rot['emitida']} {_mes_ano(c['emitida_em'], idioma)}")
        if c.get("validade"):
            partes.append(f"{rot['validade']} {_mes_ano(c['validade'], idioma)}")
        if partes:
            linha["detalhe"] = " · ".join(partes)
        certificacoes.append(linha)
    if certificacoes:
        modelo["certificacoes"] = {"itens": certificacoes}
    if fatos.get("idiomas"):
        modelo["idiomas"] = " · ".join(f"{i['idioma']} ({i['nivel']})" for i in fatos["idiomas"])
    return modelo


def regras(modelo):
    """Regras do formato que o schema não cobre. Devolve a lista de problemas."""
    problemas = []
    for i, e in enumerate(modelo["experiencias"], 1):
        if not MES.match(e["inicio"]):
            problemas.append(f"experiência {i}: início deve ser AAAA-MM")
        if e.get("fim") and not MES.match(e["fim"]):
            problemas.append(f"experiência {i}: fim deve ser AAAA-MM")
        if e.get("fim") and MES.match(e["inicio"]) and MES.match(e["fim"]) and e["fim"] < e["inicio"]:
            problemas.append(f"experiência {i}: fim anterior ao início")
        if re.search(r"\s[|/-]\s|\|", e["empresa"]):
            problemas.append(f"experiência {i}: a empresa deve ter só o nome, sem setor ou descrição")
    return problemas


def validar_modelo(modelo):
    esquema = json.loads((RAIZ / "produto" / "schemas" / "cv.json").read_text(encoding="utf-8"))
    erros = validador.validar(modelo, esquema)
    if not erros:
        erros = regras(modelo)
    if erros:
        raise ErroCV("; ".join(erros))


def renderizar_html(modelo, raiz=RAIZ):
    validar_modelo(modelo)
    idioma = modelo["idioma"]
    pasta = raiz / "produto" / "templates" / idioma
    arquivo = pasta / "cv.html"
    if not arquivo.is_file():
        raise ErroCV(f"CV sem template em {idioma}")
    try:
        return Motor(pasta / "componentes", ".html", True, formatar.filtros(idioma)).renderizar_arquivo(arquivo, modelo)
    except (ErroTemplate, ValueError) as e:
        raise ErroCV(str(e))


def _slug(texto):
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


def nome_arquivo(nome, empresa=None, idioma="pt-BR", limite=LIMITE_NOME_ARQUIVO):
    sufixo = "-en" if idioma.lower().startswith("en") else ""
    partes = _slug(nome).split("-")
    curto = "-".join(partes) if len(partes) <= 2 else partes[0] + "-" + partes[-1]
    base = "cv-" + curto
    fixo = len(".pdf") + len(sufixo)
    if empresa:
        resto = limite - fixo - len(base) - 1
        emp = _slug(empresa)[: max(resto, 0)].strip("-")
        if emp:
            base += "-" + emp
    return base[: limite - fixo].strip("-") + sufixo + ".pdf"


def achar_navegador():
    forcado = os.environ.get("MINHA_VAGA_NAVEGADOR")
    if forcado and Path(forcado).is_file():
        return forcado
    candidatos = []
    if sys.platform.startswith("win"):
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            raiz = os.environ.get(var)
            if raiz:
                candidatos += [Path(raiz) / "Google/Chrome/Application/chrome.exe",
                               Path(raiz) / "Microsoft/Edge/Application/msedge.exe"]
    elif sys.platform == "darwin":
        candidatos += [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                       Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    else:
        for nome in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
            achado = shutil.which(nome)
            if achado:
                candidatos.append(Path(achado))
    for c in candidatos:
        if Path(c).is_file():
            return str(c)
    raise ErroCV("Chrome, Chromium ou Edge não encontrado. Defina MINHA_VAGA_NAVEGADOR com o caminho do executável")


def contar_paginas(pdf):
    texto = Path(pdf).read_bytes().decode("latin-1")
    return len(re.findall(r"/Type\s*/Page[^s]", texto))


def gerar_pdf(html, destino):
    navegador = achar_navegador()
    destino = Path(destino).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        arquivo = Path(tmp) / "cv.html"
        arquivo.write_text(html, encoding="utf-8", newline="\n")
        comando = [navegador, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                   f"--user-data-dir={Path(tmp) / 'perfil'}", f"--print-to-pdf={destino}", arquivo.as_uri()]
        try:
            subprocess.run(comando, check=False, timeout=90, capture_output=True)
        except subprocess.TimeoutExpired:
            raise ErroCV("o navegador demorou demais para gerar o PDF")
    if not destino.is_file():
        raise ErroCV("o PDF não foi gerado")
    paginas = contar_paginas(destino)
    resultado = {"pdf": str(destino), "paginas": paginas}
    if paginas > PAGINAS_MAXIMO:
        resultado["aviso"] = (f"o CV tem {paginas} páginas, e o máximo aceito é {PAGINAS_MAXIMO}. "
                              "Torne compactas as experiências mais antigas")
    elif paginas > PAGINAS_IDEAL:
        resultado["aviso"] = f"o CV tem {paginas} páginas, e o ideal é {PAGINAS_IDEAL}"
    return resultado


def _ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    m = sub.add_parser("montar")
    m.add_argument("--fatos", required=True)
    m.add_argument("--base", required=True)
    m.add_argument("--ajuste")
    m.add_argument("--idioma", default="pt-BR")
    m.add_argument("--saida")
    h = sub.add_parser("html")
    h.add_argument("--dados", required=True)
    p = sub.add_parser("pdf")
    p.add_argument("--dados", required=True)
    p.add_argument("--saida", required=True)
    n = sub.add_parser("nome")
    n.add_argument("--nome", required=True)
    n.add_argument("--empresa")
    n.add_argument("--idioma", default="pt-BR")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.comando == "montar":
            modelo = montar(_ler(args.fatos), _ler(args.base), _ler(args.ajuste) if args.ajuste else None, args.idioma)
            validar_modelo(modelo)
            if args.saida:
                destino = Path(args.saida)
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(json.dumps(modelo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
                print(json.dumps({"modelo": str(destino)}, ensure_ascii=False))
            else:
                print(json.dumps(modelo, ensure_ascii=False))
        elif args.comando == "html":
            sys.stdout.write(renderizar_html(_ler(args.dados)))
        elif args.comando == "pdf":
            print(json.dumps(gerar_pdf(renderizar_html(_ler(args.dados)), args.saida), ensure_ascii=False))
        else:
            print(json.dumps({"arquivo": nome_arquivo(args.nome, args.empresa, args.idioma)}, ensure_ascii=False))
    except (ErroCV, KeyError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"erro": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
