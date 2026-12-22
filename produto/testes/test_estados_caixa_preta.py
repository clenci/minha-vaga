"""Testes de caixa-preta de `estados.py`, escritos a partir do contrato (docs/), sem ler o código do módulo.

Contrato usado:
- docs/estrutura-tecnica.md, 5 (Estados e transições) e a linha de `estados.py` na seção 9;
- docs/estrutura-tecnica.md, 4.8 (Evento) e "Gravação e correção" (seção 9);
- docs/plano-de-produto.md, S.2 e S.4;
- docs/interface.md, 3.11 (Correção: "errei, a Empresa B não recusou");
- a descrição pública do módulo (`python desenvolvimento/interface.py estados`).
"""
import json
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(RAIZ / "produto" / "testes"))

import apoio  # noqa: E402
import armazem  # noqa: E402
import estados  # noqa: E402

# Tabela da seção 5, escrita literalmente (de -> para). Estados finais não têm saída.
VAGA_ESTADOS = ["nova", "filtrada", "avaliada", "candidatar", "preparada", "descartada", "expirada", "enviada"]
VAGA_PERMITIDAS = {
    ("nova", "filtrada"), ("nova", "avaliada"),
    ("avaliada", "candidatar"), ("avaliada", "descartada"), ("avaliada", "expirada"),
    ("candidatar", "preparada"),
    ("preparada", "enviada"),
}
CAND_ESTADOS = ["aberta", "avancou", "recusada", "sem_retorno"]
CAND_PERMITIDAS = {
    ("aberta", "avancou"), ("aberta", "recusada"), ("aberta", "sem_retorno"),
    ("avancou", "recusada"), ("avancou", "sem_retorno"),
}
TIPOS_DE_EVENTO = {"busca", "captura", "filtro", "leitura", "avaliacao", "decisao", "expiracao", "preparo",
                   "envio", "resposta", "encerramento", "correcao", "config"}


def sondar(f, *a, **k):
    """Executa f e devolve ('ok', valor) ou ('erro', tipo, mensagem), sem deixar traceback aparecer."""
    try:
        return ("ok", f(*a, **k))
    except Exception as e:  # noqa: BLE001
        return ("erro", type(e).__name__, str(e))


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.iniciar()

    def vaga_em(self, estado, id_="linkedin-1", **campos):
        armazem.gravar_vaga(apoio.vaga(id_, estado=estado, **campos))
        return id_

    def cand_em(self, estado, id_="linkedin-1", **campos):
        armazem.gravar_candidatura(apoio.candidatura(id_, estado=estado, **campos))
        return id_

    def eventos(self, id_=None):
        return armazem.ler_eventos(id_)


# ---------------------------------------------------------------------------
# Seção 5: tabela de transições
# ---------------------------------------------------------------------------

