"""Testes de caixa-preta do módulo `pretensao`: escritos a partir do contrato (docs/ e schemas/), sem ler o código.

Os valores esperados vêm do contrato ou dos exemplos aprovados em `produto/testes/telas/pretensao` e
`produto/testes/telas/referencia_salarial`, nunca de cálculo feito com as funções testadas.
"""
import json
import os
import random
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import pretensao  # noqa: E402

SCRIPT = RAIZ / "produto" / "scripts" / "pretensao.py"
TELAS = RAIZ / "produto" / "testes" / "telas"
SCHEMAS_TELAS = RAIZ / "produto" / "schemas" / "telas"


def ler_texto(caminho):
    return Path(caminho).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


def ref(cargo="Head de Engenharia", local="São Paulo, SP", minimo=30000, maximo=45000, regime="clt",
        fonte="Glassdoor", consultada_em="2026-12-20", amostra=14):
    return {"cargo": cargo, "local": local, "minimo": minimo, "maximo": maximo, "regime": regime,
            "fonte": fonte, "consultada_em": consultada_em, "amostra": amostra}


def cfg(regime="clt", escopo_piso="por_alvo", escopo_alvo="por_alvo", piso=None, alvo=None, fator=1.35):
    return apoio.config(fator_conversao=fator, pretensao={
        "regime": regime, "escopo_piso": escopo_piso, "escopo_alvo": escopo_alvo,
        "piso_mensal": piso, "alvo_mensal": alvo})


def alvo_com(piso=None, alvo=None, **mudancas):
    p = {}
    if piso is not None:
        p["piso_mensal"] = piso
    if alvo is not None:
        p["alvo_mensal"] = alvo
    return apoio.alvo(pretensao=p, **mudancas)


class BasePretensao(apoio.BaseDados):
    """Grava config, alvo e vaga na pasta de dados do teste e roda o CLI como o usuário roda."""

    def preparar(self, config, alvo, vaga_extra=None):
        armazem.iniciar()
        armazem.gravar_config(config)
        armazem.gravar_alvo(alvo)
        armazem.gravar_vaga(apoio.vaga("linkedin-1", alvo=alvo["nome"], estado="avaliada", lida_em=apoio.HOJE,
                                       **(vaga_extra or {})))

    def cli(self, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, encoding="utf-8",
                           env=env, cwd=str(RAIZ))
        return r.returncode, r.stdout, r.stderr

    def cli_json(self, *args):
        rc, out, err = self.cli(*args)
        self.assertEqual(rc, 0, err)
        return json.loads(out)


# ---------------------------------------------------------------------------------------------
# Constantes e arredondamento
# ---------------------------------------------------------------------------------------------
class TestConstantes(unittest.TestCase):
    def test_o_arredondamento_e_ao_passo_de_50_reais(self):
        """docs/estrutura-tecnica.md, 9 (Pretensão): arredondados ao R$ 50 mais próximo."""
        self.assertEqual(pretensao.PASSO_ARREDONDAMENTO, 50)

    def test_a_escala_da_regua_tem_passos_de_5_mil_e_10_por_cento_de_folga(self):
        """docs/estrutura-tecnica.md, 9 (Pretensão): A escala da régua tem passos de 5 mil e 10% de folga."""
        self.assertEqual(pretensao.PASSO_ESCALA, 5000)
        self.assertAlmostEqual(pretensao.FOLGA_REGUA, 0.1)


class TestArredondar(unittest.TestCase):
    def test_arredonda_ao_multiplo_de_50_mais_proximo(self):
        """docs/plano-de-produto.md, 8 / interface do módulo: o valor convertido é arredondado ao R$ 50 mais próximo."""
        casos = {24: 0, 26: 50, 49: 50, 51: 50, 74: 50, 76: 100, 12324: 12300, 12326: 12350, 12345: 12350,
                 29629.63: 29650, 44444.44: 44450}
        for valor, esperado in casos.items():
            with self.subTest(valor=valor):
                self.assertEqual(pretensao.arredondar(valor), esperado)

    def test_valor_ja_multiplo_de_50_nao_muda(self):
        """Interface do módulo: arredondar ao R$ 50 mais próximo."""
        for valor in (0, 50, 100, 28000, 35000, 47250):
            with self.subTest(valor=valor):
                self.assertEqual(pretensao.arredondar(valor), valor)

    def test_passo_pode_ser_informado(self):
        """Interface do módulo: arredondar(valor, passo=PASSO_ARREDONDAMENTO)."""
        self.assertEqual(pretensao.arredondar(1234, 100), 1200)
        self.assertEqual(pretensao.arredondar(1260, 100), 1300)
        self.assertEqual(pretensao.arredondar(14, 10), 10)
        self.assertEqual(pretensao.arredondar(16, 10), 20)

    def test_o_resultado_e_sempre_multiplo_do_passo_e_a_menos_de_meio_passo(self):
        """Interface do módulo: arredondado ao R$ 50 mais próximo (invariante, semente fixa)."""
        rnd = random.Random(20261220)
        for _ in range(300):
            valor = rnd.uniform(0, 200000)
            r = pretensao.arredondar(valor)
            self.assertEqual(r % 50, 0, valor)
            self.assertLessEqual(abs(r - valor), 25 + 1e-6, valor)


