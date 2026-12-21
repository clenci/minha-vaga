import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import acesso  # noqa: E402
import armazem  # noqa: E402
import fontes  # noqa: E402

AMOSTRAS = fontes.PASTA / "linkedin" / "amostras"


def amostra(nome):
    return (AMOSTRAS / nome).read_text(encoding="utf-8")


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(fontes_ativas=["linkedin"]))
        armazem.gravar_alvo(apoio.alvo())

    def gravar_bruto(self, caminho, conteudo):
        arquivo = armazem.resolver(caminho)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo), encoding="utf-8")

    def responder(self, prefixo, fonte, tarefas, parou=None):
        acesso.escrever_json(f"{prefixo}-{fonte}-resposta.json", {"fonte": fonte, "tarefas": tarefas, "parou": parou})

    def pedido(self, prefixo, fonte):
        return json.loads(acesso._arquivo(f"{prefixo}-{fonte}-pedido.json").read_text(encoding="utf-8"))

    def busca_completa(self):
        acesso.plano_busca()
        pedido = self.pedido("busca", "linkedin")
        for t in pedido["tarefas"]:
            self.gravar_bruto(t["bruto"], amostra("lista.txt"))
        self.responder("busca", "linkedin", [{"id": t["id"], "resultado": "gravado"} for t in pedido["tarefas"]])
        return acesso.processar_busca("linkedin")


class TestPlanoBusca(Base):
    def test_uma_tarefa_por_consulta_e_termo_com_endereco_e_modo(self):
        r = acesso.plano_busca()
        self.assertEqual(r["pedidos"], [{"fonte": "linkedin", "nome": "LinkedIn", "arquivo": "dados/brutos/busca-linkedin-pedido.json", "tarefas": 4}])
        pedido = self.pedido("busca", "linkedin")
        t = pedido["tarefas"][0]
        self.assertEqual((t["tipo"], t["modo"], t["termo"], t["alvos"]), ("lista", "script", "Head de Engenharia", ["Liderança de engenharia"]))
        self.assertTrue(t["url"].startswith("https://www.linkedin.com/jobs/search/?keywords=Head"))
        self.assertEqual(t["bruto"], "dados/brutos/busca-linkedin-l1.txt")
        self.assertEqual(len({t["id"] for t in pedido["tarefas"]}), 4)

    def test_resumo_das_consultas_para_aprovacao(self):
        r = acesso.plano_busca()
        self.assertIn("LinkedIn · Liderança de engenharia: Head de Engenharia, Gerente de Engenharia · Brasil · remoto · últimos 30 dias", r["consultas"])
        self.assertEqual(r["alvos"], ["Liderança de engenharia"])

    def test_fonte_sem_extrator_vira_tarefa_assistida_sem_endereco(self):
        armazem.gravar_config(apoio.config(fontes_ativas=["gupy"]))
        t = acesso.plano_busca() and self.pedido("busca", "gupy")["tarefas"][0]
        self.assertEqual((t["modo"], "url" in t, t["bruto"].endswith(".json")), ("assistida", False, True))
        self.assertEqual(t["consulta"]["modalidade"], "remoto")

    def test_listagem_unica_da_michael_page_nao_se_repete(self):
        armazem.gravar_config(apoio.config(fontes_ativas=["michael-page"]))
        acesso.plano_busca()
        tarefas = self.pedido("busca", "michael-page")["tarefas"]
        self.assertEqual(len(tarefas), 1)
        self.assertEqual(tarefas[0]["alvos"], ["Liderança de engenharia"])

    def test_alvos_iguais_dividem_a_tarefa(self):
        armazem.gravar_alvo(apoio.alvo("Outro alvo"))
        acesso.plano_busca()
        tarefas = self.pedido("busca", "linkedin")["tarefas"]
        self.assertEqual(len(tarefas), 4)
        self.assertEqual(sorted(tarefas[0]["alvos"]), ["Liderança de engenharia", "Outro alvo"])

    def test_filtra_por_alvo_pedido(self):
        armazem.gravar_alvo(apoio.alvo("Outro alvo", cargos=["Arquiteto"]))
        r = acesso.plano_busca(["Outro alvo"])
        self.assertEqual(r["alvos"], ["Outro alvo"])
        self.assertEqual({t["termo"] for t in self.pedido("busca", "linkedin")["tarefas"]}, {"Arquiteto"})

    def test_sem_fonte_ativa_ou_sem_alvo(self):
        armazem.gravar_config(apoio.config(fontes_ativas=[]))
        with self.assertRaises(acesso.ErroAcesso):
            acesso.plano_busca()
        armazem.gravar_config(apoio.config(fontes_ativas=["linkedin"]))
        armazem.gravar_alvo(apoio.alvo(ativo=False))
        with self.assertRaises(acesso.ErroAcesso):
            acesso.plano_busca()


