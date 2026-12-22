import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import cv  # noqa: E402
import formatar  # noqa: E402

PASTA = Path(__file__).resolve().parent / "cv"
ATUALIZAR = os.environ.get("ATUALIZAR") == "1"

CABECALHOS = {
    "pt-BR": ["Resumo Profissional", "Qualificações Principais", "Experiência Profissional", "Competências",
              "Formação", "Certificações", "Idiomas"],
    "en": ["Professional Summary", "Key Qualifications", "Professional Experience", "Skills",
           "Education", "Certifications", "Languages"],
}


def ler(nome):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


def conferir(teste, nome, texto):
    caminho = PASTA / nome
    if ATUALIZAR:
        apoio.regravar_esperado(caminho, texto)
    teste.assertEqual(caminho.read_text(encoding="utf-8"), texto, f"{nome} difere do esperado (ATUALIZAR=1 regrava)")


def modelo(idioma):
    ajuste = ler("ajuste.pt-BR.json") if idioma == "pt-BR" else None
    return cv.montar(ler(f"fatos.{idioma}.json"), ler(f"base.{idioma}.json"), ajuste, idioma)


class TestModelo(unittest.TestCase):
    def test_modelo_montado_igual_ao_esperado(self):
        for idioma in ("pt-BR", "en"):
            conferir(self, f"modelo.{idioma}.json", json.dumps(modelo(idioma), ensure_ascii=False, indent=2) + "\n")

    def test_experiencias_em_ordem_cronologica_reversa(self):
        inicios = [e["inicio"] for e in modelo("pt-BR")["experiencias"]]
        self.assertEqual(inicios, sorted(inicios, reverse=True))

    def test_experiencia_compacta_nao_traz_escopo_nem_destaques(self):
        antiga = modelo("pt-BR")["experiencias"][-1]
        self.assertEqual(antiga["empresa"], "Empresa C")
        self.assertNotIn("escopo", antiga)
        self.assertNotIn("destaques", antiga)

    def test_ajuste_troca_titulo_resumo_e_ordem_dos_destaques(self):
        m = modelo("pt-BR")
        self.assertTrue(m["titulo"].startswith("Liderança de engenharia e modernização"))
        self.assertTrue(m["experiencias"][0]["destaques"]["itens"][0].startswith("Migração"))

    def test_ajuste_nao_pode_acrescentar_destaque_fora_dos_fatos(self):
        ajuste = {"destaques": {"e1": ["Resultado inventado."]}}
        with self.assertRaises(cv.ErroCV):
            cv.montar(ler("fatos.pt-BR.json"), ler("base.pt-BR.json"), ajuste)

    def test_ajuste_nao_pode_acrescentar_competencia_fora_dos_fatos(self):
        ajuste = {"competencias_agrupadas": [{"grupo": "Outro", "itens": ["termo inventado"]}]}
        with self.assertRaises(cv.ErroCV):
            cv.montar(ler("fatos.pt-BR.json"), ler("base.pt-BR.json"), ajuste)

    def test_experiencia_inexistente_nos_fatos(self):
        base = ler("base.pt-BR.json")
        base["experiencias"].append({"experiencia_id": "e9"})
        with self.assertRaises(cv.ErroCV):
            cv.montar(ler("fatos.pt-BR.json"), base)

    def test_formacao_em_andamento_nao_mostra_conclusao(self):
        itens = modelo("pt-BR")["formacao"]["itens"]
        self.assertEqual(itens[0]["conclusao"], "2010-12")
        self.assertNotIn("conclusao", itens[1])
        self.assertEqual(itens[1]["situacao_rotulo"], "Em andamento")

    def test_secoes_vazias_somem(self):
        fatos = ler("fatos.pt-BR.json")
        fatos["certificacoes"] = []
        base = ler("base.pt-BR.json")
        del base["qualificacoes"]
        m = cv.montar(fatos, base)
        self.assertNotIn("certificacoes", m)
        self.assertNotIn("qualificacoes", m)
        html = cv.renderizar_html(m)
        self.assertNotIn("Certificações", html)
        self.assertNotIn("Qualificações Principais", html)


class TestRegras(unittest.TestCase):
    def test_periodo_deve_ser_mes_e_ano(self):
        m = modelo("pt-BR")
        m["experiencias"][0]["inicio"] = "2021"
        with self.assertRaises(cv.ErroCV):
            cv.validar_modelo(m)

    def test_fim_nao_pode_ser_anterior_ao_inicio(self):
        m = modelo("pt-BR")
        m["experiencias"][1]["fim"] = "2000-01"
        with self.assertRaises(cv.ErroCV):
            cv.validar_modelo(m)

    def test_empresa_so_com_o_nome(self):
        m = modelo("pt-BR")
        m["experiencias"][0]["empresa"] = "Empresa A | Consultoria de tecnologia"
        with self.assertRaises(cv.ErroCV):
            cv.validar_modelo(m)

    def test_idioma_sem_template(self):
        m = modelo("pt-BR")
        m["idioma"] = "en"
        raiz = Path(tempfile.mkdtemp())
        with self.assertRaises(cv.ErroCV):
            cv.renderizar_html(m, raiz)


