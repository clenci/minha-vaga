import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import exemplos  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
# Palavras que um leigo não precisa ler: o README do produto fala de uso, não de programação.
JARGAO = ("git", "commit", "clone", "clonar", "fork", "repositório", "terminal", "script", "branch", "pull", "push", "json")


class TestExemplos(unittest.TestCase):
    def test_toda_cena_vira_pagina_com_a_tela_real_e_sem_marcador_sobrando(self):
        for nome, tela, fala, resposta in exemplos.CENAS:
            with self.subTest(cena=nome):
                pagina = exemplos.pagina(nome, tela, fala, resposta, RAIZ)
                self.assertNotRegex(pagina, r"@[A-Z]+@")
                self.assertIn('<h2 class="sr-only">', pagina)
                self.assertIn(fala, pagina)

    def test_as_imagens_so_usam_dados_ficticios(self):
        for _, tela, _, _ in exemplos.CENAS:
            texto = str(exemplos.entrada(tela, RAIZ))
            with self.subTest(tela=tela):
                self.assertNotRegex(texto, r"@\w+\.\w+")  # e-mail
                self.assertNotRegex(texto, r"\(\d{2}\)\s?\d{4,5}-\d{4}")  # telefone
                for empresa in re.findall(r"Empresa \w", texto):
                    self.assertRegex(empresa, r"Empresa [A-Z]$")

    def test_a_imagem_do_lote_nao_fica_enorme(self):
        self.assertLessEqual(len(exemplos.entrada("lote", RAIZ)["vagas"]), exemplos.VAGAS_DO_LOTE_NA_IMAGEM)

    def test_gerar_so_html_grava_uma_pagina_por_cena(self):
        with tempfile.TemporaryDirectory() as pasta:
            feitas = exemplos.gerar(pasta, so_html=True, raiz=RAIZ)
            self.assertEqual(len(feitas), len(exemplos.CENAS))
            self.assertTrue(all(Path(f).is_file() for f in feitas))


class TestReadme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = (RAIZ / "README.md").read_text(encoding="utf-8")

    def test_toda_imagem_citada_existe_e_toda_cena_esta_no_readme(self):
        citadas = set(re.findall(r'src="(docs/imagens/[^"]+\.png)"', self.texto))
        self.assertTrue(citadas)
        for caminho in citadas:
            self.assertTrue((RAIZ / caminho).is_file(), caminho)
        for nome, *_ in exemplos.CENAS:
            self.assertIn(f"docs/imagens/{nome}.png", citadas)

    def test_toda_imagem_tem_texto_alternativo(self):
        for tag in re.findall(r"<img [^>]+>", self.texto):
            self.assertRegex(tag, r'alt="[^"]{10,}"')

    def test_o_readme_do_usuario_nao_fala_de_programacao(self):
        sem_codigo = re.sub(r"https?://\S+|`[^`]*`|<img [^>]+>", "", self.texto)
        for palavra in JARGAO:
            with self.subTest(palavra=palavra):
                self.assertIsNone(re.search(rf"\b{palavra}\b", sem_codigo, re.I))

    def test_o_readme_tem_o_aviso_dos_termos_e_a_privacidade_e_aponta_o_tecnico(self):
        for trecho in ("Termos de uso dos sites", "Privacidade", "DEVELOPERS.md", "Download ZIP", "/minha-vaga ambiente"):
            self.assertIn(trecho, self.texto)
        self.assertTrue((RAIZ / "DEVELOPERS.md").is_file())

    def test_os_comandos_do_readme_existem_na_skill(self):
        skill = (RAIZ / ".claude" / "skills" / "minha-vaga" / "SKILL.md").read_text(encoding="utf-8")
        for argumento in re.findall(r"`/minha-vaga (\w+)`", self.texto):
            self.assertIn(f"| `{argumento}` |", skill)


    def test_o_readme_traz_o_pedido_pronto_para_colar(self):
        self.assertIn("Instalar com um pedido só", self.texto)
        bloco = re.search(r"```text\n(.*?)```", self.texto, re.S)
        self.assertIsNotNone(bloco)
        self.assertIn("https://github.com/clenci/minha-vaga", bloco.group(1))
        self.assertIn("antes de instalar qualquer coisa, me pergunte", bloco.group(1))


class TestExemplosDeNivelAcessivel(unittest.TestCase):
    """As imagens mostram cargos e salários de quem provavelmente vai usar: desenvolvedor sênior, não executivo."""

    def texto(self, tela):
        return str(exemplos.entrada(tela, RAIZ))

    def test_nenhum_cargo_executivo_nas_imagens(self):
        for _, tela, _, _ in exemplos.CENAS:
            with self.subTest(tela=tela):
                self.assertNotRegex(self.texto(tela), r"Head|Diretor|Gerente|Principal|Arquiteto|VP")

    def test_salarios_das_imagens_ficam_abaixo_de_25_mil(self):
        for _, tela, _, _ in exemplos.CENAS:
            for numero in re.findall(r"R\$ (\d+)(?:\.\d{3}| mil)", self.texto(tela)):
                with self.subTest(tela=tela, valor=numero):
                    self.assertLessEqual(int(numero), 25)
        pretensao = exemplos.entrada("pretensao", RAIZ)
        self.assertLessEqual(max(v["valor"] for v in pretensao["valores"]), 25000)

    def test_o_texto_da_pretensao_nao_repete_alvo_salarial_do_alvo(self):
        self.assertNotIn("alvo salarial do", self.texto("pretensao"))
        for _, tela, _, resposta in exemplos.CENAS:
            self.assertNotIn("alvo salarial do", resposta)


class TestDevelopers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = (RAIZ / "DEVELOPERS.md").read_text(encoding="utf-8")

    def test_diagramas_sao_imagens_que_existem_e_nao_mermaid(self):
        self.assertNotIn("mermaid", self.texto)
        citados = re.findall(r"\]\((docs/diagramas/[^)]+\.png)\)", self.texto)
        self.assertEqual(len(citados), 2)
        for caminho in citados:
            self.assertTrue((RAIZ / caminho).is_file(), caminho)

    def test_nao_tem_secao_do_que_falta_verificar(self):
        self.assertNotRegex(self.texto, r"(?im)^#+ .*falta verificar")

    def test_numeracao_das_secoes_e_continua(self):
        numeros = [int(n) for n in re.findall(r"(?m)^## (\d+)\.", self.texto)]
        self.assertEqual(numeros, list(range(1, len(numeros) + 1)))


if __name__ == "__main__":
    unittest.main()