class TestProcessarBusca(Base):
    def test_busca_completa_registra_as_vagas_sem_repetir(self):
        r = self.busca_completa()
        self.assertEqual((r["resultado"], r["estado_da_fonte"], len(r["novas"])), ("completo", "ok", 3))
        self.assertEqual(r["vistas"], 16)
        self.assertEqual(len(armazem.listar_vagas()), 3)

    def test_tarefa_sem_resultado_deixa_a_busca_parcial(self):
        acesso.plano_busca()
        pedido = self.pedido("busca", "linkedin")
        self.gravar_bruto(pedido["tarefas"][0]["bruto"], amostra("lista.txt"))
        self.responder("busca", "linkedin", [{"id": "l1", "resultado": "gravado"}, {"id": "l2", "resultado": "erro", "detalhe": "a lista não carregou"}])
        r = acesso.processar_busca("linkedin")
        self.assertEqual(r["resultado"], "parcial")
        self.assertTrue(any("a lista não carregou" in e for e in r["erros"]))
        self.assertTrue(any("sem resultado do agente" in e for e in r["erros"]))
        self.assertEqual(len(r["novas"]), 3)

    def test_arquivo_que_o_agente_nao_gravou_e_apontado(self):
        acesso.plano_busca()
        self.responder("busca", "linkedin", [{"id": "l1", "resultado": "gravado"}])
        r = acesso.processar_busca("linkedin")
        self.assertTrue(any("o arquivo não existe" in e for e in r["erros"]))

    def test_login_pedido_para_a_fonte_e_registra_o_estado(self):
        acesso.plano_busca()
        pedido = self.pedido("busca", "linkedin")
        self.gravar_bruto(pedido["tarefas"][0]["bruto"], amostra("lista-login.txt"))
        self.responder("busca", "linkedin", [{"id": "l1", "resultado": "gravado"}], parou="login_necessario")
        r = acesso.processar_busca("linkedin")
        self.assertEqual((r["resultado"], r["estado_da_fonte"]), ("bloqueio", "login_necessario"))
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "login_necessario")

    def test_o_bloqueio_guarda_o_que_ja_tinha_vindo(self):
        acesso.plano_busca()
        pedido = self.pedido("busca", "linkedin")
        self.gravar_bruto(pedido["tarefas"][0]["bruto"], amostra("lista.txt"))
        self.responder("busca", "linkedin", [{"id": "l1", "resultado": "gravado"}], parou="verificacao")
        r = acesso.processar_busca("linkedin")
        self.assertEqual((r["resultado"], len(r["novas"])), ("bloqueio", 3))

    def test_fonte_assistida_valida_a_resposta_do_agente(self):
        armazem.gravar_config(apoio.config(fontes_ativas=["gupy"]))
        acesso.plano_busca()
        t = self.pedido("busca", "gupy")["tarefas"][0]
        self.gravar_bruto(t["bruto"], {"fonte": "gupy", "resultado": "completo", "vistas": 2, "erros": [], "candidatas": [
            {"id_fonte": "2231", "titulo": "Gerente de Plataforma", "empresa": "Empresa B", "local": "Brasil", "url": "https://portal.gupy.io/vagas/2231"}]})
        self.responder("busca", "gupy", [{"id": t["id"], "resultado": "gravado"}] + [
            {"id": x["id"], "resultado": "pulada"} for x in self.pedido("busca", "gupy")["tarefas"][1:]])
        r = acesso.processar_busca("gupy")
        self.assertEqual((r["resultado"], r["novas"]), ("parcial", ["gupy-2231"]))

    def test_sem_pedido_ou_sem_resposta(self):
        with self.assertRaises(acesso.ErroAcesso):
            acesso.processar_busca("linkedin")
        acesso.plano_busca()
        with self.assertRaises(acesso.ErroAcesso):
            acesso.processar_busca("linkedin")


