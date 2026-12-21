import io
import json
import re
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import captura  # noqa: E402
import contrato  # noqa: E402
import fontes  # noqa: E402
import leitura  # noqa: E402

AMOSTRAS = fontes.PASTA / "linkedin" / "amostras"
E = leitura.extrator("linkedin")


def amostra(nome):
    return (AMOSTRAS / nome).read_text(encoding="utf-8")


class TestVaga(unittest.TestCase):
    def test_vaga_hibrida_completa(self):
        r = E.vaga(amostra("vaga-hibrida.txt"))
        self.assertEqual(r["estado"], "ok")
        self.assertEqual(r["metadados"], {"titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP", "modalidade": "hibrido",
                                          "dias_presenciais": 2, "publicada": "há 2 semanas", "salario": None, "candidaturas_na_fonte": 32})

    def test_descricao_vai_de_sobre_a_vaga_ate_o_marcador_de_fim(self):
        d = E.vaga(amostra("vaga-hibrida.txt"))["descricao"]
        self.assertTrue(d.startswith("Sobre a posição"))
        self.assertTrue(d.endswith("em São Paulo."))
        for fora in ("… mais", "Benefícios do seu anúncio", "Vale-refeição", "Pessoa Fictícia", "Candidatar-se", "Sobre a empresa"):
            self.assertNotIn(fora, d)
        self.assertIn("\n\nResponsabilidades\n- Definir a estratégia técnica", d)

    def test_sem_modalidade_nem_data_exata_e_com_salario(self):
        m = E.vaga(amostra("vaga-sem-modalidade.txt"))["metadados"]
        self.assertEqual((m["modalidade"], m["dias_presenciais"], m["salario"], m["candidaturas_na_fonte"]),
                         ("nao_informada", None, "R$ 30.000 - R$ 38.000 por mês", 100))
        self.assertEqual((m["local"], m["publicada"]), ("Brasil", "há 5 dias"))

    def test_descricao_cortada_no_meio_da_frase_e_incompleta(self):
        r = E.vaga(amostra("vaga-cortada.txt"))
        self.assertEqual((r["estado"], r["metadados"]["modalidade"]), ("incompleta", "remoto"))

    def test_so_o_cabecalho_pede_nova_leitura(self):
        self.assertEqual(E.vaga(amostra("vaga-so-cabecalho.txt")), {"estado": "carregando"})

    def test_vaga_fora_do_ar_ou_que_nao_aceita_candidaturas(self):
        self.assertEqual(E.vaga(amostra("vaga-fora-do-ar.txt")), {"estado": "fora_do_ar"})
        self.assertEqual(E.vaga(amostra("vaga-encerrada.txt")), {"estado": "fora_do_ar"})
        self.assertEqual(E.vaga(""), {"estado": "fora_do_ar"})

    def test_login_e_verificacao(self):
        self.assertEqual(E.vaga(amostra("vaga-login.txt")), {"estado": "bloqueio", "bloqueio": "login_necessario"})
        self.assertEqual(E.vaga(amostra("vaga-verificacao.txt")), {"estado": "bloqueio", "bloqueio": "verificacao"})

    def test_titulo_com_remoto_nao_vira_modalidade(self):
        texto = amostra("vaga-sem-modalidade.txt").replace("Gerente de Plataforma", "Gerente Remoto de Plataforma")
        self.assertEqual(E.vaga(texto)["metadados"]["modalidade"], "nao_informada")

    def test_dias_presenciais_ambiguos_ficam_vazios(self):
        texto = amostra("vaga-hibrida.txt").replace("híbrido, com 2 dias presenciais por semana", "híbrido, 2 dias presenciais ou 3 dias presenciais")
        self.assertIsNone(E.vaga(texto)["metadados"]["dias_presenciais"])

    def test_dias_presenciais_so_para_vaga_hibrida(self):
        texto = amostra("vaga-hibrida.txt").replace("Híbrido\n", "Remoto\n")
        self.assertIsNone(E.vaga(texto)["metadados"]["dias_presenciais"])


