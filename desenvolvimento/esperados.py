"""Protege os arquivos esperados (esperado.*) dos testes: a "resposta certa" de cada tela e do CV.

Esses arquivos são gerados pelo próprio código (ATUALIZAR=1). Sem proteção, um erro no código passa despercebido:
basta regravar o esperado e o teste volta a ficar verde. Aqui, cada esperado aprovado tem a sua impressão digital
guardada em produto/testes/esperados.sha256, e um teste falha se algum esperado mudar sem aprovação.

Fluxo, depois de mudar um template ou uma regra de propósito:
  1. ATUALIZAR=1 python -m unittest produto.testes.test_telas   (regrava os esperados)
  2. python desenvolvimento/esperados.py diferencas              (mostra o que mudou, para revisar)
  3. python desenvolvimento/esperados.py aprovar --revisado      (só depois de revisar a diferença)

Uso:
  python desenvolvimento/esperados.py verificar      compara com a lista de aprovados (sai com 1 se difere)
  python desenvolvimento/esperados.py diferencas     mostra o conteúdo que mudou em relação ao último commit
  python desenvolvimento/esperados.py aprovar --revisado
"""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_DOS_TESTES = Path("produto") / "testes"
LISTA = PASTA_DOS_TESTES / "esperados.sha256"


def impressao(caminho):
    """SHA-256 do arquivo com o fim de linha normalizado, para não variar entre Windows e macOS."""
    conteudo = Path(caminho).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(conteudo).hexdigest()


def esperados_atuais(raiz=RAIZ):
    """{caminho relativo com barras normais: impressão} de todo esperado.* sob produto/testes."""
    base = Path(raiz) / PASTA_DOS_TESTES
    return {p.relative_to(raiz).as_posix(): impressao(p) for p in sorted(base.rglob("esperado.*")) if p.is_file()}


def ler_lista(raiz=RAIZ):
    arquivo = Path(raiz) / LISTA
    if not arquivo.is_file():
        return {}
    saida = {}
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        if linha.strip() and not linha.startswith("#"):
            digest, _, caminho = linha.partition("  ")
            saida[caminho.strip()] = digest.strip()
    return saida


def gravar_lista(atuais, raiz=RAIZ):
    corpo = "# Impressão digital dos esperados aprovados. Gerado por desenvolvimento/esperados.py aprovar; não edite à mão.\n"
    corpo += "".join(f"{digest}  {caminho}\n" for caminho, digest in sorted(atuais.items()))
    (Path(raiz) / LISTA).write_text(corpo, encoding="utf-8", newline="\n")


def comparar(raiz=RAIZ):
    """Devolve (alterados, novos, removidos) em relação à lista de aprovados."""
    aprovados, atuais = ler_lista(raiz), esperados_atuais(raiz)
    alterados = sorted(c for c in atuais if c in aprovados and atuais[c] != aprovados[c])
    novos = sorted(c for c in atuais if c not in aprovados)
    removidos = sorted(c for c in aprovados if c not in atuais)
    return alterados, novos, removidos


def descrever(alterados, novos, removidos):
    linhas = []
    for titulo, itens in (("Alterados", alterados), ("Novos", novos), ("Removidos", removidos)):
        if itens:
            linhas.append(f"{titulo} ({len(itens)}):")
            linhas += [f"  {i}" for i in itens]
    return "\n".join(linhas)


def aprovar(raiz=RAIZ):
    """Grava a lista de aprovados com o estado atual. Devolve o que mudou; vazio se nada mudou."""
    alterados, novos, removidos = comparar(raiz)
    if alterados or novos or removidos:
        gravar_lista(esperados_atuais(raiz), raiz)
    return alterados, novos, removidos


def _diferencas_no_git(caminhos, raiz):
    try:
        r = subprocess.run(["git", "diff", "--no-color", "HEAD", "--", *caminhos], cwd=raiz, capture_output=True,
                           text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("verificar")
    sub.add_parser("diferencas")
    p_aprovar = sub.add_parser("aprovar")
    p_aprovar.add_argument("--revisado", action="store_true", help="confirma que a diferença foi revisada por uma pessoa")
    args = ap.parse_args(argv)

    if args.comando == "verificar":
        mudancas = comparar()
        if not any(mudancas):
            print(f"Os {len(esperados_atuais())} esperados são os aprovados.")
            return 0
        print("Os esperados mudaram sem aprovação:\n" + descrever(*mudancas))
        print("Revise com `python desenvolvimento/esperados.py diferencas` e aprove com `... aprovar --revisado`.")
        return 1

    if args.comando == "diferencas":
        alterados, novos, removidos = comparar()
        if not (alterados or novos or removidos):
            print("Nada mudou em relação à lista de aprovados.")
            return 0
        print(descrever(alterados, novos, removidos) + "\n")
        texto = _diferencas_no_git(alterados + removidos, RAIZ)
        print(texto if texto else "(sem diferença de conteúdo disponível no git: veja os arquivos alterados)")
        for caminho in novos:
            print(f"--- novo: {caminho}\n{(RAIZ / caminho).read_text(encoding='utf-8')}")
        return 0

    if not args.revisado:
        print("Aprovar exige --revisado: confirme que a diferença foi revisada (`diferencas`). Nada foi alterado.", file=sys.stderr)
        return 2
    alterados, novos, removidos = aprovar()
    if not (alterados or novos or removidos):
        print("Nada a aprovar: os esperados já são os aprovados.")
        return 0
    print("Aprovados:\n" + descrever(alterados, novos, removidos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
