import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import estados  # noqa: E402
import fila  # noqa: E402
import renderizar  # noqa: E402
import resumo  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"


def avaliada(id_, nota=4, avaliada_em="2026-12-18", **m):
    dados = {"estado": "avaliada", "lida_em": "2026-12-17", "avaliada_em": avaliada_em, "avaliacao": apoio.avaliacao(nota), **m}
    return apoio.vaga(id_, **dados)


def enviada(id_, empresa, enviada_em, estado="aberta", respostas=None, **m):
    armazem.gravar_vaga(apoio.vaga(id_, titulo=f"Cargo {empresa}", empresa=empresa, estado="enviada"))
    armazem.gravar_candidatura(apoio.candidatura(id_, enviada_em=enviada_em, estado=estado, respostas=respostas or [], **m))


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(onboarding={"etapa": 6, "concluido_em": "2026-12-01"}))
        armazem.gravar_alvo(apoio.alvo())


class TestProximaAcao(Base):
    def acao(self):
        return resumo.proxima_acao()["id"]

    def test_sem_dados_o_primeiro_passo_e_o_onboarding(self):
        import os
        os.environ["MINHA_VAGA_DADOS"] = str(Path(self.pasta) / "vazia")
        self.assertEqual(resumo.proxima_acao()["id"], "onboarding")

    def test_onboarding_incompleto(self):
        armazem.gravar_config(apoio.config(onboarding={"etapa": 3, "concluido_em": None}))
        a = resumo.proxima_acao()
        self.assertEqual((a["id"], a["titulo"], a["detalhe"]), ("onboarding", "Continuar o onboarding, etapa 3 de 6", "Faltam 4 etapas."))

    def test_ordem_das_prioridades(self):
        self.assertEqual(self.acao(), "buscar")
        enviada("x-1", "Empresa A", "2026-11-01")
        self.assertEqual(self.acao(), "encerrar")
        armazem.gravar_candidatura(apoio.candidatura("x-1", enviada_em="2026-12-01"))
        self.assertEqual(self.acao(), "acompanhar")
        armazem.gravar_vaga(avaliada("a-1"))
        self.assertEqual(self.acao(), "decidir")
        armazem.gravar_vaga(apoio.vaga("a-2", estado="candidatar", decidida_em="2026-12-19", empresa="Empresa B"))
        self.assertEqual(resumo.proxima_acao()["frase"], "preparar Empresa B")
        armazem.gravar_vaga(apoio.vaga("a-3", estado="preparada", empresa="Empresa C", decidida_em="2026-12-19"))
        a = resumo.proxima_acao()
        self.assertEqual((a["id"], a["frase"]), ("enviar", "enviei a da Empresa C"))

    def test_decidir_no_singular_e_no_plural_com_a_mais_antiga(self):
        armazem.gravar_vaga(avaliada("a-1", avaliada_em="2026-12-20"))
        a = resumo.proxima_acao()
        self.assertEqual((a["titulo"], a["detalhe"]), ("Decidir a vaga avaliada", "A mais antiga entrou hoje."))
        armazem.gravar_vaga(avaliada("a-2", avaliada_em="2026-12-17"))
        a = resumo.proxima_acao()
        self.assertEqual((a["titulo"], a["detalhe"]), ("Decidir as 2 vagas avaliadas", "A mais antiga espera há 3 dias."))

    def test_buscar_diz_quando_foi_a_ultima(self):
        self.assertEqual(resumo.proxima_acao()["detalhe"], "Ainda não houve busca.")
        self.agora("2026-12-18")
        armazem.anexar_evento("busca", "sistema", "busca-linkedin-1", detalhe="25 vistas")
        self.agora("2026-12-20")
        self.assertEqual(resumo.proxima_acao()["detalhe"], "A última busca foi há 2 dias.")
        self.assertEqual(resumo.ultima_busca(), 2)

    def test_texto_da_acao_para_o_proximo(self):
        self.assertEqual(resumo.texto_da_acao({"titulo": "Buscar vagas novas"}), "buscar vagas novas.")


