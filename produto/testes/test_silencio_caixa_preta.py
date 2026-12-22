"""Testes de caixa-preta da regra de silêncio (plano de produto 6.3), escritos a partir do contrato e da interface pública.

Contrato: docs/plano-de-produto.md 6.3; docs/estrutura-tecnica.md (seções 5, 9 e 10); docs/interface.md 3.10 e 3.11;
descrição do módulo e das funções em `python desenvolvimento/interface.py silencio`.
"""
import copy
import datetime
import os
import random
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import silencio  # noqa: E402

D = datetime.date


def depois(data, dias):
    return data + datetime.timedelta(days=dias)


def aberta(enviada_em="2026-12-20", **mudancas):
    return apoio.candidatura(enviada_em=enviada_em, estado="aberta", **mudancas)


def avanco(data, nota=None):
    return {"data": data, "tipo": "avanco", "nota": nota}


def em_processo(enviada_em, avancos, **mudancas):
    return apoio.candidatura(enviada_em=enviada_em, estado="avancou",
                             respostas=[avanco(d) for d in avancos], **mudancas)


def recusada(enviada_em="2026-10-01"):
    return apoio.candidatura(enviada_em=enviada_em, estado="recusada", encerrada_em="2026-11-30",
                             motivo_encerramento="Recusou",
                             respostas=[{"data": "2026-11-30", "tipo": "negativa", "nota": None}])


def encerrada_sem_retorno(enviada_em="2026-10-01"):
    return apoio.candidatura(enviada_em=enviada_em, estado="sem_retorno", encerrada_em="2026-11-30",
                             motivo_encerramento="Sem retorno")


class TestConstantes(apoio.BaseDados):
    def test_aviso_aos_14_dias(self):
        """docs/plano-de-produto.md, 6.3: "Aviso aos 14 dias sem retorno"."""
        self.assertEqual(silencio.AVISO_DIAS, 14)

    def test_sugestao_de_encerrar_aos_45_dias(self):
        """docs/plano-de-produto.md, 6.3: "sugestão de encerrar com cerca de 45 dias"."""
        self.assertEqual(silencio.ENCERRAR_DIAS, 45)


class TestContagemDeDias(apoio.BaseDados):
    def test_no_dia_do_envio_sao_zero_dias(self):
        """docs/estrutura-tecnica.md, seção 9: "os dias contam do último registro, que é o envio"."""
        c = aberta("2026-12-20")
        self.assertEqual(silencio.dias_desde_envio(c, D(2026, 12, 20)), 0)
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 0)

    def test_dias_desde_o_envio_dentro_do_mesmo_mes(self):
        """docs/estrutura-tecnica.md, seção 9: os dias contam do envio."""
        c = aberta("2026-12-06")
        self.assertEqual(silencio.dias_desde_envio(c, D(2026, 12, 20)), 14)
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 14)

    def test_dias_atravessando_virada_de_mes_e_de_ano(self):
        """docs/estrutura-tecnica.md, seção 9: contagem em dias corridos a partir do envio."""
        c = aberta("2026-12-20")
        self.assertEqual(silencio.dias_desde_envio(c, D(2027, 1, 3)), 14)
        self.assertEqual(silencio.dias_desde_envio(c, D(2027, 2, 3)), 45)

    def test_dias_atravessando_fevereiro_de_ano_bissexto(self):
        """docs/estrutura-tecnica.md, seção 9: contagem em dias corridos (2028 é bissexto)."""
        c = aberta("2028-01-20")
        self.assertEqual(silencio.dias_desde_envio(c, D(2028, 3, 5)), 45)
        self.assertEqual(silencio.dias_desde_envio(c, D(2028, 2, 3)), 14)

    def test_sem_avanco_a_ultima_novidade_e_o_envio(self):
        """docs/estrutura-tecnica.md, seção 9: "o último registro, que é o envio ou a última resposta de avanço"."""
        self.assertEqual(silencio.ultima_novidade(aberta("2026-12-06")), D(2026, 12, 6))

    def test_com_avanco_a_ultima_novidade_e_a_resposta_de_avanco(self):
        """docs/estrutura-tecnica.md, seção 9: os dias contam da última resposta de avanço."""
        c = em_processo("2026-10-01", ["2026-11-10"])
        self.assertEqual(silencio.ultima_novidade(c), D(2026, 11, 10))

    def test_com_varios_avancos_vale_o_ultimo(self):
        """docs/estrutura-tecnica.md, seção 9: "Avanços seguidos são permitidos e ficam todos registrados"; conta a última."""
        c = em_processo("2026-10-01", ["2026-10-15", "2026-11-05", "2026-12-01"])
        self.assertEqual(silencio.ultima_novidade(c), D(2026, 12, 1))
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 19)

    def test_avanco_zera_a_contagem_sem_novidade_mas_nao_os_dias_desde_o_envio(self):
        """docs/estrutura-tecnica.md, seção 9: sem novidade conta do último registro; o envio segue sendo o envio."""
        c = em_processo("2026-10-01", ["2026-11-10"])
        self.assertEqual(silencio.dias_desde_envio(c, D(2026, 12, 20)), 80)
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 40)


