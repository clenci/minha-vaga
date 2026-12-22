"""Testes caixa-preta do módulo `silencio`, só das quatro afirmações do contrato decididas na revisão por testes independentes:

1. "Pedem atenção" (pede_atencao);
2. "Quanto falta para os 45 dias" (faltam_para_encerrar), com mínimo 0;
3. a última resposta de avanço é a de data mais recente, não a última da lista;
4. "aberta" inclui "em processo".

Escritos a partir de docs/interface.md (3.10), docs/estrutura-tecnica.md ("Candidaturas e silêncio" e a tabela
"Revisão por testes independentes"), de produto/schemas/candidatura.json e da interface pública do módulo
(`python desenvolvimento/interface.py silencio`), sem ler o código. Os valores esperados estão escritos à mão.
"""
import copy
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(RAIZ / "produto" / "testes"))

import apoio  # noqa: E402
import silencio  # noqa: E402

HOJE = date(2026, 12, 20)


def iso(dias_atras, base=HOJE):
    """Data ISO (AAAA-MM-DD) de `dias_atras` dias antes de `base`."""
    return (base - timedelta(days=dias_atras)).isoformat()


def avanco(data, nota=None):
    return {"data": data, "tipo": "avanco", "nota": nota}


def aberta(dias_desde_envio, hoje=HOJE):
    """Candidatura aberta, sem resposta, enviada há `dias_desde_envio` dias."""
    return apoio.candidatura(enviada_em=iso(dias_desde_envio, hoje), estado="aberta", respostas=[])


def em_processo(envio, respostas):
    """Candidatura em processo (estado `avancou`) com as respostas na ordem dada."""
    return apoio.candidatura(enviada_em=envio, estado="avancou", respostas=respostas)


def encerrada(estado, dias_desde_envio):
    c = apoio.candidatura(enviada_em=iso(dias_desde_envio), estado=estado, respostas=[])
    c["encerrada_em"] = HOJE.isoformat()
    return c


class PedemAtencao(unittest.TestCase):
    """docs/interface.md 3.10 e docs/estrutura-tecnica.md, "Candidaturas e silêncio": "Pedem atenção são as abertas com
    14 dias ou mais sem retorno, mais qualquer candidatura aberta, em processo ou não, com 45 dias ou mais sem novidade"."""

    def test_aberta_sem_resposta_so_pede_atencao_a_partir_de_14_dias(self):
        esperado = {0: False, 1: False, 13: False, 14: True, 15: True, 30: True, 44: True, 45: True, 46: True, 60: True}
        for dias, pede in esperado.items():
            with self.subTest(dias=dias):
                self.assertIs(silencio.pede_atencao(aberta(dias), HOJE), pede)

    def test_em_processo_com_menos_de_45_dias_sem_novidade_nao_pede_atencao(self):
        """Em processo com menos de 45 dias sem novidade NÃO pede atenção (nem aos 14 dias, que valem só para a aberta sem retorno)."""
        for dias in (0, 1, 13, 14, 15, 30, 43, 44):
            with self.subTest(dias_sem_novidade=dias):
                c = em_processo(iso(dias + 20), [avanco(iso(dias), "entrevista")])
                self.assertIs(silencio.pede_atencao(c, HOJE), False)

    def test_em_processo_com_45_dias_ou_mais_sem_novidade_pede_atencao(self):
        """"um processo que ficou parado 45 dias também aparece"."""
        for dias in (45, 46, 60, 400):
            with self.subTest(dias_sem_novidade=dias):
                c = em_processo(iso(dias + 20), [avanco(iso(dias), "entrevista")])
                self.assertIs(silencio.pede_atencao(c, HOJE), True)

    def test_em_processo_conta_do_ultimo_avanco_e_nao_do_envio(self):
        """Os dias contam do último registro: um envio antigo com avanço recente não pede atenção."""
        c = em_processo(iso(200), [avanco(iso(3), "conversa com o gestor")])
        self.assertIs(silencio.pede_atencao(c, HOJE), False)

    def test_em_processo_com_avanco_antigo_e_envio_ainda_mais_antigo_pede_atencao(self):
        c = em_processo(iso(120), [avanco(iso(90))])
        self.assertIs(silencio.pede_atencao(c, HOJE), True)

    def test_recusada_nunca_pede_atencao(self):
        """"Pedem atenção são as abertas": recusada é encerrada, mesmo com muitos dias."""
        for dias in (0, 14, 45, 46, 400):
            with self.subTest(dias=dias):
                self.assertIs(silencio.pede_atencao(encerrada("recusada", dias), HOJE), False)

    def test_sem_retorno_encerrada_nunca_pede_atencao(self):
        for dias in (0, 14, 45, 46, 400):
            with self.subTest(dias=dias):
                self.assertIs(silencio.pede_atencao(encerrada("sem_retorno", dias), HOJE), False)

    def test_recusada_com_resposta_negativa_antiga_nao_pede_atencao(self):
        c = apoio.candidatura(enviada_em=iso(100), estado="recusada",
                              respostas=[{"data": iso(90), "tipo": "negativa", "nota": None}])
        c["encerrada_em"] = iso(90)
        self.assertIs(silencio.pede_atencao(c, HOJE), False)


