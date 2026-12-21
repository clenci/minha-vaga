"""Apoio comum dos construtores de tela: renderização direta e formatos de exibição."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import formatar  # noqa: E402
import renderizar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def idioma():
    return armazem.ler_config().get("idioma", "pt-BR")


def emitir(tela, dados, formato=None):
    """Sem formato, devolve os dados da tela. Com formato (widget ou texto), devolve a tela pronta."""
    if not formato or formato == "json":
        return dados
    return renderizar.renderizar(tela, dados, formato, idioma(), RAIZ)


def filtros():
    return formatar.filtros(idioma())


def imprimir(tela, dados, formato=None):
    """Escreve a tela pronta crua, ou os dados da tela em JSON."""
    import json
    saida = emitir(tela, dados, formato)
    sys.stdout.write(saida if isinstance(saida, str) else json.dumps(saida, ensure_ascii=False) + "\n")


NOMES_FONTE = {"linkedin": "LinkedIn", "gupy": "Gupy", "catho": "Catho", "indeed": "Indeed", "manual": "Entrada manual"}


def nome_fonte(fonte):
    return NOMES_FONTE.get(fonte, fonte.capitalize())


def papel_da_nota(nota):
    """4 e 5 em verde, 3 em amarelo, 1 e 2 em vermelho."""
    return "ok" if nota >= 4 else "atencao" if nota == 3 else "erro"