class TestDatasDoSilencio(apoio.BaseDados):
    def test_aviso_em_14_dias_e_sugestao_em_45_dias_a_partir_do_envio(self):
        """docs/interface.md, 3.11: Envio mostra "as datas do aviso de silêncio e da sugestão de encerrar" (14 e 45 dias)."""
        self.assertEqual(silencio.datas_do_silencio("2026-12-06"), (D(2026, 12, 20), D(2027, 1, 20)))

    def test_datas_atravessam_virada_de_ano(self):
        """docs/plano-de-produto.md, 6.3: 14 e 45 dias contados do envio."""
        self.assertEqual(silencio.datas_do_silencio("2026-12-20"), (D(2027, 1, 3), D(2027, 2, 3)))

    def test_datas_atravessam_fevereiro_bissexto(self):
        """docs/plano-de-produto.md, 6.3: 14 e 45 dias contados do envio (2028 é bissexto)."""
        self.assertEqual(silencio.datas_do_silencio("2028-01-20"), (D(2028, 2, 3), D(2028, 3, 5)))

    def test_datas_atravessam_fevereiro_comum(self):
        """docs/plano-de-produto.md, 6.3: 14 e 45 dias contados do envio (2027 não é bissexto)."""
        self.assertEqual(silencio.datas_do_silencio("2027-01-20"), (D(2027, 2, 3), D(2027, 3, 6)))

    def test_o_aviso_comeca_exatamente_na_data_do_aviso(self):
        """docs/plano-de-produto.md, 6.3: aviso aos 14 dias; a data calculada é o primeiro dia do aviso."""
        envio = "2026-11-03"
        aviso, sugestao = silencio.datas_do_silencio(envio)
        c = aberta(envio)
        self.assertFalse(silencio.esfriou(c, depois(aviso, -1)))
        self.assertTrue(silencio.esfriou(c, aviso))
        self.assertFalse(silencio.sugerir_encerrar(c, depois(sugestao, -1)))
        self.assertTrue(silencio.sugerir_encerrar(c, sugestao))


class TestAvisoAos14Dias(apoio.BaseDados):
    def test_aberta_com_13_dias_nao_esfriou(self):
        """docs/interface.md, 3.10: "Aberta: menos de 14 dias sem retorno"."""
        self.assertFalse(silencio.esfriou(aberta("2026-12-07"), D(2026, 12, 20)))

    def test_aberta_com_14_dias_esfriou(self):
        """docs/interface.md, 3.10: "Sem retorno há N dias: 14 dias ou mais"."""
        self.assertTrue(silencio.esfriou(aberta("2026-12-06"), D(2026, 12, 20)))

    def test_aberta_com_15_dias_esfriou(self):
        """docs/interface.md, 3.10: 14 dias ou mais."""
        self.assertTrue(silencio.esfriou(aberta("2026-12-05"), D(2026, 12, 20)))

    def test_aberta_com_0_dias_nao_esfriou(self):
        """docs/interface.md, 3.10: menos de 14 dias."""
        self.assertFalse(silencio.esfriou(aberta("2026-12-20"), D(2026, 12, 20)))

    def test_aberta_continua_esfriada_depois_dos_45_dias(self):
        """docs/interface.md, 3.10: 14 dias ou mais, sem teto; o produto não muda a candidatura sozinho."""
        self.assertTrue(silencio.esfriou(aberta("2026-09-01"), D(2026, 12, 20)))

    def test_candidatura_em_processo_nao_recebe_o_aviso_de_14_dias(self):
        """docs/estrutura-tecnica.md, seção 9: "O aviso aos 14 dias vale para a candidatura aberta"; em processo é outra situação."""
        c = em_processo("2026-10-01", ["2026-11-20"])
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 30)
        self.assertFalse(silencio.esfriou(c, D(2026, 12, 20)))

    def test_candidatura_recusada_nao_esfria(self):
        """docs/interface.md, 3.10: Recusada é situação encerrada (cinza), sem aviso de silêncio."""
        self.assertFalse(silencio.esfriou(recusada(), D(2026, 12, 20)))

    def test_candidatura_encerrada_sem_retorno_nao_esfria(self):
        """docs/interface.md, 3.10: "Sem retorno, encerrada" é situação encerrada, sem aviso."""
        self.assertFalse(silencio.esfriou(encerrada_sem_retorno(), D(2026, 12, 20)))