class TestLeitura(Base):
    def setUp(self):
        super().setUp()
        self.busca_completa()
        self.id = "linkedin-4482151173"

    def pedir(self, **kw):
        r = acesso.plano_leitura(**kw)
        return r, self.pedido("leitura", "linkedin")

    def test_plano_traz_as_vagas_novas_com_endereco_e_modo(self):
        r, pedido = self.pedir()
        self.assertEqual((r["pedidos"][0]["tarefas"], r["adiadas"]), (3, 0))
        t = next(t for t in pedido["tarefas"] if t["id"] == self.id)
        self.assertEqual((t["tipo"], t["modo"], t["id_fonte"], t["bruto"]), ("vaga", "texto", "4482151173", f"dados/brutos/leitura-{self.id}.txt"))
        self.assertTrue(t["url"].startswith("https://www.linkedin.com/jobs/view/"))

    def test_limite_por_fonte_e_ids(self):
        r, pedido = self.pedir(limite=2)
        self.assertEqual((len(pedido["tarefas"]), r["adiadas"]), (2, 1))
        r, pedido = self.pedir(ids=[self.id])
        self.assertEqual([t["id"] for t in pedido["tarefas"]], [self.id])
        with self.assertRaises(acesso.ErroAcesso):
            acesso.plano_leitura(ids=["linkedin-0"])

    def test_vaga_lida_vai_para_o_arquivo_e_segue_para_a_avaliacao(self):
        self.pedir(ids=[self.id])
        self.gravar_bruto(f"dados/brutos/leitura-{self.id}.txt", amostra("vaga-hibrida.txt"))
        self.responder("leitura", "linkedin", [{"id": self.id, "resultado": "gravado"}])
        r = acesso.processar_leitura("linkedin")
        self.assertEqual((r["lidas"], r["seguem"], r["filtradas"], r["bloqueio"]), (1, 1, [], None))
        v = armazem.ler_vaga(self.id)
        self.assertEqual((v["modalidade"], v["dias_presenciais"], v["descricao_arquivo"]), ("hibrido", 2, f"vagas/{self.id}.md"))
        self.assertTrue(armazem.caminho("vagas", self.id + ".md").read_text(encoding="utf-8").startswith("Sobre a posição"))
        self.assertEqual([x["id"] for x in acesso.pendentes()["a_avaliar"]], [self.id])
        self.assertNotIn(self.id, [x["id"] for x in acesso.pendentes()["a_ler"]])

    def test_pagina_carregando_pede_nova_tentativa_e_depois_vira_fora_do_ar(self):
        self.pedir(ids=[self.id])
        self.gravar_bruto(f"dados/brutos/leitura-{self.id}.txt", amostra("vaga-so-cabecalho.txt"))
        self.responder("leitura", "linkedin", [{"id": self.id, "resultado": "gravado"}])
        r = acesso.processar_leitura("linkedin")
        self.assertEqual((r["tentar_de_novo"], r["lidas"]), ([self.id], 0))
        self.assertEqual(armazem.ler_vaga(self.id)["estado"], "nova")
        r = acesso.processar_leitura("linkedin", ultima_tentativa=True)
        self.assertEqual((r["fora_do_ar"], r["tentar_de_novo"]), (1, []))
        self.assertEqual(armazem.ler_vaga(self.id)["estado"], "filtrada")

    def test_vaga_barrada_depois_da_leitura_aparece_como_filtrada(self):
        armazem.gravar_alvo(apoio.alvo(formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}]))
        self.pedir(ids=[self.id])
        self.gravar_bruto(f"dados/brutos/leitura-{self.id}.txt", amostra("vaga-hibrida.txt"))
        self.responder("leitura", "linkedin", [{"id": self.id, "resultado": "gravado"}])
        r = acesso.processar_leitura("linkedin")
        self.assertEqual((r["lidas"], r["seguem"], len(r["filtradas"])), (1, 0, 1))
        self.assertEqual(armazem.ler_vaga(self.id)["estado"], "filtrada")

    def test_verificacao_registra_a_fonte_e_nao_grava_a_vaga(self):
        self.pedir(ids=[self.id])
        self.gravar_bruto(f"dados/brutos/leitura-{self.id}.txt", amostra("vaga-verificacao.txt"))
        self.responder("leitura", "linkedin", [{"id": self.id, "resultado": "gravado"}], parou="verificacao")
        r = acesso.processar_leitura("linkedin")
        self.assertEqual(r["bloqueio"], "verificacao")
        self.assertIsNone(armazem.ler_vaga(self.id)["lida_em"])
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "verificacao")

    def test_tarefas_puladas_e_arquivo_ausente(self):
        self.pedir(ids=[self.id, "linkedin-4482151174"])
        self.responder("leitura", "linkedin", [{"id": self.id, "resultado": "gravado"},
                                               {"id": "linkedin-4482151174", "resultado": "pulada", "detalhe": "fonte parada por verificação"}])
        r = acesso.processar_leitura("linkedin")
        self.assertEqual(r["sem_leitura"], [{"id": "linkedin-4482151174", "detalhe": "fonte parada por verificação"}])
        self.assertEqual(r["erros"][0]["id"], self.id)
        self.assertIn("não existe", r["erros"][0]["erro"])

    def test_fonte_assistida_grava_a_descricao_pelo_json_do_agente(self):
        armazem.gravar_vaga(apoio.vaga("gupy-2231", titulo="Gerente de Plataforma", empresa="Empresa B", local=None, modalidade="nao_informada",
                                       dias_presenciais=None, chave_duplicidade="empresa b|gerente de plataforma"))
        acesso.plano_leitura(ids=["gupy-2231"])
        t = self.pedido("leitura", "gupy")["tarefas"][0]
        self.assertEqual(t["modo"], "assistida")
        self.gravar_bruto(t["bruto"], {"fonte": "gupy", "id_fonte": "2231", "estado": "ok", "descricao": "Descrição integral.", "metadados": {
            "titulo": "Gerente de Plataforma", "empresa": "Empresa B", "local": "Brasil", "modalidade": "remoto", "dias_presenciais": None,
            "publicada": None, "salario": None, "candidaturas_na_fonte": None}})
        self.responder("leitura", "gupy", [{"id": "gupy-2231", "resultado": "gravado"}])
        r = acesso.processar_leitura("gupy")
        self.assertEqual((r["lidas"], r["seguem"]), (1, 1))
        self.assertEqual(armazem.caminho("vagas", "gupy-2231.md").read_text(encoding="utf-8").strip(), "Descrição integral.")


