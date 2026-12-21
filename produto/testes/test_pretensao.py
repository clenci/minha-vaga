import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import pretensao  # noqa: E402
import renderizar  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"


def fixture(tela):
    return json.loads((PASTA_TELAS / tela / "entrada.json").read_text(encoding="utf-8"))


REFERENCIAS = [
    {"cargo": "Head de Engenharia", "local": "São Paulo, SP", "minimo": 30000, "maximo": 45000, "regime": "clt", "fonte": "Glassdoor", "consultada_em": "2026-12-20", "amostra": 14},
    {"cargo": "Gerente de Engenharia", "local": "São Paulo, SP", "minimo": 26000, "maximo": 38000, "regime": "clt", "fonte": "Glassdoor", "consultada_em": "2026-12-20", "amostra": 22},
    {"cargo": "Diretor de Tecnologia", "local": "São Paulo, SP", "minimo": 40000, "maximo": 50000, "regime": "clt", "fonte": "Glassdoor", "consultada_em": "2026-12-20", "amostra": 1},
]


def cfg(**pretensao):
    c = apoio.config()
    c["pretensao"] = {**c["pretensao"], "piso_mensal": 28000, **pretensao}
    return c


def alvo_com(**mudancas):
    base = {"pretensao": {"alvo_mensal": 35000}, "referencia_salarial": REFERENCIAS}
    base.update(mudancas)
    return apoio.alvo(**base)


class TestConversao(unittest.TestCase):
    def test_arredonda_ao_cinquenta_mais_proximo(self):
        self.assertEqual(pretensao.arredondar(29629.6), 29650)
        self.assertEqual(pretensao.arredondar(29624), 29600)
        self.assertEqual(pretensao.arredondar(47250), 47250)

    def test_clt_para_pj_multiplica_pelo_fator(self):
        self.assertEqual(pretensao.converter(35000, "clt", "pj", 1.35), 47250)
        self.assertEqual(pretensao.converter(32000, "clt", "pj", 1.35), 43200)

    def test_pj_para_clt_divide_pelo_fator(self):
        self.assertEqual(pretensao.converter(47250, "pj", "clt", 1.35), 35000)
        self.assertEqual(pretensao.converter(40000, "pj", "clt", 1.35), 29650)

    def test_mesmo_regime_nao_converte(self):
        self.assertEqual(pretensao.converter(33333, "clt", "clt", 1.35), 33333)

    def test_o_fator_e_o_da_configuracao(self):
        self.assertEqual(pretensao.converter(10000, "clt", "pj", 1.5), 15000)


class TestEscopos(unittest.TestCase):
    def test_piso_geral_e_alvo_por_alvo(self):
        c = cfg(escopo_piso="geral", escopo_alvo="por_alvo")
        v = pretensao.valores_do_alvo(c, alvo_com())
        self.assertEqual((v["piso"], v["alvo_salarial"]), (28000, 35000))

    def test_piso_por_alvo_e_alvo_geral(self):
        c = cfg(escopo_piso="por_alvo", escopo_alvo="geral", alvo_mensal=40000)
        a = alvo_com(pretensao={"piso_mensal": 30000, "alvo_mensal": 99999})
        v = pretensao.valores_do_alvo(c, a)
        self.assertEqual((v["piso"], v["alvo_salarial"]), (30000, 40000))

    def test_sem_alvo_salarial_a_sugestao_pede_a_definicao(self):
        with self.assertRaises(pretensao.ErroPretensao) as ctx:
            pretensao.sugerir(cfg(), alvo_com(pretensao={}))
        self.assertIn("alvo salarial", str(ctx.exception))

    def test_sugestao_so_nos_regimes_aceitos(self):
        s = pretensao.sugerir(cfg(), alvo_com(regimes=["clt", "pj"]))
        self.assertEqual(s["valores"], {"clt": 35000, "pj": 47250})
        self.assertEqual(s["piso"], {"clt": 28000, "pj": 37800})
        self.assertEqual(pretensao.sugerir(cfg(), alvo_com(regimes=["clt"]))["valores"], {"clt": 35000})
        self.assertEqual(pretensao.sugerir(cfg(), alvo_com(regimes=["pj"]))["valores"], {"pj": 47250})

    def test_regime_base_pj(self):
        c = cfg(regime="pj", piso_mensal=37800)
        a = alvo_com(pretensao={"alvo_mensal": 47250})
        self.assertEqual(pretensao.sugerir(c, a)["valores"], {"clt": 35000, "pj": 47250})


class TestOpcoes(unittest.TestCase):
    def rotulos(self, **mudancas):
        return [o["rotulo"] for o in pretensao.opcoes_decisao(cfg(), alvo_com(**mudancas))]

    def test_opcoes_com_clt_e_pj(self):
        self.assertEqual(self.rotulos(), ["R$ 35.000 em CLT", "R$ 47.250 em PJ", "Outro valor", "Não informar"])

    def test_alvo_sem_pj_nao_oferece_pj(self):
        self.assertEqual(self.rotulos(regimes=["clt"]), ["R$ 35.000 em CLT", "Outro valor", "Não informar"])

    def test_alvo_so_pj(self):
        self.assertEqual(self.rotulos(regimes=["pj"]), ["R$ 47.250 em PJ", "Outro valor", "Não informar"])

    def test_no_maximo_quatro_opcoes(self):
        self.assertLessEqual(len(self.rotulos()), 4)