class TestSugestaoDeEncerrarAos45Dias(apoio.BaseDados):
    def test_aberta_com_44_dias_nao_sugere_encerrar(self):
        """docs/plano-de-produto.md, 6.3: sugestão de encerrar com 45 dias (44 ainda não)."""
        self.assertFalse(silencio.sugerir_encerrar(aberta("2026-11-06"), D(2026, 12, 20)))

    def test_aberta_com_45_dias_sugere_encerrar(self):
        """docs/plano-de-produto.md, 6.3: sugestão de encerrar aos 45 dias."""
        self.assertTrue(silencio.sugerir_encerrar(aberta("2026-11-05"), D(2026, 12, 20)))

    def test_aberta_com_46_dias_sugere_encerrar(self):
        """docs/plano-de-produto.md, 6.3: sugestão de encerrar aos 45 dias; depois disso continua sugerida."""
        self.assertTrue(silencio.sugerir_encerrar(aberta("2026-11-04"), D(2026, 12, 20)))

    def test_aberta_com_100_dias_continua_sugerindo_encerrar(self):
        """docs/interface.md, 3.10: aos 45 dias o produto pergunta; sem confirmação, a sugestão permanece."""
        self.assertTrue(silencio.sugerir_encerrar(aberta("2026-09-11"), D(2026, 12, 20)))

    def test_aberta_com_14_dias_nao_sugere_encerrar(self):
        """docs/plano-de-produto.md, 6.3: no aviso de 14 dias ainda não há sugestão de encerrar."""
        self.assertFalse(silencio.sugerir_encerrar(aberta("2026-12-06"), D(2026, 12, 20)))

    def test_em_processo_com_44_dias_sem_novidade_nao_sugere_encerrar(self):
        """docs/estrutura-tecnica.md, seção 9: em processo é sugerida "ao fim de 45 dias sem novidade" (44 ainda não)."""
        c = em_processo("2026-10-01", ["2026-11-06"])
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 44)
        self.assertFalse(silencio.sugerir_encerrar(c, D(2026, 12, 20)))

    def test_em_processo_com_45_dias_sem_novidade_sugere_encerrar(self):
        """docs/estrutura-tecnica.md, seção 9: em processo é sugerida para encerrar ao fim de 45 dias sem novidade."""
        c = em_processo("2026-10-01", ["2026-11-05"])
        self.assertEqual(silencio.dias_sem_novidade(c, D(2026, 12, 20)), 45)
        self.assertTrue(silencio.sugerir_encerrar(c, D(2026, 12, 20)))

    def test_em_processo_conta_os_45_dias_do_avanco_e_nao_do_envio(self):
        """docs/estrutura-tecnica.md, seção 9: os dias contam da última resposta de avanço, não do envio (80 dias desde o envio)."""
        c = em_processo("2026-10-01", ["2026-12-01"])
        self.assertEqual(silencio.dias_desde_envio(c, D(2026, 12, 20)), 80)
        self.assertFalse(silencio.sugerir_encerrar(c, D(2026, 12, 20)))

    def test_um_novo_avanco_adia_a_sugestao(self):
        """docs/estrutura-tecnica.md, seção 9: "última resposta de avanço" é o ponto de partida dos 45 dias."""
        antes = em_processo("2026-10-01", ["2026-11-05"])
        depois_ = em_processo("2026-10-01", ["2026-11-05", "2026-12-10"])
        self.assertTrue(silencio.sugerir_encerrar(antes, D(2026, 12, 20)))
        self.assertFalse(silencio.sugerir_encerrar(depois_, D(2026, 12, 20)))

    def test_recusada_nunca_sugere_encerrar(self):
        """docs/estrutura-tecnica.md, seção 5: recusada é estado final ("(fim)"); não há o que encerrar."""
        self.assertFalse(silencio.sugerir_encerrar(recusada(), D(2026, 12, 20)))

    def test_encerrada_sem_retorno_nunca_sugere_encerrar(self):
        """docs/estrutura-tecnica.md, seção 5: sem_retorno é estado final ("(fim)")."""
        self.assertFalse(silencio.sugerir_encerrar(encerrada_sem_retorno(), D(2026, 12, 20)))


