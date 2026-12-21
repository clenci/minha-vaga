import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import leitura  # noqa: E402

META = {"titulo": "Gerente de Plataforma", "empresa": "Empresa B", "local": "São Paulo, SP", "modalidade": "remoto",
        "dias_presenciais": None, "publicada": None, "salario": None, "candidaturas_na_fonte": None}


def vaga(**campos):
    d = {"fonte": "gupy", "id_fonte": "123", "estado": "ok", "metadados": META, "descricao": "Descrição integral da vaga.\n\nRequisitos\n- Algo."}
    d.update(campos)
    return d


class TestModo(unittest.TestCase):
    def test_modo_de_cada_fonte_e_operacao(self):
        casos = [("linkedin", "lista", "script"), ("linkedin", "vaga", "texto"), ("linkedin", "perfil", "texto"),
                 ("michael-page", "lista", "script"), ("michael-page", "vaga", "texto"), ("michael-page", "perfil", "assistida"),
                 ("indeed", "lista", "assistida"), ("indeed", "vaga", "texto"),
                 ("gupy", "lista", "assistida"), ("gupy", "vaga", "assistida"), ("jobgether", "vaga", "assistida")]
        for fonte, operacao, esperado in casos:
            self.assertEqual(leitura.modo(fonte, operacao), esperado, f"{fonte} {operacao}")

    def test_fonte_fora_do_catalogo_e_operacao_desconhecida(self):
        with self.assertRaises(Exception):
            leitura.modo("monster", "vaga")
        with self.assertRaises(leitura.ErroLeitura):
            leitura.modo("linkedin", "salario")

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(leitura.main(["modo", "--fonte", "indeed", "--operacao", "lista"]), 0)
        self.assertEqual(json.loads(saida.getvalue()), {"fonte": "indeed", "operacao": "lista", "modo": "assistida"})


class TestAssistida(apoio.BaseDados):
    def saida(self):
        return Path(self.pasta) / "vagas" / "gupy-123.md"

    def test_vaga_grava_a_descricao_e_valida_o_resto(self):
        r = leitura.ler_assistida("ler_vaga", vaga(), str(self.saida()))
        self.assertEqual((r["estado"], r["metadados"]["empresa"]), ("ok", "Empresa B"))
        self.assertNotIn("descricao", r)
        self.assertEqual(self.saida().read_text(encoding="utf-8"), "Descrição integral da vaga.\n\nRequisitos\n- Algo.\n")

    def test_vaga_lida_sem_descricao_e_recusada(self):
        with self.assertRaises(leitura.ErroLeitura):
            leitura.ler_assistida("ler_vaga", vaga(descricao="  "), str(self.saida()))
        self.assertFalse(self.saida().exists())

    def test_vaga_fora_do_ar_e_bloqueio_dispensam_a_descricao(self):
        r = leitura.ler_assistida("ler_vaga", {"fonte": "gupy", "id_fonte": "1", "estado": "fora_do_ar"})
        self.assertEqual(r["estado"], "fora_do_ar")
        r = leitura.ler_assistida("ler_vaga", {"fonte": "gupy", "id_fonte": "1", "estado": "bloqueio", "bloqueio": "verificacao"})
        self.assertEqual(r["bloqueio"], "verificacao")

    def test_resposta_fora_do_contrato_e_recusada(self):
        with self.assertRaises(Exception):
            leitura.ler_assistida("ler_vaga", vaga(estado="talvez"), str(self.saida()))

    def test_buscar_estado_sessao_e_referencia(self):
        b = {"fonte": "gupy", "resultado": "completo", "candidatas": [], "vistas": 10, "erros": []}
        self.assertEqual(leitura.ler_assistida("buscar", b)["vistas"], 10)
        self.assertEqual(leitura.ler_assistida("estado_sessao", {"fonte": "gupy", "estado": "ok"})["estado"], "ok")
        with self.assertRaises(Exception):
            leitura.ler_assistida("buscar", {"fonte": "gupy", "resultado": "bloqueio", "candidatas": [], "vistas": 0, "erros": []})

    def test_operacao_sem_leitura_assistida_e_json_que_nao_e_objeto(self):
        with self.assertRaises(leitura.ErroLeitura):
            leitura.ler_assistida("ler_perfil_linkedin", {})
        with self.assertRaises(leitura.ErroLeitura):
            leitura.ler_assistida("buscar", [])

    def test_linha_de_comando(self):
        bruto = Path(self.pasta) / "brutos" / "v.json"
        bruto.parent.mkdir(parents=True)
        bruto.write_text(json.dumps(vaga()), encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(leitura.main(["assistida", "--operacao", "ler_vaga", "--bruto", str(bruto), "--saida", str(self.saida())]), 0)
        self.assertEqual(json.loads(saida.getvalue())["estado"], "ok")
        self.assertTrue(self.saida().is_file())


if __name__ == "__main__":
    unittest.main()
