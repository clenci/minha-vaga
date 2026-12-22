"""Ferramenta do agente avaliador: alterar de propósito uma CÓPIA do projeto e ver se os testes percebem.

O avaliador não escreve no repositório. Para provar que um teste detecta defeito, ele usa estes comandos, que só
tocam uma cópia criada na pasta temporária do sistema:

  python desenvolvimento/mutar.py preparar                          # copia o projeto (sem .git e sem dados/) e diz onde
  python desenvolvimento/mutar.py aplicar COPIA ARQUIVO "de" "para" # troca um trecho que aparece uma única vez
  python desenvolvimento/mutar.py testar COPIA MODULO_DE_TESTE...   # roda os testes na cópia e resume
  python desenvolvimento/mutar.py limpar COPIA                      # apaga a cópia

`ARQUIVO` é relativo à raiz da cópia (por exemplo `produto/scripts/silencio.py`). `MODULO_DE_TESTE` é o nome de módulo
do unittest (por exemplo `produto.testes.test_silencio_caixa_preta`). A saída é JSON; erros saem em JSON, em stderr,
com código 1.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TEMP = Path(tempfile.gettempdir()).resolve()
PREFIXO = "minha-vaga-mutacao-"
IGNORAR = shutil.ignore_patterns(".git", "dados", "__pycache__", "*.pyc")


class ErroMutacao(Exception):
    pass


def _dentro(caminho, base):
    c, b = os.path.normcase(str(caminho)), os.path.normcase(str(base))
    return c == b or c.startswith(b + os.sep)


def _copia(valor):
    """A raiz da cópia, só se for uma que este comando criou."""
    caminho = Path(valor).resolve()
    if not (_dentro(caminho, TEMP) and caminho.parent.name.startswith(PREFIXO) and (caminho / "produto").is_dir()):
        raise ErroMutacao(f"{valor} não é uma cópia criada por `mutar.py preparar`")
    return caminho


def preparar():
    pasta = Path(tempfile.mkdtemp(prefix=PREFIXO))
    destino = pasta / "projeto"
    shutil.copytree(RAIZ, destino, ignore=IGNORAR)
    return {"copia": str(destino)}


def aplicar(copia, arquivo, de, para):
    raiz = _copia(copia)
    alvo = (raiz / arquivo).resolve()
    if not _dentro(alvo, raiz) or not alvo.is_file():
        raise ErroMutacao(f"{arquivo} não é um arquivo da cópia")
    if de == para:
        raise ErroMutacao("O trecho novo é igual ao antigo: nada a alterar")
    texto = alvo.read_text(encoding="utf-8")
    vezes = texto.count(de)
    if vezes != 1:
        raise ErroMutacao(f"O trecho aparece {vezes} vezes em {arquivo}; use um trecho que apareça uma única vez")
    linha = texto[:texto.index(de)].count("\n") + 1
    alvo.write_text(texto.replace(de, para), encoding="utf-8", newline="")
    return {"arquivo": arquivo, "linha": linha, "de": de, "para": para}


def testar(copia, modulos):
    raiz = _copia(copia)
    if not modulos or not all(re.fullmatch(r"[\w.]+", m) for m in modulos):
        raise ErroMutacao("Informe os módulos de teste, por exemplo produto.testes.test_silencio_caixa_preta")
    ambiente = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    ambiente.pop("ATUALIZAR", None)
    r = subprocess.run([sys.executable, "-m", "unittest", *modulos], cwd=raiz, env=ambiente, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    saida = r.stderr + r.stdout
    falhas = re.findall(r"^(?:FAIL|ERROR): (\S+) \(([^)]*)\)", saida, flags=re.M)
    executados = re.search(r"^Ran (\d+) tests?", saida, flags=re.M)
    return {"resultado": "ok" if r.returncode == 0 else "falhou",
            "executados": int(executados.group(1)) if executados else 0,
            "detectado": r.returncode != 0,
            "falhas": sorted({f"{m} ({c.split('.')[-2] if '.' in c else c})" for m, c in falhas})[:25]}


def limpar(copia):
    raiz = _copia(copia)

    def liberar(funcao, caminho, _):
        os.chmod(caminho, stat.S_IWRITE)
        funcao(caminho)

    shutil.rmtree(raiz.parent, onerror=liberar)
    return {"apagada": str(raiz)}


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    try:
        if a[:1] == ["preparar"] and len(a) == 1:
            r = preparar()
        elif a[:1] == ["aplicar"] and len(a) == 5:
            r = aplicar(*a[1:])
        elif a[:1] == ["testar"] and len(a) >= 3:
            r = testar(a[1], a[2:])
        elif a[:1] == ["limpar"] and len(a) == 2:
            r = limpar(a[1])
        else:
            raise ErroMutacao("Uso: mutar.py preparar | aplicar COPIA ARQUIVO DE PARA | testar COPIA MODULO... | limpar COPIA")
    except (ErroMutacao, OSError, UnicodeDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