class TestAberta(apoio.BaseDados):
    def test_candidatura_aberta_e_aberta(self):
        """docs/estrutura-tecnica.md, seção 5: `aberta` = "Enviada, sem resposta"."""
        self.assertTrue(silencio.aberta(aberta()))

    def test_recusada_nao_e_aberta(self):
        """docs/estrutura-tecnica.md, seção 5: `recusada` é estado final (fim)."""
        self.assertFalse(silencio.aberta(recusada()))

    def test_encerrada_sem_retorno_nao_e_aberta(self):
        """docs/estrutura-tecnica.md, seção 5: `sem_retorno` é estado final (fim)."""
        self.assertFalse(silencio.aberta(encerrada_sem_retorno()))


class TestPedeAtencao(apoio.BaseDados):
    def test_aberta_com_13_dias_nao_pede_atencao(self):
        """docs/interface.md, 3.10: "pedem atenção (14 dias ou mais sem retorno)"."""
        self.assertFalse(silencio.pede_atencao(aberta("2026-12-07"), D(2026, 12, 20)))

    def test_aberta_com_14_dias_pede_atencao(self):
        """docs/interface.md, 3.10: pedem atenção com 14 dias ou mais sem retorno."""
        self.assertTrue(silencio.pede_atencao(aberta("2026-12-06"), D(2026, 12, 20)))

    def test_aberta_com_30_dias_pede_atencao(self):
        """docs/interface.md, 3.10: pedem atenção com 14 dias ou mais sem retorno."""
        self.assertTrue(silencio.pede_atencao(aberta("2026-11-20"), D(2026, 12, 20)))

    def test_aberta_com_60_dias_pede_atencao(self):
        """docs/interface.md, 3.10 e estrutura-tecnica 9: passou dos 45 dias, segue pedindo atenção (a decisão é da pessoa)."""
        self.assertTrue(silencio.pede_atencao(aberta("2026-10-21"), D(2026, 12, 20)))

    def test_recusada_nao_pede_atencao(self):
        """docs/interface.md, 3.10: encerradas são uma métrica à parte das que pedem atenção."""
        self.assertFalse(silencio.pede_atencao(recusada(), D(2026, 12, 20)))

    def test_encerrada_sem_retorno_nao_pede_atencao(self):
        """docs/interface.md, 3.10: encerradas são uma métrica à parte das que pedem atenção."""
        self.assertFalse(silencio.pede_atencao(encerrada_sem_retorno(), D(2026, 12, 20)))