class TestLista(unittest.TestCase):
    def test_cartoes_viram_candidatas_sem_repetir_e_sem_ruido(self):
        r = E.lista(amostra("lista.txt"))
        self.assertEqual([c["id_fonte"] for c in r["candidatas"]], ["4482151173", "4482151174", "4482151175"])
        c = r["candidatas"][0]
        self.assertEqual((c["titulo"], c["empresa"], c["local"], c["url"]), ("Head de Engenharia", "Empresa A", "São Paulo, SP", "https://www.linkedin.com/jobs/view/4482151173/"))
        self.assertEqual(r["candidatas"][1]["local"], "Brasil")
        self.assertEqual(r["vistas"], 4)
        self.assertEqual(r["erros"], ["o cartão 4482151176 não trouxe título e empresa"])

    def test_lista_vazia_legitima_login_e_quebrada(self):
        self.assertEqual(E.lista(amostra("lista-vazia.txt")), {"candidatas": [], "vistas": 0, "erros": []})
        self.assertEqual(E.lista(amostra("lista-login.txt"))["bloqueio"], "login_necessario")
        r = E.lista(amostra("lista-quebrada.txt"))
        self.assertEqual((r["bloqueio"], len(r["erros"])), ("quebrada", 1))

    def test_url_da_busca(self):
        url = E.url_busca({"local": "São Paulo, SP", "modalidade": "hibrido", "periodo_dias": 30}, "Head de Engenharia")
        self.assertEqual(url, "https://www.linkedin.com/jobs/search/?keywords=Head%20de%20Engenharia&location=S%C3%A3o%20Paulo%2C%20SP&f_WT=3&f_TPR=r2592000")
        self.assertTrue(E.url_busca({"local": "Brasil", "modalidade": "remoto", "periodo_dias": 60}, "x", 2).endswith("&f_TPR=r5184000&start=25"))
        self.assertIn("f_WT=2", E.url_busca({"local": "Brasil", "modalidade": "remoto", "periodo_dias": 7}, "x"))
        self.assertIn("f_WT=1", E.url_busca({"local": "Campinas", "modalidade": "presencial", "periodo_dias": 7}, "x"))

    def test_o_endereco_nunca_leva_alerta_nem_filtro_que_grave(self):
        url = E.url_busca({"local": "Brasil", "modalidade": "remoto", "periodo_dias": 30}, "x")
        self.assertEqual(sorted(re.findall(r"[?&](\w+)=", url)), ["f_TPR", "f_WT", "keywords", "location"])


class TestPerfil(unittest.TestCase):
    def setUp(self):
        self.r = E.perfil(amostra("perfil.txt"))
        self.p = self.r["perfil"]

    def test_pessoa_e_experiencias_em_ano_e_mes(self):
        self.assertEqual((self.r["estado"], self.p["nome"], self.p["localidade"]), ("ok", "Nome Sobrenome", "São Paulo, São Paulo, Brasil"))
        self.assertEqual([(e["empresa"], e["cargo"], e["inicio"], e["fim"]) for e in self.p["experiencias"]],
                         [("Empresa A", "Head de Engenharia", "2021-03", None), ("Empresa B", "Gerente de Arquitetura", "2016-01", "2021-02"),
                          ("Empresa C", "Desenvolvedor sênior", "2011-02", "2016-01")])

    def test_descricao_de_cada_vinculo_sem_vazar_para_o_proximo(self):
        d = [e["descricao"] for e in self.p["experiencias"]]
        self.assertEqual(d, ["Liderança de 6 times de engenharia.", "Governança de arquitetura para 12 produtos.", "Desenvolvimento de sistemas de crédito."])

    def test_vinculo_agrupado_pega_a_empresa_do_cabecalho_do_grupo(self):
        self.assertEqual(self.p["experiencias"][2]["empresa"], "Empresa C")

    def test_formacao_competencias_e_idiomas(self):
        self.assertEqual(self.p["formacao"], [{"curso": "Ciência da Computação", "instituicao": "Instituição X", "tipo": "Bacharelado"}])
        self.assertEqual(self.p["competencias"], ["Arquitetura de software", "Gestão de líderes"])
        self.assertEqual(self.p["idiomas"][1], {"idioma": "Inglês", "nivel": "Fluência profissional completa"})

    def test_ano_sem_mes_vira_aviso_e_nao_chute(self):
        self.assertEqual(self.p["avisos"], ["Formação Ciência da Computação: só o ano de conclusão (2010), sem o mês"])
        self.assertNotIn("conclusao", self.p["formacao"][0])

    def test_experiencia_ilegivel_deixa_o_perfil_incompleto(self):
        texto = amostra("perfil.txt").replace("mar. de 2021 - o momento", "2021 - o momento")
        r = E.perfil(texto)
        self.assertEqual(r["estado"], "incompleto")
        self.assertTrue(any(a.startswith("Experiência") for a in r["perfil"]["avisos"]))
        self.assertEqual(len(r["perfil"]["experiencias"]), 2)

    def test_login_e_pagina_vazia(self):
        self.assertEqual(E.perfil(amostra("vaga-login.txt")), {"estado": "login_necessario"})
        self.assertEqual(E.perfil(""), {"estado": "quebrada"})