# ---------------------------------------------------------------------------------------------
# Conversão CLT x PJ
# ---------------------------------------------------------------------------------------------
class TestConverter(unittest.TestCase):
    def test_clt_para_pj_multiplica_pelo_fator(self):
        """docs/estrutura-tecnica.md, 9: PJ = CLT x fator (padrão 1,35)."""
        casos = {35000: 47250, 28000: 37800, 1000: 1350, 10000: 13500, 33333: 45000, 12345: 16650}
        for clt, pj in casos.items():
            with self.subTest(clt=clt):
                self.assertEqual(pretensao.converter(clt, "clt", "pj", 1.35), pj)

    def test_pj_para_clt_divide_pelo_fator(self):
        """docs/estrutura-tecnica.md, 9: CLT = PJ ÷ fator, ao R$ 50 mais próximo."""
        casos = {47250: 35000, 37800: 28000, 1000: 750, 60000: 44450, 40000: 29650}
        for pj, clt in casos.items():
            with self.subTest(pj=pj):
                self.assertEqual(pretensao.converter(pj, "pj", "clt", 1.35), clt)

    def test_o_fator_informado_e_o_que_vale(self):
        """docs/plano-de-produto.md, 8: um único fator de conversão, com valor padrão ajustável."""
        self.assertEqual(pretensao.converter(35000, "clt", "pj", 1.5), 52500)
        self.assertEqual(pretensao.converter(60000, "pj", "clt", 1.5), 40000)
        self.assertEqual(pretensao.converter(35000, "clt", "pj", 1.0), 35000)

    def test_mesmo_regime_devolve_o_mesmo_valor(self):
        """Interface do módulo: converter(valor, de, para, fator) só muda o regime quando eles diferem."""
        self.assertEqual(pretensao.converter(35000, "clt", "clt", 1.35), 35000)
        self.assertEqual(pretensao.converter(47250, "pj", "pj", 1.35), 47250)

    def test_zero_continua_zero(self):
        """Interface do módulo: CLT x fator = PJ."""
        self.assertEqual(pretensao.converter(0, "clt", "pj", 1.35), 0)
        self.assertEqual(pretensao.converter(0, "pj", "clt", 1.35), 0)

    def test_converter_e_voltar_da_o_mesmo_valor_ao_r50(self):
        """Invariante: converter e voltar dá o mesmo valor, ao R$ 50 (semente fixa)."""
        rnd = random.Random(20261220)
        for _ in range(300):
            clt = rnd.randrange(0, 4000) * 50
            fator = rnd.choice([1.0, 1.2, 1.35, 1.5, 1.8])
            pj = pretensao.converter(clt, "clt", "pj", fator)
            volta = pretensao.converter(pj, "pj", "clt", fator)
            self.assertLessEqual(abs(volta - clt), 50, (clt, fator, pj, volta))

    def test_resultado_e_multiplo_de_50_e_proximo_do_calculo_exato(self):
        """docs/estrutura-tecnica.md, 9: arredondados ao R$ 50 mais próximo (semente fixa)."""
        rnd = random.Random(7)
        for _ in range(300):
            valor = rnd.randrange(1000, 200000)
            fator = rnd.choice([1.1, 1.25, 1.35, 1.6])
            pj = pretensao.converter(valor, "clt", "pj", fator)
            self.assertEqual(pj % 50, 0)
            self.assertLessEqual(abs(pj - valor * fator), 25 + 1e-6)
            clt = pretensao.converter(valor, "pj", "clt", fator)
            self.assertEqual(clt % 50, 0)
            self.assertLessEqual(abs(clt - valor / fator), 25 + 1e-6)

    def test_equivalentes_traz_os_dois_regimes(self):
        """Interface do módulo: equivalentes(valor, regime_base, fator): o valor em CLT e em PJ."""
        for valor, base in ((35000, "clt"), (47250, "pj")):
            with self.subTest(base=base):
                e = pretensao.equivalentes(valor, base, 1.35)
                self.assertEqual(e["clt"], 35000)
                self.assertEqual(e["pj"], 47250)


# ---------------------------------------------------------------------------------------------
# Piso e alvo salarial: onde vivem
# ---------------------------------------------------------------------------------------------
class TestValoresDoAlvo(unittest.TestCase):
    def test_piso_geral_e_alvo_por_alvo(self):
        """docs/estrutura-tecnica.md, 3 e 4.1: escopo_piso `geral` usa config; escopo_alvo `por_alvo` usa o arquivo do alvo."""
        v = pretensao.valores_do_alvo(cfg(escopo_piso="geral", piso=28000), alvo_com(alvo=35000))
        self.assertEqual(v["piso"], 28000)
        self.assertEqual(v["alvo_salarial"], 35000)

    def test_piso_por_alvo_e_alvo_geral(self):
        """docs/estrutura-tecnica.md, 3 e 4.1: piso `por_alvo` vem do alvo; alvo `geral` vem da config."""
        v = pretensao.valores_do_alvo(cfg(escopo_alvo="geral", alvo=60000), alvo_com(piso=30000))
        self.assertEqual(v["piso"], 30000)
        self.assertEqual(v["alvo_salarial"], 60000)

    def test_escopo_geral_ignora_o_valor_escrito_no_alvo(self):
        """docs/estrutura-tecnica.md, 3: `piso_mensal`/`alvo_mensal` da config só valem quando o escopo é `geral`."""
        v = pretensao.valores_do_alvo(cfg("clt", "geral", "geral", 20000, 30000), alvo_com(piso=1, alvo=2))
        self.assertEqual((v["piso"], v["alvo_salarial"]), (20000, 30000))

    def test_escopo_por_alvo_ignora_o_valor_geral(self):
        """docs/estrutura-tecnica.md, 4.1: valores do alvo só quando o escopo é `por_alvo`; o geral não vale."""
        v = pretensao.valores_do_alvo(cfg("clt", "por_alvo", "por_alvo", 20000, 30000), alvo_com(piso=25000, alvo=33000))
        self.assertEqual((v["piso"], v["alvo_salarial"]), (25000, 33000))

    def test_cada_alvo_tem_o_seu_valor_quando_o_escopo_e_por_alvo(self):
        """docs/plano-de-produto.md, 0.3: o alvo salarial pode ser por alvo."""
        c = cfg()
        a1 = alvo_com(piso=20000, alvo=30000, nome="A")
        a2 = alvo_com(piso=40000, alvo=55000, nome="B")
        self.assertEqual(pretensao.valores_do_alvo(c, a1)["alvo_salarial"], 30000)
        self.assertEqual(pretensao.valores_do_alvo(c, a2)["alvo_salarial"], 55000)