class FaltamParaEncerrar(unittest.TestCase):
    """docs/estrutura-tecnica.md, "Candidaturas e silêncio": ""Quanto falta para os 45 dias" tem mínimo 0: passados os
    45 dias, vale 0 e nunca fica negativo" (também docs/interface.md 3.10: "no mínimo 0")."""

    def test_aberta_falta_45_menos_os_dias_sem_retorno(self):
        esperado = {0: 45, 1: 44, 14: 31, 30: 15, 43: 2, 44: 1, 45: 0}
        for dias, faltam in esperado.items():
            with self.subTest(dias=dias):
                self.assertEqual(silencio.faltam_para_encerrar(aberta(dias), HOJE), faltam)

    def test_aberta_passados_os_45_dias_vale_zero_e_nunca_negativo(self):
        for dias in (44, 45, 46, 60, 400):
            with self.subTest(dias=dias):
                faltam = silencio.faltam_para_encerrar(aberta(dias), HOJE)
                self.assertGreaterEqual(faltam, 0)
        for dias in (46, 60, 400):
            with self.subTest(dias=dias):
                self.assertEqual(silencio.faltam_para_encerrar(aberta(dias), HOJE), 0)

    def test_em_processo_falta_45_menos_os_dias_sem_novidade(self):
        esperado = {0: 45, 1: 44, 14: 31, 44: 1, 45: 0}
        for dias, faltam in esperado.items():
            with self.subTest(dias_sem_novidade=dias):
                c = em_processo(iso(dias + 30), [avanco(iso(dias))])
                self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), faltam)

    def test_em_processo_passados_os_45_dias_vale_zero_e_nunca_negativo(self):
        for dias in (46, 60, 400):
            with self.subTest(dias_sem_novidade=dias):
                c = em_processo(iso(dias + 30), [avanco(iso(dias))])
                self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), 0)

    def test_em_processo_conta_do_ultimo_avanco_e_nao_do_envio(self):
        c = em_processo(iso(200), [avanco(iso(10))])
        self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), 35)

    def test_o_valor_devolvido_e_inteiro(self):
        faltam = silencio.faltam_para_encerrar(aberta(20), HOJE)
        self.assertIsInstance(faltam, int)
        self.assertEqual(faltam, 25)


