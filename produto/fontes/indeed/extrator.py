"""Extrator do Indeed (leitura de vaga). A busca ainda não tem extrator: o agente lê os cartões e preenche o contrato."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import extracao  # noqa: E402

INICIO = "Início do conteúdo principal"
FIM = "Denunciar anúncio"
MARCADOR_DESCRICAO = "Descrição completa da vaga"
FORA_DO_AR = ("não está mais disponível", "vaga foi removida", "this job has expired", "vaga expirou")
VERIFICACAO = ("captcha", "verifique que você é humano", "verificação adicional", "additional verification", "atividade incomum")
MODALIDADES = {"home office": "remoto", "remoto": "remoto", "híbrido": "hibrido", "hibrido": "hibrido", "presencial": "presencial"}


def bloqueio(texto):
    return "verificacao" if extracao.contem(texto, VERIFICACAO) else None


def vaga(texto):
    b = bloqueio(texto)
    if b:
        return {"estado": "bloqueio", "bloqueio": b}
    linhas = [l.strip() for l in texto.splitlines()]
    nao_vazias = [l for l in linhas if l]
    if len(nao_vazias) < 3 or extracao.contem("\n".join(nao_vazias[:8]), FORA_DO_AR):
        return {"estado": "fora_do_ar"}
    ini = linhas.index(INICIO) + 1 if INICIO in linhas else 0
    if MARCADOR_DESCRICAO not in linhas:
        return {"estado": "carregando"}
    corte = linhas.index(MARCADOR_DESCRICAO, ini)
    fim = linhas.index(FIM, corte) if FIM in linhas[corte:] else len(linhas)
    cabecalho = [l for l in linhas[ini:corte] if l]
    descricao = re.sub(r"\n{3,}", "\n\n", "\n".join(linhas[corte + 1:fim])).strip()
    if not descricao:
        return {"estado": "carregando"}
    modalidade = "nao_informada"
    for l in cabecalho[3:]:
        if l.lower() in MODALIDADES:
            modalidade = MODALIDADES[l.lower()]
            break
    meta = {"titulo": cabecalho[0] if cabecalho else None, "empresa": cabecalho[1] if len(cabecalho) > 1 else None,
            "local": cabecalho[2] if len(cabecalho) > 2 and cabecalho[2].lower() not in MODALIDADES else None,
            "modalidade": modalidade, "dias_presenciais": None, "publicada": None,
            "salario": next((l for l in cabecalho[2:] if re.search(r"R\$\s?\d", l)), None), "candidaturas_na_fonte": None}
    return {"estado": "ok", "metadados": meta, "descricao": descricao}