class TestRetomada(Base):
    def cenario(self):
        for n, dia in enumerate((17, 18, 18, 19, 19, 19, 20, 20), 1):
            armazem.gravar_vaga(avaliada(f"a-{n}", 4, f"2026-12-{dia:02d}"))
        enviada("c-a", "Empresa A", "2026-12-08")
        enviada("c-b", "Empresa B", "2026-11-28")
        enviada("c-c", "Empresa C", "2026-11-15")
        enviada("c-d", "Empresa D", "2026-12-02", "avancou", [{"data": "2026-12-12", "tipo": "avanco", "nota": "entrevista"}])
        enviada("c-e", "Empresa E", "2026-12-16")
        self.agora("2026-12-18")
        armazem.anexar_evento("busca", "sistema", "busca-1")
        self.agora("2026-12-20")

    def test_metricas_acao_e_candidaturas(self):
        self.cenario()
        tela = resumo.montar_tela_retomada()
        self.assertEqual([(m["rotulo"], m["valor"]) for m in tela["metricas"]],
                         [("A decidir", "8"), ("Candidaturas abertas", "5"), ("Pedem atenção", "2"), ("Última busca", "há 2 dias")])
        self.assertTrue(tela["metricas"][2]["destaque"])
        self.assertEqual(tela["proxima_acao"], {"titulo": "Decidir as 8 vagas avaliadas", "detalhe": "A mais antiga espera há 3 dias.", "frase": "tenho vagas para decidir?"})
        self.assertEqual([l["empresa"] for l in tela["candidaturas"]["linhas"]], ["Empresa C", "Empresa B", "Empresa D", "Empresa A", "Empresa E"])
        self.assertEqual(tela["avisos"][0]["titulo"], "2 candidaturas esfriaram")
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("retomada", tela, formato, "pt-BR"))

    def test_sem_avisos_e_sem_candidaturas(self):
        tela = resumo.montar_tela_retomada()
        self.assertNotIn("avisos", tela)
        self.assertNotIn("candidaturas", tela)
        self.assertEqual(tela["metricas"][3]["valor"], "nunca")
        self.assertNotIn("destaque", tela["metricas"][2])

    def test_retomar_expira_e_avisa_so_neste_momento(self):
        armazem.gravar_vaga(avaliada("a-1", avaliada_em="2026-12-16"))   # 4 dias: ainda vale
        armazem.gravar_vaga(avaliada("a-2", avaliada_em="2026-12-12", titulo="Cargo velho", empresa="Empresa V"))  # 8 dias
        self.assertNotIn("avisos", resumo.montar_tela_retomada())      # a tela sozinha não expira nada nem avisa antes
        saida = io.StringIO()
        with redirect_stdout(saida):
            resumo.retomar("json")
        tela = json.loads(saida.getvalue())
        self.assertEqual(tela["avisos"][0]["titulo"], "1 vaga expirou")
        self.assertEqual(tela["avisos"][0]["linhas"], ["Cargo velho · Empresa V (8 dias na fila)"])
        self.assertEqual(tela["metricas"][0]["valor"], "1")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "expirada")
        saida = io.StringIO()
        with redirect_stdout(saida):
            resumo.retomar("json")
        self.assertNotIn("avisos", json.loads(saida.getvalue()))   # só avisa uma vez

    def test_primeira_vez_mostra_o_estado_inicial(self):
        import os
        os.environ["MINHA_VAGA_DADOS"] = str(Path(self.pasta) / "vazia")
        saida = io.StringIO()
        with redirect_stdout(saida):
            resumo.retomar("texto")
        self.assertIn("Vamos definir o que você procura", saida.getvalue())

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(resumo.main(["proxima"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["id"], "buscar")


if __name__ == "__main__":
    unittest.main()