# ---------------------------------------------------------------------------------------------
# Sugestão
# ---------------------------------------------------------------------------------------------
class TestSugerir(unittest.TestCase):
    def test_sugestao_e_o_alvo_salarial_no_regime_base_e_no_outro_pelo_fator(self):
        """docs/estrutura-tecnica.md, 9: a sugestão é o alvo salarial do alvo; PJ = CLT x fator."""
        s = pretensao.sugerir(cfg(piso=28000, alvo=None), alvo_com(piso=28000, alvo=35000))
        self.assertEqual(s["valores"], {"clt": 35000, "pj": 47250})

    def test_piso_vem_nos_dois_regimes(self):
        """Interface do módulo: sugerir devolve a pretensão em cada regime aceito, com o piso."""
        s = pretensao.sugerir(cfg(), alvo_com(piso=28000, alvo=35000))
        self.assertEqual(s["piso"], {"clt": 28000, "pj": 37800})

    def test_regime_base_pj_converte_para_clt(self):
        """docs/plano-de-produto.md, 8: a pessoa escolhe o regime; o outro sai do fator."""
        s = pretensao.sugerir(cfg(regime="pj", fator=1.5), alvo_com(piso=30000, alvo=60000))
        self.assertEqual(s["valores"], {"clt": 40000, "pj": 60000})
        self.assertEqual(s["piso"], {"clt": 20000, "pj": 30000})

    def test_regime_base_pj_com_fator_padrao_arredonda_ao_r50(self):
        """docs/estrutura-tecnica.md, 9: CLT = PJ ÷ fator, ao R$ 50 mais próximo."""
        s = pretensao.sugerir(cfg(regime="pj"), alvo_com(piso=40000, alvo=60000))
        self.assertEqual(s["valores"]["clt"], 44450)
        self.assertEqual(s["piso"]["clt"], 29650)

    def test_alvo_geral_usa_o_valor_geral(self):
        """docs/estrutura-tecnica.md, 9: o alvo salarial vem do alvo ou do geral, conforme `escopo_alvo`."""
        s = pretensao.sugerir(cfg("clt", "geral", "geral", 20000, 30000), alvo_com())
        self.assertEqual(s["valores"], {"clt": 30000, "pj": 40500})
        self.assertEqual(s["piso"], {"clt": 20000, "pj": 27000})

    def test_alvo_que_so_aceita_clt_so_traz_clt(self):
        """docs/interface.md, 3.9: opções montadas pelos regimes aceitos no alvo; PJ só se o alvo aceita."""
        s = pretensao.sugerir(cfg(), alvo_com(piso=28000, alvo=35000, regimes=["clt"]))
        self.assertEqual(list(s["valores"]), ["clt"])
        self.assertEqual(list(s["piso"]), ["clt"])

    def test_alvo_que_so_aceita_pj_so_traz_pj(self):
        """Interface do módulo: a pretensão sugerida em cada regime aceito pelo alvo."""
        s = pretensao.sugerir(cfg(), alvo_com(piso=28000, alvo=35000, regimes=["pj"]))
        self.assertEqual(s["valores"], {"pj": 47250})
        self.assertEqual(s["piso"], {"pj": 37800})

    def test_sem_alvo_salarial_definido_e_erro(self):
        """docs/plano-de-produto.md, 8: a sugestão é o alvo salarial; sem ele não há o que sugerir (ErroPretensao)."""
        with self.assertRaises(pretensao.ErroPretensao) as e:
            pretensao.sugerir(cfg(), alvo_com(piso=28000))
        self.assertTrue(str(e.exception).strip())
        with self.assertRaises(pretensao.ErroPretensao):
            pretensao.sugerir(cfg("clt", "geral", "geral", 20000, None), alvo_com())

    def test_erro_de_pretensao_e_um_erro_de_dados(self):
        """Interface do módulo: `class ErroPretensao(ErroDados)`."""
        self.assertTrue(issubclass(pretensao.ErroPretensao, armazem.ErroDados))


# ---------------------------------------------------------------------------------------------
# Avaliar um valor digitado contra o piso
# ---------------------------------------------------------------------------------------------
class TestAvaliarValor(unittest.TestCase):
    def setUp(self):
        self.c = cfg()
        self.a = alvo_com(piso=28000, alvo=35000)

    def abaixo(self, regime, valor, c=None, a=None):
        return pretensao.avaliar_valor(c or self.c, a or self.a, regime, valor)["abaixo_do_piso"]

    def test_clt_limites_do_piso(self):
        """docs/interface.md, 3.9: valor abaixo do piso: aviso. Piso de 28.000 em CLT: um a menos, igual, um a mais."""
        self.assertIs(self.abaixo("clt", 27999), True)
        self.assertIs(self.abaixo("clt", 28000), False)
        self.assertIs(self.abaixo("clt", 28001), False)

    def test_pj_compara_com_o_piso_convertido_para_pj(self):
        """docs/interface.md / interface do módulo: compara no regime do próprio valor. Piso PJ = 28.000 x 1,35 = 37.800."""
        self.assertIs(self.abaixo("pj", 37799), True)
        self.assertIs(self.abaixo("pj", 37800), False)
        self.assertIs(self.abaixo("pj", 37801), False)

    def test_o_valor_nao_e_comparado_ao_piso_do_outro_regime(self):
        """Interface do módulo: compara no regime do próprio valor (30.000 PJ está abaixo, 30.000 CLT não)."""
        self.assertIs(self.abaixo("pj", 30000), True)
        self.assertIs(self.abaixo("clt", 30000), False)

    def test_piso_em_pj_na_config_vale_para_clt_pelo_fator(self):
        """docs/estrutura-tecnica.md, 3: o regime da pretensão é o dos valores; o outro sai do fator (40.000 PJ ≈ 29.650 CLT)."""
        c = cfg(regime="pj")
        a = alvo_com(piso=40000, alvo=60000)
        self.assertIs(self.abaixo("pj", 39999, c, a), True)
        self.assertIs(self.abaixo("pj", 40000, c, a), False)
        self.assertIs(self.abaixo("clt", 29600, c, a), True)
        self.assertIs(self.abaixo("clt", 29700, c, a), False)

    def test_piso_geral_tambem_vale(self):
        """docs/estrutura-tecnica.md, 3: `piso_mensal` da config quando `escopo_piso` é `geral`."""
        c = cfg(escopo_piso="geral", piso=30000)
        a = alvo_com(alvo=35000, piso=1)
        self.assertIs(self.abaixo("clt", 29999, c, a), True)
        self.assertIs(self.abaixo("clt", 30000, c, a), False)

    def test_o_fator_da_config_muda_o_piso_em_pj(self):
        """docs/plano-de-produto.md, 8: o valor padrão do fator é ajustável pela pessoa."""
        c = cfg(fator=1.5)
        self.assertIs(self.abaixo("pj", 41999, c), True)
        self.assertIs(self.abaixo("pj", 42000, c), False)

    def test_o_resultado_informa_o_piso_usado(self):
        """docs/interface.md, 3.9: o aviso é sobre o piso; o resultado traz o piso no regime do valor."""
        self.assertEqual(pretensao.avaliar_valor(self.c, self.a, "clt", 20000)["piso"], 28000)
        self.assertEqual(pretensao.avaliar_valor(self.c, self.a, "pj", 20000)["piso"], 37800)

    def test_a_referencia_de_mercado_nao_muda_o_resultado(self):
        """docs/plano-de-produto.md, 8: a referência de mercado não entra em nenhum cálculo."""
        com = alvo_com(piso=28000, alvo=35000, referencia_salarial=[ref(minimo=50000, maximo=90000)])
        sem = alvo_com(piso=28000, alvo=35000)
        for regime, valor in (("clt", 27999), ("clt", 28000), ("pj", 37799), ("pj", 37800)):
            with self.subTest(regime=regime, valor=valor):
                self.assertEqual(pretensao.avaliar_valor(self.c, com, regime, valor),
                                 pretensao.avaliar_valor(self.c, sem, regime, valor))


