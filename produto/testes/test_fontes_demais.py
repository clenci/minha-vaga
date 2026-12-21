import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import contrato  # noqa: E402
import fontes  # noqa: E402
import leitura  # noqa: E402
import playbook  # noqa: E402


def amostra(fonte, nome):
    return (fontes.PASTA / fonte / "amostras" / nome).read_text(encoding="utf-8")


class TestCatalogoEPlaybooks(unittest.TestCase):
    def test_toda_fonte_do_catalogo_tem_playbook_que_passa_na_conferencia(self):
        r = playbook.conferir()
        self.assertEqual(set(r), {f["id"] for f in fontes.catalogo()})
        self.assertEqual({k: v for k, v in r.items() if v}, {})

    def test_fonte_sem_extrator_declara_a_leitura_assistida(self):
        for f in fontes.catalogo():
            texto = (fontes.PASTA / f["id"] / "playbook.md").read_text(encoding="utf-8")
            if not (fontes.PASTA / f["id"] / "extrator.py").is_file():
                self.assertIn("Leitura assistida", texto, f["id"])

    def test_extrator_so_existe_com_amostras_e_vice_versa(self):
        for f in fontes.catalogo():
            pasta = fontes.PASTA / f["id"]
            if (pasta / "extrator.py").is_file():
                self.assertTrue(list((pasta / "amostras").glob("*.txt")), f["id"])

    def test_todo_extrator_segue_a_interface_comum(self):
        for f in fontes.catalogo():
            if (fontes.PASTA / f["id"] / "extrator.py").is_file():
                e = leitura.extrator(f["id"])
                for nome in ("bloqueio", "vaga"):
                    self.assertTrue(callable(getattr(e, nome, None)), f"{f['id']}.{nome}")

    def test_fontes_nao_verificadas_dizem_que_nao_foram_testadas(self):
        for id_ in ("jobgether", "vagas-com"):
            self.assertIn("não verificada", (fontes.PASTA / id_ / "playbook.md").read_text(encoding="utf-8"), id_)

    def test_so_o_linkedin_documenta_o_perfil(self):
        for f in fontes.catalogo():
            if f["id"] != "linkedin":
                self.assertNotIn("ler_perfil_linkedin", (fontes.PASTA / f["id"] / "playbook.md").read_text(encoding="utf-8"), f["id"])


class TestMichaelPage(unittest.TestCase):
    E = leitura.extrator("michael-page")

    def test_vaga_com_home_office_no_topo(self):
        r = self.E.vaga(amostra("michael-page", "vaga.txt"))
        self.assertEqual(r["estado"], "ok")
        self.assertEqual(r["metadados"], {"titulo": "Diretor de Tecnologia", "empresa": "Empresa anônima (Michael Page)", "local": "São Paulo",
                                          "modalidade": "remoto", "dias_presenciais": None, "publicada": "atualizada em 12/12/2026", "salario": None,
                                          "candidaturas_na_fonte": None})

    def test_descricao_vai_de_sobre_nosso_cliente_ate_o_fim_da_oferta(self):
        d = self.E.vaga(amostra("michael-page", "vaga.txt"))["descricao"]
        self.assertTrue(d.startswith("Sobre nosso cliente"))
        self.assertTrue(d.endswith("compatível com o mercado."))
        self.assertIn("COMPETÊNCIAS INTERPESSOAIS", d)
        for fora in ("Contato", "Consultor Fictício", "JN-122026", "Empregos Similares", "Gerente de Dados", "Salvar Vaga"):
            self.assertNotIn(fora, d)

    def test_modalidade_vem_do_resumo_quando_nao_ha_home_office(self):
        self.assertEqual(self.E.vaga(amostra("michael-page", "vaga-hibrida-no-resumo.txt"))["metadados"]["modalidade"], "hibrido")

    def test_so_o_cabecalho_e_pagina_vazia(self):
        self.assertEqual(self.E.vaga(amostra("michael-page", "vaga-so-cabecalho.txt")), {"estado": "carregando"})
        self.assertEqual(self.E.vaga(""), {"estado": "fora_do_ar"})

    def test_listagem_filtra_pelo_titulo_e_na_duvida_mantem(self):
        r = self.E.lista(amostra("michael-page", "lista.txt"), ["Head de Engenharia", "Diretor de Tecnologia"])
        self.assertEqual([c["titulo"] for c in r["candidatas"]], ["Diretor de Tecnologia", "Gerente de Engenharia", "Engenheiro de Software Sênior"])
        self.assertEqual((r["vistas"], r["candidatas"][0]["id_fonte"]), (4, "jn-122026-1234567"))
        self.assertTrue(r["candidatas"][0]["url"].startswith("https://www.michaelpage.com.br/job-detail/diretor-de-tecnologia/ref/"))

    def test_sem_termos_a_listagem_traz_tudo_sem_repetir(self):
        self.assertEqual(len(self.E.lista(amostra("michael-page", "lista.txt"))["candidatas"]), 4)

    def test_listagem_sem_links_e_quebrada(self):
        self.assertEqual(self.E.lista(amostra("michael-page", "lista-vazia.txt"))["bloqueio"], "quebrada")

    def test_resposta_valida_no_contrato(self):
        saida = Path(__import__("tempfile").mkdtemp()) / "d.md"
        r = leitura.ler_vaga("michael-page", "jn-122026-1234567", amostra("michael-page", "vaga.txt"), str(saida))
        contrato.validar_saida("ler_vaga", r)
        r = leitura.ler_lista("michael-page", amostra("michael-page", "lista.txt"), ["Diretor"])
        contrato.validar_saida("buscar", r)
        self.assertEqual(len(r["candidatas"]), 1)


class TestIndeed(unittest.TestCase):
    E = leitura.extrator("indeed")

    def test_vaga_remota_com_salario(self):
        r = self.E.vaga(amostra("indeed", "vaga.txt"))
        self.assertEqual(r["metadados"], {"titulo": "Gerente de Plataforma", "empresa": "Empresa B", "local": "São Paulo, SP", "modalidade": "remoto",
                                          "dias_presenciais": None, "publicada": None, "salario": "R$ 30.000 - R$ 38.000 por mês", "candidaturas_na_fonte": None})
        self.assertTrue(r["descricao"].startswith("Gerenciar a plataforma"))
        self.assertNotIn("Denunciar", r["descricao"])
        self.assertNotIn("Outra vaga qualquer", r["descricao"])

    def test_sem_salario_e_sem_modalidade(self):
        m = self.E.vaga(amostra("indeed", "vaga-sem-salario.txt"))["metadados"]
        self.assertEqual((m["salario"], m["modalidade"], m["local"]), (None, "nao_informada", "Campinas, SP"))

    def test_verificacao_e_vaga_fora_do_ar(self):
        self.assertEqual(self.E.vaga(amostra("indeed", "vaga-verificacao.txt")), {"estado": "bloqueio", "bloqueio": "verificacao"})
        self.assertEqual(self.E.vaga(amostra("indeed", "vaga-fora-do-ar.txt")), {"estado": "fora_do_ar"})

    def test_o_indeed_ainda_nao_lista_pelo_extrator(self):
        self.assertFalse(hasattr(self.E, "lista"))
        with self.assertRaises(leitura.ErroLeitura):
            leitura.ler_lista("indeed", "")


if __name__ == "__main__":
    unittest.main()