class TabelaDeTransicoes(unittest.TestCase):
    def test_tabela_publica_da_vaga_e_a_da_secao_5(self):
        """docs/estrutura-tecnica.md, 5, tabela "Vaga": cada estado e para onde vai."""
        esperado = {
            "nova": {"filtrada", "avaliada"},
            "filtrada": set(),
            "avaliada": {"candidatar", "descartada", "expirada"},
            "candidatar": {"preparada"},
            "preparada": {"enviada"},
            "descartada": set(),
            "expirada": set(),
            "enviada": set(),
        }
        self.assertEqual({k: set(v) for k, v in estados.TRANSICOES["vaga"].items()}, esperado)

    def test_tabela_publica_da_candidatura_e_a_da_secao_5(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura"."""
        esperado = {
            "aberta": {"avancou", "recusada", "sem_retorno"},
            "avancou": {"recusada", "sem_retorno"},
            "recusada": set(),
            "sem_retorno": set(),
        }
        self.assertEqual({k: set(v) for k, v in estados.TRANSICOES["candidatura"].items()}, esperado)

    def test_exigir_transicao_aceita_todas_as_transicoes_da_vaga(self):
        """docs/estrutura-tecnica.md, 5, tabela "Vaga"."""
        for de, para in sorted(VAGA_PERMITIDAS):
            with self.subTest(de=de, para=para):
                self.assertEqual(sondar(estados.exigir_transicao, "vaga", de, para)[0], "ok")

    def test_exigir_transicao_recusa_toda_transicao_da_vaga_fora_da_tabela(self):
        """docs/estrutura-tecnica.md, 5, Regras: "nenhuma vaga muda de estado fora dessas transições"."""
        for de in VAGA_ESTADOS:
            for para in VAGA_ESTADOS:
                if (de, para) in VAGA_PERMITIDAS:
                    continue
                with self.subTest(de=de, para=para):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.exigir_transicao("vaga", de, para)

    def test_exigir_transicao_aceita_todas_as_transicoes_da_candidatura(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura"."""
        for de, para in sorted(CAND_PERMITIDAS):
            with self.subTest(de=de, para=para):
                self.assertEqual(sondar(estados.exigir_transicao, "candidatura", de, para)[0], "ok")

    def test_exigir_transicao_recusa_toda_transicao_da_candidatura_fora_da_tabela(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura" e Regras."""
        for de in CAND_ESTADOS:
            for para in CAND_ESTADOS:
                if (de, para) in CAND_PERMITIDAS:
                    continue
                with self.subTest(de=de, para=para):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.exigir_transicao("candidatura", de, para)

    def test_estados_finais_da_vaga_nao_tem_saida(self):
        """docs/estrutura-tecnica.md, 5: filtrada, descartada e expirada são "(fim)"; enviada passa a vida para a candidatura."""
        for final in ("filtrada", "descartada", "expirada", "enviada"):
            for para in VAGA_ESTADOS:
                with self.subTest(final=final, para=para):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.exigir_transicao("vaga", final, para)

    def test_estados_finais_da_candidatura_nao_tem_saida(self):
        """docs/estrutura-tecnica.md, 5: recusada e sem_retorno são "(fim)"."""
        for final in ("recusada", "sem_retorno"):
            for para in CAND_ESTADOS:
                with self.subTest(final=final, para=para):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.exigir_transicao("candidatura", final, para)

    def test_vaga_nao_pula_etapas(self):
        """docs/estrutura-tecnica.md, 5: nova só vai para filtrada ou avaliada; candidatar só para preparada."""
        for de, para in [("nova", "candidatar"), ("nova", "enviada"), ("avaliada", "preparada"),
                         ("avaliada", "enviada"), ("candidatar", "enviada")]:
            with self.subTest(de=de, para=para):
                with self.assertRaises(estados.ErroTransicao):
                    estados.exigir_transicao("vaga", de, para)

    def test_vaga_nao_volta_atras_pela_tabela(self):
        """docs/estrutura-tecnica.md, 5: a tabela só tem transições para a frente; voltar só pela correção (S.4)."""
        for de, para in [("avaliada", "nova"), ("preparada", "candidatar"), ("candidatar", "avaliada"),
                         ("enviada", "preparada")]:
            with self.subTest(de=de, para=para):
                with self.assertRaises(estados.ErroTransicao):
                    estados.exigir_transicao("vaga", de, para)

    def test_estado_desconhecido_e_recusado(self):
        """docs/estrutura-tecnica.md, 5: só existem os estados da tabela."""
        with self.assertRaises(estados.ErroTransicao):
            estados.exigir_transicao("vaga", "inventado", "avaliada")
        with self.assertRaises(estados.ErroTransicao):
            estados.exigir_transicao("vaga", "nova", "inventado")

    def test_erro_de_transicao_e_erro_de_dados(self):
        """Interface pública: `ErroTransicao(ErroDados)`; erros de dados saem em JSON com código 1 (descrição do módulo)."""
        self.assertTrue(issubclass(estados.ErroTransicao, armazem.ErroDados))


# ---------------------------------------------------------------------------
# mudar_vaga e mudar_candidatura
# ---------------------------------------------------------------------------

class MudarVaga(Base):
    def test_cada_transicao_permitida_da_vaga_muda_o_estado_e_devolve_o_registro(self):
        """docs/estrutura-tecnica.md, 5, tabela "Vaga"; interface: mudar devolve o registro atualizado."""
        for de, para in sorted(VAGA_PERMITIDAS):
            with self.subTest(de=de, para=para):
                id_ = f"linkedin-{de}-{para}"
                self.vaga_em(de, id_)
                devolvido = estados.mudar_vaga(id_, para)
                self.assertEqual(devolvido["estado"], para)
                self.assertEqual(devolvido["id"], id_)
                self.assertEqual(armazem.ler_vaga(id_)["estado"], para)

    def test_cada_transicao_proibida_da_vaga_e_recusada_e_nada_muda(self):
        """docs/estrutura-tecnica.md, 5, Regras: nenhuma vaga muda de estado fora da tabela."""
        for de in VAGA_ESTADOS:
            for para in VAGA_ESTADOS:
                if (de, para) in VAGA_PERMITIDAS:
                    continue
                with self.subTest(de=de, para=para):
                    id_ = f"linkedin-{de}-{para}"
                    self.vaga_em(de, id_)
                    antes = armazem.ler_vaga(id_)
                    with self.assertRaises(estados.ErroTransicao):
                        estados.mudar_vaga(id_, para)
                    self.assertEqual(armazem.ler_vaga(id_), antes)
                    self.assertEqual(self.eventos(id_), [])

    def test_transicao_proibida_nao_grava_evento(self):
        """docs/estrutura-tecnica.md, 5, Regras: evento só acompanha mudança que aconteceu."""
        self.vaga_em("nova")
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar_vaga("linkedin-1", "enviada")
        self.assertEqual(self.eventos("linkedin-1"), [])
        self.assertEqual(self.eventos(), [])

    def test_mudar_grava_os_campos_junto_com_o_estado(self):
        """interface: "Muda o estado, grava os campos junto e registra o evento"."""
        self.vaga_em("nova")
        devolvido = estados.mudar_vaga("linkedin-1", "avaliada",
                                       campos={"avaliada_em": "2026-12-20", "alvo": "Liderança de engenharia"})
        lida = armazem.ler_vaga("linkedin-1")
        for registro in (devolvido, lida):
            self.assertEqual(registro["estado"], "avaliada")
            self.assertEqual(registro["avaliada_em"], "2026-12-20")
            self.assertEqual(registro["alvo"], "Liderança de engenharia")

    def test_mudar_nao_altera_os_outros_campos(self):
        """interface: só o estado e os campos informados mudam."""
        self.vaga_em("nova", empresa="Empresa Z", titulo="CTO")
        estados.mudar_vaga("linkedin-1", "filtrada", campos={"motivo": "exclusao por termo"})
        v = armazem.ler_vaga("linkedin-1")
        self.assertEqual((v["empresa"], v["titulo"], v["url"]), ("Empresa Z", "CTO", "https://exemplo.com/linkedin-1"))
        self.assertEqual(v["motivo"], "exclusao por termo")

    def test_descarte_grava_motivo_de_descarte_e_nota(self):
        """docs/estrutura-tecnica.md, 4.4: motivo_descarte e motivo_descarte_nota, só para descartada."""
        self.vaga_em("avaliada")
        v = estados.mudar_vaga("linkedin-1", "descartada",
                               campos={"motivo_descarte": "fora_do_que_busco", "motivo_descarte_nota": "não é para mim",
                                       "decidida_em": "2026-12-20"})
        self.assertEqual((v["estado"], v["motivo_descarte"], v["motivo_descarte_nota"], v["decidida_em"]),
                         ("descartada", "fora_do_que_busco", "não é para mim", "2026-12-20"))

    def test_campo_invalido_recusa_a_mudanca_e_nao_deixa_nada_para_tras(self):
        """docs/estrutura-tecnica.md, seção 9, Gravação: "uma gravação que falha na validação não deixa nada para trás"."""
        self.vaga_em("avaliada")
        antes = armazem.ler_vaga("linkedin-1")
        r = sondar(estados.mudar_vaga, "linkedin-1", "descartada", campos={"motivo_descarte": "motivo_inventado"})
        self.assertEqual(r[0], "erro", r)
        self.assertEqual(armazem.ler_vaga("linkedin-1"), antes)
        self.assertEqual(self.eventos("linkedin-1"), [])

    def test_vaga_inexistente_da_erro(self):
        """interface: erros em JSON; não há como mudar o estado de uma vaga que não existe."""
        r = sondar(estados.mudar_vaga, "linkedin-999", "avaliada")
        self.assertEqual(r[0], "erro")
        self.assertEqual(self.eventos(), [])

    def test_sequencia_completa_ate_o_envio(self):
        """docs/estrutura-tecnica.md, 5: nova, avaliada, candidatar, preparada e enviada, em ordem."""
        self.vaga_em("nova")
        for para in ("avaliada", "candidatar", "preparada", "enviada"):
            self.assertEqual(estados.mudar_vaga("linkedin-1", para)["estado"], para)
        self.assertEqual([(e["de"], e["para"]) for e in self.eventos("linkedin-1")],
                         [("nova", "avaliada"), ("avaliada", "candidatar"), ("candidatar", "preparada"),
                          ("preparada", "enviada")])

    def test_vaga_enviada_nao_muda_mais(self):
        """docs/estrutura-tecnica.md, 5: em enviada "a vida passa para a candidatura"."""
        self.vaga_em("enviada")
        for para in VAGA_ESTADOS:
            with self.subTest(para=para):
                with self.assertRaises(estados.ErroTransicao):
                    estados.mudar_vaga("linkedin-1", para)

    def test_mudar_vaga_nao_mexe_em_outra_vaga(self):
        """docs/estrutura-tecnica.md, 4.4: cada vaga tem seu arquivo e seu estado."""
        self.vaga_em("nova", "linkedin-1")
        self.vaga_em("nova", "linkedin-2")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.assertEqual(armazem.ler_vaga("linkedin-2")["estado"], "nova")
        self.assertEqual(self.eventos("linkedin-2"), [])


class MudarCandidatura(Base):
    def test_cada_transicao_permitida_da_candidatura_muda_o_estado(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura"."""
        for de, para in sorted(CAND_PERMITIDAS):
            with self.subTest(de=de, para=para):
                id_ = f"linkedin-{de}-{para}"
                self.cand_em(de, id_)
                devolvido = estados.mudar_candidatura(id_, para)
                self.assertEqual(devolvido["estado"], para)
                self.assertEqual(armazem.ler_candidatura(id_)["estado"], para)

    def test_cada_transicao_proibida_da_candidatura_e_recusada_e_nada_muda(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura"."""
        for de in CAND_ESTADOS:
            for para in CAND_ESTADOS:
                if (de, para) in CAND_PERMITIDAS:
                    continue
                with self.subTest(de=de, para=para):
                    id_ = f"linkedin-{de}-{para}"
                    self.cand_em(de, id_)
                    antes = armazem.ler_candidatura(id_)
                    with self.assertRaises(estados.ErroTransicao):
                        estados.mudar_candidatura(id_, para)
                    self.assertEqual(armazem.ler_candidatura(id_), antes)
                    self.assertEqual(self.eventos(id_), [])

    def test_resposta_de_avanco_grava_a_resposta_junto_com_o_estado(self):
        """docs/estrutura-tecnica.md, 4.5: `respostas` (data, tipo, nota) acompanha a mudança para avancou."""
        self.cand_em("aberta")
        resposta = {"data": "2026-12-20", "tipo": "avanco", "nota": "Entrevista dia 05/01"}
        c = estados.mudar_candidatura("linkedin-1", "avancou", campos={"respostas": [resposta]})
        self.assertEqual(c["estado"], "avancou")
        self.assertEqual(armazem.ler_candidatura("linkedin-1")["respostas"], [resposta])

    def test_encerramento_grava_data_e_motivo(self):
        """docs/estrutura-tecnica.md, 4.5: `encerrada_em` e `motivo_encerramento`."""
        self.cand_em("aberta")
        c = estados.mudar_candidatura("linkedin-1", "sem_retorno",
                                      campos={"encerrada_em": "2026-12-20", "motivo_encerramento": "45 dias sem resposta"})
        self.assertEqual((c["estado"], c["encerrada_em"], c["motivo_encerramento"]),
                         ("sem_retorno", "2026-12-20", "45 dias sem resposta"))

    def test_candidatura_recusada_ou_sem_retorno_nao_muda_mais(self):
        """docs/estrutura-tecnica.md, 5: recusada e sem_retorno são "(fim)"."""
        for final in ("recusada", "sem_retorno"):
            self.cand_em(final, f"linkedin-{final}")
            for para in CAND_ESTADOS:
                with self.subTest(final=final, para=para):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.mudar_candidatura(f"linkedin-{final}", para)

    def test_campo_invalido_nao_deixa_nada_para_tras(self):
        """docs/estrutura-tecnica.md, seção 9, Gravação."""
        self.cand_em("aberta")
        antes = armazem.ler_candidatura("linkedin-1")
        r = sondar(estados.mudar_candidatura, "linkedin-1", "avancou", campos={"respostas": "isto não é uma lista"})
        self.assertEqual(r[0], "erro", r)
        self.assertEqual(armazem.ler_candidatura("linkedin-1"), antes)
        self.assertEqual(self.eventos("linkedin-1"), [])

    def test_candidatura_inexistente_da_erro(self):
        """interface: erros em JSON."""
        r = sondar(estados.mudar_candidatura, "linkedin-999", "avancou")
        self.assertEqual(r[0], "erro")
        self.assertEqual(self.eventos(), [])


# ---------------------------------------------------------------------------
# Eventos (S.2, 4.8)
# ---------------------------------------------------------------------------

class EventoDaMudanca(Base):
    def test_toda_mudanca_grava_exatamente_um_evento(self):
        """docs/plano-de-produto.md, S.2: "Toda mudança de estado é registrada na hora"; estrutura-tecnica 5: "grava o evento"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.assertEqual(len(self.eventos("linkedin-1")), 1)
        estados.mudar_vaga("linkedin-1", "candidatar")
        self.assertEqual(len(self.eventos("linkedin-1")), 2)

    def test_evento_traz_entidade_id_de_e_para(self):
        """docs/estrutura-tecnica.md, 4.8: `ts`, `tipo`, `entidade`, `id`, `de`, `para` e `detalhe`."""
        self.vaga_em("avaliada")
        estados.mudar_vaga("linkedin-1", "candidatar")
        e = self.eventos("linkedin-1")[-1]
        self.assertEqual((e["entidade"], e["id"], e["de"], e["para"]), ("vaga", "linkedin-1", "avaliada", "candidatar"))

    def test_evento_de_candidatura_tem_entidade_candidatura(self):
        """docs/estrutura-tecnica.md, 4.8: `entidade` (vaga, candidatura ou sistema)."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "recusada")
        e = self.eventos("linkedin-1")[-1]
        self.assertEqual((e["entidade"], e["id"], e["de"], e["para"]), ("candidatura", "linkedin-1", "aberta", "recusada"))

    def test_evento_tem_o_tipo_dentro_da_lista_do_contrato(self):
        """docs/estrutura-tecnica.md, 4.8: a lista de tipos de evento."""
        for de, para in sorted(VAGA_PERMITIDAS):
            id_ = f"linkedin-{de}-{para}"
            self.vaga_em(de, id_)
            estados.mudar_vaga(id_, para)
            with self.subTest(de=de, para=para):
                self.assertIn(self.eventos(id_)[-1]["tipo"], TIPOS_DE_EVENTO)
        for de, para in sorted(CAND_PERMITIDAS):
            id_ = f"candidatura-{de}-{para}"
            self.cand_em(de, id_)
            estados.mudar_candidatura(id_, para)
            with self.subTest(de=de, para=para):
                self.assertIn(self.eventos(id_)[-1]["tipo"], TIPOS_DE_EVENTO)

    def test_tipo_do_evento_acompanha_o_nome_da_mudanca(self):
        """docs/estrutura-tecnica.md, 4.8 (tipos `filtro`, `avaliacao`, `decisao`, `expiracao`, `preparo`, `envio`, `resposta`,
        `encerramento`): cada mudança leva o tipo que tem o seu nome. (Leitura pelos nomes: ver Dúvidas.)"""
        esperados_vaga = {("nova", "filtrada"): "filtro", ("nova", "avaliada"): "avaliacao",
                          ("avaliada", "candidatar"): "decisao", ("avaliada", "descartada"): "decisao",
                          ("avaliada", "expirada"): "expiracao", ("candidatar", "preparada"): "preparo",
                          ("preparada", "enviada"): "envio"}
        for (de, para), tipo in esperados_vaga.items():
            with self.subTest(de=de, para=para):
                id_ = f"linkedin-{de}-{para}"
                self.vaga_em(de, id_)
                estados.mudar_vaga(id_, para)
                self.assertEqual(self.eventos(id_)[-1]["tipo"], tipo)
        esperados_cand = {("aberta", "avancou"): "resposta", ("aberta", "recusada"): "resposta",
                          ("avancou", "recusada"): "resposta", ("aberta", "sem_retorno"): "encerramento",
                          ("avancou", "sem_retorno"): "encerramento"}
        for (de, para), tipo in esperados_cand.items():
            with self.subTest(de=de, para=para):
                id_ = f"candidatura-{de}-{para}"
                self.cand_em(de, id_)
                estados.mudar_candidatura(id_, para)
                self.assertEqual(self.eventos(id_)[-1]["tipo"], tipo)

    def test_evento_leva_o_instante_da_mudanca(self):
        """docs/plano-de-produto.md, S.2: "registrada na hora"; estrutura-tecnica 4.8: `ts` em AAAA-MM-DDTHH:MM:SSZ."""
        self.vaga_em("nova")
        self.agora("2026-12-21", "08:30:15")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.assertEqual(self.eventos("linkedin-1")[-1]["ts"], "2026-12-21T08:30:15Z")

    def test_detalhe_e_gravado_no_evento(self):
        """docs/estrutura-tecnica.md, 4.8: o evento tem `detalhe`; interface: `mudar(..., detalhe=...)`."""
        self.vaga_em("avaliada")
        estados.mudar_vaga("linkedin-1", "descartada", campos={"motivo_descarte": "nivel_ou_escopo"},
                           detalhe="escopo menor do que busco")
        self.assertEqual(self.eventos("linkedin-1")[-1]["detalhe"], "escopo menor do que busco")

    def test_evento_de_mudanca_reversivel_guarda_o_antes(self):
        """docs/estrutura-tecnica.md, 4.8: "Quando a mudança pode ser desfeita, leva também `antes` (o registro como estava)"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada", campos={"avaliada_em": "2026-12-20"})
        antes = self.eventos("linkedin-1")[-1]["antes"]
        self.assertEqual(antes["estado"], "nova")
        self.assertIsNone(antes["avaliada_em"])

    def test_criou_vai_para_o_evento(self):
        """docs/estrutura-tecnica.md, 4.8: "se criou arquivos, `criou` (por exemplo `["candidatura"]`)"."""
        self.vaga_em("preparada")
        estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])
        self.assertEqual(self.eventos("linkedin-1")[-1]["criou"], ["candidatura"])

    def test_sem_criou_o_evento_nao_diz_que_criou_algo(self):
        """docs/estrutura-tecnica.md, 4.8: `criou` só aparece quando a mudança criou arquivos."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.assertFalse(self.eventos("linkedin-1")[-1].get("criou"))

    def test_eventos_novos_sao_acrescentados_sem_alterar_os_antigos(self):
        """docs/estrutura-tecnica.md, 4.8 e plano-tecnico: o log é só de acréscimo."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        primeiro = self.eventos("linkedin-1")[0]
        estados.mudar_vaga("linkedin-1", "candidatar")
        self.assertEqual(self.eventos("linkedin-1")[0], primeiro)


# ---------------------------------------------------------------------------
# Correção (S.4)
# ---------------------------------------------------------------------------

class CorrecaoDaVaga(Base):
    def test_corrigir_restaura_o_estado_anterior(self):
        """docs/plano-de-produto.md, S.4: a correção "restaura o estado anterior"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")

    def test_corrigir_restaura_tambem_os_campos_gravados_com_a_mudanca(self):
        """docs/estrutura-tecnica.md, seção 9: "restaurando o `antes` do evento"; interface 3.11 ("errei")."""
        self.vaga_em("avaliada", avaliada_em="2026-12-18", alvo="Liderança de engenharia")
        antes = armazem.ler_vaga("linkedin-1")
        estados.mudar_vaga("linkedin-1", "descartada",
                           campos={"motivo_descarte": "salario_abaixo_do_piso", "decidida_em": "2026-12-20"})
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1"), antes)

    def test_correcao_e_um_evento_a_mais_e_o_historico_fica(self):
        """docs/plano-de-produto.md, S.4: "A correção é um evento a mais no log... sem apagar o histórico"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        antes = self.eventos("linkedin-1")
        estados.corrigir("linkedin-1")
        depois = self.eventos("linkedin-1")
        self.assertEqual(len(depois), len(antes) + 1)
        self.assertEqual(depois[:len(antes)], antes)

    def test_evento_de_correcao_guarda_de_e_para(self):
        """docs/estrutura-tecnica.md, 4.8: "O evento `correcao` guarda o `de` e o `para` da correção"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.corrigir("linkedin-1")
        e = self.eventos("linkedin-1")[-1]
        self.assertEqual((e["tipo"], e["entidade"], e["id"], e["de"], e["para"]),
                         ("correcao", "vaga", "linkedin-1", "avaliada", "nova"))

    def test_evento_de_correcao_leva_o_instante_da_correcao(self):
        """docs/plano-de-produto.md, S.2 e S.4: a correção também é registrada na hora."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.agora("2026-12-22", "09:00:00")
        estados.corrigir("linkedin-1")
        self.assertEqual(self.eventos("linkedin-1")[-1]["ts"], "2026-12-22T09:00:00Z")

    def test_corrigir_desfaz_so_a_ultima_mudanca(self):
        """docs/estrutura-tecnica.md, 5, Regras: a correção "só desfaz a última mudança"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.mudar_vaga("linkedin-1", "candidatar")
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "avaliada")

    def test_nao_ha_duas_correcoes_seguidas(self):
        """docs/estrutura-tecnica.md, seção 9, Gravação e correção: "Só vale uma correção seguida"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.mudar_vaga("linkedin-1", "candidatar")
        estados.corrigir("linkedin-1")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "avaliada")
        self.assertEqual(len(self.eventos("linkedin-1")), 3)

    def test_apos_nova_mudanca_a_correcao_volta_a_valer(self):
        """docs/estrutura-tecnica.md, seção 9: "desfaz a última mudança que ainda vale"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.corrigir("linkedin-1")
        estados.mudar_vaga("linkedin-1", "filtrada")
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")

    def test_depois_de_corrigir_a_vaga_pode_seguir_pela_tabela(self):
        """docs/estrutura-tecnica.md, 5: o estado restaurado volta a obedecer a tabela."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.corrigir("linkedin-1")
        self.assertEqual(estados.mudar_vaga("linkedin-1", "filtrada")["estado"], "filtrada")

    def test_corrigir_descarte_devolve_a_vaga_a_fila(self):
        """docs/interface.md, 3.11: desfazer o último registro; estrutura-tecnica 5: descartada volta para avaliada."""
        self.vaga_em("avaliada")
        estados.mudar_vaga("linkedin-1", "descartada", campos={"motivo_descarte": "local_ou_modalidade"})
        estados.corrigir("linkedin-1")
        v = armazem.ler_vaga("linkedin-1")
        self.assertEqual((v["estado"], v["motivo_descarte"]), ("avaliada", None))

    def test_corrigir_expiracao_devolve_a_vaga_a_fila(self):
        """docs/estrutura-tecnica.md, 4.8 e 5: a correção vale para qualquer mudança de estado, inclusive a expiração."""
        self.vaga_em("avaliada", avaliada_em="2026-12-10")
        estados.mudar_vaga("linkedin-1", "expirada", campos={"motivo": "passou do prazo da fila"})
        estados.corrigir("linkedin-1")
        v = armazem.ler_vaga("linkedin-1")
        self.assertEqual((v["estado"], v["motivo"]), ("avaliada", None))

    def test_captura_nao_pode_ser_desfeita(self):
        """docs/estrutura-tecnica.md, seção 9: "a captura não pode ser desfeita"."""
        self.vaga_em("nova")
        armazem.anexar_evento("captura", "vaga", "linkedin-1", de=None, para="nova")
        antes = armazem.ler_vaga("linkedin-1")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1"), antes)
        self.assertEqual(len(self.eventos("linkedin-1")), 1)

    def test_sem_nenhum_registro_nao_ha_o_que_corrigir(self):
        """docs/plano-de-produto.md, S.4: corrige-se "o último registro"; sem registro, nada a desfazer."""
        self.vaga_em("nova")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-1")
        self.assertEqual(self.eventos(), [])

    def test_id_desconhecido_nao_pode_ser_corrigido(self):
        """docs/plano-de-produto.md, S.4: só se corrige vaga ou candidatura existente."""
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-999")
        self.assertEqual(self.eventos(), [])

    def test_corrigir_nao_mexe_em_outra_vaga(self):
        """docs/plano-de-produto.md, S.4: a correção é do último registro da vaga ou candidatura indicada."""
        self.vaga_em("nova", "linkedin-1")
        self.vaga_em("nova", "linkedin-2")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.mudar_vaga("linkedin-2", "avaliada")
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")
        self.assertEqual(armazem.ler_vaga("linkedin-2")["estado"], "avaliada")
        self.assertEqual(len(self.eventos("linkedin-2")), 1)

    def test_corrigir_um_envio_move_a_candidatura_para_candidaturas_corrigidas(self):
        """docs/estrutura-tecnica.md, seção 9: "corrigir um envio move `dados/candidaturas/<id>` para
        `dados/candidaturas-corrigidas/`"."""
        self.vaga_em("preparada")
        estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])
        armazem.gravar_candidatura(apoio.candidatura("linkedin-1"))
        pasta = Path(self.pasta)
        self.assertTrue((pasta / "candidaturas" / "linkedin-1").is_dir())
        estados.corrigir("linkedin-1")
        self.assertFalse((pasta / "candidaturas" / "linkedin-1").exists())
        movidos = [p.name for p in (pasta / "candidaturas-corrigidas").iterdir()]
        self.assertEqual(len(movidos), 1)
        self.assertTrue(movidos[0].startswith("linkedin-1"), movidos)
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "preparada")

    def test_corrigir_um_envio_nao_apaga_o_registro_enviado(self):
        """docs/estrutura-tecnica.md, seção 9: o envio corrigido é movido, não apagado."""
        self.vaga_em("preparada")
        estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])
        armazem.gravar_candidatura(apoio.candidatura("linkedin-1"))
        estados.corrigir("linkedin-1")
        arquivos = [p for p in (Path(self.pasta) / "candidaturas-corrigidas").rglob("*") if p.is_file()]
        self.assertTrue(any(p.name == "registro.json" for p in arquivos), [p.name for p in arquivos])

    def test_corrigir_mudanca_que_nao_criou_nada_nao_cria_candidaturas_corrigidas(self):
        """docs/estrutura-tecnica.md, 4.8: só mudança que criou arquivos tem o que mover."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        estados.corrigir("linkedin-1")
        self.assertFalse((Path(self.pasta) / "candidaturas-corrigidas").exists())

    def test_vaga_corrigida_de_envio_pode_ser_enviada_de_novo(self):
        """docs/estrutura-tecnica.md, 5: preparada vai para enviada; após a correção a pessoa pode reenviar."""
        self.vaga_em("preparada")
        estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])
        armazem.gravar_candidatura(apoio.candidatura("linkedin-1"))
        estados.corrigir("linkedin-1")
        self.assertEqual(estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])["estado"], "enviada")


class CorrecaoDaCandidatura(Base):
    def test_corrigir_resposta_de_recusa_reabre_a_candidatura(self):
        """docs/interface.md, 3.11: "errei, a Empresa B não recusou" — a confirmação mostra o estado restaurado."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "recusada",
                                  campos={"encerrada_em": "2026-12-20", "motivo_encerramento": "recusa"})
        estados.corrigir("linkedin-1")
        c = armazem.ler_candidatura("linkedin-1")
        self.assertEqual((c["estado"], c["encerrada_em"], c["motivo_encerramento"]), ("aberta", None, None))

    def test_corrigir_avanco_remove_a_resposta_gravada_com_ele(self):
        """docs/estrutura-tecnica.md, seção 9: restaura o `antes` do evento (as respostas voltam como estavam)."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "avancou",
                                  campos={"respostas": [{"data": "2026-12-20", "tipo": "avanco", "nota": "RH ligou"}]})
        estados.corrigir("linkedin-1")
        c = armazem.ler_candidatura("linkedin-1")
        self.assertEqual((c["estado"], c["respostas"]), ("aberta", []))

    def test_evento_de_correcao_da_candidatura(self):
        """docs/estrutura-tecnica.md, 4.8: o evento `correcao` guarda `de` e `para`; `entidade` é candidatura."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "sem_retorno")
        estados.corrigir("linkedin-1")
        e = self.eventos("linkedin-1")[-1]
        self.assertEqual((e["tipo"], e["entidade"], e["de"], e["para"]),
                         ("correcao", "candidatura", "sem_retorno", "aberta"))

    def test_candidatura_corrigida_so_uma_vez_seguida(self):
        """docs/estrutura-tecnica.md, seção 9: "Só vale uma correção seguida"."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "avancou")
        estados.mudar_candidatura("linkedin-1", "recusada")
        estados.corrigir("linkedin-1")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_candidatura("linkedin-1")["estado"], "avancou")

    def test_candidatura_corrigida_volta_a_obedecer_a_tabela(self):
        """docs/estrutura-tecnica.md, 5, tabela "Candidatura": de avancou segue para recusada ou sem_retorno."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "avancou")
        estados.mudar_candidatura("linkedin-1", "recusada")
        estados.corrigir("linkedin-1")
        self.assertEqual(estados.mudar_candidatura("linkedin-1", "sem_retorno")["estado"], "sem_retorno")