class TestSituacao(apoio.BaseDados):
    def rotulo(self, c, hoje):
        return silencio.situacao(c, hoje)["rotulo"]

    def test_aberta_com_menos_de_14_dias_e_aberta(self):
        """docs/interface.md, 3.10: "Aberta: menos de 14 dias sem retorno"."""
        self.assertEqual(self.rotulo(aberta("2026-12-07"), D(2026, 12, 20)), "Aberta")

    def test_aberta_no_dia_do_envio_e_aberta(self):
        """docs/interface.md, 3.10: "Aberta: menos de 14 dias sem retorno"."""
        self.assertEqual(self.rotulo(aberta("2026-12-20"), D(2026, 12, 20)), "Aberta")

    def test_aberta_com_14_dias_e_sem_retorno_ha_14_dias(self):
        """docs/interface.md, 3.10: "Sem retorno há N dias: 14 dias ou mais"."""
        self.assertEqual(self.rotulo(aberta("2026-12-06"), D(2026, 12, 20)), "Sem retorno há 14 dias")

    def test_aberta_com_30_dias_diz_o_numero_de_dias(self):
        """docs/interface.md, 3.10: rótulo "Sem retorno há N dias" com N = dias sem retorno."""
        self.assertEqual(self.rotulo(aberta("2026-11-20"), D(2026, 12, 20)), "Sem retorno há 30 dias")

    def test_aberta_com_45_dias_continua_sem_retorno_e_nao_encerrada(self):
        """docs/estrutura-tecnica.md, seção 9: o produto nunca encerra sozinho; o rótulo segue "Sem retorno há N dias"."""
        self.assertEqual(self.rotulo(aberta("2026-11-05"), D(2026, 12, 20)), "Sem retorno há 45 dias")

    def test_aberta_com_100_dias_continua_sem_retorno_e_nao_encerrada(self):
        """docs/estrutura-tecnica.md, seção 9: o produto nunca encerra sozinho."""
        self.assertEqual(self.rotulo(aberta("2026-09-11"), D(2026, 12, 20)), "Sem retorno há 100 dias")

    def test_em_processo_e_em_processo(self):
        """docs/interface.md, 3.10: "Em processo: houve avanço"."""
        c = em_processo("2026-10-01", ["2026-12-10"])
        self.assertEqual(self.rotulo(c, D(2026, 12, 20)), "Em processo")

    def test_em_processo_continua_em_processo_com_mais_de_45_dias(self):
        """docs/estrutura-tecnica.md, seção 9: "A candidatura em processo continua 'Em processo'" mesmo sugerida para encerrar."""
        c = em_processo("2026-09-01", ["2026-10-01"])
        self.assertTrue(silencio.sugerir_encerrar(c, D(2026, 12, 20)))
        self.assertEqual(self.rotulo(c, D(2026, 12, 20)), "Em processo")

    def test_em_processo_com_14_dias_sem_novidade_nao_vira_sem_retorno(self):
        """docs/estrutura-tecnica.md, seção 9: continua "Em processo"."""
        c = em_processo("2026-10-01", ["2026-12-06"])
        self.assertEqual(self.rotulo(c, D(2026, 12, 20)), "Em processo")

    def test_recusada_e_recusada(self):
        """docs/interface.md, 3.10: "Recusada: resposta negativa registrada"."""
        self.assertEqual(self.rotulo(recusada(), D(2026, 12, 20)), "Recusada")

    def test_encerrada_por_silencio_e_sem_retorno_encerrada(self):
        """docs/interface.md, 3.10: "Sem retorno, encerrada: encerrada por silêncio"."""
        self.assertEqual(self.rotulo(encerrada_sem_retorno(), D(2026, 12, 20)), "Sem retorno, encerrada")

    def test_o_papel_distingue_aberta_aviso_e_em_processo(self):
        """docs/interface.md, 3.10: selos verde (Aberta), amarelo (Sem retorno há N dias) e azul (Em processo) são diferentes."""
        hoje = D(2026, 12, 20)
        verde = silencio.situacao(aberta("2026-12-10"), hoje)["papel"]
        amarelo = silencio.situacao(aberta("2026-11-20"), hoje)["papel"]
        azul = silencio.situacao(em_processo("2026-10-01", ["2026-12-10"]), hoje)["papel"]
        self.assertEqual(len({verde, amarelo, azul}), 3)

    def test_o_papel_do_aviso_e_o_mesmo_em_qualquer_numero_de_dias(self):
        """docs/interface.md, 3.10: "Sem retorno há N dias" tem um selo só (amarelo)."""
        hoje = D(2026, 12, 20)
        papeis = {silencio.situacao(aberta(depois(hoje, -n).isoformat()), hoje)["papel"] for n in (14, 20, 44, 45, 90)}
        self.assertEqual(len(papeis), 1)

    def test_recusada_e_encerrada_sem_retorno_tem_o_mesmo_selo_cinza(self):
        """docs/interface.md, 3.10: Recusada e "Sem retorno, encerrada" são as duas cinza."""
        hoje = D(2026, 12, 20)
        self.assertEqual(silencio.situacao(recusada(), hoje)["papel"],
                         silencio.situacao(encerrada_sem_retorno(), hoje)["papel"])

    def test_o_selo_cinza_e_diferente_dos_selos_das_candidaturas_em_andamento(self):
        """docs/interface.md, 3.10: cinza para encerradas, distinto de verde, amarelo e azul."""
        hoje = D(2026, 12, 20)
        cinza = silencio.situacao(recusada(), hoje)["papel"]
        andamento = {silencio.situacao(aberta("2026-12-10"), hoje)["papel"],
                     silencio.situacao(aberta("2026-11-20"), hoje)["papel"],
                     silencio.situacao(em_processo("2026-10-01", ["2026-12-10"]), hoje)["papel"]}
        self.assertNotIn(cinza, andamento)

    def test_situacao_traz_rotulo_e_papel(self):
        """docs/interface.md e descrição de `situacao`: "Rótulo e papel da situação, para o painel"."""
        s = silencio.situacao(aberta(), D(2026, 12, 20))
        self.assertIn("rotulo", s)
        self.assertIn("papel", s)


