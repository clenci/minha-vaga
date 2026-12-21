import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import diagnostico  # noqa: E402
import fontes  # noqa: E402

OK = {"navegador": True, "javascript": True}


def sessao(fonte, estado="ok", detalhe=None):
    return {"fonte": fonte, "estado": estado, "detalhe": detalhe}


def busca(fonte, vistas=25, resultado="completo", **m):
    d = {"fonte": fonte, "resultado": resultado, "candidatas": [], "vistas": vistas, "erros": []}
    d.update(m)
    return d


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config())
        armazem.gravar_alvo(apoio.alvo())


class TestPlano(Base):
    def test_so_as_fontes_ativas_entram(self):
        fontes.definir_ativas(["linkedin", "catho"])
        p = diagnostico.plano()
        self.assertEqual([f["fonte"] for f in p["fontes"]], ["linkedin", "catho"])

    def test_cada_fonte_tem_sessao_e_busca_minima_validadas(self):
        p = diagnostico.plano()
        linkedin = p["fontes"][0]
        self.assertEqual([e["operacao"] for e in linkedin["etapas"]], ["estado_sessao", "buscar"])
        consulta = linkedin["etapas"][1]["entrada"]
        self.assertEqual((consulta["limite"], consulta["consulta"]["termos"], consulta["consulta"]["modalidade"]), (5, ["Head de Engenharia"], "remoto"))

    def test_fonte_sem_busca_no_catalogo_so_testa_a_sessao(self):
        fontes.definir_ativas(["glassdoor"])
        self.assertEqual([e["operacao"] for e in diagnostico.plano()["fontes"][0]["etapas"]], ["estado_sessao"])

    def test_sem_alvo_usa_o_termo_padrao(self):
        armazem.caminho("alvos", armazem.slug("Liderança de engenharia") + ".json").unlink()
        self.assertEqual(diagnostico.plano()["fontes"][0]["etapas"][1]["entrada"]["consulta"]["termos"], ["gerente"])

    def test_o_teste_de_acesso_do_agente_vem_uma_vez_so(self):
        p = diagnostico.plano()
        self.assertEqual(set(p["acesso_do_agente"]), {"navegador", "javascript"})
        self.assertTrue(any("login" in r for r in p["regras"]))

    def test_sem_fontes_ativas(self):
        fontes.definir_ativas([])
        with self.assertRaises(diagnostico.ErroDiagnostico):
            diagnostico.plano()