# ---------------------------------------------------------------------------
# Invariantes
# ---------------------------------------------------------------------------

class Invariantes(Base):
    def test_percurso_aleatorio_so_anda_pelas_transicoes_da_tabela(self):
        """docs/estrutura-tecnica.md, 5, Regras: a vaga só muda de estado pelas transições da tabela."""
        rnd = random.Random(20261220)
        for i in range(120):
            de = rnd.choice(VAGA_ESTADOS)
            para = rnd.choice(VAGA_ESTADOS)
            id_ = f"linkedin-r{i}"
            self.vaga_em(de, id_)
            r = sondar(estados.mudar_vaga, id_, para)
            with self.subTest(i=i, de=de, para=para):
                if (de, para) in VAGA_PERMITIDAS:
                    self.assertEqual(r[0], "ok", r)
                    self.assertEqual(armazem.ler_vaga(id_)["estado"], para)
                    self.assertEqual(len(self.eventos(id_)), 1)
                else:
                    self.assertEqual(r[0], "erro", r)
                    self.assertEqual(armazem.ler_vaga(id_)["estado"], de)
                    self.assertEqual(self.eventos(id_), [])

    def test_mudar_e_corrigir_devolve_exatamente_o_registro_anterior(self):
        """docs/plano-de-produto.md, S.4 e estrutura-tecnica seção 9: corrigir restaura o `antes`; vale para cada passo
        do caminho da vaga, com campos diferentes em cada um."""
        rnd = random.Random(42)
        proximos = {"nova": ["filtrada", "avaliada"], "avaliada": ["candidatar", "descartada", "expirada"],
                    "candidatar": ["preparada"], "preparada": ["enviada"]}
        campos_por_destino = {
            "filtrada": {"motivo": "termo excluído"},
            "avaliada": {"avaliada_em": "2026-12-19", "alvo": "Liderança de engenharia"},
            "candidatar": {"decidida_em": "2026-12-20"},
            "descartada": {"motivo_descarte": "fora_do_que_busco", "decidida_em": "2026-12-20"},
            "expirada": {"motivo": "prazo da fila"},
            "preparada": {"lida_em": "2026-12-20"},
            "enviada": {},
        }
        for rodada in range(30):
            id_ = f"linkedin-w{rodada}"
            self.vaga_em("nova", id_)
            estado = "nova"
            while estado in proximos:
                para = rnd.choice(proximos[estado])
                antes = armazem.ler_vaga(id_)
                n_eventos = len(self.eventos(id_))
                estados.mudar_vaga(id_, para, campos=dict(campos_por_destino[para]))
                self.assertEqual(armazem.ler_vaga(id_)["estado"], para)
                estados.corrigir(id_)
                with self.subTest(rodada=rodada, de=estado, para=para):
                    self.assertEqual(armazem.ler_vaga(id_), antes)
                    self.assertEqual(len(self.eventos(id_)), n_eventos + 2)
                estados.mudar_vaga(id_, para, campos=dict(campos_por_destino[para]))
                estado = para

    def test_historico_so_cresce(self):
        """docs/estrutura-tecnica.md, 4.8: "O histórico não perde nenhum evento"; plano-de-produto S.4."""
        self.vaga_em("nova")
        vistos = []
        passos = [("mudar", "avaliada"), ("mudar", "candidatar"), ("corrigir", None), ("mudar", "expirada"), ("corrigir", None)]
        for acao, para in passos:
            if acao == "mudar":
                estados.mudar_vaga("linkedin-1", para)
            else:
                estados.corrigir("linkedin-1")
            atuais = self.eventos("linkedin-1")
            self.assertEqual(atuais[:len(vistos)], vistos)
            self.assertEqual(len(atuais), len(vistos) + 1)
            vistos = atuais


