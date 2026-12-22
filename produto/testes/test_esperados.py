import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "desenvolvimento"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import esperados  # noqa: E402


class TestEsperadosDoRepositorio(unittest.TestCase):
    def test_os_esperados_sao_os_aprovados(self):
        """Falha quando um esperado.* mudou sem passar por `esperados.py aprovar --revisado`."""
        alterados, novos, removidos = esperados.comparar(RAIZ)
        self.assertEqual((alterados, novos, removidos), ([], [], []),
                         "Esperados mudaram sem aprovação:\n" + esperados.descrever(alterados, novos, removidos) +
                         "\nRevise com `python desenvolvimento/esperados.py diferencas` e, só depois, aprove com `aprovar --revisado`.")

    def test_a_lista_cobre_todo_esperado_do_repositorio(self):
        self.assertEqual(set(esperados.ler_lista(RAIZ)), set(esperados.esperados_atuais(RAIZ)))
        self.assertGreater(len(esperados.ler_lista(RAIZ)), 0)


class TestEsperadosEmPastaTemporaria(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)
        self.pasta = self.raiz / "produto" / "testes" / "telas" / "x"
        self.pasta.mkdir(parents=True)
        self.arquivo = self.pasta / "esperado.texto.md"
        self.arquivo.write_text("um\n", encoding="utf-8", newline="\n")

    def test_sem_lista_o_arquivo_e_novo_e_depois_de_aprovar_nada_difere(self):
        self.assertEqual(esperados.comparar(self.raiz), ([], ["produto/testes/telas/x/esperado.texto.md"], []))
        esperados.aprovar(self.raiz)
        self.assertEqual(esperados.comparar(self.raiz), ([], [], []))

    def test_mudanca_de_conteudo_e_detectada_e_aprovar_a_aceita(self):
        esperados.aprovar(self.raiz)
        self.arquivo.write_text("dois\n", encoding="utf-8", newline="\n")
        self.assertEqual(esperados.comparar(self.raiz)[0], ["produto/testes/telas/x/esperado.texto.md"])
        esperados.aprovar(self.raiz)
        self.assertEqual(esperados.comparar(self.raiz), ([], [], []))

    def test_arquivo_removido_e_detectado(self):
        esperados.aprovar(self.raiz)
        self.arquivo.unlink()
        self.assertEqual(esperados.comparar(self.raiz), ([], [], ["produto/testes/telas/x/esperado.texto.md"]))

    def test_fim_de_linha_do_windows_nao_conta_como_mudanca(self):
        esperados.aprovar(self.raiz)
        self.arquivo.write_bytes(b"um\r\n")
        self.assertEqual(esperados.comparar(self.raiz), ([], [], []))

    def test_so_esperado_conta_outros_arquivos_da_pasta_nao(self):
        (self.pasta / "entrada.json").write_text("{}", encoding="utf-8")
        self.assertEqual(list(esperados.esperados_atuais(self.raiz)), ["produto/testes/telas/x/esperado.texto.md"])

    def test_aprovar_sem_mudanca_nao_regrava_a_lista(self):
        esperados.aprovar(self.raiz)
        lista = self.raiz / esperados.LISTA
        antes = lista.stat().st_mtime_ns
        self.assertEqual(esperados.aprovar(self.raiz), ([], [], []))
        self.assertEqual(lista.stat().st_mtime_ns, antes)


class TestLinhaDeComando(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)
        pasta = self.raiz / "produto" / "testes" / "telas" / "x"
        pasta.mkdir(parents=True)
        self.arquivo = pasta / "esperado.texto.md"
        self.arquivo.write_text("um\n", encoding="utf-8", newline="\n")

    def executar(self, *argumentos):
        """Roda main() apontando para a pasta temporária."""
        original_comparar, original_atuais = esperados.comparar, esperados.esperados_atuais
        saida, erro = io.StringIO(), io.StringIO()
        raiz = self.raiz
        with mock.patch.object(esperados, "RAIZ", raiz), \
                mock.patch.object(esperados, "comparar", lambda r=raiz: original_comparar(r)), \
                mock.patch.object(esperados, "esperados_atuais", lambda r=raiz: original_atuais(r)), \
                mock.patch.object(esperados, "aprovar", lambda r=raiz, f=esperados.aprovar: f(r)), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            codigo = esperados.main(list(argumentos))
        return codigo, saida.getvalue(), erro.getvalue()

    def test_aprovar_exige_a_confirmacao_de_revisao_e_nao_altera_nada(self):
        codigo, _, erro = self.executar("aprovar")
        self.assertEqual(codigo, 2)
        self.assertIn("--revisado", erro)
        self.assertFalse((self.raiz / esperados.LISTA).exists())

    def test_verificar_falha_ate_aprovar_e_passa_depois(self):
        self.assertEqual(self.executar("verificar")[0], 1)
        self.assertEqual(self.executar("aprovar", "--revisado")[0], 0)
        codigo, saida, _ = self.executar("verificar")
        self.assertEqual(codigo, 0)
        self.assertIn("1 esperados são os aprovados", saida)

    def test_verificar_diz_o_que_fazer_quando_difere(self):
        codigo, saida, _ = self.executar("verificar")
        self.assertEqual(codigo, 1)
        self.assertIn("aprovar --revisado", saida)
        self.assertIn("Novos (1)", saida)


class TestAvisoDeRegravacao(unittest.TestCase):
    def test_avisa_quando_o_esperado_muda_e_fica_quieto_quando_nao_muda(self):
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "esperado.texto.md"
            arquivo.write_text("um\n", encoding="utf-8", newline="\n")
            with mock.patch.object(apoio, "RAIZ", Path(tmp)):
                erro = io.StringIO()
                with contextlib.redirect_stderr(erro):
                    apoio.regravar_esperado(arquivo, "um\n")
                self.assertEqual(erro.getvalue(), "")
                with contextlib.redirect_stderr(erro):
                    apoio.regravar_esperado(arquivo, "dois\n")
                self.assertIn("ATENÇÃO: esperado regravado (mudou): esperado.texto.md", erro.getvalue())
                self.assertEqual(arquivo.read_text(encoding="utf-8"), "dois\n")


if __name__ == "__main__":
    unittest.main()