class TestPerfil(Base):
    def test_perfil_lido_vira_a_resposta_do_contrato(self):
        r = acesso.plano_perfil()
        self.assertEqual(r["pedidos"][0]["arquivo"], "dados/brutos/perfil-linkedin-pedido.json")
        t = self.pedido("perfil", "linkedin")["tarefas"][0]
        self.assertEqual((t["tipo"], t["modo"], t["bruto"]), ("perfil", "texto", "dados/brutos/linkedin-perfil.txt"))
        self.gravar_bruto(t["bruto"], amostra("perfil.txt"))
        self.responder("perfil", "linkedin", [{"id": "perfil", "resultado": "gravado"}])
        lido = acesso.processar_perfil()
        self.assertIn(lido["estado"], ("ok", "incompleto"))
        self.assertTrue(lido["perfil"]["experiencias"])

    def test_login_pedido_pela_pagina_fica_no_estado_da_fonte(self):
        acesso.plano_perfil()
        self.gravar_bruto("dados/brutos/linkedin-perfil.txt", amostra("vaga-login.txt"))
        self.responder("perfil", "linkedin", [{"id": "perfil", "resultado": "gravado"}])
        lido = acesso.processar_perfil()
        self.assertEqual(lido["estado"], "login_necessario")
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "login_necessario")

    def test_agente_que_parou_por_verificacao(self):
        acesso.plano_perfil()
        self.responder("perfil", "linkedin", [{"id": "perfil", "resultado": "pulada"}], parou="verificacao")
        self.assertEqual(acesso.processar_perfil(), {"estado": "verificacao"})
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "verificacao")

    def test_agente_que_nao_leu_e_apontado(self):
        acesso.plano_perfil()
        self.responder("perfil", "linkedin", [{"id": "perfil", "resultado": "erro", "detalhe": "a página não abriu"}])
        with self.assertRaises(acesso.ErroAcesso):
            acesso.processar_perfil()