class TestFaltamParaEncerrar(apoio.BaseDados):
    def test_no_dia_do_envio_faltam_45(self):
        """docs/interface.md, 3.10: bloco de aviso mostra "quanto falta para os 45 dias"."""
        self.assertEqual(silencio.faltam_para_encerrar(aberta("2026-12-20"), D(2026, 12, 20)), 45)

    def test_com_14_dias_faltam_31(self):
        """docs/interface.md, 3.10: quanto falta para os 45 dias (45 - 14)."""
        self.assertEqual(silencio.faltam_para_encerrar(aberta("2026-12-06"), D(2026, 12, 20)), 31)

    def test_com_44_dias_falta_1(self):
        """docs/interface.md, 3.10: quanto falta para os 45 dias (45 - 44)."""
        self.assertEqual(silencio.faltam_para_encerrar(aberta("2026-11-06"), D(2026, 12, 20)), 1)

    def test_com_45_dias_faltam_0(self):
        """docs/interface.md, 3.10: quanto falta para os 45 dias (45 - 45)."""
        self.assertEqual(silencio.faltam_para_encerrar(aberta("2026-11-05"), D(2026, 12, 20)), 0)

    def test_em_processo_conta_do_ultimo_avanco(self):
        """docs/estrutura-tecnica.md, seção 9: 45 dias sem novidade, contados da última resposta de avanço (40 dias → faltam 5)."""
        c = em_processo("2026-10-01", ["2026-11-10"])
        self.assertEqual(silencio.faltam_para_encerrar(c, D(2026, 12, 20)), 5)

    def test_faltam_diminui_um_a_cada_dia(self):
        """docs/interface.md, 3.10: quanto falta para os 45 dias, dia a dia."""
        c = aberta("2026-12-01")
        faltam = [silencio.faltam_para_encerrar(c, depois(D(2026, 12, 1), n)) for n in (10, 11, 12)]
        self.assertEqual(faltam, [35, 34, 33])


class TestNuncaEncerraSozinho(apoio.BaseDados):
    FUNCOES_COM_HOJE = ("dias_desde_envio", "dias_sem_novidade", "esfriou", "sugerir_encerrar", "pede_atencao",
                        "situacao", "faltam_para_encerrar")

    def test_chamar_as_funcoes_nao_altera_o_registro(self):
        """docs/estrutura-tecnica.md, seção 9: "O produto nunca encerra sozinho"; a regra só sugere."""
        for dias in (0, 14, 45, 100, 400):
            c = aberta(depois(D(2026, 12, 20), -dias).isoformat())
            copia = copy.deepcopy(c)
            for nome in self.FUNCOES_COM_HOJE:
                getattr(silencio, nome)(c, D(2026, 12, 20))
            silencio.ultima_novidade(c)
            silencio.aberta(c)
            self.assertEqual(c, copia, f"o registro mudou com {dias} dias ({nome})")

    def test_com_muito_tempo_sem_retorno_o_estado_continua_aberta(self):
        """docs/estrutura-tecnica.md, seção 9: a sugestão sempre pede a confirmação da pessoa; o estado não muda sozinho."""
        c = aberta("2025-01-01")
        silencio.sugerir_encerrar(c, D(2026, 12, 20))
        silencio.situacao(c, D(2026, 12, 20))
        self.assertEqual(c["estado"], "aberta")
        self.assertIsNone(c["encerrada_em"])
        self.assertIsNone(c["motivo_encerramento"])
        self.assertTrue(silencio.aberta(c))

    def test_candidatura_em_processo_com_muito_tempo_segue_avancou(self):
        """docs/estrutura-tecnica.md, seção 9: o produto nunca encerra sozinho, nem a em processo."""
        c = em_processo("2025-01-01", ["2025-02-01"])
        silencio.sugerir_encerrar(c, D(2026, 12, 20))
        self.assertEqual(c["estado"], "avancou")
        self.assertIsNone(c["encerrada_em"])

    def test_a_regra_nao_grava_nada_na_pasta_de_dados(self):
        """docs/estrutura-tecnica.md, seção 9: a sugestão sempre pede a confirmação; calcular a regra não grava nem encerra."""
        c = aberta("2025-01-01")
        for nome in self.FUNCOES_COM_HOJE:
            getattr(silencio, nome)(c, D(2026, 12, 20))
        silencio.datas_do_silencio(c["enviada_em"])
        self.assertEqual(os.listdir(self.pasta), [])


