"""Atualização do produto: traz a versão nova pelo git e roda as migrações de formato dos dados.

O produto é um clone. A regra que torna a atualização limpa: a pessoa nunca edita arquivo rastreado pelo git, e toda
personalização vive em `dados/`. Por isso a atualização é um `git pull --ff-only`, que nunca mescla nem sobrescreve.
`verificar` só consulta (faz um `git fetch`). `aplicar` traz as mudanças e migra os dados, e a skill só o chama
depois da confirmação da pessoa.

Uso:
  python produto/scripts/atualizar.py verificar
  python produto/scripts/atualizar.py aplicar
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import migracoes  # noqa: E402
from armazem import ErroDados  # noqa: E402

RAIZ = armazem.RAIZ
MAX_COMMITS = 15


class ErroAtualizacao(ErroDados):
    pass


def _git(args, raiz, tempo=60):
    try:
        r = subprocess.run(["git", *args], cwd=str(raiz), capture_output=True, text=True, encoding="utf-8", timeout=tempo)
    except FileNotFoundError:
        raise ErroAtualizacao("O git não está instalado, e a atualização depende dele. Instale o git e tente de novo")
    except subprocess.TimeoutExpired:
        raise ErroAtualizacao("O git demorou demais para responder. Confira a conexão e tente de novo")
    return r.returncode, r.stdout.rstrip("\r\n"), r.stderr.strip()


def verificar(raiz=RAIZ, buscar=True):
    """O que a atualização faria. `estado` diz o caminho: atualizado, ha_novidades, alteracoes_locais, divergente,
    sem_repositorio, sem_upstream ou sem_rede."""
    saida = {"estado": None, "alteracoes_locais": [], "novidades": 0, "commits": [], "migracoes": migracoes.pendentes()}
    codigo, _, _ = _git(["rev-parse", "--is-inside-work-tree"], raiz)
    if codigo != 0:
        saida["estado"] = "sem_repositorio"
        return saida
    _, status, _ = _git(["status", "--porcelain", "--untracked-files=no"], raiz)
    saida["alteracoes_locais"] = [linha[3:] for linha in status.splitlines() if linha.strip()]
    if saida["alteracoes_locais"]:
        saida["estado"] = "alteracoes_locais"
        return saida
    codigo, _, _ = _git(["rev-parse", "--abbrev-ref", "@{u}"], raiz)
    if codigo != 0:
        saida["estado"] = "sem_upstream"
        return saida
    if buscar:
        codigo, _, erro = _git(["fetch", "--quiet"], raiz)
        if codigo != 0:
            saida["estado"], saida["detalhe"] = "sem_rede", erro.splitlines()[-1] if erro else "o fetch falhou"
            return saida
    _, atras, _ = _git(["rev-list", "--count", "HEAD..@{u}"], raiz)
    _, adiante, _ = _git(["rev-list", "--count", "@{u}..HEAD"], raiz)
    saida["novidades"] = int(atras or 0)
    if int(adiante or 0) and saida["novidades"]:
        saida["estado"] = "divergente"
    elif saida["novidades"]:
        saida["estado"] = "ha_novidades"
        _, log, _ = _git(["log", "--pretty=%s", f"-{MAX_COMMITS}", "HEAD..@{u}"], raiz)
        saida["commits"] = log.splitlines()
    else:
        saida["estado"] = "atualizado"
    return saida


def aplicar(raiz=RAIZ, buscar=True):
    """Traz as mudanças (só avanço, sem mesclar) e migra os dados. Recusa qualquer outro estado."""
    antes = verificar(raiz, buscar)
    if antes["estado"] not in ("ha_novidades", "atualizado"):
        raise ErroAtualizacao(f"Não dá para atualizar agora: {antes['estado']}. Rode a verificação e siga o que ela diz")
    _, de, _ = _git(["rev-parse", "HEAD"], raiz)
    if antes["estado"] == "ha_novidades":
        codigo, _, erro = _git(["pull", "--ff-only", "--quiet"], raiz)
        if codigo != 0:
            raise ErroAtualizacao(f"O git não conseguiu atualizar: {erro.splitlines()[-1] if erro else 'erro desconhecido'}. Nada foi alterado")
    _, para, _ = _git(["rev-parse", "HEAD"], raiz)
    _, mudou, _ = _git(["diff", "--name-only", de, para], raiz)
    arquivos = mudou.splitlines()
    resultado = {"de": de[:7], "para": para[:7], "novidades": antes["novidades"],
                 "recarregar": any(a.startswith((".claude/", "CLAUDE.md")) for a in arquivos),
                 "migracao": migracoes.migrar()}
    return resultado


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("verificar")
    sub.add_parser("aplicar")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        print(json.dumps(verificar() if args.comando == "verificar" else aplicar(), ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
