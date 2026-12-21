import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import atualizar  # noqa: E402
import migracoes  # noqa: E402

AMBIENTE = {"GIT_AUTHOR_NAME": "Teste", "GIT_AUTHOR_EMAIL": "t@exemplo.com", "GIT_COMMITTER_NAME": "Teste", "GIT_COMMITTER_EMAIL": "t@exemplo.com"}


def git(pasta, *args):
    r = subprocess.run(["git", *args], cwd=str(pasta), capture_output=True, text=True, encoding="utf-8", env={**os.environ, **AMBIENTE})
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class Repositorios(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        base = Path(self.pasta)
        self.origem, self.clone, self.autor = base / "origem.git", base / "clone", base / "autor"
        git(base, "init", "--bare", "-b", "main", str(self.origem))
        git(base, "clone", "-q", str(self.origem), str(self.autor))
        (self.autor / "a.txt").write_text("1", encoding="utf-8")
        git(self.autor, "add", "a.txt")
        git(self.autor, "commit", "-q", "-m", "primeira")
        git(self.autor, "push", "-q", "origin", "HEAD:main")
        git(base, "clone", "-q", str(self.origem), str(self.clone))

    def publicar(self, nome="b.txt", mensagem="segunda"):
        (self.autor / nome).write_text("2", encoding="utf-8")
        git(self.autor, "add", nome)
        git(self.autor, "commit", "-q", "-m", mensagem)
        git(self.autor, "push", "-q", "origin", "HEAD:main")


class TestVerificar(Repositorios):
    def test_sem_novidades_esta_atualizado(self):
        self.assertEqual(atualizar.verificar(self.clone)["estado"], "atualizado")

    def test_com_novidades_lista_os_commits(self):
        self.publicar(mensagem="acerta a fila")
        r = atualizar.verificar(self.clone)
        self.assertEqual((r["estado"], r["novidades"], r["commits"]), ("ha_novidades", 1, ["acerta a fila"]))

    def test_arquivo_rastreado_alterado_impede(self):
        (self.clone / "a.txt").write_text("mudei", encoding="utf-8")
        r = atualizar.verificar(self.clone)
        self.assertEqual((r["estado"], r["alteracoes_locais"]), ("alteracoes_locais", ["a.txt"]))

    def test_arquivo_novo_nao_rastreado_nao_impede(self):
        (self.clone / "meu.txt").write_text("x", encoding="utf-8")
        self.assertEqual(atualizar.verificar(self.clone)["estado"], "atualizado")

    def test_historia_divergente(self):
        self.publicar()
        (self.clone / "c.txt").write_text("3", encoding="utf-8")
        git(self.clone, "add", "c.txt")
        git(self.clone, "commit", "-q", "-m", "local")
        self.assertEqual(atualizar.verificar(self.clone)["estado"], "divergente")

    def test_pasta_que_nao_e_repositorio_e_ramo_sem_upstream(self):
        sem = Path(self.pasta) / "solta"
        sem.mkdir()
        self.assertEqual(atualizar.verificar(sem)["estado"], "sem_repositorio")
        git(self.clone, "checkout", "-q", "-b", "outro")
        self.assertEqual(atualizar.verificar(self.clone)["estado"], "sem_upstream")


class TestAplicar(Repositorios):
    def test_traz_as_mudancas_e_avisa_quando_o_claude_precisa_recarregar(self):
        (self.autor / ".claude").mkdir()
        self.publicar(".claude/novo.md", "nova skill")
        r = atualizar.aplicar(self.clone)
        self.assertEqual((r["novidades"], r["recarregar"], r["migracao"]["migrados"]), (1, True, []))
        self.assertTrue((self.clone / ".claude" / "novo.md").is_file())

    def test_mudanca_fora_de_claude_nao_pede_recarga(self):
        self.publicar()
        self.assertFalse(atualizar.aplicar(self.clone)["recarregar"])

    def test_nao_aplica_com_alteracao_local_nem_historia_divergente(self):
        self.publicar()
        (self.clone / "a.txt").write_text("mudei", encoding="utf-8")
        with self.assertRaises(atualizar.ErroAtualizacao):
            atualizar.aplicar(self.clone)
        self.assertFalse((self.clone / "b.txt").exists())

    def test_ja_atualizado_so_roda_as_migracoes(self):
        r = atualizar.aplicar(self.clone)
        self.assertEqual((r["novidades"], r["de"], r["para"]), (0, r["de"], r["de"]))


class TestMigracoes(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.iniciar()
        self.hoje("2026-12-21")

    def escrever(self, relativo, dados):
        arquivo = armazem.caminho(relativo)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(dados), encoding="utf-8")

    def test_sem_arquivo_antigo_nao_ha_o_que_migrar(self):
        self.assertEqual(migracoes.pendentes()["antigos"], [])
        self.assertEqual(migracoes.migrar(), {"migrados": [], "backup": None})

    def test_arquivo_antigo_e_convertido_com_copia_de_seguranca(self):
        self.escrever("alvos/x.json", {"versao_formato": 0, "nome": "X"})
        self.escrever("brutos/ignorado.json", {"versao_formato": 0})
        self.assertEqual([a["arquivo"] for a in migracoes.pendentes()["antigos"]], ["alvos/x.json"])

        def subir(dados, caminho):
            return {**dados, "versao_formato": 1, "migrado": caminho}
        r = migracoes.migrar({0: subir})
        self.assertEqual(r["migrados"], ["alvos/x.json"])
        self.assertEqual(json.loads(armazem.caminho("alvos/x.json").read_text(encoding="utf-8"))["migrado"], "alvos/x.json")
        copia = armazem.caminho(r["backup"].split("/", 1)[1], "alvos", "x.json")
        self.assertEqual(json.loads(copia.read_text(encoding="utf-8"))["versao_formato"], 0)
        self.assertEqual(migracoes.pendentes()["antigos"], [])

    def test_falta_de_migracao_ou_migracao_que_nao_sobe_a_versao_nao_altera_nada(self):
        self.escrever("alvos/x.json", {"versao_formato": 0, "nome": "X"})
        self.escrever("alvos/y.json", {"versao_formato": 0, "nome": "Y"})
        with self.assertRaises(migracoes.ErroMigracao):
            migracoes.migrar({})
        with self.assertRaises(migracoes.ErroMigracao):
            migracoes.migrar({0: lambda d, c: d})
        for nome in ("x", "y"):
            self.assertEqual(json.loads(armazem.caminho(f"alvos/{nome}.json").read_text(encoding="utf-8"))["versao_formato"], 0)
        self.assertFalse([p for p in armazem.dados_dir().iterdir() if p.name.startswith("backup-")])

    def test_dado_em_formato_mais_novo_recusa(self):
        self.escrever("alvos/x.json", {"versao_formato": 9, "nome": "X"})
        with self.assertRaises(migracoes.ErroMigracao):
            migracoes.migrar()

    def test_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(migracoes.main(["pendentes"]), 0)
            self.assertEqual(migracoes.main(["migrar"]), 0)
        self.assertEqual(json.loads(saida.getvalue().splitlines()[0])["versao_do_produto"], 1)


if __name__ == "__main__":
    unittest.main()
