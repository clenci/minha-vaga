import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import cadastro  # noqa: E402
import renderizar  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"


def fixture(tela):
    return json.loads((PASTA_TELAS / tela / "entrada.json").read_text(encoding="utf-8"))


def cv_base(alvo):
    return {"versao_formato": 1, "alvo": alvo, "idioma": "pt-BR", "titulo": "t", "resumo": "r", "experiencias": [{"experiencia_id": "e1"}], "gerado_em": "2026-12-20"}


class TestAlvos(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(pretensao={"regime": "clt", "escopo_piso": "geral", "escopo_alvo": "por_alvo",
                                                      "piso_mensal": 28000, "alvo_mensal": None}))
        armazem.gravar_alvo(apoio.alvo(
            formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None},
                      {"local": "São Paulo", "modalidade": "hibrido", "dias_presenciais_max": 2}],
            cargos=["Head de Engenharia", "Gerente de Engenharia", "Diretor de Tecnologia"],
            exclusoes={"empresas": ["Empresa X"], "termos_titulo": ["estágio", "júnior"]},
            preferencias={"termos": ["plataforma", "modernização"], "porte": ["grande"], "setor": ["serviços financeiros", "varejo"]},
            pretensao={"piso_mensal": None, "alvo_mensal": 35000}, cv_base="cv/lideranca/base.json"))
        armazem.gravar_alvo(apoio.alvo(
            "Arquitetura", cargos=["Arquiteto Principal", "Arquiteto de Soluções"], nivel="Principal",
            formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}], regimes=["pj"],
            preferencias={"termos": ["arquitetura corporativa", "governança"], "porte": ["medio", "grande"]},
            pretensao={"piso_mensal": None, "alvo_mensal": 32000}, cv_base="cv/arquitetura/base.json"))
        for pasta in ("lideranca", "arquitetura"):
            armazem.gravar_json(armazem.caminho("cv", pasta, "base.json"), "cv_base", cv_base(pasta))

    def test_tela_igual_a_amostra_aprovada(self):
        self.assertEqual(cadastro.montar_tela_alvos(), fixture("alvos"))

    def test_renderiza(self):
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("alvos", cadastro.montar_tela_alvos(), formato, "pt-BR"))

    def test_cv_base_pendente(self):
        armazem.caminho("cv", "arquitetura", "base.json").unlink()
        bloco = cadastro.montar_tela_alvos()["alvos"][0]
        self.assertEqual(bloco["cv_base"], {"rotulo": "CV base ainda não aprovado", "papel": "atencao"})

    def test_piso_por_alvo_aparece_no_alvo_e_nao_no_geral(self):
        armazem.gravar_config(apoio.config(pretensao={"regime": "pj", "escopo_piso": "por_alvo", "escopo_alvo": "por_alvo",
                                                      "piso_mensal": None, "alvo_mensal": None}))
        alvo = armazem.ler_alvo("Arquitetura")
        alvo["pretensao"]["piso_mensal"] = 40000
        armazem.gravar_alvo(alvo)
        tela = cadastro.montar_tela_alvos()
        self.assertEqual([g["rotulo"] for g in tela["gerais"]], ["Período de publicação", "Expiração da fila"])
        linha = [l for l in tela["alvos"][0]["linhas"] if l["rotulo"] == "Piso"][0]
        self.assertEqual(linha["valor"], "R$ 29.650 CLT · R$ 40.000 PJ")

    def test_alvo_desativado_e_sem_blocos_vazios(self):
        alvo = armazem.ler_alvo("Arquitetura")
        alvo["ativo"] = False
        alvo["preferencias"] = {}
        armazem.gravar_alvo(alvo)
        bloco = cadastro.montar_tela_alvos()["alvos"][0]
        self.assertEqual(bloco["nome"], "Arquitetura (desativado)")
        self.assertNotIn("preferencias", bloco)
        self.assertNotIn("Exclusões", [l["rotulo"] for l in bloco["linhas"]])

    def test_sem_alvos(self):
        for a in armazem.listar_alvos():
            armazem.caminho("alvos", armazem.slug(a["nome"]) + ".json").unlink()
        with self.assertRaises(cadastro.ErroDados):
            cadastro.montar_tela_alvos()