class TestReferencia(Base):
    NOME = "Liderança de engenharia"

    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(fontes_ativas=["linkedin", "glassdoor"]))

    def lida(self, cargo, local, estado="ok", minimo=30000, maximo=45000):
        refs = [{"cargo": cargo, "local": local, "minimo": minimo, "maximo": maximo, "regime": "clt", "amostra": 25, "consultada_em": "2026-12-20"}]
        return {"fonte": "glassdoor", "estado": estado, "referencias": refs if estado == "ok" else []}

    def test_uma_tarefa_por_cargo_e_local_com_limite_por_execucao(self):
        r = acesso.plano_referencia(self.NOME)
        tarefas = self.pedido("referencia", "lideranca-de-engenharia")["tarefas"]
        self.assertEqual((r["pedidos"][0]["fonte"], len(tarefas), r["adiadas"]), ("glassdoor", 4, 0))
        self.assertEqual({(t["cargo"], t["local"]) for t in tarefas}, {(c, l) for c in ("Head de Engenharia", "Gerente de Engenharia") for l in ("Brasil", "São Paulo, SP")})
        self.assertEqual(acesso.plano_referencia(self.NOME, limite=3)["adiadas"], 1)

    def test_sem_fonte_de_referencia_ativa(self):
        armazem.gravar_config(apoio.config(fontes_ativas=["linkedin"]))
        with self.assertRaises(acesso.ErroAcesso):
            acesso.plano_referencia(self.NOME)
        with self.assertRaises(acesso.ErroAcesso):
            acesso.plano_referencia("Nao existe")

    def test_referencias_validas_entram_no_alvo_com_o_nome_da_fonte(self):
        acesso.plano_referencia(self.NOME)
        tarefas = self.pedido("referencia", "lideranca-de-engenharia")["tarefas"]
        for t in tarefas:
            self.gravar_bruto(t["bruto"], self.lida(t["cargo"], t["local"]))
        self.responder("referencia", "lideranca-de-engenharia", [{"id": t["id"], "resultado": "gravado"} for t in tarefas])
        r = acesso.processar_referencia(self.NOME)
        self.assertEqual((r["gravadas"], r["no_alvo"], r["erros"], r["bloqueio"]), (4, 4, [], None))
        ref = armazem.ler_alvo(self.NOME)["referencia_salarial"][0]
        self.assertEqual((ref["fonte"], ref["regime"], ref["amostra"]), ("Glassdoor", "clt", 25))

    def test_sem_dados_bloqueio_e_erro_nao_gravam_e_dizem_o_que_houve(self):
        acesso.plano_referencia(self.NOME)
        t = self.pedido("referencia", "lideranca-de-engenharia")["tarefas"]
        self.gravar_bruto(t[0]["bruto"], self.lida(t[0]["cargo"], t[0]["local"], "sem_dados"))
        self.gravar_bruto(t[1]["bruto"], self.lida(t[1]["cargo"], t[1]["local"], "verificacao"))
        self.gravar_bruto(t[2]["bruto"], {"fonte": "glassdoor", "estado": "ok", "referencias": [{"cargo": "x"}]})
        self.responder("referencia", "lideranca-de-engenharia", [{"id": x["id"], "resultado": "gravado"} for x in t[:3]] + [{"id": t[3]["id"], "resultado": "erro", "detalhe": "não abriu"}])
        r = acesso.processar_referencia(self.NOME)
        self.assertEqual((r["gravadas"], len(r["sem_dados"]), len(r["erros"]), r["bloqueio"]), (0, 1, 2, "verificacao"))
        self.assertNotIn("referencia_salarial", armazem.ler_alvo(self.NOME))
        self.assertEqual(fontes.estado_de("glassdoor")["estado"], "verificacao")

    def test_nova_consulta_substitui_a_do_mesmo_cargo_local_e_regime_e_mantem_as_outras(self):
        antigas = [{"cargo": "Head de Engenharia", "local": "Brasil", "minimo": 1, "maximo": 2, "regime": "clt", "fonte": "Glassdoor", "consultada_em": "2026-01-01", "amostra": 3},
                   {"cargo": "CTO", "local": "Brasil", "minimo": 50000, "maximo": 80000, "regime": "pj", "fonte": "informado pela pessoa", "consultada_em": "2026-01-01", "amostra": 0}]
        gravar = __import__("gravar")
        gravar.gravar_referencia(self.NOME, antigas)
        acesso.plano_referencia(self.NOME)
        t = self.pedido("referencia", "lideranca-de-engenharia")["tarefas"][0]
        self.gravar_bruto(t["bruto"], self.lida("Head de Engenharia", "Brasil", minimo=31000, maximo=44000))
        self.responder("referencia", "lideranca-de-engenharia", [{"id": t["id"], "resultado": "gravado"}])
        acesso.processar_referencia(self.NOME)
        refs = armazem.ler_alvo(self.NOME)["referencia_salarial"]
        self.assertEqual([(x["cargo"], x["minimo"]) for x in refs], [("CTO", 50000), ("Head de Engenharia", 31000)])


