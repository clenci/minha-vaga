"""Mostra só a interface pública de um módulo de produto/scripts: nomes, assinaturas e descrições, sem o corpo.

Serve ao agente que gera testes sem ver a implementação: ele escreve os testes a partir do contrato (os documentos) e
usa esta saída só para saber como chamar o código. Não mostra funções privadas (nome começando com `_`), nem o corpo
de nenhuma função, nem os comentários.

Uso:
  python desenvolvimento/interface.py <módulo>        por exemplo: silencio
  python desenvolvimento/interface.py --listar        módulos disponíveis
"""
import argparse
import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "produto" / "scripts"
LIMITE_DO_VALOR = 80


def _publico(nome):
    return not nome.startswith("_")


def _assinatura(no):
    argumentos = ast.unparse(no.args)
    retorno = f" -> {ast.unparse(no.returns)}" if no.returns else ""
    prefixo = "async def" if isinstance(no, ast.AsyncFunctionDef) else "def"
    return f"{prefixo} {no.name}({argumentos}){retorno}"


def _descricao(no, recuo):
    texto = ast.get_docstring(no)
    if not texto:
        return []
    return [f"{recuo}{linha}".rstrip() for linha in texto.splitlines()]


def _constante(no):
    """(nome, valor) de uma constante MAIÚSCULA com valor literal curto; None nos demais casos."""
    if not isinstance(no, (ast.Assign, ast.AnnAssign)):
        return None
    alvos = no.targets if isinstance(no, ast.Assign) else [no.target]
    if len(alvos) != 1 or not isinstance(alvos[0], ast.Name):
        return None
    nome = alvos[0].id
    if not (nome.isupper() and _publico(nome)) or no.value is None:
        return None
    try:
        ast.literal_eval(no.value)
    except (ValueError, SyntaxError):
        return nome, None
    valor = ast.unparse(no.value)
    return nome, valor if len(valor) <= LIMITE_DO_VALOR else None


def interface(codigo, nome_do_modulo):
    arvore = ast.parse(codigo)
    saida = [f"# {nome_do_modulo}"]
    saida += _descricao(arvore, "")
    constantes, funcoes, classes = [], [], []
    for no in arvore.body:
        achada = _constante(no)
        if achada:
            constantes.append(achada)
        elif isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and _publico(no.name):
            funcoes.append(no)
        elif isinstance(no, ast.ClassDef) and _publico(no.name):
            classes.append(no)
    if constantes:
        saida.append("\n## Constantes")
        saida += [f"{n} = {v}" if v is not None else f"{n}" for n, v in constantes]
    if funcoes:
        saida.append("\n## Funções")
        for no in funcoes:
            saida.append(_assinatura(no))
            saida += _descricao(no, "    ")
    for no in classes:
        bases = f"({', '.join(ast.unparse(b) for b in no.bases)})" if no.bases else ""
        saida.append(f"\n## Classe {no.name}{bases}")
        saida += _descricao(no, "")
        for metodo in no.body:
            if isinstance(metodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and _publico(metodo.name):
                saida.append("    " + _assinatura(metodo))
                saida += _descricao(metodo, "        ")
    if len(saida) == 1 + len(_descricao(arvore, "")):
        saida.append("(sem interface pública: o módulo só tem linha de comando ou nomes privados)")
    return "\n".join(saida) + "\n"


def modulos(pasta=PASTA):
    return sorted(p.stem for p in Path(pasta).glob("*.py") if not p.stem.startswith("_"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modulo", nargs="?")
    ap.add_argument("--listar", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.listar or not args.modulo:
        print("\n".join(modulos()))
        return 0
    arquivo = PASTA / f"{args.modulo}.py"
    if not arquivo.is_file():
        print(f"Erro: não existe produto/scripts/{args.modulo}.py. Módulos: {', '.join(modulos())}", file=sys.stderr)
        return 1
    sys.stdout.write(interface(arquivo.read_text(encoding="utf-8"), args.modulo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
