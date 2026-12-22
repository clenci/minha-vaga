"""Ganchos PreToolUse que dão aos dois agentes de teste isolamento por permissão, e não só por instrução.

Cada agente (`desenvolvimento/.claude/agents/`) chama este arquivo no próprio frontmatter, só enquanto ele roda:

  python guardas.py gerador     # gerador de testes: não lê o código dos módulos nem os testes deles
  python guardas.py avaliador   # avaliador: lê tudo, não escreve no repositório e nunca aprova esperado

Entrada: o JSON do gancho PreToolUse, pela entrada padrão. Saída: código 2 e o motivo em stderr para bloquear, código 0
para deixar passar. Diferente do gancho do produto, aqui uma falha do próprio gancho BLOQUEIA: um isolamento que se
desliga sozinho não isola.

O que isto garante, e o que não garante: barra os caminhos diretos (ler o arquivo, buscar dentro dele, listar com
`cat`, `git show`, redirecionar saída) e deixa passar só uma lista curta de comandos. Um script Python escrito pelo
próprio agente ainda poderia abrir um arquivo. O objetivo é impedir o acidente e deixar o contorno à vista da revisão,
não resistir a um agente que queira burlar.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TEMP = Path(tempfile.gettempdir()).resolve()

# O gerador só lê o contrato (documentos, esquemas, amostras, procedimentos) e as ferramentas de apoio.
LEITURA_DO_GERADOR = [RAIZ / p for p in ("docs", "produto/schemas", "produto/templates", "produto/procedimentos",
                                         "produto/fontes", "produto/exemplos", "produto/testes/telas", "produto/testes/cv",
                                         ".claude/skills", ".claude/agents", "desenvolvimento")]
ARQUIVOS_DO_GERADOR = [RAIZ / "produto/testes/apoio.py", RAIZ / "produto/testes/test_esperados.py"]
CAIXA_PRETA = re.compile(r"^test_\w+_caixa_preta\w*\.py$")

PROGRAMAS_LIVRES = {"ls", "dir", "pwd", "cd", "echo", "export", "true"}
PROGRAMAS_DE_FILTRO = {"head", "tail", "wc", "sort", "uniq", "grep", "cut", "tr"}
GIT_DE_LEITURA = {"status", "diff", "log", "show", "ls-files", "rev-parse", "blame", "grep", "branch"}
FERRAMENTAS = {n: RAIZ / "desenvolvimento" / f"{n}.py" for n in ("interface", "executar", "mutar", "esperados")}
SKILLS = RAIZ / "produto" / "scripts" / "skills.py"
PYTHON_DO_GERADOR = [FERRAMENTAS["interface"], FERRAMENTAS["executar"]]
PYTHON_DO_AVALIADOR = [FERRAMENTAS["interface"], FERRAMENTAS["mutar"], FERRAMENTAS["executar"]]


class Bloqueio(Exception):
    pass


def _forma(caminho):
    return os.path.normcase(os.path.normpath(str(caminho)))


def _sob(caminho, base):
    c, b = _forma(caminho), _forma(base)
    return c == b or c.startswith(b + os.sep)


def _absoluto(valor, cwd):
    p = Path(str(valor))
    if not p.is_absolute():
        p = Path(cwd or RAIZ) / p
    try:
        return p.resolve()
    except OSError:
        return p


def _nega(motivo):
    raise Bloqueio(motivo)


# ---- caminhos

def _pode_ler_o_gerador(caminho):
    if _sob(caminho, TEMP) and not _sob(caminho, RAIZ):
        return True
    if not _sob(caminho, RAIZ):
        return False
    if any(_forma(caminho) == _forma(a) for a in ARQUIVOS_DO_GERADOR):
        return True
    if CAIXA_PRETA.match(caminho.name) and _forma(caminho.parent) == _forma(RAIZ / "produto/testes"):
        return True
    if caminho.suffix == ".py":
        return _sob(caminho, RAIZ / "desenvolvimento")
    if caminho.parent == RAIZ and caminho.suffix == ".md":
        return True
    return any(_sob(caminho, base) for base in LEITURA_DO_GERADOR)


def _pode_escrever_o_gerador(caminho):
    if _sob(caminho, RAIZ):
        return _forma(caminho.parent) == _forma(RAIZ / "produto/testes") and bool(CAIXA_PRETA.match(caminho.name))
    return _sob(caminho, TEMP)


def _caminho_da_ferramenta(entrada, cwd):
    valor = entrada.get("file_path") or entrada.get("path")
    return _absoluto(valor, cwd) if valor else None


def _checar_arquivos(papel, ferramenta, entrada, cwd):
    caminho = _caminho_da_ferramenta(entrada, cwd)
    if ferramenta in ("Write", "Edit", "NotebookEdit"):
        if papel == "avaliador":
            _nega("O avaliador não escreve nada: ele só lê. Para alterar uma cópia use `python desenvolvimento/mutar.py`.")
        if caminho is None or not _pode_escrever_o_gerador(caminho):
            _nega("O gerador só escreve o arquivo `produto/testes/test_<módulo>_caixa_preta*.py` e arquivos na pasta temporária "
                  f"do sistema ({TEMP}). Nada mais.")
        return
    if ferramenta == "Glob":
        if caminho is not None and _sob(caminho, RAIZ / "dados"):
            _nega("`dados/` guarda dados pessoais e não é lido.")
        return  # listar nomes de arquivo não mostra código
    if ferramenta in ("Read", "Grep"):
        if ferramenta == "Grep" and caminho is None:
            _nega("Informe `path` na busca, dentro das pastas que você pode ler (docs/, produto/schemas/ e semelhantes).")
        if caminho is not None and _sob(caminho, RAIZ / "dados"):
            _nega("`dados/` guarda dados pessoais e não é lido.")
        if papel == "avaliador" or caminho is None:
            return
        if not _pode_ler_o_gerador(caminho):
            _nega(f"O gerador não lê {caminho.relative_to(RAIZ) if _sob(caminho, RAIZ) else caminho}: o código dos módulos "
                  "(`produto/scripts/`) e os testes que já existem são fechados para ele, para o teste ser independente. "
                  "Use `python desenvolvimento/interface.py <módulo>` para a interface e os documentos para o contrato.")


# ---- comandos

def _tokens(segmento):
    return [t.strip("\"'") for t in segmento.split()]


def _script(tokens, cwd):
    """O caminho absoluto do script que o `python` vai rodar, resolvido a partir da pasta onde o comando roda."""
    return _absoluto(tokens[1], cwd) if len(tokens) > 1 and not tokens[1].startswith("-") else None


def _e(caminho, alvo):
    return caminho is not None and _forma(caminho) == _forma(alvo)


def _checar_python(papel, tokens, cwd):
    script = _script(tokens, cwd)
    if papel == "gerador":
        if not any(_e(script, s) for s in PYTHON_DO_GERADOR):
            _nega("O gerador roda Python só por `python executar.py <arquivo.py | -m unittest módulo>` (que omite o código dos "
                  "módulos nos erros) ou `python interface.py <módulo>`, a partir da pasta `desenvolvimento/`.")
        if "--tudo" in tokens:
            _nega("`--tudo` mostra o código dos módulos nos erros, e é só do avaliador.")
        return
    resto = [t.lower() for t in tokens[2:]]
    if _e(script, FERRAMENTAS["esperados"]):
        if resto[:1] not in (["verificar"], ["diferencas"]):
            _nega("O avaliador só roda `esperados.py verificar` ou `diferencas`. Aprovar esperado é decisão de uma pessoa.")
    elif _e(script, SKILLS):
        if resto[:1] != ["conferir"]:
            _nega("O avaliador só roda `skills.py conferir`.")
    elif any(_e(script, s) for s in PYTHON_DO_AVALIADOR):
        pass
    elif tokens[1:3] == ["-m", "unittest"]:
        pass
    else:
        _nega("O avaliador roda Python só por: unittest, interface.py, mutar.py, executar.py, `esperados.py verificar|diferencas` "
              "e `skills.py conferir`.")


def _checar_segmento(papel, tokens, depois_de_pipe, cwd):
    while tokens and re.fullmatch(r"\w+=\S*", tokens[0]):
        if tokens[0].split("=")[0].upper() == "ATUALIZAR":
            _nega("`ATUALIZAR` regrava esperados, e isso é decisão de uma pessoa.")
        tokens = tokens[1:]
    if not tokens:
        return
    programa = os.path.basename(tokens[0].replace("\\", "/")).lower().removesuffix(".exe")
    if depois_de_pipe:
        if programa not in PROGRAMAS_DE_FILTRO:
            _nega(f"Depois de `|` só filtros de saída ({', '.join(sorted(PROGRAMAS_DE_FILTRO))}).")
        return
    if programa in PROGRAMAS_LIVRES:
        return
    if programa in ("python", "python3", "py"):
        _checar_python(papel, tokens, cwd)
        return
    if programa == "git" and papel == "avaliador":
        sub = next((t for t in tokens[1:] if not t.startswith("-")), "")
        if sub not in GIT_DE_LEITURA:
            _nega("O avaliador só usa Git de leitura (status, diff, log, show, ls-files, blame).")
        if sub == "branch" and len(tokens) > 2:
            _nega("O avaliador só lista branches; não cria nem apaga.")
        return
    quem = "O gerador" if papel == "gerador" else "O avaliador"
    _nega(f"{quem} não pode rodar `{programa}`. Os comandos livres são: {', '.join(sorted(PROGRAMAS_LIVRES))}.")


def _checar_comando(papel, comando, cwd):
    limpo = comando.replace("2>&1", " ")
    if re.search(r"ATUALIZAR", limpo, flags=re.I):
        _nega("`ATUALIZAR` regrava esperados, e isso é decisão de uma pessoa.")
    if re.search(r"[<>`]|\$\(", limpo):
        _nega("Sem redirecionamento (`<`, `>`) nem substituição de comando (`` ` ``, `$(`). Escreva arquivos com a ferramenta "
              "de escrita, quando o seu papel permitir.")
    pedacos = re.split(r"(&&|\|\||;|\||\n)", limpo)
    depois_de_pipe = False
    for pedaco in pedacos:
        if pedaco in ("&&", "||", ";", "\n"):
            depois_de_pipe = False
        elif pedaco == "|":
            depois_de_pipe = True
        elif pedaco.strip():
            _checar_segmento(papel, _tokens(pedaco), depois_de_pipe, cwd)


def decidir(papel, evento):
    """O texto do bloqueio, ou None se a chamada pode seguir."""
    if papel not in ("gerador", "avaliador"):
        return f"Papel desconhecido: {papel}"
    ferramenta = evento.get("tool_name") or ""
    entrada = evento.get("tool_input") or {}
    cwd = evento.get("cwd")
    try:
        if ferramenta == "Bash":
            _checar_comando(papel, entrada.get("command") or "", cwd)
        else:
            _checar_arquivos(papel, ferramenta, entrada, cwd)
    except Bloqueio as b:
        return f"Bloqueado pelo isolamento do {papel}: {b}"
    return None


def main(argv=None, entrada=None):
    argumentos = list(sys.argv[1:] if argv is None else argv)
    try:
        evento = json.loads(entrada if entrada is not None else sys.stdin.read())
        motivo = decidir(argumentos[0] if argumentos else "", evento)
    except Exception as erro:  # um isolamento que se desliga sozinho não isola
        motivo = f"Bloqueado: o gancho de isolamento falhou ({type(erro).__name__}) e, na dúvida, não deixa passar."
    if motivo:
        print(motivo, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