class UltimaRespostaDeAvancoEhAMaisRecente(unittest.TestCase):
    """docs/estrutura-tecnica.md, "Candidaturas e silêncio": "os dias contam do último registro, que é o envio ou a
    data mais recente entre as respostas de avanço (a ordem em que foram registradas não importa, porque a pessoa pode
    informar uma data passada)"; tabela "Revisão por testes independentes": "A de data mais recente, e não a última da
    lista". Interface do módulo: "ultima_novidade: A data mais recente entre o envio e as respostas"."""

    ENVIO = "2026-11-01"

    def _fora_de_ordem(self):
        """Avanço de 10/12 registrado primeiro e avanço de 05/12 registrado depois (a pessoa informou uma data passada)."""
        return em_processo(self.ENVIO, [avanco("2026-12-10", "entrevista técnica"), avanco("2026-12-05", "triagem com RH")])

    def _em_ordem(self):
        return em_processo(self.ENVIO, [avanco("2026-12-05", "triagem com RH"), avanco("2026-12-10", "entrevista técnica")])

    def test_ultima_novidade_e_a_data_mais_recente_e_nao_a_ultima_da_lista(self):
        self.assertEqual(silencio.ultima_novidade(self._fora_de_ordem()), date(2026, 12, 10))

    def test_dias_sem_novidade_contam_da_data_mais_recente(self):
        # 10/12 -> 20/12 são 10 dias (de 05/12 seriam 15).
        self.assertEqual(silencio.dias_sem_novidade(self._fora_de_ordem(), HOJE), 10)

    def test_faltam_para_encerrar_conta_da_data_mais_recente(self):
        self.assertEqual(silencio.faltam_para_encerrar(self._fora_de_ordem(), HOJE), 35)

    def test_o_resultado_nao_depende_da_ordem_do_registro(self):
        fora, dentro = self._fora_de_ordem(), self._em_ordem()
        self.assertEqual(silencio.ultima_novidade(fora), silencio.ultima_novidade(dentro))
        self.assertEqual(silencio.dias_sem_novidade(fora, HOJE), silencio.dias_sem_novidade(dentro, HOJE))
        self.assertEqual(silencio.faltam_para_encerrar(fora, HOJE), 35)
        self.assertEqual(silencio.faltam_para_encerrar(dentro, HOJE), 35)

    def test_sugerir_encerrar_nao_chega_antes_da_hora_com_resposta_antiga_registrada_depois(self):
        """O defeito corrigido: "o aviso que chegava antes da hora". De 10/12, 2027-01-23 são 44 dias (de 05/12 seriam 49)."""
        hoje = date(2027, 1, 23)
        c = self._fora_de_ordem()
        self.assertEqual(silencio.dias_sem_novidade(c, hoje), 44)
        self.assertIs(silencio.sugerir_encerrar(c, hoje), False)
        self.assertIs(silencio.pede_atencao(c, hoje), False)
        self.assertEqual(silencio.faltam_para_encerrar(c, hoje), 1)

    def test_sugerir_encerrar_chega_aos_45_dias_da_data_mais_recente(self):
        hoje = date(2027, 1, 24)  # 45 dias depois de 10/12
        c = self._fora_de_ordem()
        self.assertEqual(silencio.dias_sem_novidade(c, hoje), 45)
        self.assertIs(silencio.sugerir_encerrar(c, hoje), True)
        self.assertIs(silencio.pede_atencao(c, hoje), True)
        self.assertEqual(silencio.faltam_para_encerrar(c, hoje), 0)

    def test_sugerir_encerrar_e_pede_atencao_na_data_mais_recente_dez_dias_atras(self):
        c = self._fora_de_ordem()
        self.assertIs(silencio.sugerir_encerrar(c, HOJE), False)
        self.assertIs(silencio.pede_atencao(c, HOJE), False)
        self.assertIs(silencio.esfriou(c, HOJE), False)

    def test_esfriou_continua_falso_para_candidatura_em_processo(self):
        """Interface: "esfriou: Aviso aos 14 dias: só para a candidatura aberta, ainda sem nenhuma resposta"."""
        c = em_processo(self.ENVIO, [avanco("2026-11-20"), avanco("2026-11-10")])  # 30 e 40 dias atrás
        self.assertIs(silencio.esfriou(c, HOJE), False)

    def test_rotulo_de_situacao_usa_a_nota_da_resposta_mais_recente(self):
        rotulo = silencio.situacao(self._fora_de_ordem(), HOJE)["rotulo"]
        self.assertEqual(rotulo, "Em processo · entrevista técnica")

    def test_rotulo_de_situacao_em_ordem_cronologica_usa_a_nota_da_ultima(self):
        rotulo = silencio.situacao(self._em_ordem(), HOJE)["rotulo"]
        self.assertEqual(rotulo, "Em processo · entrevista técnica")

    def test_com_tres_respostas_vale_a_mais_recente_esteja_ela_onde_estiver(self):
        casos = {
            "no meio": [avanco("2026-11-20", "a"), avanco("2026-12-12", "b"), avanco("2026-12-01", "c")],
            "no início": [avanco("2026-12-12", "b"), avanco("2026-11-20", "a"), avanco("2026-12-01", "c")],
            "no fim": [avanco("2026-11-20", "a"), avanco("2026-12-01", "c"), avanco("2026-12-12", "b")],
        }
        for onde, respostas in casos.items():
            with self.subTest(mais_recente=onde):
                c = em_processo(self.ENVIO, respostas)
                self.assertEqual(silencio.ultima_novidade(c), date(2026, 12, 12))
                self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 8)
                self.assertEqual(silencio.situacao(c, HOJE)["rotulo"], "Em processo · b")

    def test_em_empate_de_data_vale_a_registrada_por_ultimo(self):
        c = em_processo(self.ENVIO, [avanco("2026-12-10", "primeira"), avanco("2026-12-10", "segunda")])
        self.assertEqual(silencio.ultima_novidade(c), date(2026, 12, 10))
        self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 10)
        self.assertEqual(silencio.situacao(c, HOJE)["rotulo"], "Em processo · segunda")

    def test_em_empate_de_data_com_outra_mais_antiga_no_fim_vale_o_ultimo_empatado(self):
        c = em_processo(self.ENVIO, [avanco("2026-12-10", "primeira"), avanco("2026-12-10", "segunda"),
                                     avanco("2026-12-01", "antiga")])
        self.assertEqual(silencio.situacao(c, HOJE)["rotulo"], "Em processo · segunda")

    def test_uma_so_resposta(self):
        c = em_processo(self.ENVIO, [avanco("2026-12-05", "triagem com RH")])
        self.assertEqual(silencio.ultima_novidade(c), date(2026, 12, 5))
        self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 15)
        self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), 30)
        self.assertEqual(silencio.situacao(c, HOJE)["rotulo"], "Em processo · triagem com RH")

    def test_nenhuma_resposta_conta_do_envio(self):
        c = aberta(20)
        self.assertEqual(silencio.ultima_novidade(c), HOJE - timedelta(days=20))
        self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 20)
        self.assertEqual(silencio.dias_desde_envio(c, HOJE), 20)
        self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), 25)

    def test_dias_desde_envio_nao_muda_com_as_respostas(self):
        c = self._fora_de_ordem()
        self.assertEqual(silencio.dias_desde_envio(c, HOJE), 49)  # 01/11 -> 20/12
        self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 10)

    def test_resposta_no_proprio_dia_zera_a_contagem(self):
        c = em_processo(self.ENVIO, [avanco("2026-12-05"), avanco(HOJE.isoformat(), "hoje")])
        self.assertEqual(silencio.dias_sem_novidade(c, HOJE), 0)
        self.assertEqual(silencio.faltam_para_encerrar(c, HOJE), 45)

    def test_avanco_sem_nota_nao_mostra_nota_no_rotulo(self):
        """docs/interface.md 3.10: "Em processo: Houve avanço, com o próximo passo quando informado"."""
        c = em_processo(self.ENVIO, [avanco("2026-12-10", None)])
        rotulo = silencio.situacao(c, HOJE)["rotulo"]
        self.assertTrue(rotulo.startswith("Em processo"), rotulo)
        self.assertNotIn("None", rotulo)

    def test_rotulo_de_em_processo_parado_ha_45_dias_continua_em_processo(self):
        """"A candidatura em processo continua 'em processo', mas passa a ser sugerida para encerrar"."""
        c = em_processo(self.ENVIO, [avanco(iso(50), "x"), avanco(iso(45), "y")])
        self.assertTrue(silencio.situacao(c, HOJE)["rotulo"].startswith("Em processo"))
        self.assertIs(silencio.sugerir_encerrar(c, HOJE), True)


