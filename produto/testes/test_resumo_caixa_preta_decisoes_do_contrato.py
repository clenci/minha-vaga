"""Testes caixa-preta do módulo `resumo`: a escolha da vaga ou da candidatura citada pela próxima ação.

Escritos a partir do contrato, sem ler o código do módulo nem os testes que já existiam para ele.
Afirmações cobertas (docs/estrutura-tecnica.md):
- 9, "Retomada", segundo item: "Quando há mais de uma vaga para enviar ou para preparar, a ação cita a de decisão mais
  antiga (em empate, a de menor id). Quando há mais de uma candidatura a encerrar, cita a parada há mais dias sem novidade."
- 12, "Revisão por testes independentes", linha "Vaga ou candidatura citada pela próxima ação".
- 9, "Retomada", primeiro item: a ordem entre os tipos de ação.
- 9, "Candidaturas e silêncio": os dias contam do último registro (o envio ou a data mais recente entre as respostas de
  avanço, qualquer que seja a ordem de registro); 45 dias ou mais sem novidade pedem o encerramento; só as abertas
  contam (em processo incluídas).

Data fixada em 2026-12-20 (apoio.HOJE). Dias sem novidade usados nos casos (até 2026-12-20):
  2026-07-01 = 172 | 08-01 = 141 | 09-01 = 110 | 09-05 = 106 | 09-20 = 91 | 10-01 = 80 | 10-10 = 71 |
  10-15 = 66 | 10-20 = 61 | 11-01 = 49 | 11-04 = 46 | 11-05 = 45 | 11-06 = 44 | 11-30 = 20 | 12-10 = 10
"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(RAIZ / "produto" / "testes"))

import apoio  # noqa: E402
import armazem  # noqa: E402
import resumo  # noqa: E402

ALVO = "Liderança de engenharia"
EMPRESAS = ("Alfa", "Beta", "Gama", "Delta")


class BaseResumo(apoio.BaseDados):
    """Dados em pasta temporária, com o onboarding concluído para ele não ser a próxima ação."""

    def setUp(self):
        super().setUp()
        armazem.iniciar()
        c = armazem.ler_config()
        c["onboarding"] = {"etapa": 6, "concluido_em": "2026-12-01"}
        armazem.gravar_config(c)

    # --- cadastro ---------------------------------------------------------------------------------------------
    def vaga_em(self, estado, id_, empresa, decidida_em):
        armazem.gravar_vaga(apoio.vaga(id_, empresa=empresa, estado=estado, decidida_em=decidida_em, alvo=ALVO))

    def vagas_em(self, estado, cadastro):
        """Grava as vagas na ordem dada: lista de (n, empresa, decidida_em), com id `linkedin-<n>`."""
        for n, empresa, decidida_em in cadastro:
            self.vaga_em(estado, f"linkedin-{n}", empresa, decidida_em)

    def candidaturas_de(self, cadastro):
        """Grava as candidaturas na ordem dada: lista de (n, empresa, enviada_em, avancos, extra).

        `avancos` é a lista de datas das respostas de avanço, na ordem em que foram registradas.
        """
        for n, empresa, enviada_em, avancos, extra in cadastro:
            id_ = f"linkedin-{n}"
            armazem.gravar_vaga(apoio.vaga(id_, empresa=empresa, estado="enviada", alvo=ALVO))
            campos = {"enviada_em": enviada_em}
            if avancos:
                campos["estado"] = "avancou"
                campos["respostas"] = [{"data": d, "tipo": "avanco", "nota": None} for d in avancos]
            campos.update(extra)
            armazem.gravar_candidatura(apoio.candidatura(id_, **campos))

    def fila_de(self, *empresas):
        """Vagas avaliadas, na fila de decisão, ainda dentro do prazo (avaliadas em 2026-12-19)."""
        for i, empresa in enumerate(empresas, start=7):
            armazem.gravar_vaga(apoio.vaga(f"linkedin-{i}", empresa=empresa, estado="avaliada", lida_em="2026-12-19",
                                           avaliada_em="2026-12-19", alvo=ALVO, avaliacao=apoio.avaliacao(4)))

    # --- conferência ------------------------------------------------------------------------------------------
    def confere_citada(self, acao, id_esperado, esperada, frase_cita=True):
        """A ação é do tipo esperado, cita a empresa escolhida e nenhuma das outras."""
        self.assertIsNotNone(acao)
        self.assertEqual(id_esperado, acao["id"], acao)
        self.assertIn(esperada, acao["titulo"], acao)
        if frase_cita:
            self.assertIn(esperada, acao["frase"], acao)
        texto = resumo.texto_da_acao(acao)
        self.assertIn(esperada, texto)
        for outra in EMPRESAS:
            if outra == esperada:
                continue
            for nome in ("titulo", "detalhe", "frase"):
                self.assertNotIn(outra, acao.get(nome, ""), f"{nome} cita {outra}: {acao}")
            self.assertNotIn(outra, texto)


def c(n, empresa, enviada_em, *avancos, **extra):
    """Uma candidatura do cadastro: id `linkedin-<n>`, envio e datas das respostas de avanço."""
    return (n, empresa, enviada_em, list(avancos), extra)


ENCERRADA = {"estado": "sem_retorno", "encerrada_em": "2026-11-30", "motivo_encerramento": "Sem retorno"}


class CitacaoDeVagaComum:
    """Casos de escolha entre vagas de um mesmo tipo (enviar ou preparar). Subclasses dão o estado e o tipo de ação."""

    ESTADO = None
    ID_ACAO = None

    def escolhe(self, cadastro, esperada):
        self.vagas_em(self.ESTADO, cadastro)
        acao = resumo.proxima_acao()
        self.confere_citada(acao, self.ID_ACAO, esperada)

    def roda(self, cenarios):
        for nome, (cadastro, esperada) in cenarios.items():
            with self.subTest(nome):
                # cada caso numa pasta de dados limpa
                self.setUp()
                self.escolhe(cadastro, esperada)

    # docs/estrutura-tecnica.md, 9 "Retomada": "cita a de decisão mais antiga"
    def test_com_duas_vagas_cita_a_de_decisao_mais_antiga(self):
        self.roda({
            "mais antiga cadastrada por último e de maior id":
                ([(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")], "Beta"),
            "mais antiga cadastrada por último e de menor id":
                ([(2, "Beta", "2026-12-15"), (1, "Alfa", "2026-12-10")], "Alfa"),
            "mais antiga cadastrada primeiro e de maior id":
                ([(2, "Beta", "2026-12-10"), (1, "Alfa", "2026-12-15")], "Beta"),
        })

    def test_com_tres_vagas_cita_a_de_decisao_mais_antiga(self):
        self.roda({
            "mais antiga é a última cadastrada e a de maior id":
                ([(1, "Alfa", "2026-12-12"), (2, "Beta", "2026-12-09"), (3, "Gama", "2026-12-05")], "Gama"),
            "mais antiga é a do meio por id e a última cadastrada":
                ([(3, "Gama", "2026-12-12"), (1, "Alfa", "2026-12-09"), (2, "Beta", "2026-12-05")], "Beta"),
            "mais antiga é a primeira cadastrada e a de maior id":
                ([(3, "Gama", "2026-12-05"), (2, "Beta", "2026-12-09"), (1, "Alfa", "2026-12-12")], "Gama"),
            "mais antiga é a última cadastrada e a de menor id":
                ([(3, "Gama", "2026-12-12"), (2, "Beta", "2026-12-09"), (1, "Alfa", "2026-12-05")], "Alfa"),
        })

    def test_data_de_decisao_manda_mais_que_o_id_e_que_a_ordem_do_cadastro(self):
        # a de menor id é a mais nova; a de maior id é a mais antiga
        self.roda({
            "ids em ordem inversa à das datas":
                ([(1, "Alfa", "2026-12-18"), (2, "Beta", "2026-12-14"), (3, "Gama", "2026-12-02")], "Gama"),
            "datas de meses diferentes":
                ([(1, "Alfa", "2026-12-01"), (2, "Beta", "2026-11-28")], "Beta"),
        })

    # docs/estrutura-tecnica.md, 9 "Retomada": "(em empate, a de menor id)"
    def test_em_empate_de_data_cita_a_de_menor_id(self):
        self.roda({
            "duas com a mesma data, a de maior id cadastrada primeiro":
                ([(2, "Beta", "2026-12-10"), (1, "Alfa", "2026-12-10")], "Alfa"),
            "duas com a mesma data, a de menor id cadastrada primeiro":
                ([(1, "Alfa", "2026-12-10"), (2, "Beta", "2026-12-10")], "Alfa"),
            "duas com a mesma data, com ids 3 e 2":
                ([(3, "Gama", "2026-12-05"), (2, "Beta", "2026-12-05")], "Beta"),
            "três com a mesma data":
                ([(3, "Gama", "2026-12-10"), (1, "Alfa", "2026-12-10"), (2, "Beta", "2026-12-10")], "Alfa"),
        })

    def test_desempate_vale_so_entre_as_empatadas_na_data_mais_antiga(self):
        # a de menor id de todas (Alfa, id 1) é mais nova e não pode ganhar
        self.roda({
            "empate entre as duas mais antigas, a de menor id geral é mais nova":
                ([(3, "Gama", "2026-12-05"), (1, "Alfa", "2026-12-10"), (2, "Beta", "2026-12-05")], "Beta"),
            "empate entre as duas mais antigas, a de id do meio é mais nova":
                ([(2, "Beta", "2026-12-12"), (3, "Gama", "2026-12-05"), (1, "Alfa", "2026-12-05")], "Alfa"),
            "empate entre as duas mais novas não atrapalha a mais antiga":
                ([(1, "Alfa", "2026-12-10"), (2, "Beta", "2026-12-10"), (3, "Gama", "2026-12-03")], "Gama"),
        })

    def test_a_frase_e_o_texto_da_acao_citam_a_vaga_escolhida(self):
        self.vagas_em(self.ESTADO, [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10"), (3, "Gama", "2026-12-12")])
        acao = resumo.proxima_acao()
        self.confere_citada(acao, self.ID_ACAO, "Beta")
        self.assertTrue(resumo.texto_da_acao(acao).strip())

    def test_retomar_em_json_mostra_a_mesma_vaga_na_proxima_acao(self):
        self.vagas_em(self.ESTADO, [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10"), (3, "Gama", "2026-12-12")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.retomar(formato="json")
        tela = json.loads(saida.getvalue())
        acao = tela["proxima_acao"]
        self.assertIn("Beta", acao["titulo"])
        self.assertIn("Beta", acao["frase"])
        for outra in ("Alfa", "Gama"):
            self.assertNotIn(outra, acao["titulo"])
            self.assertNotIn(outra, acao["frase"])

    def test_retomar_em_texto_mostra_a_mesma_vaga_na_linha_da_proxima_acao(self):
        self.vagas_em(self.ESTADO, [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10"), (3, "Gama", "2026-12-12")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.retomar(formato="texto")
        linhas = [l for l in saida.getvalue().splitlines() if "Próxima ação" in l]
        self.assertEqual(1, len(linhas), saida.getvalue())
        self.assertIn("Beta", linhas[0])
        for outra in ("Alfa", "Gama"):
            self.assertNotIn(outra, linhas[0])

    def test_comando_proxima_diz_o_mesmo(self):
        self.vagas_em(self.ESTADO, [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10"), (3, "Gama", "2026-12-12")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.main(["proxima"])
        acao = json.loads(saida.getvalue())
        self.confere_citada(acao, self.ID_ACAO, "Beta")

    def test_a_escolha_nao_depende_de_vagas_de_outros_estados(self):
        # uma vaga já enviada ou descartada, de decisão ainda mais antiga, não entra na escolha
        self.vagas_em(self.ESTADO, [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")])
        armazem.gravar_vaga(apoio.vaga("linkedin-5", empresa="Gama", estado="descartada", decidida_em="2026-11-01",
                                       motivo_descarte="fora_do_que_busco", alvo=ALVO))
        armazem.gravar_vaga(apoio.vaga("linkedin-6", empresa="Delta", estado="enviada", decidida_em="2026-11-02",
                                       alvo=ALVO))
        armazem.gravar_candidatura(apoio.candidatura("linkedin-6", enviada_em="2026-12-18"))
        acao = resumo.proxima_acao()
        self.confere_citada(acao, self.ID_ACAO, "Beta")


class CitacaoParaEnviarTest(CitacaoDeVagaComum, BaseResumo):
    """Vaga pronta para enviar: estado `preparada`."""

    ESTADO = "preparada"
    ID_ACAO = "enviar"


class CitacaoParaPrepararTest(CitacaoDeVagaComum, BaseResumo):
    """Vaga a preparar: estado `candidatar`."""

    ESTADO = "candidatar"
    ID_ACAO = "preparar"


class CitacaoParaEncerrarTest(BaseResumo):
    """docs/estrutura-tecnica.md, 9 "Retomada": com mais de uma candidatura a encerrar, cita a parada há mais dias sem novidade."""

    def roda(self, cenarios):
        for nome, (cadastro, esperada) in cenarios.items():
            with self.subTest(nome):
                self.setUp()
                self.candidaturas_de(cadastro)
                acao = resumo.proxima_acao()
                self.confere_citada(acao, "encerrar", esperada, frase_cita=False)

    def test_com_duas_candidaturas_cita_a_parada_ha_mais_dias(self):
        self.roda({
            "mais parada cadastrada por último e de maior id":
                ([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01")], "Beta"),
            "mais parada cadastrada por último e de menor id":
                ([c(2, "Beta", "2026-10-01"), c(1, "Alfa", "2026-09-01")], "Alfa"),
            "mais parada cadastrada primeiro e de maior id":
                ([c(2, "Beta", "2026-09-01"), c(1, "Alfa", "2026-10-01")], "Beta"),
        })

    def test_com_tres_candidaturas_cita_a_parada_ha_mais_dias(self):
        self.roda({
            "mais parada é a última cadastrada e a de maior id":
                ([c(1, "Alfa", "2026-10-20"), c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-09-01")], "Gama"),
            "mais parada é a do meio por id e a última cadastrada":
                ([c(3, "Gama", "2026-10-01"), c(1, "Alfa", "2026-10-20"), c(2, "Beta", "2026-09-01")], "Beta"),
            "mais parada é a primeira cadastrada e a de maior id":
                ([c(3, "Gama", "2026-09-01"), c(2, "Beta", "2026-10-01"), c(1, "Alfa", "2026-10-20")], "Gama"),
            "mais parada é a última cadastrada e a de menor id":
                ([c(3, "Gama", "2026-10-20"), c(2, "Beta", "2026-10-01"), c(1, "Alfa", "2026-09-01")], "Alfa"),
        })

    def test_a_citada_e_a_de_mais_dias_e_nao_a_de_menor_id_nem_a_primeira_cadastrada(self):
        self.roda({
            "a de menor id é a menos parada":
                ([c(1, "Alfa", "2026-11-04"), c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-09-01")], "Gama"),
            "diferença de um dia entre as duas":
                ([c(2, "Beta", "2026-11-04"), c(1, "Alfa", "2026-11-05")], "Beta"),
        })

    def test_dias_contam_do_envio_quando_nao_ha_resposta_de_avanco(self):
        self.roda({
            "sem respostas, vale o envio":
                ([c(1, "Alfa", "2026-09-20"), c(2, "Beta", "2026-09-01"), c(3, "Gama", "2026-10-01")], "Beta"),
        })

    def test_dias_contam_da_resposta_de_avanco_mais_recente_e_nao_do_envio(self):
        # Alfa foi enviada há 172 dias, mas teve avanço há 49: Beta (91 dias) é a mais parada
        self.roda({
            "avanço recente de uma candidatura enviada há muito tempo":
                ([c(1, "Alfa", "2026-07-01", "2026-11-01"), c(2, "Beta", "2026-09-20")], "Beta"),
        })

    def test_dias_contam_da_data_mais_recente_e_nao_da_ultima_resposta_registrada(self):
        # Alfa: avanços em 10-20 (registrado primeiro) e 08-01 (registrado depois): vale 10-20, 61 dias.
        # Se valesse o último registrado (08-01, 141 dias) ou o envio (172 dias), Alfa seria citada por engano.
        self.roda({
            "resposta antiga registrada depois da nova":
                ([c(1, "Alfa", "2026-07-01", "2026-10-20", "2026-08-01"),
                  c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-10-15")], "Beta"),
            "resposta antiga registrada antes da nova":
                ([c(1, "Alfa", "2026-07-01", "2026-08-01", "2026-10-20"),
                  c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-10-15")], "Beta"),
            "resposta antiga registrada depois da nova, outra candidata no meio":
                ([c(1, "Alfa", "2026-07-01", "2026-11-01", "2026-08-01"), c(2, "Beta", "2026-09-20")], "Beta"),
        })

    def test_candidatura_com_avanco_recente_nao_e_citada_mesmo_enviada_ha_muito_tempo(self):
        # Alfa: envio há 172 dias, avanço há 10: não tem 45 dias sem novidade, fica fora
        self.roda({
            "avanço de 10 dias":
                ([c(1, "Alfa", "2026-07-01", "2026-12-10"), c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-10-15")], "Beta"),
        })

    def test_candidatura_em_processo_parada_ha_mais_dias_e_citada(self):
        # "Em processo" é aberta e entra na escolha; Gama (avanço há 106 dias) é a mais parada
        self.roda({
            "em processo, a mais parada":
                ([c(1, "Alfa", "2026-09-20"), c(2, "Beta", "2026-10-10"), c(3, "Gama", "2026-08-01", "2026-09-05")], "Gama"),
            "em processo, não é a mais parada":
                ([c(1, "Alfa", "2026-08-01", "2026-10-20"), c(2, "Beta", "2026-09-20")], "Beta"),
        })

    def test_candidatura_encerrada_nao_entra_na_escolha(self):
        self.roda({
            "encerrada sem retorno, mais antiga":
                ([c(1, "Alfa", "2026-07-01", **ENCERRADA), c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-10-15")], "Beta"),
            "encerrada por recusa, mais antiga":
                ([c(1, "Alfa", "2026-07-01", estado="recusada", encerrada_em="2026-08-01",
                    motivo_encerramento="Recusada", respostas=[{"data": "2026-08-01", "tipo": "negativa", "nota": None}]),
                  c(2, "Beta", "2026-10-01"), c(3, "Gama", "2026-10-15")], "Beta"),
        })

    def test_candidatura_com_menos_de_45_dias_nao_entra_na_escolha(self):
        # 44 dias não conta; 45 conta ("45 dias ou mais sem novidade")
        self.roda({
            "44, 45 e 46 dias":
                ([c(1, "Alfa", "2026-11-06"), c(2, "Beta", "2026-11-05"), c(3, "Gama", "2026-11-04")], "Gama"),
            "44 e 45 dias":
                ([c(1, "Alfa", "2026-11-06"), c(2, "Beta", "2026-11-05")], "Beta"),
            "duas elegíveis e uma de 20 dias":
                ([c(3, "Gama", "2026-11-30"), c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-10-15")], "Alfa"),
        })

    def test_retomar_em_json_mostra_a_mesma_candidatura_na_proxima_acao(self):
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01"), c(3, "Gama", "2026-10-20")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.retomar(formato="json")
        acao = json.loads(saida.getvalue())["proxima_acao"]
        self.assertIn("Beta", acao["titulo"])
        for outra in ("Alfa", "Gama"):
            self.assertNotIn(outra, acao["titulo"])
            self.assertNotIn(outra, acao["frase"])

    def test_retomar_em_texto_mostra_a_mesma_candidatura_na_linha_da_proxima_acao(self):
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01"), c(3, "Gama", "2026-10-20")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.retomar(formato="texto")
        linhas = [l for l in saida.getvalue().splitlines() if "Próxima ação" in l]
        self.assertEqual(1, len(linhas), saida.getvalue())
        self.assertIn("Beta", linhas[0])
        for outra in ("Alfa", "Gama"):
            self.assertNotIn(outra, linhas[0])

    def test_comando_proxima_diz_o_mesmo(self):
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01"), c(3, "Gama", "2026-10-20")])
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            resumo.main(["proxima"])
        acao = json.loads(saida.getvalue())
        self.confere_citada(acao, "encerrar", "Beta", frase_cita=False)


class OrdemEntreTiposNaoMudaTest(BaseResumo):
    """A escolha dentro de um tipo não altera a ordem entre os tipos (docs/estrutura-tecnica.md, 9 "Retomada", primeiro item)."""

    def test_enviar_vem_antes_de_preparar_mesmo_com_vagas_a_preparar_mais_antigas(self):
        self.vagas_em("candidatar", [(4, "Delta", "2026-11-20"), (5, "Gama", "2026-11-25")])
        self.vagas_em("preparada", [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")])
        self.confere_citada(resumo.proxima_acao(), "enviar", "Beta")

    def test_enviar_com_uma_so_vaga_pronta_cita_essa_e_nao_a_mais_antiga_a_preparar(self):
        self.vagas_em("candidatar", [(1, "Alfa", "2026-11-20"), (2, "Beta", "2026-11-25")])
        self.vagas_em("preparada", [(3, "Gama", "2026-12-15")])
        self.confere_citada(resumo.proxima_acao(), "enviar", "Gama")

    def test_enviar_vem_antes_da_fila_e_de_encerrar(self):
        self.vagas_em("preparada", [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")])
        self.fila_de("Delta")
        self.candidaturas_de([c(3, "Gama", "2026-09-01")])
        self.confere_citada(resumo.proxima_acao(), "enviar", "Beta")

    def test_preparar_vem_antes_da_fila_e_de_encerrar(self):
        self.vagas_em("candidatar", [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")])
        self.fila_de("Delta")
        self.candidaturas_de([c(3, "Gama", "2026-09-01"), c(4, "Gama", "2026-08-01")])
        self.confere_citada(resumo.proxima_acao(), "preparar", "Beta")

    def test_a_fila_vem_antes_de_encerrar_candidaturas(self):
        self.fila_de("Delta")
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01")])
        acao = resumo.proxima_acao()
        self.assertEqual("decidir", acao["id"], acao)
        for nome in ("Alfa", "Beta"):
            self.assertNotIn(nome, acao["titulo"])

    def test_encerrar_vem_antes_de_acompanhar_as_que_esfriaram(self):
        # Delta (20 dias) só esfriou; Alfa e Beta passaram dos 45
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01"), c(3, "Delta", "2026-11-30")])
        self.confere_citada(resumo.proxima_acao(), "encerrar", "Beta", frase_cita=False)

    def test_duas_candidaturas_que_so_esfriaram_nao_pedem_encerrar(self):
        # 44 e 20 dias: ficam em "acompanhar", e o produto nunca cita uma delas como encerramento
        self.candidaturas_de([c(1, "Alfa", "2026-11-06"), c(2, "Beta", "2026-11-30")])
        acao = resumo.proxima_acao()
        self.assertNotEqual("encerrar", acao["id"], acao)
        self.assertEqual("acompanhar", acao["id"], acao)

    def test_encerrar_vem_antes_de_buscar_vagas_novas(self):
        self.candidaturas_de([c(1, "Alfa", "2026-10-01"), c(2, "Beta", "2026-09-01")])
        acao = resumo.proxima_acao()
        self.assertEqual("encerrar", acao["id"], acao)
        self.assertNotEqual("buscar", acao["id"])

    def test_onboarding_incompleto_vem_antes_de_enviar_preparar_e_encerrar(self):
        self.vagas_em("preparada", [(1, "Alfa", "2026-12-15"), (2, "Beta", "2026-12-10")])
        self.vagas_em("candidatar", [(3, "Gama", "2026-12-01")])
        self.candidaturas_de([c(4, "Delta", "2026-09-01")])
        cfg = armazem.ler_config()
        cfg["onboarding"] = {"etapa": 3, "concluido_em": None}
        armazem.gravar_config(cfg)
        acao = resumo.proxima_acao()
        self.assertNotIn(acao["id"], ("enviar", "preparar", "encerrar"), acao)
        for nome in EMPRESAS:
            self.assertNotIn(nome, acao["titulo"])

    def test_sem_nada_pendente_a_proxima_acao_e_buscar(self):
        acao = resumo.proxima_acao()
        self.assertEqual("buscar", acao["id"], acao)


if __name__ == "__main__":
    unittest.main()