class TestAbaixoDoPiso(unittest.TestCase):
    def test_clt_abaixo_e_acima(self):
        self.assertTrue(pretensao.avaliar_valor(cfg(), alvo_com(), "clt", 25000)["abaixo_do_piso"])
        self.assertFalse(pretensao.avaliar_valor(cfg(), alvo_com(), "clt", 28000)["abaixo_do_piso"])

    def test_pj_compara_com_o_piso_convertido(self):
        r = pretensao.avaliar_valor(cfg(), alvo_com(), "pj", 30000)
        self.assertTrue(r["abaixo_do_piso"])
        self.assertEqual(r["piso"], 37800)
        self.assertFalse(pretensao.avaliar_valor(cfg(), alvo_com(), "pj", 40000)["abaixo_do_piso"])

    def test_sem_piso_nunca_avisa(self):
        self.assertFalse(pretensao.avaliar_valor(cfg(piso_mensal=None), alvo_com(), "clt", 1000)["abaixo_do_piso"])


class TestRegua(unittest.TestCase):
    def test_escala_em_degraus_de_cinco_mil(self):
        self.assertEqual(pretensao.escala([28000, 35000, 30000, 45000], 0.10), (25000, 50000))
        self.assertEqual(pretensao.escala([26000, 50000]), (25000, 50000))

    def test_percentual_limitado_a_0_e_100(self):
        self.assertEqual(pretensao.percentual(30000, 25000, 50000), 20)
        self.assertEqual(pretensao.percentual(1, 25000, 50000), 0)
        self.assertEqual(pretensao.percentual(99999, 25000, 50000), 100)


class TestTelas(apoio.BaseDados):
    def vaga(self, **m):
        dados = {"titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP", "alvo": "Liderança de engenharia", **m}
        return apoio.vaga(**dados)

    def test_tela_de_pretensao_igual_a_amostra_aprovada(self):
        c = cfg(escopo_piso="por_alvo", piso_mensal=None)
        a = alvo_com(pretensao={"piso_mensal": 28000, "alvo_mensal": 35000})
        self.assertEqual(pretensao.montar_tela_pretensao(self.vaga(), a, c), fixture("pretensao"))

    def test_tela_de_referencia_igual_a_amostra_aprovada(self):
        tela = pretensao.montar_tela_referencia(alvo_com(), cfg())
        self.assertEqual(tela, fixture("referencia_salarial"))

    def test_as_duas_telas_passam_no_schema_e_renderizam(self):
        for nome, dados in (("pretensao", pretensao.montar_tela_pretensao(self.vaga(), alvo_com(), cfg())),
                            ("referencia_salarial", pretensao.montar_tela_referencia(alvo_com(), cfg()))):
            for formato in ("widget", "texto"):
                self.assertTrue(renderizar.renderizar(nome, dados, formato, "pt-BR"))

    def test_sem_referencia_da_vaga_a_regua_nao_tem_faixa(self):
        tela = pretensao.montar_tela_pretensao(self.vaga(titulo="Cargo Sem Referência"), alvo_com(), cfg())
        self.assertNotIn("faixa", tela["regua"])
        self.assertNotIn("referencia", tela)

    def test_referencia_em_pj_e_convertida_e_avisada(self):
        refs = [{**REFERENCIAS[0], "regime": "pj", "minimo": 40500, "maximo": 60750}]
        tela = pretensao.montar_tela_pretensao(self.vaga(), alvo_com(referencia_salarial=refs), cfg())
        self.assertIn("R$ 30 mil a R$ 45 mil (CLT)", tela["referencia"])
        self.assertIn("convertidos pelo fator 1,35", tela["referencia"])

    def test_alvo_salarial_geral_muda_o_subtitulo(self):
        c = cfg(escopo_alvo="geral", alvo_mensal=35000)
        tela = pretensao.montar_tela_pretensao(self.vaga(), alvo_com(pretensao={}), c)
        self.assertIn("alvo salarial geral", tela["subtitulo"])

    def test_pretensao_sem_alvo_salarial_e_erro(self):
        with self.assertRaises(pretensao.ErroPretensao):
            pretensao.montar_tela_pretensao(self.vaga(), alvo_com(pretensao={}), cfg())

    def test_referencia_sem_dados_e_erro(self):
        with self.assertRaises(pretensao.ErroPretensao):
            pretensao.montar_tela_referencia(alvo_com(referencia_salarial=[]), cfg())

    def test_linha_de_comando(self):
        import io
        from contextlib import redirect_stdout
        armazem.gravar_config(cfg())
        armazem.gravar_alvo(alvo_com())
        armazem.gravar_vaga(self.vaga())
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(pretensao.main(["opcoes", "--vaga", "linkedin-1"]), 0)
        self.assertEqual(len(json.loads(saida.getvalue())), 4)
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(pretensao.main(["tela", "--vaga", "linkedin-1", "--formato", "texto"]), 0)
        self.assertIn("R$ 35.000", saida.getvalue())
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(pretensao.main(["avaliar", "--vaga", "linkedin-1", "--regime", "clt", "--valor", "25000"]), 0)
        self.assertTrue(json.loads(saida.getvalue())["abaixo_do_piso"])


if __name__ == "__main__":
    unittest.main()