class AbertaIncluiEmProcesso(unittest.TestCase):
    """docs/estrutura-tecnica.md, "Candidaturas e silêncio": ""Aberta" é a candidatura ainda não encerrada, e inclui as
    em processo"; docs/estrutura-tecnica.md, estados da candidatura: `aberta`, `avancou` seguem vivas, `recusada` e
    `sem_retorno` são fim."""

    def test_aberta_e_verdadeira_para_aberta(self):
        self.assertIs(silencio.aberta(aberta(3)), True)

    def test_aberta_e_verdadeira_para_em_processo(self):
        c = em_processo("2026-11-01", [avanco("2026-12-10", "entrevista")])
        self.assertIs(silencio.aberta(c), True)

    def test_aberta_e_verdadeira_para_avancou_mesmo_sem_respostas_na_lista(self):
        self.assertIs(silencio.aberta(apoio.candidatura(estado="avancou", respostas=[])), True)

    def test_aberta_e_falsa_para_recusada(self):
        self.assertIs(silencio.aberta(encerrada("recusada", 20)), False)

    def test_aberta_e_falsa_para_sem_retorno(self):
        self.assertIs(silencio.aberta(encerrada("sem_retorno", 50)), False)

    def test_aberta_nao_depende_dos_dias_parados(self):
        self.assertIs(silencio.aberta(aberta(400)), True)
        self.assertIs(silencio.aberta(em_processo(iso(500), [avanco(iso(400))])), True)


class NuncaEncerraSozinho(unittest.TestCase):
    """docs/estrutura-tecnica.md, "Candidaturas e silêncio": "O produto nunca encerra sozinho: a pessoa confirma"."""

    def test_consultar_o_silencio_nao_altera_o_registro(self):
        casos = [
            aberta(60),
            em_processo("2026-11-01", [avanco("2026-12-10", "a"), avanco("2026-12-05", "b")]),
            em_processo(iso(200), [avanco(iso(100), "parado")]),
        ]
        for c in casos:
            antes = copy.deepcopy(c)
            with self.subTest(estado=c["estado"], enviada_em=c["enviada_em"]):
                silencio.dias_desde_envio(c, HOJE)
                silencio.ultima_novidade(c)
                silencio.dias_sem_novidade(c, HOJE)
                silencio.aberta(c)
                silencio.esfriou(c, HOJE)
                silencio.sugerir_encerrar(c, HOJE)
                silencio.pede_atencao(c, HOJE)
                silencio.situacao(c, HOJE)
                silencio.faltam_para_encerrar(c, HOJE)
                self.assertEqual(c, antes)

    def test_passados_os_45_dias_o_estado_continua_aberto(self):
        c = aberta(100)
        self.assertIs(silencio.sugerir_encerrar(c, HOJE), True)
        self.assertEqual(c["estado"], "aberta")
        self.assertIsNone(c["encerrada_em"])
        self.assertIs(silencio.aberta(c), True)


if __name__ == "__main__":
    unittest.main()
