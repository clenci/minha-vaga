"""Conferência dos playbooks de fonte: estrutura obrigatória e proteção S.1.

Cada fonte do catálogo tem `produto/fontes/<id>/playbook.md`. O playbook só pode usar as ações abstratas do
contrato, e os controles que o `revelar` aciona precisam estar declarados na seção "Controles de leitura",
uma tabela com as colunas Controle, Texto visível, Seletor e Efeito. Nenhum texto visível pode casar com a
lista de proibidos.

Uso:
  python produto/scripts/playbook.py conferir [--fonte ID]
Saída em JSON. Sai com código 1 se houver problema.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fontes  # noqa: E402
import proibidos  # noqa: E402

SECOES = ("Identificação", "Consultas", "Extratores", "Controles de leitura", "Leitura de vaga", "Limites", "Problemas conhecidos", "Amostras")
COLUNAS = ("Controle", "Texto visível", "Seletor", "Efeito")
SEM_CONTROLE = "nenhum"
ORIGENS = ("verificado", "registrado", "não verificada")


def secoes(texto):
    """Seções de nível 2 do playbook: título para conteúdo."""
    partes = re.split(r"^## +(.+?) *$", texto, flags=re.M)
    return {partes[i].strip(): partes[i + 1] for i in range(1, len(partes) - 1, 2)}


def controles(conteudo):
    """Linhas da tabela de controles. Devolve (lista de dicts, problemas de formato)."""
    linhas = [l.strip() for l in conteudo.splitlines() if l.strip().startswith("|")]
    if not linhas:
        return [], [] if SEM_CONTROLE in conteudo.lower() else ["a seção não tem a tabela de controles nem a palavra 'nenhum'"]
    cabecalho = [c.strip() for c in linhas[0].strip("|").split("|")]
    if tuple(cabecalho) != COLUNAS:
        return [], [f"a tabela deve ter as colunas {', '.join(COLUNAS)}"]
    itens = []
    for l in linhas[2:]:
        celulas = [c.strip() for c in l.strip("|").split("|")]
        if len(celulas) != len(COLUNAS):
            return itens, [f"linha de controle com {len(celulas)} colunas: {l}"]
        itens.append(dict(zip(COLUNAS, celulas)))
    return itens, []


def conferir_playbook(texto):
    """Problemas de um playbook, em frases. Lista vazia quando está tudo certo."""
    problemas = []
    s = secoes(texto)
    for nome in SECOES:
        if nome not in s:
            problemas.append(f"falta a seção '{nome}'")
        elif not s[nome].strip():
            problemas.append(f"a seção '{nome}' está vazia")
    if "Controles de leitura" in s:
        itens, formato = controles(s["Controles de leitura"])
        problemas += [f"Controles de leitura: {p}" for p in formato]
        for item in itens:
            termo = proibidos.casa(item["Texto visível"])
            if termo:
                problemas.append(f"o controle '{item['Controle']}' tem o texto '{item['Texto visível']}', que casa com o termo proibido '{termo}'")
            if not item["Seletor"] or not item["Efeito"]:
                problemas.append(f"o controle '{item['Controle']}' precisa de seletor e de efeito")
    if "Identificação" in s and not any(o in s["Identificação"].lower() for o in ORIGENS):
        problemas.append("a seção 'Identificação' deve dizer a origem do que se sabe: verificado, registrado ou não verificada")
    return problemas


def conferir(id_=None):
    resultado = {}
    for f in fontes.catalogo():
        if id_ and f["id"] != id_:
            continue
        arquivo = fontes.PASTA / f["id"] / "playbook.md"
        resultado[f["id"]] = ["não existe produto/fontes/" + f["id"] + "/playbook.md"] if not arquivo.is_file() \
            else conferir_playbook(arquivo.read_text(encoding="utf-8"))
    if id_ and not resultado:
        raise fontes.ErroFontes(f"A fonte {id_} não está no catálogo")
    return resultado


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("conferir")
    c.add_argument("--fonte")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        r = conferir(args.fonte)
    except fontes.ErroFontes as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False))
    return 0 if not any(r.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