# ---------------------------------------------------------------------------------------------
# Opções da pergunta de pretensão
# ---------------------------------------------------------------------------------------------
class TestOpcoesDecisao(unittest.TestCase):
    def test_alvo_com_clt_e_pj_tem_quatro_opcoes_na_ordem_do_contrato(self):
        """docs/interface.md, 3.9: valor sugerido em CLT, equivalente em PJ, "Outro valor" e "Não informar"."""
        o = pretensao.opcoes_decisao(cfg(), alvo_com(piso=28000, alvo=35000))
        self.assertEqual(len(o), 4)
        self.assertEqual((o[0]["regime"], o[0]["valor"]), ("clt", 35000))
        self.assertEqual((o[1]["regime"], o[1]["valor"]), ("pj", 47250))
        self.assertEqual(o[2]["rotulo"], "Outro valor")
        self.assertEqual(o[3]["rotulo"], "Não informar")

    def test_os_rotulos_mostram_valor_e_regime(self):
        """docs/interface.md, 3.9: as opções trazem o valor sugerido em CLT e o equivalente em PJ."""
        o = pretensao.opcoes_decisao(cfg(), alvo_com(piso=28000, alvo=35000))
        self.assertIn("35.000", o[0]["rotulo"])
        self.assertIn("CLT", o[0]["rotulo"])
        self.assertIn("47.250", o[1]["rotulo"])
        self.assertIn("PJ", o[1]["rotulo"])

    def test_pj_so_aparece_se_o_alvo_aceita_pj(self):
        """docs/interface.md, 3.9: equivalente em PJ (só se o alvo aceita PJ)."""
        o = pretensao.opcoes_decisao(cfg(), alvo_com(piso=28000, alvo=35000, regimes=["clt"]))
        self.assertEqual([x["rotulo"] for x in o][1:], ["Outro valor", "Não informar"])
        self.assertEqual((o[0]["regime"], o[0]["valor"]), ("clt", 35000))
        self.assertEqual(len(o), 3)

    def test_alvo_so_pj_nao_oferece_clt(self):
        """docs/interface.md, 3.9: opções montadas pelos regimes aceitos no alvo."""
        o = pretensao.opcoes_decisao(cfg(), alvo_com(piso=28000, alvo=35000, regimes=["pj"]))
        self.assertEqual(len(o), 3)
        self.assertEqual((o[0]["regime"], o[0]["valor"]), ("pj", 47250))
        self.assertNotIn("clt", [x["regime"] for x in o])

    def test_regime_base_pj_oferece_clt_convertido(self):
        """docs/plano-de-produto.md, 8: a pessoa pensa em PJ; o CLT sai do fator."""
        o = pretensao.opcoes_decisao(cfg(regime="pj", fator=1.5), alvo_com(piso=30000, alvo=60000))
        valores = {x["regime"]: x["valor"] for x in o if x["regime"]}
        self.assertEqual(valores, {"clt": 40000, "pj": 60000})

    def test_sem_alvo_salarial_e_erro(self):
        """docs/plano-de-produto.md, 8: a pretensão sugerida é o alvo salarial."""
        with self.assertRaises(pretensao.ErroPretensao):
            pretensao.opcoes_decisao(cfg(), alvo_com(piso=28000))


# ---------------------------------------------------------------------------------------------
# Escala e posição na régua
# ---------------------------------------------------------------------------------------------
class TestEscala(unittest.TestCase):
    def test_sem_folga_os_limites_sao_multiplos_de_5_mil_que_contem_os_valores(self):
        """docs/estrutura-tecnica.md, 9: a escala da régua tem passos de 5 mil."""
        self.assertEqual(tuple(pretensao.escala([25000, 50000])), (25000, 50000))
        self.assertEqual(tuple(pretensao.escala([24999, 50001])), (20000, 55000))
        self.assertEqual(tuple(pretensao.escala([26000, 49000])), (25000, 50000))

    def test_com_folga_de_10_por_cento_a_escala_se_alarga(self):
        """docs/estrutura-tecnica.md, 9: passos de 5 mil e 10% de folga."""
        self.assertEqual(tuple(pretensao.escala([25000, 50000], 0.1)), (20000, 55000))
        self.assertEqual(tuple(pretensao.escala([30000, 45000], 0.1)), (25000, 50000))
        self.assertEqual(tuple(pretensao.escala([28000, 35000, 30000, 45000], 0.1)), (25000, 50000))

    def test_invariantes_da_escala(self):
        """docs/estrutura-tecnica.md, 9: múltiplos de 5 mil que contêm os valores, e com folga sobra margem (semente fixa)."""
        rnd = random.Random(20261220)
        for _ in range(200):
            valores = [rnd.randrange(10000, 120000, 50) for _ in range(rnd.randrange(2, 6))]
            if min(valores) == max(valores):
                continue
            sem = pretensao.escala(valores, 0.0)
            com = pretensao.escala(valores, pretensao.FOLGA_REGUA)
            for esc in (sem, com):
                self.assertEqual(esc[0] % 5000, 0, valores)
                self.assertEqual(esc[1] % 5000, 0, valores)
                self.assertLessEqual(esc[0], min(valores))
                self.assertGreaterEqual(esc[1], max(valores))
            self.assertLess(com[0], min(valores), valores)
            self.assertGreater(com[1], max(valores), valores)
            self.assertLessEqual(com[0], sem[0])
            self.assertGreaterEqual(com[1], sem[1])

    def test_passo_pode_ser_informado(self):
        """Interface do módulo: escala(valores, folga=0.0, passo=PASSO_ESCALA)."""
        self.assertEqual(tuple(pretensao.escala([28000, 35000], 0.0, 1000)), (28000, 35000))
        self.assertEqual(tuple(pretensao.escala([27500, 35500], 0.0, 1000)), (27000, 36000))