class TestRegraDeSilencioEmVariosCenarios(apoio.BaseDados):
    """Invariante da regra: com N dias sem novidade, aviso se N ≥ 14, sugestão se N ≥ 45 e faltam max(0, 45 - N)."""

    def test_candidatura_aberta_em_datas_e_prazos_sorteados(self):
        """docs/plano-de-produto.md 6.3 e docs/interface.md 3.10: 14 dias para o aviso, 45 para sugerir encerrar."""
        sorteio = random.Random(20261220)
        for _ in range(300):
            envio = D(2025, 1, 1) + datetime.timedelta(days=sorteio.randint(0, 700))
            n = sorteio.randint(0, 120)
            hoje = depois(envio, n)
            c = aberta(envio.isoformat())
            contexto = f"envio={envio} hoje={hoje} n={n}"
            self.assertEqual(silencio.dias_desde_envio(c, hoje), n, contexto)
            self.assertEqual(silencio.dias_sem_novidade(c, hoje), n, contexto)
            self.assertEqual(silencio.esfriou(c, hoje), n >= 14, contexto)
            self.assertEqual(silencio.pede_atencao(c, hoje), n >= 14, contexto)
            self.assertEqual(silencio.sugerir_encerrar(c, hoje), n >= 45, contexto)
            self.assertEqual(silencio.faltam_para_encerrar(c, hoje), max(0, 45 - n), contexto)
            rotulo = "Aberta" if n < 14 else f"Sem retorno há {n} dias"
            self.assertEqual(silencio.situacao(c, hoje)["rotulo"], rotulo, contexto)

    def test_candidatura_em_processo_em_datas_e_prazos_sorteados(self):
        """docs/estrutura-tecnica.md, seção 9: em processo, 45 dias sem novidade contados do último avanço; segue "Em processo"."""
        sorteio = random.Random(20261221)
        for _ in range(300):
            envio = D(2025, 1, 1) + datetime.timedelta(days=sorteio.randint(0, 500))
            ultimo = depois(envio, sorteio.randint(1, 100))
            n = sorteio.randint(0, 120)
            hoje = depois(ultimo, n)
            c = em_processo(envio.isoformat(), [ultimo.isoformat()])
            contexto = f"envio={envio} avanco={ultimo} hoje={hoje} n={n}"
            self.assertEqual(silencio.ultima_novidade(c), ultimo, contexto)
            self.assertEqual(silencio.dias_sem_novidade(c, hoje), n, contexto)
            self.assertFalse(silencio.esfriou(c, hoje), contexto)
            self.assertEqual(silencio.sugerir_encerrar(c, hoje), n >= 45, contexto)
            self.assertEqual(silencio.faltam_para_encerrar(c, hoje), max(0, 45 - n), contexto)
            self.assertEqual(silencio.situacao(c, hoje)["rotulo"], "Em processo", contexto)

    def test_datas_do_silencio_em_envios_sorteados(self):
        """docs/plano-de-produto.md, 6.3: 14 e 45 dias a partir do envio."""
        sorteio = random.Random(20261222)
        for _ in range(300):
            envio = D(2024, 1, 1) + datetime.timedelta(days=sorteio.randint(0, 1500))
            esperado = (envio + datetime.timedelta(days=14), envio + datetime.timedelta(days=45))
            self.assertEqual(silencio.datas_do_silencio(envio.isoformat()), esperado, f"envio={envio}")


if __name__ == "__main__":
    unittest.main()
