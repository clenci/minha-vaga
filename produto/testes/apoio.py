"""Apoio dos testes de dados: pasta temporária, relógio fixo e fábricas de registros válidos."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))

import armazem  # noqa: E402

HOJE = "2026-12-20"


def regravar_esperado(caminho, texto):
    """Regrava um arquivo esperado (ATUALIZAR=1) e avisa, porque a regravação só vale depois de revisada e aprovada."""
    caminho = Path(caminho)
    antes = caminho.read_text(encoding="utf-8") if caminho.is_file() else None
    if antes != texto:
        caminho.write_text(texto, encoding="utf-8", newline="\n")
        print(f"ATENÇÃO: esperado regravado ({'novo' if antes is None else 'mudou'}): {caminho.relative_to(RAIZ).as_posix()}. "
              "Revise com `python desenvolvimento/esperados.py diferencas` e aprove com `aprovar --revisado`.", file=sys.stderr)


class BaseDados(unittest.TestCase):
    """Cada teste roda em uma pasta de dados própria e com a data fixada em 2026-12-20."""

    def setUp(self):
        self.pasta = tempfile.mkdtemp(prefix="minha-vaga-teste-")
        self._env = {k: os.environ.get(k) for k in ("MINHA_VAGA_DADOS", "MINHA_VAGA_HOJE", "MINHA_VAGA_AGORA")}
        os.environ["MINHA_VAGA_DADOS"] = self.pasta
        os.environ["MINHA_VAGA_HOJE"] = HOJE
        os.environ["MINHA_VAGA_AGORA"] = HOJE + "T12:00:00Z"
        self.addCleanup(self._limpar)

    def _limpar(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.pasta, ignore_errors=True)

    def agora(self, data, hora="12:00:00"):
        os.environ["MINHA_VAGA_AGORA"] = f"{data}T{hora}Z"

    def hoje(self, data):
        os.environ["MINHA_VAGA_HOJE"] = data
        self.agora(data)


def config(**mudancas):
    c = armazem.config_padrao()
    c.update(mudancas)
    return c


def alvo(nome="Liderança de engenharia", **mudancas):
    a = {"versao_formato": 1, "nome": nome, "ativo": True, "cargos": ["Head de Engenharia", "Gerente de Engenharia"],
         "nivel": "Sênior a executivo",
         "formatos": [{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None},
                      {"local": "São Paulo, SP", "modalidade": "hibrido", "dias_presenciais_max": 2}],
         "regimes": ["clt", "pj"], "cv_base": "cv/lideranca/base.json"}
    a.update(mudancas)
    return a


def vaga(id_="linkedin-1", **mudancas):
    fonte, _, id_fonte = id_.partition("-")
    v = {"versao_formato": 1, "id": id_, "fonte": fonte, "id_fonte": id_fonte, "url": f"https://exemplo.com/{id_}",
         "chave_duplicidade": f"empresa a|titulo {id_}", "empresa": "Empresa A", "titulo": "Head de Engenharia",
         "local": "São Paulo, SP", "modalidade": "hibrido", "dias_presenciais": 2, "salario": None, "publicada": None,
         "candidaturas_na_fonte": None, "estado": "nova", "motivo": None, "motivo_descarte": None,
         "motivo_descarte_nota": None, "alvo": None, "capturada_em": HOJE, "lida_em": None, "avaliada_em": None,
         "decidida_em": None, "avaliacao": None, "descricao_arquivo": None}
    v.update(mudancas)
    return v


def avaliacao(nota=4, **mudancas):
    a = {"nota": nota, "resumo": "Liderar times de engenharia de uma plataforma.",
         "fatores": {"modalidade": "Híbrido, 2 dias", "nivel": "Compatível", "encaixe": "Alto"},
         "encaixa": ["Liderança de times grandes."], "lacunas": [], "atencao": [], "leitura": "Vale candidatar."}
    a.update(mudancas)
    return a


def candidatura(id_="linkedin-1", **mudancas):
    c = {"versao_formato": 1, "id": id_, "alvo": "Liderança de engenharia", "enviada_em": HOJE,
         "cv_enviado": f"candidaturas/{id_}/cv-enviado.pdf", "pretensao_informada": {"regime": "clt", "valor": 35000},
         "estado": "aberta", "respostas": [], "encerrada_em": None, "motivo_encerramento": None}
    c.update(mudancas)
    return c
