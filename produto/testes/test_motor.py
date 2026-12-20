import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import formatar  # noqa: E402
from motor import ErroTemplate, Motor  # noqa: E402


def motor(escapar=True, parciais=None):
    pasta = Path(tempfile.mkdtemp())
    for nome, conteudo in (parciais or {}).items():
        (pasta / (nome + ".html")).write_text(conteudo, encoding="utf-8")
    return Motor(pasta, ".html", escapar, formatar.filtros("pt-BR"))


class TestMotor(unittest.TestCase):
    def test_variavel_com_escape(self):
        self.assertEqual(motor().renderizar("{{a}}", {"a": "<b>&\"x\""}), "&lt;b&gt;&amp;&quot;x&quot;")

    def test_sem_escape_no_texto(self):
        self.assertEqual(motor(escapar=False).renderizar("{{a}}", {"a": "<b>"}), "<b>")

    def test_caminho_com_pontos(self):
        self.assertEqual(motor().renderizar("{{a.b}}", {"a": {"b": "ok"}}), "ok")

    def test_campo_ausente_e_erro(self):
        with self.assertRaises(ErroTemplate):
            motor().renderizar("{{x}}", {})

    def test_campo_nulo_vira_texto_vazio(self):
        self.assertEqual(motor().renderizar("[{{x}}]", {"x": None}), "[]")

    def test_zero_nao_e_vazio(self):
        self.assertEqual(motor().renderizar("{{#n}}tem{{/n}}", {"n": 0}), "tem")

    def test_secao_lista_repete_e_ponto_e_o_item(self):
        self.assertEqual(motor().renderizar("{{#l}}[{{.}}]{{/l}}", {"l": ["a", "b"]}), "[a][b]")

    def test_secao_vazia_ou_ausente_some(self):
        m = motor()
        for dados in ({"l": []}, {"l": ""}, {"l": None}, {"l": False}, {"l": {}}, {}):
            self.assertEqual(m.renderizar("{{#l}}x{{/l}}", dados), "")

    def test_secao_objeto_abre_contexto(self):
        self.assertEqual(motor().renderizar("{{#o}}{{c}}{{/o}}", {"o": {"c": "v"}}), "v")

    def test_contexto_externo_visivel_dentro_da_secao(self):
        self.assertEqual(motor().renderizar("{{#l}}{{t}}{{.}}{{/l}}", {"t": "-", "l": ["a", "b"]}), "-a-b")

    def test_secao_invertida(self):
        m = motor()
        self.assertEqual(m.renderizar("{{^l}}vazio{{/l}}", {"l": []}), "vazio")
        self.assertEqual(m.renderizar("{{^l}}vazio{{/l}}", {"l": [1]}), "")

    def test_linha_so_com_etiqueta_de_bloco_some(self):
        modelo = "a\n{{#l}}\n- {{.}}\n{{/l}}\nb\n"
        self.assertEqual(motor().renderizar(modelo, {"l": ["x", "y"]}), "a\n- x\n- y\nb\n")

    def test_filtros(self):
        m = motor()
        self.assertEqual(m.renderizar("{{d | data}}", {"d": "2026-12-20"}), "20/12")
        self.assertEqual(m.renderizar('{{d | data "completa"}}', {"d": "2026-12-20"}), "20/12/2026")
        self.assertEqual(m.renderizar("{{d | data_hora}}", {"d": "2026-12-20T15:10:00"}), "20/12 às 15:10")
        self.assertEqual(m.renderizar("{{v | dinheiro}}", {"v": 35000}), "R$ 35.000")
        self.assertEqual(m.renderizar("{{v | dinheiro}}", {"v": 1234.5}), "R$ 1.234,50")
        self.assertEqual(m.renderizar('{{n | plural "vaga" "vagas"}}', {"n": 1}), "1 vaga")
        self.assertEqual(m.renderizar('{{n | plural "vaga" "vagas"}}', {"n": 3}), "3 vagas")
        self.assertEqual(m.renderizar("{{n | ha_dias}}", {"n": 0}), "hoje")
        self.assertEqual(m.renderizar("{{n | ha_dias}}", {"n": 1}), "há 1 dia")
        self.assertEqual(m.renderizar("{{n | ha_dias}}", {"n": 5}), "há 5 dias")

    def test_filtro_desconhecido_e_erro(self):
        with self.assertRaises(ErroTemplate):
            motor().renderizar("{{a | nada}}", {"a": 1})

    def test_parcial_com_argumentos(self):
        m = motor(parciais={"selo": "<i class=\"{{papel}}\">{{rotulo}}</i>"})
        self.assertEqual(m.renderizar("{{> selo rotulo=nome papel=\"ok\"}}", {"nome": "X"}), '<i class="ok">X</i>')

    def test_parcial_ausente_e_erro(self):
        with self.assertRaises(ErroTemplate):
            motor().renderizar("{{> nada}}", {})

    def test_secao_nao_fechada_e_fechamento_extra_sao_erro(self):
        with self.assertRaises(ErroTemplate):
            motor().renderizar("{{#a}}x", {"a": 1})
        with self.assertRaises(ErroTemplate):
            motor().renderizar("x{{/a}}", {"a": 1})


if __name__ == "__main__":
    unittest.main()