# ---------------------------------------------------------------------------
# Linha de comando
# ---------------------------------------------------------------------------

class LinhaDeComando(Base):
    def rodar(self, *args):
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run([sys.executable, str(RAIZ / "produto" / "scripts" / "estados.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(RAIZ))

    def test_corrigir_pela_linha_de_comando_devolve_json_e_restaura(self):
        """Descrição do módulo: `estados.py corrigir --id ID`, "Saída em JSON"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        p = self.rodar("corrigir", "--id", "linkedin-1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsInstance(json.loads(p.stdout), dict)
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")
        self.assertEqual(self.eventos("linkedin-1")[-1]["tipo"], "correcao")

    def test_erro_sai_em_json_no_stderr_com_codigo_1(self):
        """Descrição do módulo: "Erros saem em JSON, em stderr, com código 1"."""
        self.vaga_em("nova")
        p = self.rodar("corrigir", "--id", "linkedin-1")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout.strip(), "")
        erro = json.loads(p.stderr)
        self.assertIsInstance(erro, dict)
        self.assertTrue(erro)

    def test_id_desconhecido_pela_linha_de_comando_e_erro_em_json(self):
        """Descrição do módulo: "Erros saem em JSON, em stderr, com código 1"."""
        p = self.rodar("corrigir", "--id", "linkedin-999")
        self.assertEqual(p.returncode, 1)
        json.loads(p.stderr)

    def test_segunda_correcao_seguida_pela_linha_de_comando_e_erro(self):
        """docs/estrutura-tecnica.md, seção 9: "Só vale uma correção seguida"."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        self.assertEqual(self.rodar("corrigir", "--id", "linkedin-1").returncode, 0)
        p = self.rodar("corrigir", "--id", "linkedin-1")
        self.assertEqual(p.returncode, 1)
        json.loads(p.stderr)
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")

    def test_comando_sem_id_nao_corrige_nada(self):
        """Descrição do módulo: `corrigir --id ID` exige o id."""
        self.vaga_em("nova")
        estados.mudar_vaga("linkedin-1", "avaliada")
        p = self.rodar("corrigir")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "avaliada")

    def test_corrigir_pela_linha_de_comando_trata_candidatura(self):
        """docs/interface.md, 3.11: a pessoa desfaz o último registro de uma candidatura."""
        self.cand_em("aberta")
        estados.mudar_candidatura("linkedin-1", "recusada")
        p = self.rodar("corrigir", "--id", "linkedin-1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(armazem.ler_candidatura("linkedin-1")["estado"], "aberta")


if __name__ == "__main__":
    unittest.main()