class TestHtml(unittest.TestCase):
    def html(self, idioma):
        return cv.renderizar_html(modelo(idioma))

    def test_html_igual_ao_esperado(self):
        for idioma in ("pt-BR", "en"):
            conferir(self, f"esperado.{idioma}.html", self.html(idioma))

    def test_formato_seguro_para_leitor_automatico(self):
        for idioma in ("pt-BR", "en"):
            html = self.html(idioma)
            for proibido in ("<table", "display:grid", "display:flex", "float:", "column-count", "columns:", "<img", "<svg", "position:absolute"):
                self.assertNotIn(proibido, html, f"{idioma}: {proibido}")

    def test_cabecalhos_padrao_na_ordem(self):
        for idioma in ("pt-BR", "en"):
            titulos = re.findall(r"<h2>(.*?)</h2>", self.html(idioma))
            self.assertEqual(titulos, CABECALHOS[idioma])

    def test_periodos_em_mes_e_ano(self):
        for idioma, ate, atual in (("pt-BR", "a", "atual"), ("en", "to", "present")):
            periodos = re.findall(r'<p class="periodo">(.*?)</p>', self.html(idioma))
            self.assertEqual(len(periodos), 3)
            for p in periodos:
                self.assertRegex(p, rf"^\d\d/\d{{4}} {ate} (\d\d/\d{{4}}|{atual})$")

    def test_empresa_cargo_e_periodo_em_linhas_seguidas(self):
        for idioma in ("pt-BR", "en"):
            blocos = re.findall(r'<p class="empresa">.*?</p>\n<p class="cargo">.*?</p>\n<p class="periodo">.*?</p>', self.html(idioma))
            self.assertEqual(len(blocos), 3)

    def test_texto_com_e_comercial_sai_escapado(self):
        self.assertIn("Empresa B &amp; Cia", self.html("pt-BR"))

    def test_html_bem_formado_e_idioma_declarado(self):
        for idioma, lang in (("pt-BR", "pt-BR"), ("en", "en")):
            html = self.html(idioma)
            self.assertIn(f'<html lang="{lang}">', html)
            self.assertEqual(html.count("<h1>"), 1)
            for tag in ("ul", "p", "h2", "body", "html"):
                self.assertEqual(len(re.findall(rf"<{tag}[\s>]", html)), html.count(f"</{tag}>"), tag)


class TestArquivoEPdf(unittest.TestCase):
    def test_nome_do_arquivo(self):
        self.assertEqual(cv.nome_arquivo("Nome Sobrenome", "Empresa A"), "cv-nome-sobrenome-empresa-a.pdf")
        self.assertEqual(cv.nome_arquivo("Nome Sobrenome", "Empresa A", "en"), "cv-nome-sobrenome-empresa-a-en.pdf")
        self.assertEqual(cv.nome_arquivo("José da Silva Araújo", "Açaí"), "cv-jose-araujo-acai.pdf")

    def test_nome_do_arquivo_respeita_o_limite(self):
        for idioma in ("pt-BR", "en"):
            nome = cv.nome_arquivo("Nome Muito Comprido Sobrenome", "Empresa de Nome Absurdamente Longo Ltda", idioma)
            self.assertLessEqual(len(nome), cv.LIMITE_NOME_ARQUIVO)
            self.assertTrue(nome.endswith(".pdf"))
            self.assertRegex(nome, r"^[a-z0-9-]+\.pdf$")

    def test_conta_paginas(self):
        pdf = Path(tempfile.mkdtemp()) / "x.pdf"
        pdf.write_bytes(b"%PDF-1.4\n/Type /Pages\n/Type /Page\n/Type/Page\n")
        self.assertEqual(cv.contar_paginas(pdf), 2)

    def test_mes_ano_nos_dois_idiomas(self):
        for idioma in ("pt-BR", "en"):
            self.assertEqual(formatar.filtros(idioma)["mes_ano"]("2021-03"), "03/2021")

    @unittest.skipUnless(os.environ.get("MINHA_VAGA_TESTE_PDF") == "1", "defina MINHA_VAGA_TESTE_PDF=1 para gerar um PDF real")
    def test_pdf_real(self):
        for idioma in ("pt-BR", "en"):
            destino = Path(tempfile.mkdtemp()) / "cv.pdf"
            r = cv.gerar_pdf(cv.renderizar_html(modelo(idioma)), destino)
            self.assertTrue(destino.is_file())
            self.assertIn(r["paginas"], (1, 2))


class TestLinhaDeComando(unittest.TestCase):
    def test_montar_grava_o_modelo_no_arquivo_pedido(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "novo" / "modelo.json"
            r = subprocess.run([sys.executable, str(RAIZ / "produto" / "scripts" / "cv.py"), "montar", "--fatos", str(PASTA / "fatos.pt-BR.json"),
                                "--base", str(PASTA / "base.pt-BR.json"), "--saida", str(destino)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout), {"modelo": str(destino)})
            self.assertEqual(json.loads(destino.read_text(encoding="utf-8")), modelo_sem_ajuste("pt-BR"))


def modelo_sem_ajuste(idioma):
    return json.loads(json.dumps(cv.montar(ler(f"fatos.{idioma}.json"), ler(f"base.{idioma}.json"), None, idioma), ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
