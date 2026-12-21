"""Formatação por idioma, usada como filtros dos templates.

Cada idioma é uma função que devolve o dicionário de filtros. Para acrescentar um idioma,
escreva outra função e registre-a em IDIOMAS.
"""
from datetime import datetime


def _numero(valor):
    return float(valor) if not isinstance(valor, (int, float)) else valor


def _filtros_pt_br():
    def data(valor, modo="curta"):
        d = datetime.fromisoformat(str(valor)[:10])
        return d.strftime("%d/%m/%Y" if modo == "completa" else "%d/%m")

    def data_hora(valor):
        d = datetime.fromisoformat(str(valor))
        return d.strftime("%d/%m às %H:%M")

    def dinheiro(valor):
        n = _numero(valor)
        if float(n).is_integer():
            texto = f"{int(n):,}".replace(",", ".")
        else:
            texto = f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return "R$ " + texto

    def plural(valor, singular, plural_):
        n = int(valor)
        return f"{n} {singular if n == 1 else plural_}"

    def ha_dias(valor):
        n = int(valor)
        if n == 0:
            return "hoje"
        return "há 1 dia" if n == 1 else f"há {n} dias"

    def mil(valor):
        n = _numero(valor) / 1000
        texto = str(int(n)) if float(n).is_integer() else f"{n:.1f}".replace(".", ",")
        return f"R$ {texto} mil"

    return {"data": data, "data_hora": data_hora, "dinheiro": dinheiro,
            "plural": plural, "ha_dias": ha_dias, "mes_ano": _mes_ano, "mil": mil}


def _mes_ano(valor):
    """'2021-03' (ou data completa) vira '03/2021'. Serve a qualquer idioma."""
    ano, mes = str(valor)[:7].split("-")
    return f"{mes}/{ano}"


def _filtros_en():
    def data(valor, modo="curta"):
        d = datetime.fromisoformat(str(valor)[:10])
        return d.strftime("%m/%d/%Y" if modo == "completa" else "%m/%d")

    def data_hora(valor):
        d = datetime.fromisoformat(str(valor))
        return d.strftime("%m/%d at %H:%M")

    def dinheiro(valor):
        n = _numero(valor)
        texto = f"{int(n):,}" if float(n).is_integer() else f"{n:,.2f}"
        return "R$ " + texto

    def plural(valor, singular, plural_):
        n = int(valor)
        return f"{n} {singular if n == 1 else plural_}"

    def ha_dias(valor):
        n = int(valor)
        if n == 0:
            return "today"
        return "1 day ago" if n == 1 else f"{n} days ago"

    def mil(valor):
        n = _numero(valor) / 1000
        texto = str(int(n)) if float(n).is_integer() else f"{n:.1f}"
        return f"R$ {texto}k"

    return {"data": data, "data_hora": data_hora, "dinheiro": dinheiro,
            "plural": plural, "ha_dias": ha_dias, "mes_ano": _mes_ano, "mil": mil}


IDIOMAS = {"pt-BR": _filtros_pt_br, "en": _filtros_en}


def filtros(idioma):
    if idioma not in IDIOMAS:
        raise ValueError(f"idioma sem formatação: {idioma}")
    return IDIOMAS[idioma]()
