"""Regra de silêncio (6.3), fixa: aviso aos 14 dias sem retorno e sugestão de encerrar aos 45.

Os dias contam do último registro: o envio, ou a data mais recente entre as respostas de avanço. O aviso aos 14 dias
vale para a candidatura aberta. A candidatura em processo continua "em processo", mas passa a ser
sugerida para encerrar quando fica 45 dias sem novidade. O produto nunca encerra sozinho: a
sugestão sempre pede a confirmação da pessoa.
"""
from datetime import date, timedelta

AVISO_DIAS = 14
ENCERRAR_DIAS = 45


def _d(texto):
    return date.fromisoformat(texto)


def dias_desde_envio(registro, hoje):
    return (hoje - _d(registro["enviada_em"])).days


def ultima_novidade(registro):
    """A data mais recente entre o envio e as respostas. A ordem do registro não importa: a pessoa pode informar uma data passada."""
    datas = [_d(r["data"]) for r in registro.get("respostas") or []]
    return max(datas + [_d(registro["enviada_em"])])


def _resposta_mais_recente(registro):
    """A resposta de data mais recente; em empate de data, a registrada por último."""
    respostas = registro["respostas"]
    return max(enumerate(respostas), key=lambda par: (par[1]["data"], par[0]))[1]


def dias_sem_novidade(registro, hoje):
    return (hoje - ultima_novidade(registro)).days


def datas_do_silencio(enviada_em):
    """Data do aviso e data da sugestão de encerrar, a partir do envio."""
    base = _d(enviada_em)
    return base + timedelta(days=AVISO_DIAS), base + timedelta(days=ENCERRAR_DIAS)


def aberta(registro):
    return registro["estado"] in ("aberta", "avancou")


def esfriou(registro, hoje):
    """Aviso aos 14 dias: só para a candidatura aberta, ainda sem nenhuma resposta."""
    return registro["estado"] == "aberta" and dias_sem_novidade(registro, hoje) >= AVISO_DIAS


def sugerir_encerrar(registro, hoje):
    return aberta(registro) and dias_sem_novidade(registro, hoje) >= ENCERRAR_DIAS


def pede_atencao(registro, hoje):
    return esfriou(registro, hoje) or sugerir_encerrar(registro, hoje)


def situacao(registro, hoje):
    """Rótulo e papel da situação, para o painel."""
    estado = registro["estado"]
    if estado == "recusada":
        return {"rotulo": "Recusada", "papel": "neutro"}
    if estado == "sem_retorno":
        return {"rotulo": "Sem retorno, encerrada", "papel": "neutro"}
    if estado == "avancou":
        nota = (_resposta_mais_recente(registro).get("nota") or "").strip()
        return {"rotulo": f"Em processo · {nota}" if nota else "Em processo", "papel": "processo"}
    dias = dias_sem_novidade(registro, hoje)
    if dias >= AVISO_DIAS:
        return {"rotulo": f"Sem retorno há {dias} dias", "papel": "atencao"}
    return {"rotulo": "Aberta", "papel": "ok"}


def faltam_para_encerrar(registro, hoje):
    return max(0, ENCERRAR_DIAS - dias_sem_novidade(registro, hoje))
