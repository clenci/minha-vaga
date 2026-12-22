import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "desenvolvimento"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import executar  # noqa: E402
import guardas  # noqa: E402
import interface  # noqa: E402
import mutar  # noqa: E402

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


class TestAgentesReais(unittest.TestCase):
    """Os dois agentes de teste são agentes do Claude Code, com ferramentas limitadas e gancho de isolamento."""

    @classmethod
    def setUpClass(cls):
        cls.pasta = RAIZ / "desenvolvimento" / ".claude" / "agents"
        cls.texto = {n: (cls.pasta / f"{n}.md").read_text(encoding="utf-8") for n in ("gerador-de-testes", "avaliador-de-resultados")}
        cls.leia_me = (RAIZ / "desenvolvimento" / "README.md").read_text(encoding="utf-8")
        cls.claude_md = (RAIZ / "desenvolvimento" / "CLAUDE.md").read_text(encoding="utf-8")

    def cabecalho(self, nome):
        texto = self.texto[nome]
        self.assertTrue(texto.startswith("---\n"))
        return texto.split("---\n", 2)[1]

    def corpo(self, nome):
        return self.texto[nome].split("---\n", 2)[2]

    def ferramentas(self, nome):
        linha = next(l for l in self.cabecalho(nome).splitlines() if l.startswith("tools:"))
        return {t.strip() for t in linha.removeprefix("tools:").split(",")}

    def test_cada_agente_tem_nome_descricao_e_arquivo_com_o_mesmo_nome(self):
        for nome in self.texto:
            with self.subTest(agente=nome):
                cabecalho = self.cabecalho(nome)
                self.assertIn(f"name: {nome}\n", cabecalho)
                self.assertRegex(cabecalho, r"(?m)^description: .{80,}")

    def test_gerador_escreve_e_avaliador_so_le(self):
        self.assertEqual(self.ferramentas("gerador-de-testes"), {"Read", "Write", "Edit", "Glob", "Grep", "Bash"})
        self.assertEqual(self.ferramentas("avaliador-de-resultados"), {"Read", "Glob", "Grep", "Bash"})

    def test_cada_agente_chama_o_gancho_do_proprio_papel(self):
        for nome, papel in (("gerador-de-testes", "gerador"), ("avaliador-de-resultados", "avaliador")):
            with self.subTest(agente=nome):
                cabecalho = self.cabecalho(nome)
                self.assertIn("hooks:\n  PreToolUse:", cabecalho)
                self.assertIn('matcher: "Read|Grep|Glob|Write|Edit|Bash"', cabecalho)
                self.assertIn(f'command: "python \\"${{CLAUDE_PROJECT_DIR}}/guardas.py\\" {papel}"', cabecalho)

    def test_agentes_nao_recebem_o_claude_md_do_projeto(self):
        for nome in self.texto:
            self.assertIn("omitClaudeMd: true\n", self.cabecalho(nome))

    def test_gerador_nao_le_o_codigo_nem_os_testes_do_modulo(self):
        corpo = self.corpo("gerador-de-testes")
        self.assertIn("**sem ler a implementação dele**", corpo)
        self.assertIn("Ler **qualquer arquivo de `produto/scripts/`**", corpo)
        self.assertIn("Ler os testes que já existem para o módulo", corpo)
        self.assertIn("python interface.py <módulo>", corpo)
        self.assertIn("test_<módulo>_caixa_preta.py", corpo)
        self.assertIn("**Não conserte o teste para ele passar.**", corpo)
        self.assertIn("python executar.py", corpo)

    def test_avaliador_nao_edita_e_nunca_aprova_esperado(self):
        corpo = self.corpo("avaliador-de-resultados")
        self.assertIn("**Você não corrige nada.**", corpo)
        self.assertIn("**Nunca rode `python esperados.py aprovar`.**", corpo)
        self.assertIn("python mutar.py preparar", corpo)
        self.assertIn("git status --short", corpo)

    def test_comandos_citados_existem(self):
        for nome in ("interface", "executar", "mutar", "esperados", "guardas"):
            self.assertTrue((RAIZ / "desenvolvimento" / f"{nome}.py").is_file(), nome)
        self.assertTrue((RAIZ / "produto" / "scripts" / "skills.py").is_file())

    def test_documentos_apontam_para_os_agentes_e_para_o_claude_md(self):
        for nome in self.texto:
            self.assertIn(f".claude/agents/{nome}.md", self.leia_me)
        self.assertIn("@README.md", self.claude_md)
        self.assertTrue((RAIZ / "desenvolvimento" / "README.md").is_file())

    def test_agentes_ficam_fora_do_que_vai_para_o_usuario(self):
        raiz = RAIZ / ".claude" / "agents"
        self.assertFalse(list(raiz.glob("*gerador*")))
        self.assertFalse(list(raiz.glob("*avaliador-de-resultados*")))
        self.assertFalse((RAIZ / "desenvolvimento" / "agentes").exists(), "os roteiros antigos viraram os agentes reais")


