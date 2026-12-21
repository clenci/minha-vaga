import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import fontes  # noqa: E402
import renderizar  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"


def fixture(tela):
    return json.loads((PASTA_TELAS / tela / "entrada.json").read_text(encoding="utf-8"))


class TestCatalogo(apoio.BaseDados):
    def test_nove_fontes_em_tres_grupos(self):
        c = fontes.catalogo()
        self.assertEqual(len(c), 9)
        self.assertEqual([x["id"] for x in c if x["grupo"] == "primaria"], ["linkedin"])
        self.assertEqual([x["id"] for x in c if x["grupo"] == "sugerida"], ["gupy", "catho", "indeed"])
        self.assertEqual(len([x for x in c if x["grupo"] == "disponivel"]), 5)
        self.assertEqual(len({x["id"] for x in c}), 9)

    def test_so_operacoes_do_contrato(self):
        import contrato
        for x in fontes.catalogo():
            self.assertTrue(set(x["operacoes"]) <= set(contrato.OPERACOES), x["id"])

    def test_so_o_linkedin_le_o_perfil(self):
        self.assertEqual([x["id"] for x in fontes.catalogo() if "ler_perfil_linkedin" in x["operacoes"]], ["linkedin"])

    def test_a_referencia_salarial_tem_quem_atenda(self):
        self.assertIn("glassdoor", [x["id"] for x in fontes.catalogo() if "consultar_referencia_salarial" in x["operacoes"]])

    def test_as_fontes_padrao_estao_no_catalogo_e_nos_grupos_certos(self):
        padrao = armazem.config_padrao()["fontes_ativas"]
        self.assertEqual(padrao, ["linkedin", "gupy", "catho", "indeed"])
        self.assertEqual([x["id"] for x in fontes.catalogo() if x["grupo"] in ("primaria", "sugerida")], padrao)

    def test_fonte_desconhecida(self):
        with self.assertRaises(fontes.ErroFontes):
            fontes.fonte("monster")
        self.assertIsNone(fontes.nome("monster"))


class TestAtivas(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config())

    def test_substitui_a_lista_inteira_e_registra_o_evento(self):
        self.assertEqual(fontes.definir_ativas(["gupy", "michael-page", "gupy"]), ["gupy", "michael-page"])
        self.assertEqual(armazem.ler_config()["fontes_ativas"], ["gupy", "michael-page"])
        self.assertEqual(armazem.ler_eventos("fontes_ativas")[-1]["tipo"], "config")

    def test_linkedin_pode_sair_e_a_lista_pode_ficar_vazia(self):
        self.assertEqual(fontes.definir_ativas([]), [])
        self.assertEqual(fontes.ativas(), [])

    def test_fonte_fora_do_catalogo_nao_grava_nada(self):
        with self.assertRaises(fontes.ErroFontes):
            fontes.definir_ativas(["gupy", "monster"])
        self.assertEqual(armazem.ler_config()["fontes_ativas"], ["linkedin", "gupy", "catho", "indeed"])


class TestEstadoEDiagnostico(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config())

    def test_registra_e_substitui_o_estado_da_fonte(self):
        fontes.registrar_estado("catho", "login_necessario", "pede entrada")
        fontes.registrar_estado("catho", "ok")
        e = fontes.estado_de("catho")
        self.assertEqual((e["estado"], e["detalhe"]), ("ok", None))
        self.assertEqual(len(armazem.ler_fontes_estado()["fontes"]), 1)

    def test_estado_invalido_ou_fonte_desconhecida(self):
        with self.assertRaises(fontes.ErroFontes):
            fontes.registrar_estado("catho", "talvez")
        with self.assertRaises(fontes.ErroFontes):
            fontes.registrar_estado("monster", "ok")

    def test_tela_igual_a_amostra_aprovada(self):
        self.agora("2026-12-20", "15:10:00")
        for f, e in (("linkedin", "ok"), ("gupy", "ok"), ("catho", "login_necessario"), ("indeed", "verificacao")):
            fontes.registrar_estado(f, e)
        self.assertEqual(fontes.montar_tela_fontes(), fixture("fontes"))

    def test_tela_renderiza(self):
        fontes.registrar_estado("indeed", "quebrada")
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("fontes", fontes.montar_tela_fontes(), formato, "pt-BR"))

    def test_sem_testes_nao_ha_data_nem_aviso(self):
        tela = fontes.montar_tela_fontes()
        self.assertNotIn("testadas_em", tela)
        self.assertNotIn("precisam_de_voce", tela)
        self.assertEqual({f["teste"] for g in tela["grupos"] for f in g["fontes"]}, {"Não testada"})

    def test_fonte_inativa_com_problema_nao_pede_nada_da_pessoa(self):
        fontes.registrar_estado("michael-page", "verificacao")
        self.assertNotIn("precisam_de_voce", fontes.montar_tela_fontes())

    def test_fonte_quebrada_nao_leva_o_rodape_de_login(self):
        fontes.registrar_estado("gupy", "quebrada")
        aviso = fontes.montar_tela_fontes()["precisam_de_voce"]
        self.assertEqual(aviso["titulo"], "1 fonte precisa de você")
        self.assertIn("atualizar", aviso["linhas"][0])
        self.assertNotIn("rodape", aviso)

    def test_linkedin_desativado_aparece_inativo(self):
        fontes.definir_ativas(["gupy"])
        tela = fontes.montar_tela_fontes()
        self.assertEqual(tela["ativas"], 1)
        self.assertEqual(tela["grupos"][0]["fontes"][0]["situacao"], "Inativa")

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(fontes.main(["estado", "--fonte", "catho", "--estado", "login_necessario"]), 0)
            self.assertEqual(fontes.main(["tela", "--formato", "texto"]), 0)
        self.assertIn("Catho: abra o Catho no Chrome", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
