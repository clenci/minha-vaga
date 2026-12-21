import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import vazios  # noqa: E402


class TestLinhaDeComando(apoio.BaseDados):
    def rodar(self, *args):
        saida, erro = io.StringIO(), io.StringIO()
        with redirect_stdout(saida), redirect_stderr(erro):
            codigo = vazios.main(list(args))
        return codigo, saida.getvalue(), erro.getvalue()

    def test_telas_simples_em_texto(self):
        codigo, saida, _ = self.rodar("fila-vazia", "--formato", "texto")
        self.assertEqual(codigo, 0)
        self.assertIn("Não há vagas para decidir", saida)
        self.assertIn("Vamos definir o que você procura", self.rodar("primeira-vez", "--formato", "texto")[1])

    def test_busca_sem_novas_leva_os_numeros(self):
        _, saida, _ = self.rodar("busca-sem-novas", "--vistas", "30", "--filtradas", "12", "--formato", "texto")
        self.assertIn("Foram vistas 30 vagas e 12 ficaram de fora", saida)

    def test_fonte_bloqueada_leva_o_nome_do_catalogo_e_o_estado(self):
        _, saida, _ = self.rodar("fonte-bloqueada", "--fonte", "linkedin", "--estado", "verificacao", "--outras", "1", "--novas", "0", "--formato", "texto")
        self.assertIn("A busca seguiu sem o LinkedIn", saida)
        self.assertIn("A outra fonte rodou normalmente, com nenhuma vaga nova.", saida)

    def test_erro_a_partir_da_mensagem_do_script(self):
        mensagem = "O arquivo alvos/arquitetura.json tem um campo inválido: $.cargos deve ter ao menos 1 item"
        codigo, saida, _ = self.rodar("erro", "--mensagem", mensagem, "--formato", "json")
        dados = json.loads(saida)
        self.assertEqual((codigo, dados["titulo"]), (0, "O arquivo alvos/arquitetura.json tem um campo inválido"))

    def test_json_e_o_padrao(self):
        self.assertEqual(json.loads(self.rodar("fila-vazia")[1])["rotulo"], "Fila vazia")


if __name__ == "__main__":
    unittest.main()
