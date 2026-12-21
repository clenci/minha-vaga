import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import gravar  # noqa: E402

FATOS = {"pessoa": {"nome": "Nome Sobrenome", "localidade": "São Paulo, SP"},
         "experiencias": [{"id": "e1", "empresa": "Empresa A", "cargo": "Head de Engenharia", "inicio": "2021-03", "fim": None,
                           "resultados": ["Liderou 6 times"]},
                          {"id": "e2", "empresa": "Empresa B", "cargo": "Gerente", "inicio": "2016-01", "fim": "2021-02"}],
         "origem": {"fonte": "manual", "lido_em": "2026-12-01"}}
BASE = {"versao_formato": 1, "alvo": "Liderança de engenharia", "idioma": "pt-BR", "titulo": "Head de Engenharia",
        "resumo": "Resumo aprovado.", "experiencias": [{"experiencia_id": "e1", "destaques": ["Liderou 6 times"]}], "gerado_em": "2026-12-01"}


def novo_alvo(**m):
    a = apoio.alvo(**m)
    a.pop("cv_base", None)
    return a


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.iniciar()
        self.hoje("2026-12-21")


class TestAlvo(Base):
    def test_alvo_novo_nasce_sem_cv_e_ativo(self):
        r = gravar.gravar_alvo(novo_alvo())
        self.assertTrue(r["criado"])
        a = armazem.ler_alvo("Liderança de engenharia")
        self.assertEqual((a["ativo"], a["cv_base"]), (True, ""))

    def test_alterar_alvo_preserva_cv_e_referencia(self):
        armazem.gravar_alvo(apoio.alvo(referencia_salarial=[{"cargo": "Head", "local": "SP", "minimo": 1, "maximo": 2, "regime": "clt",
                                                            "fonte": "Glassdoor", "consultada_em": "2026-12-01", "amostra": 10}]))
        r = gravar.gravar_alvo(novo_alvo(cargos=["Diretor de Engenharia"]))
        self.assertFalse(r["criado"])
        a = armazem.ler_alvo("Liderança de engenharia")
        self.assertEqual((a["cargos"], a["cv_base"], len(a["referencia_salarial"])), (["Diretor de Engenharia"], "cv/lideranca/base.json", 1))

    def test_alvo_invalido_nao_grava(self):
        with self.assertRaises(armazem.ErroDados):
            gravar.gravar_alvo(novo_alvo(regimes=["mei"]))
        self.assertEqual(armazem.listar_alvos(), [])

    def test_ativar_e_desativar(self):
        gravar.gravar_alvo(novo_alvo())
        gravar.ativar_alvo("Liderança de engenharia", False)
        self.assertFalse(armazem.ler_alvo("Liderança de engenharia")["ativo"])
        with self.assertRaises(gravar.ErroGravacao):
            gravar.ativar_alvo("Outro", True)


class TestFatos(Base):
    def test_rascunho_nao_e_confirmado(self):
        self.assertIsNone(gravar.gravar_fatos(FATOS)["confirmado_em"])

    def test_so_o_confirmar_grava_a_data(self):
        self.assertEqual(gravar.gravar_fatos(FATOS, confirmar=True)["confirmado_em"], "2026-12-21")
        self.assertEqual(armazem.ler_json(armazem.caminho("fatos.json"))["confirmado_em"], "2026-12-21")

    def test_dados_que_trazem_confirmado_em_nao_burlam_a_confirmacao(self):
        r = gravar.gravar_fatos(dict(FATOS, confirmado_em="2020-01-01"))
        self.assertIsNone(r["confirmado_em"])

    def test_fatos_invalidos_nao_gravam(self):
        with self.assertRaises(armazem.ErroDados):
            gravar.gravar_fatos({"pessoa": {}})
        self.assertFalse(armazem.caminho("fatos.json").exists())


class TestCVBase(Base):
    def setUp(self):
        super().setUp()
        gravar.gravar_alvo(novo_alvo())

    def test_sem_fatos_confirmados_nao_nasce_cv(self):
        with self.assertRaises(gravar.ErroGravacao):
            gravar.gravar_cv_base(BASE)
        gravar.gravar_fatos(FATOS)
        with self.assertRaises(gravar.ErroGravacao):
            gravar.gravar_cv_base(BASE)

    def test_experiencia_fora_dos_fatos_e_recusada(self):
        gravar.gravar_fatos(FATOS, confirmar=True)
        ruim = dict(BASE, experiencias=[{"experiencia_id": "e9", "destaques": []}])
        with self.assertRaises(gravar.ErroGravacao) as ctx:
            gravar.gravar_cv_base(ruim)
        self.assertIn("e9", str(ctx.exception))
        self.assertFalse(armazem.caminho("cv").exists())

    def test_cv_base_valido_grava_e_liga_ao_alvo(self):
        gravar.gravar_fatos(FATOS, confirmar=True)
        r = gravar.gravar_cv_base(BASE)
        self.assertEqual(r["cv_base"], "dados/cv/lideranca-de-engenharia/base.json")
        self.assertEqual(armazem.ler_alvo("Liderança de engenharia")["cv_base"], "cv/lideranca-de-engenharia/base.json")
        self.assertEqual(armazem.ler_json(armazem.caminho("cv/lideranca-de-engenharia/base.json"))["resumo"], "Resumo aprovado.")

    def test_alvo_inexistente(self):
        gravar.gravar_fatos(FATOS, confirmar=True)
        with self.assertRaises(gravar.ErroGravacao):
            gravar.gravar_cv_base(dict(BASE, alvo="Outro"))