class TestPercentual(unittest.TestCase):
    def test_posicao_do_valor_na_escala(self):
        """docs/estrutura-tecnica.md, 8: as posições da régua são percentuais calculados pelo script de domínio."""
        casos = {25000: 0, 26000: 4, 27500: 10, 30000: 20, 35000: 40, 37500: 50, 50000: 100}
        for valor, esperado in casos.items():
            with self.subTest(valor=valor):
                self.assertEqual(pretensao.percentual(valor, 25000, 50000), esperado)

    def test_posicao_e_um_inteiro_de_0_a_100(self):
        """produto/schemas/telas/pretensao.json: `posicao` é inteiro entre 0 e 100."""
        for valor in (0, 24999, 25000, 33333, 50000, 60000):
            with self.subTest(valor=valor):
                p = pretensao.percentual(valor, 25000, 50000)
                self.assertIsInstance(p, int)
                self.assertGreaterEqual(p, 0)
                self.assertLessEqual(p, 100)

    def test_posicao_arredonda_para_o_inteiro_mais_proximo(self):
        """produto/schemas/telas/pretensao.json: `posicao` inteiro; 35.000 em 25.000 a 40.000 fica a 66,7%."""
        self.assertIn(pretensao.percentual(35000, 25000, 40000), (66, 67))


