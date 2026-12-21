import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import ambiente  # noqa: E402
import renderizar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


class TestAmbiente(apoio.BaseDados):
    def verificar(self, sistema="windows", chrome="C:/chrome.exe", git="C:/git.exe", navegador=True, raiz=RAIZ):
        achar_navegador = mock.Mock(return_value="x") if navegador else mock.Mock(side_effect=ambiente.cv.ErroCV("nada"))
        with mock.patch.object(ambiente, "plataforma", return_value=sistema), \
                mock.patch.object(ambiente, "achar_chrome", return_value=chrome), \
                mock.patch.object(ambiente.shutil, "which", return_value=git), \
                mock.patch.object(ambiente.cv, "achar_navegador", achar_navegador):
            return ambiente.verificar(raiz)

    def por_id(self, resultado):
        return {i["id"]: i for i in resultado["itens"]}

    def test_ambiente_completo_so_pede_confirmar_a_extensao(self):
        r = self.verificar()
        self.assertTrue(r["pronto"])
        self.assertEqual((r["faltam"], r["a_confirmar"]), ([], ["claude-in-chrome"]))
        self.assertEqual(ambiente.tela(r)["resumo"], {"rotulo": "Falta confirmar o Claude in Chrome", "papel": "neutro"})

    def test_sem_chrome_e_obrigatorio_e_traz_o_comando_de_instalar(self):
        r = self.verificar(chrome=None)
        chrome = self.por_id(r)["chrome"]
        self.assertFalse(r["pronto"])
        self.assertEqual((chrome["estado"], chrome["papel"]), ("faltando", "erro"))
        self.assertIn("Google.Chrome", chrome["comando"])
        self.assertEqual(ambiente.tela(r)["resumo"]["papel"], "erro")

    def test_sem_chrome_a_extensao_espera_o_chrome(self):
        r = self.verificar(chrome=None)
        extensao = self.por_id(r)["claude-in-chrome"]
        self.assertEqual((extensao["estado"], extensao["situacao"], extensao["papel"]), ("depois", "Depois do Chrome", "neutro"))
        self.assertEqual(r["a_confirmar"], [])
        linhas = ambiente.tela(r)["precisam_de_voce"]["linhas"]
        self.assertEqual(len(linhas), 1)
        self.assertTrue(linhas[0].startswith("Google Chrome"))

    def test_sem_git_e_so_um_ajuste_opcional(self):
        r = self.verificar(git=None)
        item = self.por_id(r)["atualizacoes"]
        self.assertTrue(r["pronto"])
        self.assertEqual((item["papel"], item["obrigatorio"]), ("atencao", False))
        self.assertIn("Git.Git", item["comando"])
        self.assertEqual(ambiente.tela(r)["resumo"]["rotulo"], "Pronto para usar, com um ajuste opcional")

    def test_copia_sem_repositorio_nao_se_atualiza_e_nao_oferece_instalar(self):
        sem_repositorio = Path(self.pasta) / "copia"
        sem_repositorio.mkdir()
        item = self.por_id(self.verificar(raiz=sem_repositorio))["atualizacoes"]
        self.assertEqual(item["estado"], "faltando")
        self.assertNotIn("comando", item)

    def test_no_mac_os_comandos_usam_o_brew(self):
        r = self.verificar(sistema="mac", chrome=None, git=None)
        self.assertEqual(self.por_id(r)["chrome"]["comando"], "brew install --cask google-chrome")
        self.assertEqual(self.por_id(r)["atualizacoes"]["comando"], "brew install git")

    def test_linux_e_wsl_nao_sao_suportados(self):
        with mock.patch.object(ambiente, "dentro_do_wsl", return_value=True):
            item = self.por_id(self.verificar(sistema="linux"))["sistema"]
        self.assertEqual((item["estado"], item["papel"]), ("indisponivel", "erro"))
        self.assertFalse(self.verificar(sistema="linux")["pronto"])

    def test_sem_navegador_para_pdf_avisa_sem_bloquear(self):
        item = self.por_id(self.verificar(navegador=False))["pdf"]
        self.assertEqual((item["estado"], item["obrigatorio"]), ("faltando", False))

    def test_verificar_nao_cria_a_pasta_de_dados(self):
        ausente = Path(self.pasta) / "ainda-nao-existe"
        with mock.patch.dict("os.environ", {"MINHA_VAGA_DADOS": str(ausente)}):
            self.verificar()
        self.assertFalse(ausente.exists())

    def test_tela_valida_nos_dois_formatos_e_com_python_antigo(self):
        with mock.patch.object(ambiente.sys, "version_info", SimpleNamespace(major=3, minor=9, micro=1)):
            r = self.verificar()
        self.assertEqual(self.por_id(r)["python"]["papel"], "erro")
        self.assertIn("python", self.por_id(r)["python"]["detalhe"].lower())
        for formato in ("widget", "texto"):
            saida = renderizar.renderizar("ambiente", ambiente.tela(r), formato, "pt-BR", RAIZ)
            self.assertIn("Preparação do ambiente", saida)

    def test_so_comandos_de_instalacao_conhecidos(self):
        for sistema in ambiente.INSTALAR.values():
            for comando in sistema.values():
                self.assertRegex(comando, r"^(winget install --id [\w.]+ -e --source winget --accept-package-agreements --accept-source-agreements|brew install( --cask)? [\w-]+)$")

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(ambiente.main(["verificar"]), 0)
        dados = json.loads(saida.getvalue())
        self.assertIn("pronto", dados)
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(ambiente.main(["verificar", "--formato", "texto"]), 0)
        self.assertIn("Preparação do ambiente", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