class TestGuardas(unittest.TestCase):
    """O gancho de isolamento: o que cada papel pode e não pode fazer. A sessão dos agentes abre em desenvolvimento/."""

    CWD = RAIZ / "desenvolvimento"
    GIT = "git"

    def ev(self, ferramenta, **entrada):
        return {"tool_name": ferramenta, "tool_input": entrada, "cwd": str(self.CWD)}

    def bloqueia(self, papel, ferramenta, **entrada):
        motivo = guardas.decidir(papel, self.ev(ferramenta, **entrada))
        self.assertIsNotNone(motivo, f"{papel} {ferramenta} {entrada} devia ser bloqueado")
        self.assertTrue(motivo.startswith("Bloqueado"), motivo)

    def passa(self, papel, ferramenta, **entrada):
        self.assertIsNone(guardas.decidir(papel, self.ev(ferramenta, **entrada)), f"{papel} {ferramenta} {entrada} devia passar")

    def test_gerador_nao_le_o_codigo_dos_modulos(self):
        for caminho in ("../produto/scripts/silencio.py", str(RAIZ / "produto/scripts/fila.py"), "../produto/scripts/../scripts/estados.py"):
            with self.subTest(caminho=caminho):
                self.bloqueia("gerador", "Read", file_path=caminho)

    def test_gerador_nao_le_testes_que_ja_existem_mas_le_o_apoio_e_os_caixa_preta(self):
        self.bloqueia("gerador", "Read", file_path="../produto/testes/test_silencio.py")
        self.bloqueia("gerador", "Read", file_path="../produto/testes/test_telas.py")
        self.passa("gerador", "Read", file_path="../produto/testes/apoio.py")
        self.passa("gerador", "Read", file_path="../produto/testes/test_esperados.py")
        self.passa("gerador", "Read", file_path="../produto/testes/test_fila_caixa_preta.py")

    def test_gerador_le_o_contrato(self):
        for caminho in ("../docs/estrutura-tecnica.md", "../produto/schemas/vaga.json", "../produto/testes/telas/lote/entrada.json",
                        "../README.md", "../.claude/skills/minha-vaga/SKILL.md"):
            with self.subTest(caminho=caminho):
                self.passa("gerador", "Read", file_path=caminho)

    def test_ninguem_le_dados(self):
        for papel in ("gerador", "avaliador"):
            self.bloqueia(papel, "Read", file_path="../dados/config.json")
            self.bloqueia(papel, "Glob", path="../dados", pattern="*")

    def test_busca_do_gerador_precisa_de_pasta_permitida(self):
        self.bloqueia("gerador", "Grep", pattern="x")
        self.bloqueia("gerador", "Grep", pattern="x", path="../produto/scripts")
        self.bloqueia("gerador", "Grep", pattern="x", path="..")
        self.passa("gerador", "Grep", pattern="x", path="../docs")
        self.passa("gerador", "Glob", pattern="*.py", path="../produto/scripts")  # só nomes de arquivo

    def test_gerador_so_escreve_o_arquivo_de_teste_e_temporarios(self):
        self.passa("gerador", "Write", file_path="../produto/testes/test_fila_caixa_preta.py")
        self.passa("gerador", "Write", file_path="../produto/testes/test_fila_caixa_preta_decisoes.py")
        self.passa("gerador", "Write", file_path=str(guardas.TEMP / "sonda.py"))
        for caminho in ("../produto/scripts/fila.py", "../docs/estrutura-tecnica.md", "../produto/testes/test_fila.py",
                        "../produto/testes/apoio.py", "../produto/testes/telas/lote/esperado.texto.md", "../dados/x.json"):
            with self.subTest(caminho=caminho):
                self.bloqueia("gerador", "Write", file_path=caminho)
                self.bloqueia("gerador", "Edit", file_path=caminho)

    def test_gerador_so_roda_o_executor_e_a_interface(self):
        self.passa("gerador", "Bash", command="python executar.py -m unittest produto.testes.test_fila_caixa_preta")
        self.passa("gerador", "Bash", command="PYTHONIOENCODING=utf-8 python executar.py -m unittest produto.testes.test_x 2>&1 | tail -5")
        self.passa("gerador", "Bash", command="python interface.py silencio")
        self.passa("gerador", "Bash", command="python ../desenvolvimento/interface.py silencio && ls ../docs")
        for comando in ("python ../produto/scripts/silencio.py --help", "python -m unittest produto.testes.test_x",
                        "python -c \"print(1)\"", "python executar.py --tudo -m unittest produto.testes.test_x",
                        "cat ../produto/scripts/silencio.py", "type ..\\produto\\scripts\\silencio.py", "grep -r x ../produto/scripts",
                        "sed -n 1,20p ../produto/scripts/fila.py", f"{self.GIT} show HEAD:produto/scripts/fila.py",
                        f"{self.GIT} diff", "python interface.py silencio > saida.txt", "echo $(cat ../produto/scripts/fila.py)",
                        "ls ../docs | python executar.py x", "rm -rf ../produto"):
            with self.subTest(comando=comando):
                self.bloqueia("gerador", "Bash", command=comando)

    def test_avaliador_le_tudo_menos_dados_e_nao_escreve(self):
        self.passa("avaliador", "Read", file_path="../produto/scripts/silencio.py")
        self.passa("avaliador", "Grep", pattern="x", path="../produto/scripts")
        for ferramenta in ("Write", "Edit"):
            self.bloqueia("avaliador", ferramenta, file_path="../docs/x.md")
            self.bloqueia("avaliador", ferramenta, file_path=str(guardas.TEMP / "x.py"))

    def test_avaliador_so_usa_git_de_leitura(self):
        self.passa("avaliador", "Bash", command=f"{self.GIT} status --short && {self.GIT} diff --stat")
        self.passa("avaliador", "Bash", command=f"{self.GIT} log --oneline -5 | head -3")
        for sub in ("add -A", "commit -m x", "checkout -- .", "reset --hard", "stash", "push", "restore .", "clean -fd", "rm x", "branch -D x"):
            with self.subTest(git=sub):
                self.bloqueia("avaliador", "Bash", command=f"{self.GIT} {sub}")

    def test_avaliador_nunca_aprova_esperado_nem_regrava(self):
        self.passa("avaliador", "Bash", command="python esperados.py verificar")
        self.passa("avaliador", "Bash", command="python esperados.py diferencas")
        self.bloqueia("avaliador", "Bash", command="python esperados.py aprovar --revisado")
        self.bloqueia("avaliador", "Bash", command="python ../desenvolvimento/esperados.py aprovar --revisado")
        self.bloqueia("avaliador", "Bash", command="ATUALIZAR=1 python executar.py -m unittest produto.testes.test_telas")
        self.bloqueia("avaliador", "Bash", command="export ATUALIZAR=1 && python executar.py -m unittest produto.testes.test_telas")

    def test_avaliador_roda_testes_verificador_e_mutacao(self):
        for comando in ("python executar.py --tudo -m unittest discover -s produto/testes 2>&1 | tail -5",
                        "python executar.py -m unittest produto.testes.test_silencio_caixa_preta",
                        "python ../produto/scripts/skills.py conferir", "python interface.py silencio", "python mutar.py preparar",
                        "python mutar.py testar COPIA produto.testes.test_silencio_caixa_preta"):
            with self.subTest(comando=comando):
                self.passa("avaliador", "Bash", command=comando)
        for comando in ("python ../produto/scripts/skills.py gravar", "python ../produto/scripts/candidaturas.py enviar --id x",
                        "sed -i s/a/b/ ../produto/scripts/silencio.py", "rm -rf ../produto", "cp ../docs/x.md ../docs/y.md",
                        "echo x > ../docs/x.md", "python -c \"open('x','w')\""):
            with self.subTest(comando=comando):
                self.bloqueia("avaliador", "Bash", command=comando)

    def test_falha_do_proprio_gancho_bloqueia_em_vez_de_liberar(self):
        for papel in ("gerador", "avaliador"):
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro):
                self.assertEqual(guardas.main([papel], entrada="isto não é JSON"), 2)
            self.assertIn("não deixa passar", erro.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(guardas.main(["intruso"], entrada=json.dumps(self.ev("Read", file_path="../docs/x.md"))), 2)
            self.assertEqual(guardas.main([], entrada=json.dumps(self.ev("Read", file_path="../docs/x.md"))), 2)

    def test_codigo_de_saida_e_a_mensagem_do_bloqueio(self):
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            codigo = guardas.main(["gerador"], entrada=json.dumps(self.ev("Read", file_path="../produto/scripts/silencio.py")))
        self.assertEqual(codigo, 2)
        self.assertIn("produto/scripts", erro.getvalue())
        self.assertIn("interface.py", erro.getvalue())
        self.assertEqual(guardas.main(["gerador"], entrada=json.dumps(self.ev("Read", file_path="../docs/x.md"))), 0)

    def test_funciona_tambem_com_a_sessao_aberta_na_raiz(self):
        evento = {"tool_name": "Read", "tool_input": {"file_path": "produto/scripts/silencio.py"}, "cwd": str(RAIZ)}
        self.assertIsNotNone(guardas.decidir("gerador", evento))
        evento = {"tool_name": "Bash", "tool_input": {"command": "python desenvolvimento/executar.py -m unittest x"}, "cwd": str(RAIZ)}
        self.assertIsNone(guardas.decidir("gerador", evento))

    def test_o_gancho_roda_como_programa_e_le_a_entrada_padrao(self):
        evento = json.dumps(self.ev("Read", file_path="../produto/scripts/silencio.py"))
        r = subprocess.run([sys.executable, str(RAIZ / "desenvolvimento" / "guardas.py"), "gerador"], input=evento, capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Bloqueado pelo isolamento do gerador", r.stderr)


class TestExecutar(unittest.TestCase):
    TRACEBACK = ('Traceback (most recent call last):\n'
                 '  File "C:\\\\x\\\\sonda.py", line 7, in <module>\n'
                 '    silencio.dias_sem_novidade(r, h)\n'
                 '    ~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^\n'
                 '  File "{codigo}", line 35, in dias_sem_novidade\n'
                 '    return (hoje - ultima_novidade(registro)).days\n'
                 '            ~~~~~^~~~~~~~~~~~~~~~~~~~~~~~~~~~\n'
                 'TypeError: unsupported operand type(s)\n')

    def test_troca_o_quadro_do_codigo_e_deixa_o_resto(self):
        texto = self.TRACEBACK.format(codigo=RAIZ / "produto" / "scripts" / "silencio.py")
        saida = executar.ocultar_codigo(texto)
        self.assertNotIn("return (hoje", saida)
        self.assertNotIn("~~~~~^~~~", saida)
        self.assertIn("quadro de silencio.py, função dias_sem_novidade: código omitido de propósito", saida)
        self.assertIn("silencio.dias_sem_novidade(r, h)", saida)  # a linha do próprio script continua
        self.assertIn("TypeError: unsupported operand type(s)", saida)

    def test_quadro_de_fora_de_produto_scripts_fica_intacto(self):
        texto = self.TRACEBACK.format(codigo=RAIZ / "produto" / "testes" / "apoio.py")
        self.assertEqual(executar.ocultar_codigo(texto), texto)

    def test_texto_sem_traceback_passa_igual(self):
        for texto in ("", "OK\n", "Ran 3 tests in 0.1s\n\nOK\n", "linha sem quebra"):
            self.assertEqual(executar.ocultar_codigo(texto), texto)

    def test_rodando_de_verdade_o_erro_perde_o_codigo_e_o_tudo_o_mostra(self):
        with tempfile.TemporaryDirectory() as pasta:
            sonda = Path(pasta) / "sonda.py"
            sonda.write_text("import sys\nsys.path.insert(0, 'produto/scripts')\nimport silencio\n"
                             "print('antes')\nsilencio.dias_sem_novidade({'enviada_em': '2026-01-01', 'respostas': []}, 'x')\n", encoding="utf-8")
            executor = str(RAIZ / "desenvolvimento" / "executar.py")
            oculto = subprocess.run([sys.executable, executor, str(sonda)], capture_output=True, text=True, encoding="utf-8")
            completo = subprocess.run([sys.executable, executor, "--tudo", str(sonda)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(oculto.returncode, 1)
        self.assertIn("antes", oculto.stdout)
        self.assertIn("TypeError", oculto.stderr)
        self.assertIn("código omitido de propósito", oculto.stderr)
        self.assertNotIn(".days", oculto.stderr)
        self.assertIn(".days", completo.stderr)
        self.assertNotIn("omitido", completo.stderr)

    def test_sem_argumentos_diz_como_usar(self):
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            self.assertEqual(executar.main([]), 2)
        self.assertIn("Uso:", erro.getvalue())


class TestMutar(unittest.TestCase):
    """A cópia do avaliador: altera só a cópia, nunca o repositório."""

    @classmethod
    def setUpClass(cls):
        cls.copia = mutar.preparar()["copia"]
        cls.addClassCleanup(lambda: Path(cls.copia).exists() and mutar.limpar(cls.copia))

    def test_a_copia_nao_leva_git_nem_dados_e_fica_na_pasta_temporaria(self):
        copia = Path(self.copia)
        self.assertTrue((copia / "produto" / "scripts" / "silencio.py").is_file())
        self.assertFalse((copia / ".git").exists())
        self.assertFalse((copia / "dados").exists())
        self.assertTrue(str(copia.resolve()).startswith(str(mutar.TEMP)))

    def test_alterar_a_copia_e_detectar_pelo_teste_sem_tocar_no_repositorio(self):
        original = (RAIZ / "produto" / "scripts" / "silencio.py").read_text(encoding="utf-8")
        modulo = "produto.testes.test_silencio_caixa_preta"
        antes = mutar.testar(self.copia, [modulo])
        self.assertEqual((antes["resultado"], antes["detectado"], antes["falhas"]), ("ok", False, []))
        r = mutar.aplicar(self.copia, "produto/scripts/silencio.py", "AVISO_DIAS = 14", "AVISO_DIAS = 15")
        self.assertEqual((r["arquivo"], r["linha"]), ("produto/scripts/silencio.py", 10))
        depois = mutar.testar(self.copia, [modulo])
        self.assertEqual(depois["resultado"], "falhou")
        self.assertTrue(depois["detectado"])
        self.assertTrue(any("14" in f for f in depois["falhas"]))
        self.assertEqual((RAIZ / "produto" / "scripts" / "silencio.py").read_text(encoding="utf-8"), original)
        mutar.aplicar(self.copia, "produto/scripts/silencio.py", "AVISO_DIAS = 15", "AVISO_DIAS = 14")

    def test_recusa_trecho_que_nao_aparece_uma_so_vez(self):
        with self.assertRaisesRegex(mutar.ErroMutacao, "0 vezes"):
            mutar.aplicar(self.copia, "produto/scripts/silencio.py", "TRECHO_QUE_NAO_EXISTE", "x")
        with self.assertRaisesRegex(mutar.ErroMutacao, "vezes"):
            mutar.aplicar(self.copia, "produto/scripts/silencio.py", "def ", "async def ")
        with self.assertRaisesRegex(mutar.ErroMutacao, "igual"):
            mutar.aplicar(self.copia, "produto/scripts/silencio.py", "AVISO_DIAS", "AVISO_DIAS")

    def test_recusa_sair_da_copia_e_aceitar_o_repositorio_como_copia(self):
        with self.assertRaisesRegex(mutar.ErroMutacao, "não é um arquivo da cópia"):
            mutar.aplicar(self.copia, "../../x.txt", "a", "b")
        with self.assertRaisesRegex(mutar.ErroMutacao, "não é uma cópia"):
            mutar.aplicar(str(RAIZ), "produto/scripts/silencio.py", "AVISO_DIAS = 14", "AVISO_DIAS = 99")
        with self.assertRaisesRegex(mutar.ErroMutacao, "não é uma cópia"):
            mutar.limpar(str(RAIZ))
        with self.assertRaisesRegex(mutar.ErroMutacao, "não é uma cópia"):
            mutar.limpar(tempfile.gettempdir())

    def test_so_aceita_nome_de_modulo_de_teste(self):
        with self.assertRaises(mutar.ErroMutacao):
            mutar.testar(self.copia, ["produto.testes.test_x; rm -rf x"])
        with self.assertRaises(mutar.ErroMutacao):
            mutar.testar(self.copia, [])

    def test_linha_de_comando_saida_json_e_erro_em_json(self):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            self.assertEqual(mutar.main(["aplicar", self.copia, "produto/scripts/silencio.py", "NAO_EXISTE", "x"]), 1)
            self.assertEqual(mutar.main(["nada"]), 1)
        self.assertIn("erro", json.loads(erro.getvalue().splitlines()[0]))
        self.assertEqual(saida.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