# ---------------------------------------------------------------------------------------------
# Tela de pretensão (montador e CLI)
# ---------------------------------------------------------------------------------------------
class TestTelaPretensao(BasePretensao):
    """O exemplo aprovado: produto/testes/telas/pretensao/entrada.json."""

    def montar_exemplo(self):
        self.preparar(cfg(piso=None, alvo=None),
                      alvo_com(piso=28000, alvo=35000, referencia_salarial=[ref()]))
        self.exemplo = json.loads((TELAS / "pretensao" / "entrada.json").read_text(encoding="utf-8"))

    def test_a_tela_json_e_a_do_exemplo_aprovado(self):
        """produto/testes/telas/pretensao/entrada.json: valores CLT 35.000, PJ 47.250 (fator 1,35), piso 28.000, régua 25 a 50 mil."""
        self.montar_exemplo()
        self.assertEqual(self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json"), self.exemplo)

    def test_a_tela_em_texto_e_a_do_exemplo_aprovado(self):
        """produto/testes/telas/pretensao/esperado.texto.md."""
        self.montar_exemplo()
        rc, out, err = self.cli("tela", "--vaga", "linkedin-1", "--formato", "texto")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.replace("\r\n", "\n").rstrip("\n"), ler_texto(TELAS / "pretensao" / "esperado.texto.md"))

    def test_a_tela_em_widget_e_a_do_exemplo_aprovado(self):
        """produto/testes/telas/pretensao/esperado.widget.html."""
        self.montar_exemplo()
        rc, out, err = self.cli("tela", "--vaga", "linkedin-1", "--formato", "widget")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.replace("\r\n", "\n").rstrip("\n"), ler_texto(TELAS / "pretensao" / "esperado.widget.html"))

    def test_o_montador_devolve_os_dados_do_exemplo_aprovado(self):
        """Interface do módulo: montar_tela_pretensao(vaga, alvo, config); produto/testes/telas/pretensao/entrada.json."""
        self.montar_exemplo()
        c = cfg()
        a = alvo_com(piso=28000, alvo=35000, referencia_salarial=[ref()])
        v = apoio.vaga("linkedin-1", alvo=a["nome"], estado="avaliada", lida_em=apoio.HOJE)
        self.assertEqual(pretensao.montar_tela_pretensao(v, a, c), self.exemplo)

    def test_a_tela_obedece_o_schema_de_telas(self):
        """produto/schemas/telas/pretensao.json: só os campos do schema, com os obrigatórios, até 4 valores."""
        self.montar_exemplo()
        schema = json.loads((SCHEMAS_TELAS / "pretensao.json").read_text(encoding="utf-8"))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertTrue(set(schema["required"]) <= set(tela))
        self.assertTrue(set(tela) <= set(schema["properties"]))
        self.assertTrue(1 <= len(tela["valores"]) <= 4)
        for m in tela["regua"]["marcadores"]:
            self.assertTrue(0 <= m["posicao"] <= 100)
        faixa = tela["regua"]["faixa"]
        self.assertTrue(0 <= faixa["inicio"] <= 100 and 0 <= faixa["largura"] <= 100)

    def test_a_tela_diz_que_nao_entra_no_cv(self):
        """docs/interface.md, 3.9: o passo diz que a pretensão não entra no CV."""
        self.montar_exemplo()
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertIn("Não entra no CV", tela["subtitulo"])

    def test_a_tela_mostra_o_fator_usado(self):
        """docs/estrutura-tecnica.md, 9: a tela mostra o fator usado."""
        self.montar_exemplo()
        rotulos = [x["rotulo"] for x in self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")["valores"]]
        self.assertTrue(any("fator 1,35" in r for r in rotulos), rotulos)

    def test_a_tela_mostra_o_fator_configurado(self):
        """docs/estrutura-tecnica.md, 9: a tela mostra o fator usado (e não o padrão)."""
        self.preparar(cfg(fator=1.5), alvo_com(piso=28000, alvo=35000))
        valores = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")["valores"]
        pj = [x for x in valores if "PJ" in x["rotulo"]][0]
        self.assertEqual(pj["valor"], 52500)
        self.assertIn("fator", pj["rotulo"])
        self.assertNotIn("1,35", pj["rotulo"])

    def test_a_tela_mostra_clt_pj_e_piso_com_marcadores_de_piso_e_sugerida(self):
        """docs/interface.md, 3.9: alvo salarial em CLT e PJ, piso e faixa de mercado na régua."""
        self.montar_exemplo()
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertEqual([x["valor"] for x in tela["valores"]], [35000, 47250, 28000])
        marcadores = {m["rotulo"]: m for m in tela["regua"]["marcadores"]}
        self.assertEqual(marcadores["piso R$ 28 mil"]["posicao"], 12)
        self.assertEqual(marcadores["sugerida R$ 35 mil"]["posicao"], 40)
        self.assertTrue(marcadores["sugerida R$ 35 mil"].get("destaque"))
        self.assertFalse(marcadores["piso R$ 28 mil"].get("destaque"))
        self.assertEqual(tela["regua"]["faixa"], {"inicio": 20, "largura": 60})

    def test_regime_pj_inverte_o_que_e_base_e_o_que_e_equivalente(self):
        """docs/plano-de-produto.md, 8: a pessoa pensa os valores no regime que escolheu; o outro sai do fator."""
        self.preparar(cfg(regime="pj"), alvo_com(piso=40000, alvo=60000))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertEqual([x["valor"] for x in tela["valores"]], [60000, 44450, 40000])
        self.assertTrue(tela["valores"][0]["rotulo"].startswith("PJ"))
        self.assertTrue(tela["valores"][1]["rotulo"].startswith("CLT"))
        rotulos = [m["rotulo"] for m in tela["regua"]["marcadores"]]
        self.assertIn("sugerida R$ 60 mil", rotulos)
        self.assertIn("piso R$ 40 mil", rotulos)

    def test_sem_referencia_para_o_cargo_nao_ha_faixa_nem_texto_de_mercado(self):
        """docs/estrutura-tecnica.md, 8: bloco sem conteúdo fica ausente; referência é opcional."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertNotIn("referencia", tela)
        self.assertNotIn("faixa", tela["regua"])

    def test_referencia_de_outro_cargo_nao_aparece(self):
        """docs/estrutura-tecnica.md, 4.1: uma entrada por cargo e local; a tela da vaga usa a do cargo da vaga."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000,
                                      referencia_salarial=[ref(cargo="Diretor de Tecnologia", minimo=40000, maximo=50000)]))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertNotIn("referencia", tela)

    def test_referencia_mostra_faixa_fonte_amostra_e_data(self):
        """docs/estrutura-tecnica.md, 4.1: fonte, consultada_em e amostra; produto/testes/telas/pretensao/entrada.json."""
        self.montar_exemplo()
        texto = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")["referencia"]
        for parte in ("Head de Engenharia", "São Paulo", "R$ 30 mil", "R$ 45 mil", "Glassdoor", "14 relatos", "20/12"):
            self.assertIn(parte, texto)

    def test_a_referencia_de_mercado_nao_muda_valores_nem_piso(self):
        """docs/plano-de-produto.md, 8: a referência de mercado só é exibida: não entra em nenhum cálculo."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000))
        sem = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        sem_opcoes = self.cli_json("opcoes", "--vaga", "linkedin-1")
        for minimo, maximo in ((1000, 2000), (90000, 120000), (30000, 45000)):
            with self.subTest(minimo=minimo):
                self.preparar(cfg(), alvo_com(piso=28000, alvo=35000,
                                              referencia_salarial=[ref(minimo=minimo, maximo=maximo)]))
                com = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
                self.assertEqual(com["valores"], sem["valores"])
                self.assertEqual(self.cli_json("opcoes", "--vaga", "linkedin-1"), sem_opcoes)
                marc = {m["rotulo"] for m in com["regua"]["marcadores"]}
                self.assertEqual(marc, {m["rotulo"] for m in sem["regua"]["marcadores"]})

    def test_referencia_em_pj_e_convertida_para_o_regime_da_pretensao(self):
        """docs/estrutura-tecnica.md, 4.1 e 9: regime da referência é o da fonte; a escala fica no regime da pretensão (fator 1,35)."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000,
                                      referencia_salarial=[ref(regime="pj", minimo=40500, maximo=60750)]))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertIn("R$ 30 mil", tela["referencia"])
        self.assertIn("R$ 45 mil", tela["referencia"])
        self.assertEqual(tela["regua"]["faixa"], {"inicio": 20, "largura": 60})

    def test_salario_da_vaga_nao_entra_na_regua_nem_altera_a_pretensao(self):
        """docs/plano-de-produto.md, 11 (Decisões registradas: Salário da vaga): salário da vaga não entra na régua nem altera a pretensão."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000))
        sem = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        for salario in ("R$ 60 mil", "R$ 10 mil", "R$ 35 mil a R$ 40 mil"):
            with self.subTest(salario=salario):
                self.preparar(cfg(), alvo_com(piso=28000, alvo=35000), {"salario": salario})
                self.assertEqual(self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json"), sem)
                self.assertEqual(self.cli_json("opcoes", "--vaga", "linkedin-1")[0]["valor"], 35000)

    def test_o_widget_nao_usa_gradiente_nem_cor_escrita_direto_e_tem_titulo_oculto(self):
        """docs/plano-tecnico.md (Pretensão: widget em régua, sem gradiente de cores); docs/estrutura-tecnica.md, 8: título oculto e nenhuma cor escrita direto."""
        self.montar_exemplo()
        rc, out, err = self.cli("tela", "--vaga", "linkedin-1", "--formato", "widget")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("gradient", out.lower())
        self.assertIsNone(re.search(r"(?<![&\w])#[0-9a-fA-F]{3,8}\b", out))
        self.assertNotIn("rgb(", out)
        self.assertIn("sr-only", out)

    def test_texto_e_widget_trazem_os_mesmos_fatos(self):
        """docs/estrutura-tecnica.md, 8: mesmos fatos em widget e texto."""
        self.montar_exemplo()
        _, widget, _ = self.cli("tela", "--vaga", "linkedin-1", "--formato", "widget")
        _, texto, _ = self.cli("tela", "--vaga", "linkedin-1", "--formato", "texto")
        for fato in ("R$ 35.000", "R$ 47.250", "R$ 28.000", "R$ 25 mil", "R$ 50 mil", "piso R$ 28 mil",
                     "sugerida R$ 35 mil", "Head de Engenharia · Empresa A", "Glassdoor"):
            self.assertIn(fato, texto)
            self.assertIn(fato, widget)

    def test_pj_so_aparece_na_tela_se_o_alvo_aceita(self):
        """docs/interface.md, 3.9: equivalente em PJ só se o alvo aceita PJ."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000, regimes=["clt"]))
        valores = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")["valores"]
        self.assertFalse(any("PJ" in x["rotulo"] for x in valores), valores)
        self.assertEqual(valores[0]["valor"], 35000)

    def test_a_escala_nao_se_estende_ate_o_equivalente_no_outro_regime(self):
        """produto/testes/telas/pretensao: escala em CLT (25 a 50 mil), sem folga extra para o PJ de 47.250 caber em 40 mil."""
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000))
        regua = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")["regua"]
        self.assertEqual((regua["minimo_rotulo"], regua["maximo_rotulo"]), ("R$ 25 mil", "R$ 40 mil"))
        self.assertEqual([m["posicao"] for m in regua["marcadores"]], [20, 67])

    def test_piso_geral_aparece_na_tela_com_o_alvo_salarial_por_alvo(self):
        """docs/estrutura-tecnica.md, 3: piso `geral` vem da config e aparece com o alvo salarial por alvo."""
        self.preparar(cfg("clt", "geral", "por_alvo", 28000, None), alvo_com(alvo=35000))
        tela = self.cli_json("tela", "--vaga", "linkedin-1", "--formato", "json")
        self.assertEqual([x["valor"] for x in tela["valores"]], [35000, 47250, 28000])


