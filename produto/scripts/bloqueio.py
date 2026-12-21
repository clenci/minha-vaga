"""Gancho que bloqueia `git commit` quando há arquivo de dados na área de preparação (segunda camada).

A proteção real dos dados pessoais é o `.gitignore`: a pasta `dados/` nunca entra no git. Este gancho só alcança
os comandos que o próprio Claude roda. Ele recusa:
  - `git commit` quando algum arquivo de `dados/` está na área de preparação ou já é rastreado pelo git;
  - `git add` forçado (-f, --force), que poderia levar dados/ para a área de preparação mesmo ignorada.

Entrada: o JSON do gancho PreToolUse, pela entrada padrão. Saída: código 2 e o motivo em stderr para bloquear,
código 0 para deixar passar. Qualquer falha do próprio gancho deixa passar.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MOTIVO = ("Bloqueado pelo minha-vaga: {o_que}. A pasta dados/ guarda dados pessoais e nunca vai para o git. "
          "Tire esses arquivos da área de preparação (git restore --staged dados) e repita.")
COMMIT = re.compile(r"(^|[;&|(\s])git\s+(-\S+\s+(\S+\s+)?)*commit(?![-\w])")
ADD_FORCADO = re.compile(r"(^|[;&|(\s])git\s+(-\S+\s+(\S+\s+)?)*add\b[^;&|]*\s(--force\b|-[a-zA-Z]*f[a-zA-Z]*\b)")


def _git(args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=20)
    return r.stdout.split("\n") if r.returncode == 0 else []


def motivo_do_bloqueio(comando, cwd=None):
    """O texto do bloqueio, ou None se o comando pode seguir."""
    cwd = str(cwd or RAIZ)
    if ADD_FORCADO.search(comando):
        return MOTIVO.format(o_que="`git add` forçado, que pode levar arquivos de dados/ para o commit")
    if COMMIT.search(comando):
        preparados = [a for a in _git(["diff", "--cached", "--name-only", "--", "dados"], cwd) if a.strip()]
        rastreados = [a for a in _git(["ls-files", "--", "dados"], cwd) if a.strip()]
        if preparados or rastreados:
            exemplo = (preparados or rastreados)[0]
            return MOTIVO.format(o_que=f"há arquivo de dados/ no commit ou no repositório ({exemplo})")
    return None


def main(argv=None, entrada=None):
    try:
        evento = json.loads(entrada if entrada is not None else sys.stdin.read())
        if evento.get("tool_name") not in (None, "Bash"):
            return 0
        comando = (evento.get("tool_input") or {}).get("command") or ""
        motivo = motivo_do_bloqueio(comando, evento.get("cwd"))
    except Exception:  # o gancho nunca bloqueia por defeito próprio
        return 0
    if motivo:
        print(motivo, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
