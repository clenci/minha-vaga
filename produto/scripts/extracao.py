"""Ajudas comuns dos extratores de fonte: texto sem acento, linhas sem repetição e comparação de títulos com os termos."""
import re
import unicodedata

PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "e", "em", "para", "a", "o", "of", "the", "and"}


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


def contem(texto, termos):
    t = texto.lower()
    return any(x in t for x in termos)


def sem_repetidas(linhas):
    saida = []
    for l in linhas:
        if not saida or saida[-1] != l:
            saida.append(l)
    return saida


def _radicais(texto):
    return {p[:5] for p in re.findall(r"[a-z0-9]+", sem_acento(texto)) if p not in PALAVRAS_VAZIAS and len(p) > 2}


def combina_com_termos(titulo, termos):
    """Generoso de propósito: o título combina se dividir o começo de alguma palavra com algum termo. Sem termos, combina."""
    if not termos:
        return True
    tit = _radicais(titulo)
    return any(tit & _radicais(t) for t in termos)