class TestOnboarding(apoio.BaseDados):
    def test_etapa_1_igual_a_amostra_aprovada(self):
        self.assertEqual(cadastro.montar_tela_onboarding(armazem.config_padrao()), fixture("onboarding"))

    def test_etapa_do_meio(self):
        config = armazem.config_padrao()
        config["onboarding"]["etapa"] = 3
        tela = cadastro.montar_tela_onboarding(config)
        self.assertEqual([e["estado"] for e in tela["etapas"]], ["feita", "feita", "atual", "proxima", "proxima", "proxima"])
        self.assertEqual([e["estado_rotulo"] for e in tela["etapas"]][:4], ["feita", "feita", "etapa atual", "a fazer"])
        self.assertTrue(tela["progresso"].startswith("Etapa 3 de 6"))
        self.assertNotIn("pergunta", tela)

    def test_pergunta_da_etapa_vem_de_quem_conduz(self):
        config = armazem.config_padrao()
        config["onboarding"]["etapa"] = 2
        pergunta = {"titulo": "t", "texto": "x", "opcoes": [{"nome": "a", "detalhe": "b"}, {"nome": "c", "detalhe": "d"}]}
        self.assertEqual(cadastro.montar_tela_onboarding(config, pergunta)["pergunta"], pergunta)

    def test_concluido(self):
        config = armazem.config_padrao()
        config["onboarding"] = {"etapa": 6, "concluido_em": "2026-12-20"}
        tela = cadastro.montar_tela_onboarding(config)
        self.assertEqual({e["estado"] for e in tela["etapas"]}, {"feita"})
        self.assertIn("seis etapas estão feitas", tela["progresso"])
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("onboarding", tela, formato, "pt-BR"))


FATOS = {"versao_formato": 1, "pessoa": {"nome": "Nome Sobrenome", "localidade": "São Paulo, SP", "email": "nome@exemplo.com", "linkedin": "linkedin.com/in/exemplo"},
         "experiencias": [
             {"id": "e1", "empresa": "Empresa A", "cargo": "Head de Engenharia", "inicio": "2021-03", "fim": None,
              "resumo": "Liderança de 6 times de engenharia em uma plataforma de pagamentos.",
              "resultados": ["Redução do tempo de entrega de 6 semanas para 2.", "Migração de 40 serviços para a nova plataforma."]},
             {"id": "e2", "empresa": "Empresa B", "cargo": "Gerente de Arquitetura", "inicio": "2016-01",
              "resumo": "Governança de arquitetura para 12 produtos.", "resultados": ["Padrões de integração adotados por 9 equipes."]},
             {"id": "e3", "empresa": "Empresa C", "cargo": "Desenvolvedor sênior", "inicio": "2011-02", "fim": "2016-01",
              "resumo": "Desenvolvimento de sistemas de crédito."}],
         "formacao": [{"tipo": "Bacharelado", "curso": "Ciência da Computação", "instituicao": "Instituição X", "situacao": "concluido", "conclusao": "2010-12"}],
         "idiomas": [{"idioma": "Português", "nivel": "nativo"}, {"idioma": "Inglês", "nivel": "avançado"}],
         "competencias": ["Arquitetura de software", "Gestão de líderes", "Modernização", "Governança"],
         "origem": {"fonte": "linkedin", "lido_em": "2026-12-20"}, "confirmado_em": None}


class TestFatos(apoio.BaseDados):
    def test_tela_igual_a_amostra_aprovada(self):
        armazem.gravar_json(armazem.caminho("fatos.json"), "fatos", FATOS)
        self.assertEqual(cadastro.montar_tela_fatos(), fixture("fatos"))

    def test_renderiza(self):
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("fatos", cadastro.montar_tela_fatos(FATOS), formato, "pt-BR"))

    def test_sem_nada_para_conferir_o_aviso_some(self):
        fatos = json.loads(json.dumps(FATOS))
        fatos["experiencias"][1]["fim"] = "2020-12"
        fatos["experiencias"][2]["resultados"] = ["Entrega de 3 sistemas."]
        tela = cadastro.montar_tela_fatos(fatos)
        self.assertNotIn("aviso", tela)
        self.assertNotIn("alerta", tela["experiencias"]["itens"][2])

    def test_um_item_para_conferir_no_singular(self):
        fatos = json.loads(json.dumps(FATOS))
        fatos["experiencias"][2]["resultados"] = ["Entrega de 3 sistemas."]
        self.assertEqual(cadastro.montar_tela_fatos(fatos)["aviso"]["titulo"], "1 item para conferir")

    def test_fatos_aprovados(self):
        fatos = json.loads(json.dumps(FATOS))
        fatos["confirmado_em"] = "2026-12-20"
        tela = cadastro.montar_tela_fatos(fatos)
        self.assertEqual((tela["titulo"], tela["origem"]), ("Seus fatos", {"rotulo": "Aprovado em 20/12", "papel": "ok"}))

    def test_origem_manual_e_arquivo(self):
        fatos = json.loads(json.dumps(FATOS))
        fatos["origem"] = {"fonte": "manual", "lido_em": "2026-12-20"}
        self.assertEqual(cadastro.montar_tela_fatos(fatos)["origem"]["rotulo"], "Digitado à mão em 20/12")
        fatos["origem"] = {"fonte": "arquivo", "lido_em": "2026-12-20", "tipo": "pdf"}
        self.assertEqual(cadastro.montar_tela_fatos(fatos)["origem"]["rotulo"], "Lido do arquivo em 20/12")

    def test_sem_fatos(self):
        with self.assertRaises(cadastro.ErroDados):
            cadastro.montar_tela_fatos()

    def test_linha_de_comando(self):
        armazem.gravar_json(armazem.caminho("fatos.json"), "fatos", FATOS)
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(cadastro.main(["fatos", "--formato", "texto"]), 0)
        self.assertIn("Rascunho dos seus fatos", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
