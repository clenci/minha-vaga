"""Verificador das skills, dos agentes e dos procedimentos.

O Claude Code ignora em silêncio campo de cabeçalho que não conhece, e uma skill não tem como falhar num
teste de comportamento. Por isso este script confere, antes de tudo, o que dá para conferir: nomes e campos
dos cabeçalhos, as ferramentas de cada agente, os comandos e caminhos citados nos textos e as regras de
segurança (só o agente leitor navega; a lista de proibidos dele é a do `proibidos.py`).

Uso:
  python produto/scripts/skills.py conferir
Saída em JSON, com os problemas por arquivo. Sai com código 1 se houver algum.
"""
import contextlib
import importlib.util
import io
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import proibidos  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent

# Campos do cabeçalho conforme a documentação do Claude Code. Quem não consta aqui é ignorado em silêncio.
CAMPOS_DE_SKILL = {"name", "description", "when_to_use", "argument-hint", "arguments", "disable-model-invocation", "user-invocable",
                   "allowed-tools", "disallowed-tools", "model", "effort", "context", "agent", "background", "hooks", "paths",
                   "shell", "metadata", "license", "compatibility"}
CAMPOS_DE_AGENTE = {"name", "description", "tools", "disallowedTools", "model", "permissionMode", "maxTurns", "autoCompactWindow",
                    "skills", "mcpServers", "hooks", "memory", "background", "omitClaudeMd", "effort", "isolation", "color",
                    "initialPrompt", "experimental"}

SKILLS = ("minha-vaga", "minha-vaga-alvos", "minha-vaga-fontes", "minha-vaga-triagem", "minha-vaga-candidaturas")
ESPECIALISTAS = SKILLS[1:]
SKILLS_SEM_NAVEGADOR = tuple(s for s in SKILLS if s != "minha-vaga-fontes")
AGENTES = ("leitor-de-fonte", "avaliador-de-vaga")
NAVEGADOR = "mcp__claude-in-chrome__*"
PROIBIDAS_NO_AGENTE = {"leitor-de-fonte": {"Bash", "Edit", "WebFetch", "WebSearch", "NotebookEdit"},
                       "avaliador-de-vaga": {"Bash", "Edit", "WebFetch", "WebSearch", "NotebookEdit"}}
ROTEAMENTO = {"alvos": "minha-vaga-alvos", "buscar": "minha-vaga-triagem", "avaliar": "minha-vaga-triagem",
              "preparar": "minha-vaga-candidaturas", "candidaturas": "minha-vaga-candidaturas", "fontes": "minha-vaga-fontes",
              "ajustes": "minha-vaga-alvos", "atualizar": "minha-vaga"}
MAX_LINHAS_DA_SKILL = 500
MAX_DESCRICAO = 1500


# ---- cabeçalho

def ler_cabecalho(texto):
    """Devolve (campos, problemas, corpo). O cabeçalho só aceita `chave: valor` numa linha."""
    problemas = []
    if not texto.startswith("---\n") and not texto.startswith("---\r\n"):
        return {}, ["falta o cabeçalho entre linhas ---"], texto
    resto = texto.split("\n", 1)[1]
    fim = re.search(r"^---\s*$", resto, re.M)
    if not fim:
        return {}, ["o cabeçalho não fecha com ---"], texto
    bloco, corpo = resto[:fim.start()], resto[fim.end():]
    campos = {}
    for linha in bloco.splitlines():
        if not linha.strip():
            continue
        m = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", linha)
        if not m:
            problemas.append(f"linha do cabeçalho fora do formato chave: valor: {linha[:60]}")
            continue
        chave, valor = m.group(1), m.group(2).strip()
        if chave in campos:
            problemas.append(f"campo repetido no cabeçalho: {chave}")
        campos[chave] = valor.strip("\"'")
    return campos, problemas, corpo


def _lista(valor):
    return [x.strip() for x in (valor or "").strip("[]").split(",") if x.strip()]


# ---- comandos e caminhos citados