# ---------------------------------------------------------------------------------------------
# CLI: opcoes, avaliar, erros
# ---------------------------------------------------------------------------------------------
class TestCli(BasePretensao):
    def setUp(self):
        super().setUp()
        self.preparar(cfg(), alvo_com(piso=28000, alvo=35000))

    def test_opcoes_sai_em_json_com_as_quatro_opcoes(self):
        """Interface do módulo: `pretensao.py opcoes --vaga ID`, saída em JSON; docs/interface.md, 3.9."""
        o = self.cli_json("opcoes", "--vaga", "linkedin-1")
        self.assertEqual(len(o), 4)
        self.assertEqual((o[0]["regime"], o[0]["valor"]), ("clt", 35000))
        self.assertEqual((o[1]["regime"], o[1]["valor"]), ("pj", 47250))
        self.assertEqual([x["rotulo"] for x in o][2:], ["Outro valor", "Não informar"])

    def test_avaliar_em_clt_sai_em_json(self):
        """Interface do módulo: `pretensao.py avaliar --vaga ID --regime clt|pj --valor N`, saída em JSON."""
        self.assertIs(self.cli_json("avaliar", "--vaga", "linkedin-1", "--regime", "clt", "--valor", "27999")["abaixo_do_piso"], True)
        self.assertIs(self.cli_json("avaliar", "--vaga", "linkedin-1", "--regime", "clt", "--valor", "28000")["abaixo_do_piso"], False)

    def test_avaliar_em_pj_usa_o_piso_convertido(self):
        """docs/estrutura-tecnica.md, 9: PJ = CLT x fator; o piso de 28.000 CLT vale 37.800 em PJ."""
        self.assertIs(self.cli_json("avaliar", "--vaga", "linkedin-1", "--regime", "pj", "--valor", "37799")["abaixo_do_piso"], True)
        self.assertIs(self.cli_json("avaliar", "--vaga", "linkedin-1", "--regime", "pj", "--valor", "37800")["abaixo_do_piso"], False)

    def test_regime_invalido_e_recusado(self):
        """Interface do módulo: `--regime clt|pj`."""
        rc, out, err = self.cli("avaliar", "--vaga", "linkedin-1", "--regime", "mei", "--valor", "30000")
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.strip(), "")

    def test_valor_nao_numerico_e_recusado(self):
        """Interface do módulo: `--valor N`."""
        rc, out, err = self.cli("avaliar", "--vaga", "linkedin-1", "--regime", "clt", "--valor", "muito")
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.strip(), "")

    def test_faltando_argumento_obrigatorio_e_recusado(self):
        """Interface do módulo: `tela --vaga ID`, `avaliar --vaga ID --regime ... --valor N` têm argumentos obrigatórios."""
        self.assertNotEqual(self.cli("tela")[0], 0)
        self.assertNotEqual(self.cli("avaliar", "--vaga", "linkedin-1", "--regime", "clt")[0], 0)
        self.assertNotEqual(self.cli("referencia")[0], 0)

    def test_sem_comando_e_recusado(self):
        """Interface do módulo: o uso exige um dos comandos tela, opcoes, avaliar, referencia."""
        self.assertNotEqual(self.cli()[0], 0)

    def test_vaga_inexistente_sai_com_erro_json_em_stderr_e_codigo_1(self):
        """Interface do módulo: erros saem em JSON, em stderr, com código 1."""
        for comando in (("tela", "--vaga", "nao-existe"), ("opcoes", "--vaga", "nao-existe"),
                        ("avaliar", "--vaga", "nao-existe", "--regime", "clt", "--valor", "1")):
            with self.subTest(comando=comando[0]):
                rc, out, err = self.cli(*comando)
                self.assertEqual(rc, 1, err)
                self.assertEqual(out.strip(), "")
                erro = json.loads(err)
                self.assertIsInstance(erro, dict)
                self.assertTrue(erro)

    def test_alvo_salarial_nao_definido_sai_com_erro_json_e_codigo_1(self):
        """docs/plano-de-produto.md, 8 e interface do módulo: sem alvo salarial não há sugestão; erro em JSON, stderr, código 1."""
        self.preparar(cfg(), alvo_com(piso=28000))
        for comando in ("tela", "opcoes"):
            with self.subTest(comando=comando):
                rc, out, err = self.cli(comando, "--vaga", "linkedin-1")
                self.assertEqual(rc, 1, err)
                self.assertEqual(out.strip(), "")
                self.assertIsInstance(json.loads(err), dict)

    def test_os_comandos_de_leitura_nao_alteram_os_dados(self):
        """docs/estrutura-tecnica.md, 9: a pretensão é cálculo e tela; a decisão só é gravada no preparo (candidaturas)."""
        def foto():
            return {str(p.relative_to(self.pasta)): p.read_bytes() for p in Path(self.pasta).rglob("*") if p.is_file()}
        antes = foto()
        self.cli_json("opcoes", "--vaga", "linkedin-1")
        self.cli_json("avaliar", "--vaga", "linkedin-1", "--regime", "clt", "--valor", "1000")
        self.cli("tela", "--vaga", "linkedin-1", "--formato", "texto")
        self.assertEqual(foto(), antes)


