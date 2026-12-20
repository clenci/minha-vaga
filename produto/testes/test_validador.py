import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from validador import validar  # noqa: E402


class TestValidador(unittest.TestCase):
    def test_tipos(self):
        self.assertEqual(validar("a", {"type": "string"}), [])
        self.assertTrue(validar(1, {"type": "string"}))
        self.assertTrue(validar(True, {"type": "integer"}))
        self.assertEqual(validar(None, {"type": ["string", "null"]}), [])

    def test_obrigatorio_e_campo_nao_previsto(self):
        schema = {"type": "object", "required": ["a"], "additionalProperties": False,
                  "properties": {"a": {"type": "integer"}}}
        self.assertEqual(validar({"a": 1}, schema), [])
        self.assertIn("ausente", validar({}, schema)[0])
        self.assertIn("não previsto", validar({"a": 1, "b": 2}, schema)[0])

    def test_limites_numericos_enum_e_padrao(self):
        self.assertTrue(validar(7, {"type": "integer", "minimum": 1, "maximum": 5}))
        self.assertTrue(validar("x", {"enum": ["a", "b"]}))
        self.assertTrue(validar("ftp://x", {"type": "string", "pattern": "^https?://"}))
        self.assertEqual(validar("https://x", {"type": "string", "pattern": "^https?://"}), [])

    def test_listas(self):
        schema = {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "integer"}}
        self.assertEqual(validar([1], schema), [])
        self.assertTrue(validar([], schema))
        self.assertTrue(validar([1, 2, 3], schema))
        self.assertIn("$[1]", validar([1, "x"], schema)[0])

    def test_referencia_interna(self):
        schema = {"type": "object", "properties": {"a": {"$ref": "#/definicoes/n"}},
                  "definicoes": {"n": {"type": "integer"}}}
        self.assertEqual(validar({"a": 1}, schema), [])
        self.assertTrue(validar({"a": "x"}, schema))


if __name__ == "__main__":
    unittest.main()
