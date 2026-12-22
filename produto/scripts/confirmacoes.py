"""Confirmações de registro (3.11): molde fixo com título, linhas e uma só ação em "Próximo".

Serve a envio, resposta, encerramento e correção. A decisão do lote fica em fila.py.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import resumo  # noqa: E402
import silencio  # noqa: E402
import telas  # noqa: E402

ESTADO_DA_VAGA = {"nova": "Nova", "filtrada": "Filtrada", "avaliada": "Na fila de decisão", "candidatar": "A candidatar",
                  "preparada": "Pronta para enviar", "descartada": "Descartada", "expirada": "Expirada", "enviada": "Enviada"}
ESTADO_DA_CANDIDATURA = {"aberta": "Aberta", "avancou": "Em processo", "recusada": "Recusada", "sem_retorno": "Sem retorno, encerrada"}
DESFEITO = {"avaliacao": "A avaliação", "filtro": "O filtro", "decisao": "A decisão", "expiracao": "A expiração", "preparo": "O preparo",
            "envio": "O envio", "resposta": "A resposta", "encerramento": "O encerramento"}


def _vaga(id_):
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise armazem.ErroDados(f"A vaga {id_} não foi encontrada. Confira o registro antes de continuar")
    return vaga


def _nome(vaga):
    return f"{vaga['titulo']} · {vaga['empresa']}"


def montar_tela_envio(registro, hoje=None):
    f = telas.filtros()
    vaga = _vaga(registro["id"])
    aviso, encerrar = silencio.datas_do_silencio(registro["enviada_em"])
    linhas = [{"rotulo": "Enviada em", "valor": f["data"](registro["enviada_em"])},
              {"rotulo": "CV", "valor": f"{Path(vaga['cv_aprovado']).name}, guardado como foi enviado"}]
    p = registro.get("pretensao_informada")
    if p:
        linhas.append({"rotulo": "Pretensão", "valor": f"{f['dinheiro'](p['valor'])} {p['regime'].upper()}"})
    linhas.append({"rotulo": "Silêncio", "valor": f"Aviso em {f['data'](aviso.isoformat())} · sugestão de encerrar em {f['data'](encerrar.isoformat())}"})
    return {"titulo": f"Candidatura registrada: {_nome(vaga)}", "linhas": linhas, "proximo": resumo.texto_da_acao(resumo.proxima_acao(hoje))}


def montar_tela_resposta(registro, hoje=None):
    f = telas.filtros()
    vaga = _vaga(registro["id"])
    ultima = registro["respostas"][-1]
    linhas = [{"rotulo": "Tipo", "valor": "Recusa" if ultima["tipo"] == "negativa" else "Avanço no processo"},
              {"rotulo": "Data", "valor": f["data"](ultima["data"])}]
    if ultima.get("nota"):
        linhas.append({"rotulo": "Nota", "valor": ultima["nota"]})
    linhas.append({"rotulo": "Situação", "valor": ESTADO_DA_CANDIDATURA[registro["estado"]]})
    proximo = ("registrar a próxima resposta quando houver novidade." if registro["estado"] == "avancou"
               else resumo.texto_da_acao(resumo.proxima_acao(hoje)))
    return {"titulo": f"Resposta registrada: {_nome(vaga)}", "linhas": linhas, "proximo": proximo}


def montar_tela_encerramento(registro, hoje=None):
    f = telas.filtros()
    vaga = _vaga(registro["id"])
    dias = (date.fromisoformat(registro["encerrada_em"]) - date.fromisoformat(registro["enviada_em"])).days
    linhas = [{"rotulo": "Situação", "valor": ESTADO_DA_CANDIDATURA[registro["estado"]]},
              {"rotulo": "Encerrada em", "valor": f["data"](registro["encerrada_em"])},
              {"rotulo": "Tempo", "valor": f"{f['plural'](dias, 'dia', 'dias')} desde o envio"}]
    return {"titulo": f"Candidatura encerrada: {_nome(vaga)}", "linhas": linhas, "proximo": resumo.texto_da_acao(resumo.proxima_acao(hoje))}


def montar_tela_correcao(resultado, hoje=None):
    """O que foi desfeito e o estado restaurado. O histórico fica, e a correção é um registro a mais."""
    vaga = _vaga(resultado["id"])
    rotulos = ESTADO_DA_CANDIDATURA if resultado["entidade"] == "candidatura" else ESTADO_DA_VAGA
    linhas = [{"rotulo": "Desfeito", "valor": DESFEITO.get(resultado["desfeito"], resultado["desfeito"])},
              {"rotulo": "Situação agora", "valor": rotulos.get(resultado["para"], str(resultado["para"]))},
              {"rotulo": "Histórico", "valor": "Mantido. A correção é um registro a mais."}]
    return {"titulo": f"Correção registrada: {_nome(vaga)}", "linhas": linhas, "proximo": resumo.texto_da_acao(resumo.proxima_acao(hoje))}
