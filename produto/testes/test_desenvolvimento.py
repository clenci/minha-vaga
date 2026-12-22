import contextlib
import io
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "desenvolvimento"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import interface  # noqa: E402

CODIGO = '''"""Regra de exemplo, com prazo fixo."""
PRAZO = 14
LISTA = [1, 2, 3]
NOME_PRIVADO_ = 1
_escondida = 5
SEGREDO_ENORME = "%s"


def publica(a, b=PRAZO, *resto, **extra):
    """Soma o que recebe.

    Detalhe a mais.
    """
    valor_secreto = a + b + 123456
    return valor_secreto


def _privada(x):
    """Não aparece."""
    return x * 987654


async def assincrona(x: int) -> str:
    return str(x)


class Exemplo(Base):
    """Uma classe."""

    def metodo(self, a: int) -> int:
        """Dobra."""
        return a * 2 + 424242

    def _interno(self):
        return 1
''' % ("x" * 200)


class TestInterface(unittest.TestCase):
    def setUp(self):
        self.saida = interface.interface(CODIGO, "exemplo")

    def test_mostra_nomes_assinaturas_e_descricoes(self):
        for trecho in ("# exemplo", "Regra de exemplo, com prazo fixo.", "PRAZO = 14", "LISTA = [1, 2, 3]",
                       "def publica(a, b=PRAZO, *resto, **extra)", "Soma o que recebe.", "Detalhe a mais.",
                       "async def assincrona(x: int) -> str", "## Classe Exemplo(Base)", "def metodo(self, a: int) -> int", "Dobra."):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, self.saida)

    def test_nunca_mostra_o_corpo_nem_nomes_privados(self):
        for trecho in ("valor_secreto", "123456", "987654", "424242", "_privada", "_interno", "_escondida", "Não aparece"):
            with self.subTest(trecho=trecho):
                self.assertNotIn(trecho, self.saida)

    def test_constante_longa_aparece_so_pelo_nome(self):
        self.assertIn("SEGREDO_ENORME\n", self.saida)
        self.assertNotIn("xxxxxxxx", self.saida)

    def test_modulo_sem_interface_publica_diz_isso(self):
        self.assertIn("sem interface pública", interface.interface('"""Só linha de comando."""\ndef _a():\n    pass\n', "m"))

    def test_todo_modulo_do_produto_gera_interface_sem_erro(self):
        for nome in interface.modulos():
            with self.subTest(modulo=nome):
                texto = interface.interface((interface.PASTA / f"{nome}.py").read_text(encoding="utf-8"), nome)
                self.assertTrue(texto.startswith(f"# {nome}"))

    def test_linha_de_comando(self):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            self.assertEqual(interface.main(["silencio"]), 0)
            self.assertEqual(interface.main(["nao_existe"]), 1)
            self.assertEqual(interface.main(["--listar"]), 0)
        self.assertIn("AVISO_DIAS = 14", saida.getvalue())
        self.assertIn("não existe produto/scripts/nao_existe.py", erro.getvalue())


class TestRoteirosDosAgentes(unittest.TestCase):
    """Os roteiros dos agentes isolados não podem perder as travas que os tornam independentes."""

    @classmethod
    def setUpClass(cls):
        pasta = RAIZ / "desenvolvimento" / "agentes"
        cls.gerador = (pasta / "gerador-de-testes.md").read_text(encoding="utf-8")
        cls.avaliador = (pasta / "avaliador-de-resultados.md").read_text(encoding="utf-8")
        cls.leia_me = (RAIZ / "desenvolvimento" / "README.md").read_text(encoding="utf-8")

    def test_gerador_nao_le_o_codigo_nem_os_testes_do_modulo(self):
        self.assertIn("Não abra nenhum arquivo de `produto/scripts/`", self.gerador)
        self.assertIn("Não abra os testes que já existem para o módulo", self.gerador)
        self.assertIn("python desenvolvimento/interface.py", self.gerador)
        self.assertIn("test_<módulo>_caixa_preta.py", self.gerador)
        self.assertIn("Não conserte o teste para ele passar", self.gerador)

    def test_avaliador_nao_edita_e_nunca_aprova_esperado(self):
        self.assertIn("Você não corrige nada", self.avaliador)
        self.assertIn("Nunca rode `python desenvolvimento/esperados.py aprovar`", self.avaliador)
        self.assertIn("fora do repositório", self.avaliador)
        self.assertIn("git status", self.avaliador)

    def test_comandos_citados_existem(self):
        for texto in (self.gerador, self.avaliador, self.leia_me):
            for caminho in ("desenvolvimento/interface.py", "desenvolvimento/esperados.py"):
                if caminho in texto:
                    self.assertTrue((RAIZ / caminho).is_file(), caminho)
        for roteiro in ("gerador-de-testes.md", "avaliador-de-resultados.md"):
            self.assertIn(f"agentes/{roteiro}", self.leia_me)

    def test_agentes_ficam_fora_do_que_vai_para_o_usuario(self):
        self.assertFalse(list((RAIZ / ".claude" / "agents").glob("*gerador*")))
        self.assertFalse(list((RAIZ / ".claude" / "agents").glob("*avaliador-de-resultados*")))


if __name__ == "__main__":
    unittest.main()