# ---------------------------------------------------------------------------------------------
# Referência salarial
# ---------------------------------------------------------------------------------------------
class TestReferenciaSalarial(BasePretensao):
    """O exemplo aprovado: produto/testes/telas/referencia_salarial."""

    def referencias(self):
        return [ref(),
                ref(cargo="Gerente de Engenharia", minimo=26000, maximo=38000, amostra=22),
                ref(cargo="Diretor de Tecnologia", minimo=40000, maximo=50000, amostra=1)]

    def montar_exemplo(self):
        self.a = alvo_com(piso=28000, alvo=35000, referencia_salarial=self.referencias())
        self.preparar(cfg(), self.a)
        self.exemplo = json.loads((TELAS / "referencia_salarial" / "entrada.json").read_text(encoding="utf-8"))

    def test_json_e_o_do_exemplo_aprovado(self):
        """docs/interface.md, 3.3: uma barra por cargo, em escala comum, com mínimo, máximo, fonte, amostra e data."""
        self.montar_exemplo()
        self.assertEqual(self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json"), self.exemplo)

    def test_texto_e_o_do_exemplo_aprovado(self):
        """produto/testes/telas/referencia_salarial/esperado.texto.md."""
        self.montar_exemplo()
        rc, out, err = self.cli("referencia", "--alvo", self.a["nome"], "--formato", "texto")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.replace("\r\n", "\n").rstrip("\n"), ler_texto(TELAS / "referencia_salarial" / "esperado.texto.md"))

    def test_widget_e_o_do_exemplo_aprovado(self):
        """produto/testes/telas/referencia_salarial/esperado.widget.html."""
        self.montar_exemplo()
        rc, out, err = self.cli("referencia", "--alvo", self.a["nome"], "--formato", "widget")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.replace("\r\n", "\n").rstrip("\n"), ler_texto(TELAS / "referencia_salarial" / "esperado.widget.html"))

    def test_o_montador_devolve_os_dados_do_exemplo_aprovado(self):
        """Interface do módulo: montar_tela_referencia(alvo, config)."""
        self.montar_exemplo()
        self.assertEqual(pretensao.montar_tela_referencia(self.a, cfg()), self.exemplo)

    def test_uma_linha_por_cargo_sem_media_consolidada(self):
        """docs/estrutura-tecnica.md, 4.1 e docs/interface.md, 3.3: uma entrada por cargo e local; sem média consolidada."""
        self.montar_exemplo()
        tela = self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json")
        self.assertEqual([c["cargo"] for c in tela["cargos"]],
                         ["Head de Engenharia", "Gerente de Engenharia", "Diretor de Tecnologia"])
        bruto = json.dumps(tela, ensure_ascii=False).lower()
        self.assertNotIn("média", bruto)
        self.assertNotIn("media", bruto)
        _, texto, _ = self.cli("referencia", "--alvo", self.a["nome"], "--formato", "texto")
        self.assertNotIn("média", texto.lower())

    def test_cada_cargo_traz_fonte_amostra_e_data(self):
        """docs/interface.md, 3.3: mínimo, máximo, fonte, tamanho da amostra e data."""
        self.montar_exemplo()
        cargos = self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json")["cargos"]
        self.assertEqual([(c["fonte"], c["amostra"], c["consultada_em"]) for c in cargos],
                         [("Glassdoor", 14, "2026-12-20"), ("Glassdoor", 22, "2026-12-20"), ("Glassdoor", 1, "2026-12-20")])
        self.assertEqual([(c["minimo_rotulo"], c["maximo_rotulo"]) for c in cargos],
                         [("R$ 30 mil", "R$ 45 mil"), ("R$ 26 mil", "R$ 38 mil"), ("R$ 40 mil", "R$ 50 mil")])

    def test_as_barras_usam_uma_escala_comum(self):
        """docs/interface.md, 3.3: uma barra por cargo, em escala comum (25 a 50 mil no exemplo)."""
        self.montar_exemplo()
        tela = self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json")
        self.assertEqual(tela["escala"], {"minimo_rotulo": "R$ 25 mil", "maximo_rotulo": "R$ 50 mil"})
        self.assertEqual([(c["inicio"], c["largura"]) for c in tela["cargos"]], [(20, 60), (4, 48), (60, 40)])

    def test_texto_usa_singular_para_um_relato(self):
        """produto/testes/telas/referencia_salarial/esperado.texto.md: amostra de 1 aparece como "1 relato"."""
        self.montar_exemplo()
        _, texto, _ = self.cli("referencia", "--alvo", self.a["nome"], "--formato", "texto")
        self.assertIn("Glassdoor, 1 relato, 20/12", texto)
        self.assertIn("Glassdoor, 14 relatos, 20/12", texto)

    def test_a_tela_diz_que_e_so_consulta(self):
        """docs/estrutura-tecnica.md, 4.1: a referência só é exibida, não entra em cálculo."""
        self.montar_exemplo()
        tela = self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json")
        self.assertIn("só para consulta", tela["observacao"])

    def test_obedece_o_schema_de_telas(self):
        """produto/schemas/telas/referencia_salarial.json: campos obrigatórios e permitidos, posições de 0 a 100."""
        self.montar_exemplo()
        schema = json.loads((SCHEMAS_TELAS / "referencia_salarial.json").read_text(encoding="utf-8"))
        tela = self.cli_json("referencia", "--alvo", self.a["nome"], "--formato", "json")
        self.assertTrue(set(schema["required"]) <= set(tela))
        self.assertTrue(set(tela) <= set(schema["properties"]))
        for c in tela["cargos"]:
            self.assertTrue(0 <= c["inicio"] <= 100 and 0 <= c["largura"] <= 100)
            self.assertLessEqual(c["inicio"] + c["largura"], 100)

    def test_referencia_em_pj_e_mostrada_no_regime_da_pretensao(self):
        """docs/estrutura-tecnica.md, 4.1 e 9: regime da fonte; conversão pelo fator fixo (60.750 PJ ÷ 1,35 = 45.000 CLT)."""
        a = alvo_com(piso=28000, alvo=35000, referencia_salarial=[ref(regime="pj", minimo=40500, maximo=60750)])
        self.preparar(cfg(), a)
        cargo = self.cli_json("referencia", "--alvo", a["nome"], "--formato", "json")["cargos"][0]
        self.assertEqual((cargo["minimo_rotulo"], cargo["maximo_rotulo"]), ("R$ 30 mil", "R$ 45 mil"))

    def test_referencia_nao_altera_os_dados(self):
        """docs/estrutura-tecnica.md, 4.1: a referência só é exibida."""
        self.montar_exemplo()
        antes = {str(p.relative_to(self.pasta)): p.read_bytes() for p in Path(self.pasta).rglob("*") if p.is_file()}
        self.cli("referencia", "--alvo", self.a["nome"], "--formato", "json")
        depois = {str(p.relative_to(self.pasta)): p.read_bytes() for p in Path(self.pasta).rglob("*") if p.is_file()}
        self.assertEqual(antes, depois)

    def test_alvo_inexistente_sai_com_erro_json_e_codigo_1(self):
        """Interface do módulo: erros saem em JSON, em stderr, com código 1."""
        self.montar_exemplo()
        rc, out, err = self.cli("referencia", "--alvo", "Alvo que não existe")
        self.assertEqual(rc, 1, err)
        self.assertEqual(out.strip(), "")
        self.assertIsInstance(json.loads(err), dict)

    def test_alvo_sem_referencia_sai_com_erro_json_e_codigo_1(self):
        """docs/interface.md, 3.3: a referência é oferecida na fase 0 e pode ser recusada; sem ela não há tela."""
        a = alvo_com(piso=28000, alvo=35000)
        self.preparar(cfg(), a)
        rc, out, err = self.cli("referencia", "--alvo", a["nome"])
        self.assertEqual(rc, 1, err)
        self.assertEqual(out.strip(), "")
        self.assertIsInstance(json.loads(err), dict)


if __name__ == "__main__":
    unittest.main()
