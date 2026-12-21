"""Extrator da Michael Page. A empresa é anônima e o salário não aparece. A listagem não tem busca por termo."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import extracao  # noqa: E402

BASE = "https://www.michaelpage.com.br"
EMPRESA = "Empresa anônima (Michael Page)"
INICIO = "Sobre nosso cliente"
FIM = "O que está sendo ofertado"
SECAO_SEGUINTE = ("Contato", "Referência da Vaga", "Resumo da vaga", "Candidate-se", "Empregos Similares")
FORA_DO_AR = ("vaga não encontrada", "página não encontrada", "esta vaga não está mais disponível", "404")
VERIFICACAO = ("captcha", "verifique que você é humano", "atividade incomum", "acesso negado", "access denied")
MODALIDADES = {"remoto": "remoto", "home office": "remoto", "híbrido": "hibrido", "hibrido": "hibrido", "presencial": "presencial"}


def bloqueio(texto):
    return "verificacao" if extracao.contem(texto, VERIFICACAO) else None


def _modalidade(cabecalho, resumo):
    for l in cabecalho:
        if l.lower() == "home office":
            return "remoto"
    for l in resumo:
        m = re.match(r"^modelo de trabalho\s*:\s*(.+)$", l, re.I)
        if m:
            return MODALIDADES.get(m.group(1).strip().lower(), "nao_informada")
    return "nao_informada"


def vaga(texto):
    b = bloqueio(texto)
    if b:
        return {"estado": "bloqueio", "bloqueio": b}
    linhas = [l.strip() for l in texto.splitlines()]
    nao_vazias = [l for l in linhas if l]
    if len(nao_vazias) < 3 or extracao.contem("\n".join(nao_vazias[:6]), FORA_DO_AR):
        return {"estado": "fora_do_ar"}
    if INICIO not in linhas:
        return {"estado": "carregando"}
    ini = linhas.index(INICIO)
    try:
        fim_oferta = linhas.index(FIM, ini)
    except ValueError:
        return {"estado": "carregando"}
    fim_secao = next((i for i in range(fim_oferta + 1, len(linhas)) if linhas[i] in SECAO_SEGUINTE), len(linhas))
    descricao = re.sub(r"\n{3,}", "\n\n", "\n".join(linhas[ini:fim_secao])).strip()
    topo = [l for l in linhas[:ini] if l]
    if topo and topo[0].lower() == "voltar à pesquisa":
        topo = topo[1:]
    atualizada = next((re.search(r"\d{2}/\d{2}/\d{4}", l).group(0) for l in topo if re.match(r"^atualizada", l, re.I) and re.search(r"\d{2}/\d{2}/\d{4}", l)), None)
    resumo = []
    if "Resumo da vaga" in linhas:
        i = linhas.index("Resumo da vaga")
        resumo = [l for l in linhas[i + 1:i + 12] if l]
    meta = {"titulo": topo[0] if topo else None, "empresa": EMPRESA, "local": topo[1] if len(topo) > 1 else None,
            "modalidade": _modalidade(topo, resumo), "dias_presenciais": None,
            "publicada": f"atualizada em {atualizada}" if atualizada else None, "salario": None, "candidaturas_na_fonte": None}
    return {"estado": "ok", "metadados": meta, "descricao": descricao}


def lista(texto, termos=None):
    """Cada linha: `<caminho /job-detail/.../ref/jn-...>\\t<título>`. A listagem traz vagas de vários níveis, e o título filtra."""
    if bloqueio(texto):
        return {"bloqueio": bloqueio(texto), "candidatas": [], "vistas": 0, "erros": []}
    candidatas, vistos, vistas = [], set(), 0
    for linha in texto.splitlines():
        caminho, _, titulo = linha.partition("\t")
        m = re.search(r"/job-detail/[^/]+/ref/(jn-[\w-]+)", caminho.strip(), re.I)
        if not m or m.group(1).lower() in vistos:
            continue
        vistos.add(m.group(1).lower())
        vistas += 1
        titulo = titulo.strip()
        if titulo and extracao.combina_com_termos(titulo, termos):
            candidatas.append({"id_fonte": m.group(1).lower(), "titulo": titulo, "empresa": EMPRESA, "local": None, "url": BASE + caminho.strip()})
    if not vistas:
        return {"bloqueio": "quebrada", "candidatas": [], "vistas": 0, "erros": ["a listagem não trouxe nenhum link job-detail"]}
    return {"candidatas": candidatas, "vistas": vistas, "erros": []}


def url_busca(consulta, termo, pagina=1):
    """A fonte só tem a listagem de tecnologia: os termos filtram depois, pelo título. Paginação não testada."""
    return BASE + "/jobs/tecnologia"
