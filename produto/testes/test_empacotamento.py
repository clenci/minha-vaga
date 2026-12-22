import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


class TestSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = json.loads((RAIZ / ".claude" / "settings.json").read_text(encoding="utf-8"))

    def comandos(self):
        achados = []
        if "statusLine" in self.settings:
            achados.append(self.settings["statusLine"]["command"])
        for eventos in self.settings.get("hooks", {}).values():
            for grupo in eventos:
                achados += [h["command"] for h in grupo["hooks"]]
        return achados

    def test_todo_comando_chama_um_script_que_existe(self):
        for comando in self.comandos():
            alvo = re.search(r"produto/scripts/\w+\.py", comando)
            self.assertTrue(alvo, comando)
            self.assertTrue((RAIZ / alvo.group(0)).is_file(), comando)

    def test_o_gancho_de_commit_olha_so_o_bash_e_o_de_inicio_nao_tem_filtro_de_ferramenta(self):
        self.assertEqual([g["matcher"] for g in self.settings["hooks"]["PreToolUse"]], ["Bash"])
        self.assertTrue(all("matcher" not in g or g["matcher"] in ("", "*") for g in self.settings["hooks"]["SessionStart"]))

    def test_permissoes_so_liberam_os_scripts_do_produto_a_versao_do_python_e_a_pasta_de_brutos(self):
        self.assertEqual(set(self.settings["permissions"]["allow"]), {"Bash(python produto/scripts/*)", "Bash(python --version)", "Edit(/dados/brutos/**)",
                                                                                 "Skill(minha-vaga)", "Skill(minha-vaga-alvos)", "Skill(minha-vaga-triagem)",
                                                                                 "Skill(minha-vaga-candidaturas)", "Skill(minha-vaga-fontes)"})
        self.assertNotIn("deny", self.settings["permissions"])

    def test_nenhuma_permissao_libera_git_nem_rede(self):
        texto = json.dumps(self.settings["permissions"])
        for proibido in ("git", "curl", "pip", "Bash(*)"):
            self.assertNotIn(proibido, texto)

    def test_o_gitignore_protege_os_dados(self):
        linhas = (RAIZ / ".gitignore").read_text(encoding="utf-8").split()
        self.assertIn("dados/", linhas)
        for arquivo in ("dados/fatos.json", "dados/backup-1/x.json"):
            r = subprocess.run(["git", "check-ignore", "-q", arquivo], cwd=str(RAIZ))
            self.assertEqual(r.returncode, 0, arquivo)


class TestComoOClaudeCodeChama(unittest.TestCase):
    """Roda os scripts pela raiz do projeto, com o JSON de entrada que o Claude Code manda."""

    def rodar(self, script, entrada=""):
        r = subprocess.run([sys.executable, f"produto/scripts/{script}.py"], cwd=str(RAIZ), input=entrada, capture_output=True,
                           text=True, encoding="utf-8", env={**__import__("os").environ, "MINHA_VAGA_DADOS": str(RAIZ / "dados-que-nao-existe")})
        return r

    def test_linha_de_status_ignora_a_entrada_e_responde_sem_dados(self):
        r = self.rodar("status", json.dumps({"workspace": {"project_dir": str(RAIZ)}}))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "minha-vaga · diga /minha-vaga para começar"))

    def test_gancho_de_inicio_escreve_so_o_contexto(self):
        r = self.rodar("inicio", json.dumps({"hook_event_name": "SessionStart", "source": "startup"}))
        self.assertEqual(r.returncode, 0)
        self.assertIn("Ainda não há dados", r.stdout)
        self.assertEqual(r.stderr, "")

    def test_bloqueio_deixa_passar_o_que_nao_e_commit(self):
        evento = json.dumps({"tool_name": "Bash", "tool_input": {"command": "python produto/scripts/resumo.py retomar"}, "cwd": str(RAIZ)})
        r = self.rodar("bloqueio", evento)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
