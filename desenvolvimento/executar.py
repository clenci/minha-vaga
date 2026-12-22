"""Roda um comando Python do projeto sem deixar o código dos módulos aparecer nos erros.

O gerador de testes não pode ler `produto/scripts/`. Um erro de execução, porém, imprime as linhas do código em que
falhou (o traceback). Este executor roda o comando como filho, e na saída troca cada quadro do traceback que aponta
para `produto/scripts/` por uma linha de aviso. Os nomes de arquivo, de função e a mensagem do erro continuam.

  python desenvolvimento/executar.py -m unittest produto.testes.test_silencio_caixa_preta
  python desenvolvimento/executar.py <arquivo.py> [argumentos]
  python desenvolvimento/executar.py --tudo ...    # sem ocultar nada (só o avaliador, que pode ler o código)

O código de saída é o do comando. A entrada padrão passa direto ao comando.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CODIGO = (RAIZ / "produto" / "scripts").resolve()
QUADRO = re.compile(r'^\s*File "(?P<arquivo>[^"]+)", line \d+(?:, in (?P<funcao>.+))?\s*$')
OMITIDO = '  [quadro de {arquivo}, função {funcao}: código omitido de propósito]'


def _do_codigo(arquivo):
    try:
        caminho = Path(arquivo).resolve()
    except OSError:
        return False
    return os.path.normcase(str(caminho)).startswith(os.path.normcase(str(CODIGO)) + os.sep)


def ocultar_codigo(texto):
    """O texto com os quadros de traceback de `produto/scripts/` trocados por um aviso."""
    saida, pulando = [], False
    for linha in texto.splitlines():
        achou = QUADRO.match(linha)
        if achou:
            pulando = _do_codigo(achou["arquivo"])
            if pulando:
                saida.append(OMITIDO.format(arquivo=Path(achou["arquivo"]).name, funcao=achou["funcao"] or "?"))
                continue
        elif pulando and linha.startswith("    "):
            continue  # linha de código ou marcador do traceback, do quadro omitido
        else:
            pulando = False
        saida.append(linha)
    return "\n".join(saida) + ("\n" if texto.endswith("\n") else "")


def main(argv=None):
    argumentos = list(sys.argv[1:] if argv is None else argv)
    if not argumentos:
        print("Uso: python desenvolvimento/executar.py (-m módulo | arquivo.py) [argumentos]", file=sys.stderr)
        return 2
    tudo = argumentos[:1] == ["--tudo"]
    argumentos = argumentos[1:] if tudo else argumentos
    filtrar = (lambda t: t) if tudo else ocultar_codigo
    ambiente = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, *argumentos], cwd=RAIZ, env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding="utf-8", errors="replace", timeout=600)
    sys.stdout.write(filtrar(r.stdout))
    sys.stderr.write(filtrar(r.stderr))
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