class TestReferenciaEConfig(Base):
    def test_referencia_entra_no_alvo(self):
        gravar.gravar_alvo(novo_alvo())
        ref = [{"cargo": "Head de Engenharia", "local": "São Paulo, SP", "minimo": 30000, "maximo": 45000, "regime": "clt",
                "fonte": "Glassdoor", "consultada_em": "2026-12-21", "amostra": 25}]
        gravar.gravar_referencia("Liderança de engenharia", ref)
        self.assertEqual(armazem.ler_alvo("Liderança de engenharia")["referencia_salarial"], ref)

    def test_referencia_manual_marca_a_fonte_e_mantem_as_outras(self):
        gravar.gravar_alvo(novo_alvo())
        n = "Liderança de engenharia"
        gravar.gravar_referencia_manual(n, "Head de Engenharia", "Brasil", 30000, 45000, "clt")
        gravar.gravar_referencia_manual(n, "CTO", "Brasil", 50000, 80000, "pj")
        gravar.gravar_referencia_manual(n, "Head de Engenharia", "Brasil", 32000, 46000, "clt")
        refs = armazem.ler_alvo(n)["referencia_salarial"]
        self.assertEqual([(x["cargo"], x["minimo"]) for x in refs], [("CTO", 50000), ("Head de Engenharia", 32000)])
        self.assertEqual((refs[0]["fonte"], refs[0]["amostra"], refs[0]["consultada_em"]), ("informado pela pessoa", 0, "2026-12-21"))

    def test_referencia_manual_recusa_minimo_maior_que_maximo(self):
        gravar.gravar_alvo(novo_alvo())
        with self.assertRaises(gravar.ErroGravacao):
            gravar.gravar_referencia_manual("Liderança de engenharia", "CTO", "Brasil", 90000, 80000, "pj")
        self.assertNotIn("referencia_salarial", armazem.ler_alvo("Liderança de engenharia"))

    def test_referencia_invalida_nao_grava(self):
        gravar.gravar_alvo(novo_alvo())
        with self.assertRaises(armazem.ErroDados):
            gravar.gravar_referencia("Liderança de engenharia", [{"cargo": "x"}])
        self.assertNotIn("referencia_salarial", armazem.ler_alvo("Liderança de engenharia"))

    def test_configurar_campo_aninhado_e_registra_evento(self):
        r = gravar.configurar("pretensao.piso_mensal", 25000)
        self.assertEqual((r["antes"], r["valor"]), (None, 25000))
        self.assertEqual(armazem.ler_config()["pretensao"]["piso_mensal"], 25000)
        self.assertEqual(armazem.ler_eventos()[-1]["tipo"], "config")

    def test_configurar_recusa_valor_invalido_e_campo_fora_da_lista(self):
        with self.assertRaises(armazem.ErroDados):
            gravar.configurar("expiracao_dias", "cinco")
        for campo in ("fontes_ativas", "driver", "versao_formato", "pretensao.inexistente"):
            with self.assertRaises(gravar.ErroGravacao):
                gravar.configurar(campo, 1)
        self.assertEqual(armazem.ler_config()["expiracao_dias"], 5)

    def test_idioma_so_aceita_os_que_o_produto_formata(self):
        self.assertEqual(gravar.configurar("idioma", "en")["valor"], "en")
        with self.assertRaises(gravar.ErroGravacao):
            gravar.configurar("idioma", "fr")
        self.assertEqual(armazem.ler_config()["idioma"], "en")

    def test_onboarding_marca_a_etapa_e_conclui_com_a_data_de_hoje(self):
        r = gravar.avancar_onboarding(etapa=3)
        self.assertEqual((r["antes"], r["onboarding"]), ({"etapa": 1, "concluido_em": None}, {"etapa": 3, "concluido_em": None}))
        r = gravar.avancar_onboarding(concluir=True)
        self.assertEqual(r["onboarding"], {"etapa": 6, "concluido_em": "2026-12-21"})
        self.assertEqual(armazem.ler_eventos()[-1]["detalhe"], "onboarding concluído")

    def test_onboarding_recusa_etapa_fora_de_1_a_6_e_pedido_ambiguo(self):
        for args in ({"etapa": 0}, {"etapa": 7}, {}, {"etapa": 2, "concluir": True}):
            with self.assertRaises(armazem.ErroDados):
                gravar.avancar_onboarding(**args)
        self.assertEqual(armazem.ler_config()["onboarding"]["etapa"], 1)

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(gravar.main(["configurar", "--campo", "expiracao_dias", "--valor", "7"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["valor"], 7)
        arquivo = Path(self.pasta) / "a.json"
        arquivo.write_text(json.dumps(novo_alvo()), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gravar.main(["alvo", "--dados", str(arquivo)]), 0)
            self.assertEqual(gravar.main(["ativar-alvo", "--alvo", "Liderança de engenharia", "--ativo", "nao"]), 0)
        self.assertFalse(armazem.ler_alvo("Liderança de engenharia")["ativo"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gravar.main(["onboarding", "--etapa", "2"]), 0)
        self.assertEqual(armazem.ler_config()["onboarding"]["etapa"], 2)


if __name__ == "__main__":
    unittest.main()
