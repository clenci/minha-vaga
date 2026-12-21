"""Normalização de texto para comparar empresas e títulos de vaga."""
import re
import unicodedata

# Sufixos societários que não distinguem uma empresa de outra.
SUFIXOS = {"ltda", "sa", "eireli", "me", "epp", "inc", "llc", "ltd", "corp", "gmbh", "cia"}


def normalizar(texto):
    """Minúsculas, sem acento, sem pontuação e com espaços únicos."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", sem_acento.lower())).strip()


def normalizar_empresa(empresa):
    nome = re.sub(r"\bs\.\s?a\b\.?", "sa", empresa or "", flags=re.I)
    partes = normalizar(nome).split()
    while len(partes) > 1 and partes[-1] in SUFIXOS:
        partes.pop()
    return " ".join(partes)


def chave_duplicidade(empresa, titulo):
    return f"{normalizar_empresa(empresa)}|{normalizar(titulo)}"