class TestVagaManual(Base):
    def test_vaga_manual_sem_texto_nao_entra_na_leitura_e_com_texto_espera_avaliacao(self):
        armazem.gravar_vaga(apoio.vaga("manual-aaa", fonte="manual", id_fonte="aaa"))
        armazem.gravar_vaga(apoio.vaga("manual-bbb", fonte="manual", id_fonte="bbb", lida_em="2026-12-20", descricao_arquivo="vagas/manual-bbb.md"))
        self.assertEqual(acesso.plano_leitura(), {"pedidos": [], "adiadas": 0})
        self.assertEqual(acesso.pendentes(), {"a_ler": [], "a_avaliar": [{"id": "manual-bbb", "fonte": "manual", "titulo": "Head de Engenharia", "empresa": "Empresa A"}]})


class TestLinhaDeComando(Base):
    def test_comandos(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(acesso.main(["plano-busca"]), 0)
            self.assertEqual(acesso.main(["pendentes"]), 0)
            self.assertEqual(acesso.main(["plano-leitura"]), 0)
        linhas = [json.loads(x) for x in saida.getvalue().strip().splitlines()]
        self.assertEqual(linhas[0]["pedidos"][0]["tarefas"], 4)
        self.assertEqual(linhas[1], {"a_ler": [], "a_avaliar": []})
        self.assertEqual(linhas[2], {"pedidos": [], "adiadas": 0})


if __name__ == "__main__":
    unittest.main()
