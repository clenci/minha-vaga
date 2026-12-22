"""Testes das telas: arquivo esperado, fatos nos dois formatos, HTML bem formado e sem cor fixa.

Para regravar os arquivos esperados depois de mudar um template, rode com ATUALIZAR=1 e depois revise e aprove a diferença
(desenvolvimento/esperados.py). Sem a aprovação, test_esperados falha.
"""
import html
import json
import os
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import renderizar  # noqa: E402

IDIOMA = "pt-BR"
PASTA_TEMPLATES = RAIZ / "produto" / "templates" / IDIOMA
PASTA_TESTES = RAIZ / "produto" / "testes" / "telas"
VAZIOS = {"area", "base", "br", "col", "hr", "img", "input", "link", "meta", "wbr"}
DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}")


class Estrutura(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pilha, self.erros = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VAZIOS:
            self.pilha.append(tag)

    def handle_endtag(self, tag):
        if tag in VAZIOS:
            return
        if not self.pilha or self.pilha[-1] != tag:
            self.erros.append(f"fechamento inesperado: </{tag}>")
        else:
            self.pilha.pop()


def folhas_de_texto(dados, chave=""):
    if isinstance(dados, dict):
        for k, v in dados.items():
            yield from folhas_de_texto(v, k)
    elif isinstance(dados, list):
        for v in dados:
            yield from folhas_de_texto(v, chave)
    elif isinstance(dados, str) and not chave.endswith("papel") and chave != "estado" and not DATA_ISO.match(dados):
        yield dados


def telas():
    return renderizar.telas_disponiveis(RAIZ, IDIOMA)


class TestTelas(unittest.TestCase):
    def test_toda_tela_tem_texto_schema_e_amostra(self):
        self.assertTrue(telas())
        for tela in telas():
            with self.subTest(tela=tela):
                self.assertTrue((PASTA_TEMPLATES / f"{tela}.texto.md").is_file())
                self.assertTrue((RAIZ / "produto" / "schemas" / "telas" / f"{tela}.json").is_file())
                self.assertTrue((PASTA_TESTES / tela / "entrada.json").is_file())

    def test_saida_igual_ao_esperado(self):
        for tela in telas():
            entrada = json.loads((PASTA_TESTES / tela / "entrada.json").read_text(encoding="utf-8"))
            for formato, nome in (("widget", "esperado.widget.html"), ("texto", "esperado.texto.md")):
                with self.subTest(tela=tela, formato=formato):
                    saida = renderizar.renderizar(tela, entrada, formato, IDIOMA, RAIZ)
                    arquivo = PASTA_TESTES / tela / nome
                    if os.environ.get("ATUALIZAR") == "1":
                        apoio.regravar_esperado(arquivo, saida)
                    self.assertEqual(saida, arquivo.read_text(encoding="utf-8"))

    def test_widget_e_texto_trazem_os_mesmos_fatos(self):
        for tela in telas():
            entrada = json.loads((PASTA_TESTES / tela / "entrada.json").read_text(encoding="utf-8"))
            widget = renderizar.renderizar(tela, entrada, "widget", IDIOMA, RAIZ)
            texto = renderizar.renderizar(tela, entrada, "texto", IDIOMA, RAIZ)
            for valor in folhas_de_texto(entrada):
                with self.subTest(tela=tela, valor=valor):
                    self.assertIn(html.escape(valor, quote=True), widget)
                    self.assertIn(valor, texto)

    def test_widget_abre_com_titulo_oculto_e_html_bem_formado(self):
        for tela in telas():
            entrada = json.loads((PASTA_TESTES / tela / "entrada.json").read_text(encoding="utf-8"))
            widget = renderizar.renderizar(tela, entrada, "widget", IDIOMA, RAIZ)
            with self.subTest(tela=tela):
                self.assertTrue(widget.startswith('<h2 class="sr-only">'))
                analisador = Estrutura()
                analisador.feed(widget)
                self.assertEqual(analisador.erros, [])
                self.assertEqual(analisador.pilha, [])

    def test_templates_nao_escrevem_cor_direto(self):
        etiquetas = re.compile(r"\{\{.*?\}\}", re.S)
        cor = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
        # O CV é papel branco, com cores fixas (ver test_cv.py). Só telas e componentes herdam o tema.
        for arquivo in sorted(PASTA_TEMPLATES.rglob("*.*")):
            if arquivo.name == "cv.html":
                continue
            with self.subTest(arquivo=arquivo.name):
                texto = etiquetas.sub("", arquivo.read_text(encoding="utf-8"))
                self.assertIsNone(cor.search(texto))

    def test_dados_invalidos_sao_recusados(self):
        with self.assertRaises(renderizar.ErroTela):
            renderizar.renderizar("retomada", {"titulo": "x"}, "texto", IDIOMA, RAIZ)

    def test_tela_inexistente_e_recusada(self):
        with self.assertRaises(renderizar.ErroTela):
            renderizar.renderizar("nada", {}, "texto", IDIOMA, RAIZ)


if __name__ == "__main__":
    unittest.main()