class TestRegistro(Base):
    def resultado(self, *itens, acesso=OK):
        return {"acesso_do_agente": acesso, "fontes": list(itens)}

    def test_fonte_que_responde_fica_ok(self):
        r = diagnostico.registrar(self.resultado({"fonte": "linkedin", "estado_sessao": sessao("linkedin"), "busca": busca("linkedin")}))
        self.assertEqual(r["registradas"], [{"fonte": "linkedin", "estado": "ok", "detalhe": None}])
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "ok")

    def test_login_necessario_vem_da_sessao_e_dispensa_a_busca(self):
        r = diagnostico.registrar(self.resultado({"fonte": "catho", "estado_sessao": sessao("catho", "login_necessario", "pede entrada")}))
        self.assertEqual(r["registradas"][0]["estado"], "login_necessario")
        self.assertEqual(fontes.estado_de("catho")["detalhe"], "pede entrada")

    def test_verificacao_vem_da_busca(self):
        b = busca("indeed", vistas=0, resultado="bloqueio", bloqueio="verificacao", erros=["desafio de segurança"])
        r = diagnostico.registrar(self.resultado({"fonte": "indeed", "estado_sessao": sessao("indeed"), "busca": b}))
        self.assertEqual((r["registradas"][0]["estado"], r["registradas"][0]["detalhe"]), ("verificacao", "desafio de segurança"))

    def test_busca_sem_resultado_algum_e_playbook_quebrado(self):
        r = diagnostico.registrar(self.resultado({"fonte": "gupy", "estado_sessao": sessao("gupy"), "busca": busca("gupy", vistas=0)}))
        self.assertEqual(r["registradas"][0]["estado"], "quebrada")
        self.assertIn("playbook", r["registradas"][0]["detalhe"])

    def test_varias_fontes_cada_uma_com_o_seu_estado(self):
        r = diagnostico.registrar(self.resultado(
            {"fonte": "linkedin", "estado_sessao": sessao("linkedin"), "busca": busca("linkedin")},
            {"fonte": "catho", "estado_sessao": sessao("catho", "login_necessario")}))
        self.assertEqual([x["estado"] for x in r["registradas"]], ["ok", "login_necessario"])
        self.assertEqual(armazem.ler_eventos()[-1]["tipo"], "busca")

    def test_sem_acesso_ao_navegador_ou_ao_javascript_nada_e_registrado(self):
        for acesso in ({"navegador": False, "javascript": True}, {"navegador": True, "javascript": False}, {}):
            r = diagnostico.registrar(self.resultado({"fonte": "linkedin", "estado_sessao": sessao("linkedin")}, acesso=acesso))
            self.assertEqual(r["registradas"], [])
            self.assertIn("o agente não alcançou", r["problema"])
        self.assertEqual(armazem.ler_fontes_estado()["fontes"], [])

    def test_fonte_inativa_nao_e_testada(self):
        with self.assertRaises(diagnostico.ErroDiagnostico):
            diagnostico.registrar(self.resultado({"fonte": "jobgether", "estado_sessao": sessao("jobgether")}))
        self.assertEqual(armazem.ler_fontes_estado()["fontes"], [])

    def test_resposta_fora_do_contrato_nao_grava(self):
        with self.assertRaises(diagnostico.ErroDados):
            diagnostico.registrar(self.resultado({"fonte": "linkedin", "estado_sessao": {"fonte": "linkedin", "estado": "talvez"}}))
        self.assertEqual(armazem.ler_fontes_estado()["fontes"], [])

    def test_linha_de_comando_plano_e_registro_com_a_tela_de_fontes(self):
        arquivo = Path(self.pasta) / "r.json"
        arquivo.write_text(json.dumps(self.resultado({"fonte": "catho", "estado_sessao": sessao("catho", "login_necessario")})), encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(diagnostico.main(["plano"]), 0)
            self.assertEqual(diagnostico.main(["registrar", "--resultado", str(arquivo), "--formato", "texto"]), 0)
        self.assertIn("Catho: abra o Catho no Chrome e entre na sua conta.", saida.getvalue())


class TestColetar(Base):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(fontes_ativas=["linkedin", "gupy"]))

    def gravar(self, nome, conteudo):
        arquivo = armazem.caminho("brutos", nome)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo), encoding="utf-8")

    def test_o_plano_traz_um_pedido_por_fonte_e_o_teste_de_acesso_so_na_primeira(self):
        r = diagnostico.plano()
        self.assertEqual([i["pedido"] for i in r["fontes"]], ["dados/brutos/diag-linkedin-pedido.json", "dados/brutos/diag-gupy-pedido.json"])
        pedido = json.loads(armazem.caminho("brutos", "diag-linkedin-pedido.json").read_text(encoding="utf-8"))
        self.assertEqual([t["id"] for t in pedido["tarefas"]], ["sessao", "busca", "acesso"])
        self.assertEqual(pedido["tarefas"][1]["modo"], "script")
        gupy = json.loads(armazem.caminho("brutos", "diag-gupy-pedido.json").read_text(encoding="utf-8"))
        self.assertEqual([t["id"] for t in gupy["tarefas"]], ["sessao", "busca"])
        self.assertEqual(gupy["tarefas"][1]["modo"], "assistida")

    def test_coleta_converte_o_que_o_agente_gravou_e_registra_cada_fonte(self):
        diagnostico.plano()
        amostra = (fontes.PASTA / "linkedin" / "amostras" / "lista.txt").read_text(encoding="utf-8")
        self.gravar("diag-acesso.json", {"navegador": True, "javascript": True})
        self.gravar("diag-linkedin-sessao.json", sessao("linkedin"))
        self.gravar("diag-linkedin-busca.txt", amostra)
        self.gravar("diag-gupy-sessao.json", sessao("gupy", "login_necessario", "pede entrada"))
        r = diagnostico.coletar()
        self.assertEqual([(x["fonte"], x["estado"]) for x in r["registradas"]], [("linkedin", "ok"), ("gupy", "login_necessario")])
        self.assertEqual(r["sem_resultado"], [])

    def test_sem_o_teste_de_acesso_nada_e_registrado(self):
        diagnostico.plano()
        self.gravar("diag-linkedin-sessao.json", sessao("linkedin"))
        r = diagnostico.coletar()
        self.assertTrue(r["problema"])
        self.assertEqual(armazem.ler_fontes_estado()["fontes"], [])

    def test_fonte_sem_arquivo_fica_sem_resultado_e_resposta_fora_do_contrato_quebra_so_ela(self):
        diagnostico.plano()
        self.gravar("diag-acesso.json", {"navegador": True, "javascript": True})
        self.gravar("diag-gupy-sessao.json", {"fonte": "gupy", "estado": "talvez"})
        r = diagnostico.coletar()
        self.assertEqual(r["sem_resultado"], ["linkedin"])
        self.assertEqual([(x["fonte"], x["estado"]) for x in r["registradas"]], [("gupy", "quebrada")])

    def test_linha_de_comando_coletar(self):
        diagnostico.plano()
        self.gravar("diag-acesso.json", {"navegador": True, "javascript": True})
        self.gravar("diag-gupy-sessao.json", sessao("gupy", "login_necessario"))
        self.gravar("diag-linkedin-sessao.json", sessao("linkedin", "login_necessario"))
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(diagnostico.main(["coletar", "--formato", "texto"]), 0)
        self.assertIn("Gupy: abra o Gupy no Chrome e entre na sua conta.", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