@lru_cache(maxsize=None)
def _modulo(nome):
    arquivo = SCRIPTS / f"{nome}.py"
    if not arquivo.is_file():
        return None
    spec = importlib.util.spec_from_file_location(f"verificado_{nome}", arquivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@lru_cache(maxsize=None)
def _ajuda(script, sub):
    """(válido, opções) de `script sub`, pedindo a ajuda ao próprio argparse. Sem sub, só confere o script."""
    modulo = _modulo(script)
    if modulo is None or not hasattr(modulo, "main"):
        return False, frozenset()
    saida, erro = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
        try:
            modulo.main(([sub] if sub else []) + ["--help"])
        except SystemExit as e:
            if e.code not in (0, None):
                return False, frozenset()
    return True, frozenset(re.findall(r"(?<![\w-])--[a-z][a-z-]*", saida.getvalue()))


_COMANDO = re.compile(r"(?:python\s+produto/scripts/)?\b([a-z_]+)\.py\b([^`\n]*)")


def conferir_comandos(texto):
    """Todo script citado existe, com o subcomando e as opções que o texto usa."""
    problemas = []
    for m in _COMANDO.finditer(texto):
        script, resto = m.group(1), m.group(2)
        if script in ("extrator", "__init__") or not (SCRIPTS / f"{script}.py").is_file():
            if m.group(0).startswith("python produto/scripts/"):
                problemas.append(f"o script {script}.py não existe")
            continue
        tokens = resto.split()
        sub = tokens[0] if tokens and re.match(r"^[a-z][a-z-]*$", tokens[0]) else None
        valido, _ = _ajuda(script, sub)
        if not valido:
            problemas.append(f"{script}.py {sub or ''}: comando inexistente".replace("  ", " "))
            continue
        _, opcoes = _ajuda(script, sub)
        for opcao in re.findall(r"(?<![\w-])--[a-z][a-z-]*", resto):
            if opcao not in opcoes and opcao != "--help":
                problemas.append(f"{script}.py {sub or ''}: a opção {opcao} não existe".replace("  ", " "))
    return sorted(set(problemas))


_CAMINHO = re.compile(r"(?<![A-Za-z0-9_])(?:produto|\.claude)/[A-Za-z0-9_./-]*[A-Za-z0-9_/]")


def conferir_caminhos(texto, raiz=RAIZ):
    """Todo caminho de `produto/` ou `.claude/` citado existe. Caminho com marcador (<fonte>, *) é cortado no marcador e confere o pai."""
    problemas = []
    for m in _CAMINHO.finditer(texto):
        caminho = m.group(0)
        seguinte = texto[m.end():m.end() + 1]
        if seguinte in ("<", "*", "{"):
            caminho = caminho.rsplit("/", 1)[0] + "/" if "/" in caminho else caminho
        if not (raiz / caminho).exists():
            problemas.append(f"o caminho {caminho} não existe")
    return sorted(set(problemas))


def conferir_links(texto, pasta):
    """Links relativos em Markdown apontam para arquivos que existem."""
    problemas = []
    for alvo in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", texto):
        if re.match(r"^[a-z]+://", alvo) or alvo.startswith("mailto:"):
            continue
        if not (pasta / alvo).exists():
            problemas.append(f"o link {alvo} não aponta para um arquivo")
    return sorted(set(problemas))


def conferir_texto(texto, raiz=RAIZ, pasta=None):
    problemas = conferir_comandos(texto) + conferir_caminhos(texto, raiz)
    if pasta is not None:
        problemas += conferir_links(texto, pasta)
    if "mcp__claude-in-chrome" in texto:
        problemas.append("cita as ferramentas do navegador, que só o driver e o agente leitor podem citar")
    return problemas


# ---- skills

def conferir_skill(pasta, raiz=RAIZ):
    problemas = []
    nome = pasta.name
    arquivo = pasta / "SKILL.md"
    if nome not in SKILLS:
        problemas.append(f"a skill {nome} não está entre as cinco do produto")
    if not arquivo.is_file():
        return {f"{nome}/SKILL.md": ["não existe"]}
    texto = arquivo.read_text(encoding="utf-8")
    campos, erros, corpo = ler_cabecalho(texto)
    problemas += erros
    for campo in campos:
        if campo not in CAMPOS_DE_SKILL:
            problemas.append(f"campo desconhecido no cabeçalho (seria ignorado em silêncio): {campo}")
    if campos.get("name") != nome:
        problemas.append(f"o nome ({campos.get('name')}) deve ser o da pasta ({nome})")
    descricao = campos.get("description", "")
    if not descricao:
        problemas.append("falta a descrição, que o Claude usa para decidir quando acionar a skill")
    elif len(descricao) > MAX_DESCRICAO:
        problemas.append(f"a descrição passa de {MAX_DESCRICAO} caracteres")
    if "disable-model-invocation" in campos:
        problemas.append("nenhuma skill leva disable-model-invocation: o disparo por frase natural é desejado")
    if nome in ESPECIALISTAS and campos.get("user-invocable") != "false":
        problemas.append("a skill especialista deve levar user-invocable: false, para não aparecer entre os comandos digitáveis")
    if nome == "minha-vaga" and campos.get("user-invocable") == "false":
        problemas.append("a skill minha-vaga é a única digitável: não pode ter user-invocable: false")
    bloqueadas = _lista(campos.get("disallowed-tools"))
    if nome in SKILLS_SEM_NAVEGADOR and NAVEGADOR not in bloqueadas:
        problemas.append(f"falta {NAVEGADOR} em disallowed-tools: só o agente leitor, chamado pela minha-vaga-fontes, navega")
    if nome == "minha-vaga-fontes" and NAVEGADOR in bloqueadas:
        problemas.append("a minha-vaga-fontes chama o agente leitor: não pode bloquear o navegador")
    if len(texto.splitlines()) > MAX_LINHAS_DA_SKILL:
        problemas.append(f"o SKILL.md passa de {MAX_LINHAS_DA_SKILL} linhas: leve o detalhe para um procedimento")
    problemas += conferir_texto(corpo, raiz, pasta)
    resultado = {f"{nome}/SKILL.md": problemas}
    for extra in sorted(pasta.glob("*.md")):
        if extra.name == "SKILL.md":
            continue
        p = conferir_texto(extra.read_text(encoding="utf-8"), raiz, pasta)
        if extra.name not in corpo:
            p.append("o procedimento não é citado no SKILL.md, então a skill nunca o lerá")
        resultado[f"{nome}/{extra.name}"] = p
    return resultado


def conferir_roteamento(pasta):
    """A tabela da orquestradora cobre todos os argumentos e leva só a skills que existem."""
    arquivo = pasta / "minha-vaga" / "SKILL.md"
    if not arquivo.is_file():
        return []
    texto = arquivo.read_text(encoding="utf-8")
    problemas = []
    for argumento, destino in ROTEAMENTO.items():
        if f"`{argumento}" not in texto:
            problemas.append(f"o roteamento não cita o argumento {argumento}")
        if destino not in texto:
            problemas.append(f"o roteamento não cita a skill {destino}")
        elif destino != "minha-vaga" and not (pasta / destino / "SKILL.md").is_file():
            problemas.append(f"a skill {destino}, do roteamento, não existe")
    return problemas


# ---- agentes

def _bloco_de_proibidos(corpo):
    m = re.search(r"^## Lista de proibidos.*?\n(.*?)(?=^## |\Z)", corpo, re.M | re.S)
    return re.findall(r"^- `([^`]+)`\s*$", m.group(1), re.M) if m else []


def conferir_agente(arquivo, raiz=RAIZ):
    problemas = []
    nome = arquivo.stem
    texto = arquivo.read_text(encoding="utf-8")
    campos, erros, corpo = ler_cabecalho(texto)
    problemas += erros
    for campo in campos:
        if campo not in CAMPOS_DE_AGENTE:
            problemas.append(f"campo desconhecido no cabeçalho (seria ignorado em silêncio): {campo}")
    if nome not in AGENTES:
        problemas.append(f"o agente {nome} não está entre os dois do produto")
    if campos.get("name") != nome:
        problemas.append(f"o nome ({campos.get('name')}) deve ser o do arquivo ({nome})")
    if not campos.get("description"):
        problemas.append("falta a descrição")
    ferramentas = _lista(campos.get("tools"))
    if not ferramentas:
        problemas.append("falta tools: sem ela o agente herda tudo, inclusive o Bash")
    for proibida in sorted(PROIBIDAS_NO_AGENTE.get(nome, set()) & set(ferramentas)):
        problemas.append(f"o agente não pode ter a ferramenta {proibida}")
    if nome == "leitor-de-fonte":
        if NAVEGADOR not in ferramentas:
            problemas.append(f"o leitor precisa de {NAVEGADOR}")
        if "Write" not in ferramentas:
            problemas.append("o leitor precisa de Write para gravar o texto bruto")
        if _bloco_de_proibidos(corpo) != list(proibidos.PROIBIDOS):
            problemas.append("a lista de proibidos do agente difere da de produto/scripts/proibidos.py")
    if nome == "avaliador-de-vaga" and any(f.startswith("mcp__") for f in ferramentas):
        problemas.append("o avaliador não navega: não pode ter ferramentas do navegador")
    sem_navegador = texto.replace(NAVEGADOR, "").replace("mcp__claude-in-chrome__*", "")
    problemas += [p for p in conferir_texto(sem_navegador, raiz) if "navegador" not in p]
    return {f"agents/{arquivo.name}": problemas}


# ---- procedimentos compartilhados

def conferir_procedimentos(pasta, raiz=RAIZ):
    resultado = {}
    for arquivo in sorted(pasta.glob("*.md")):
        resultado[f"procedimentos/{arquivo.name}"] = conferir_texto(arquivo.read_text(encoding="utf-8"), raiz, pasta)
    return resultado


def conferir(raiz=RAIZ):
    """Os problemas por arquivo. Arquivo sem problema aparece com lista vazia."""
    resultado = {}
    skills = raiz / ".claude" / "skills"
    for pasta in sorted(p for p in skills.iterdir() if p.is_dir()) if skills.is_dir() else []:
        resultado.update(conferir_skill(pasta, raiz))
    if skills.is_dir():
        extra = conferir_roteamento(skills)
        if extra:
            resultado.setdefault("minha-vaga/SKILL.md", []).extend(extra)
    agentes = raiz / ".claude" / "agents"
    for arquivo in sorted(agentes.glob("*.md")) if agentes.is_dir() else []:
        resultado.update(conferir_agente(arquivo, raiz))
    procedimentos = raiz / "produto" / "procedimentos"
    if procedimentos.is_dir():
        resultado.update(conferir_procedimentos(procedimentos, raiz))
    return resultado


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_subparsers(dest="comando", required=True).add_parser("conferir")
    ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    resultado = conferir()
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return 1 if any(resultado.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