class TestLeitura(apoio.BaseDados):
    def bruto(self, nome):
        arquivo = Path(self.pasta) / "bruto.txt"
        arquivo.write_text(amostra(nome), encoding="utf-8")
        return str(arquivo)

    def test_vaga_grava_a_descricao_e_valida_a_resposta(self):
        saida = Path(self.pasta) / "vagas" / "x.md"
        r = leitura.ler_vaga("linkedin", "4482151173", amostra("vaga-hibrida.txt"), str(saida))
        self.assertEqual((r["estado"], r["metadados"]["modalidade"]), ("ok", "hibrido"))
        self.assertTrue(saida.read_text(encoding="utf-8").startswith("Sobre a posição"))
        contrato.validar_saida("ler_vaga", r)

    def test_carregando_pede_nova_leitura_e_na_ultima_tentativa_vira_fora_do_ar(self):
        saida = Path(self.pasta) / "x.md"
        self.assertEqual(leitura.ler_vaga("linkedin", "1", amostra("vaga-so-cabecalho.txt"), str(saida)), {"estado": "carregando", "tentar_de_novo": True})
        r = leitura.ler_vaga("linkedin", "1", amostra("vaga-so-cabecalho.txt"), str(saida), True)
        self.assertEqual(r["estado"], "fora_do_ar")
        self.assertFalse(saida.exists())

    def test_bloqueio_nao_grava_descricao(self):
        saida = Path(self.pasta) / "x.md"
        r = leitura.ler_vaga("linkedin", "1", amostra("vaga-verificacao.txt"), str(saida))
        self.assertEqual((r["estado"], r["bloqueio"]), ("bloqueio", "verificacao"))
        self.assertFalse(saida.exists())

    def test_lista_vira_resposta_de_buscar(self):
        r = leitura.ler_lista("linkedin", amostra("lista.txt"))
        self.assertEqual((r["fonte"], r["resultado"], len(r["candidatas"])), ("linkedin", "completo", 3))
        r = leitura.ler_lista("linkedin", amostra("lista-login.txt"))
        self.assertEqual((r["resultado"], r["bloqueio"]), ("bloqueio", "login_necessario"))

    def test_fonte_sem_extrator_e_fonte_fora_do_catalogo(self):
        with self.assertRaises(leitura.ErroLeitura):
            leitura.extrator("jobgether")
        with self.assertRaises(fontes.ErroFontes):
            leitura.extrator("monster")

    def test_ponta_a_ponta_da_lista_a_vaga_lida(self):
        armazem.gravar_config(apoio.config())
        armazem.gravar_alvo(apoio.alvo())
        busca = leitura.ler_lista("linkedin", amostra("lista.txt"))
        r = captura.receber_busca(busca)
        self.assertEqual(len(r["novas"]), 3)
        id_ = "linkedin-4482151173"
        entrada = captura.entrada_de_leitura(id_)
        resposta = leitura.ler_vaga("linkedin", "4482151173", amostra("vaga-hibrida.txt"), entrada["arquivo_saida"])
        resultado = captura.receber_leitura(id_, resposta)
        v = armazem.ler_vaga(id_)
        self.assertEqual((resultado["leitura"], resultado["filtro"]["resultado"], v["modalidade"], v["dias_presenciais"]), ("lida", "segue", "hibrido", 2))
        self.assertTrue(armazem.caminho(v["descricao_arquivo"]).read_text(encoding="utf-8").startswith("Sobre a posição"))

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(leitura.main(["lista", "--fonte", "linkedin", "--bruto", self.bruto("lista.txt")]), 0)
            self.assertEqual(leitura.main(["busca-url", "--fonte", "linkedin", "--consulta",
                                           json.dumps({"local": "Brasil", "modalidade": "remoto", "periodo_dias": 30}), "--termo", "Head"]), 0)
        linhas = saida.getvalue().strip().splitlines()
        self.assertEqual(len(json.loads(linhas[0])["candidatas"]), 3)
        self.assertTrue(json.loads(linhas[1])["url"].startswith("https://www.linkedin.com/jobs/search/?keywords=Head"))


class TestSegurancaDoJavaScript(unittest.TestCase):
    """O script que roda na página só lê: nada de clique, envio, rede ou armazenamento."""

    def test_nenhum_script_de_fonte_clica_ou_grava(self):
        proibidos = ("click(", "submit(", "fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "document.cookie", "dispatchEvent",
                     "window.open", "location.href", "form.", ".value =", "sendBeacon")
        scripts = list(fontes.PASTA.rglob("*.js"))
        self.assertTrue(scripts)
        for s in scripts:
            codigo = "\n".join(l for l in s.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("//"))
            for p in proibidos:
                self.assertNotIn(p, codigo, f"{s.name}: {p}")


if __name__ == "__main__":
    unittest.main()
