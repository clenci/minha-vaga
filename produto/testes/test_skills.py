import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402,F401
import proibidos  # noqa: E402
import skills  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]

SKILL_OK = """---
name: minha-vaga-triagem
description: Busca, avalia e decide vagas.
user-invocable: false
disallowed-tools: mcp__claude-in-chrome__*
---

# Triagem

Veja [buscar](buscar.md).
"""

LEITOR_OK = """---
name: leitor-de-fonte
description: Lê páginas.
tools: Read, Write, ToolSearch, mcp__claude-in-chrome__*
---

Corpo.

## Lista de proibidos

""" + "\n".join(f"- `{t}`" for t in proibidos.PROIBIDOS) + "\n\n## Outra seção\n"

AVALIADOR_OK = """---
name: avaliador-de-vaga
description: Avalia vagas.
tools: Read, Write, Glob, Grep
---

Corpo.
"""


def montar(tmp, skill=None, leitor=None, avaliador=None, procedimentos=None, extras=None):
    raiz = Path(tmp)
    (raiz / "produto" / "procedimentos").mkdir(parents=True)
    (raiz / "produto" / "scripts").mkdir()
    if skill is not None:
        pasta = raiz / ".claude" / "skills" / "minha-vaga-triagem"
        pasta.mkdir(parents=True)
        (pasta / "SKILL.md").write_text(skill, encoding="utf-8")
        for nome, texto in (extras or {}).items():
            (pasta / nome).write_text(texto, encoding="utf-8")
    agentes = raiz / ".claude" / "agents"
    agentes.mkdir(parents=True)
    if leitor is not None:
        (agentes / "leitor-de-fonte.md").write_text(leitor, encoding="utf-8")
    if avaliador is not None:
        (agentes / "avaliador-de-vaga.md").write_text(avaliador, encoding="utf-8")
    for nome, texto in (procedimentos or {}).items():
        (raiz / "produto" / "procedimentos" / nome).write_text(texto, encoding="utf-8")
    return raiz


class TestProdutoReal(unittest.TestCase):
    def test_tudo_o_que_existe_passa_na_conferencia(self):
        problemas = {a: p for a, p in skills.conferir().items() if p}
        self.assertEqual(problemas, {})

    def test_os_dois_agentes_e_os_quatro_procedimentos_existem(self):
        r = skills.conferir()
        for arquivo in ("agents/leitor-de-fonte.md", "agents/avaliador-de-vaga.md", "procedimentos/cv.md", "procedimentos/pretensao.md",
                        "procedimentos/importar-fatos.md", "procedimentos/apresentar-telas.md"):
            self.assertIn(arquivo, r)

    def test_as_skills_de_fontes_e_triagem_existem_com_seus_procedimentos(self):
        r = skills.conferir()
        for arquivo in ("minha-vaga-fontes/SKILL.md", "minha-vaga-fontes/escolher.md", "minha-vaga-fontes/diagnostico.md",
                        "minha-vaga-fontes/acesso.md", "minha-vaga-triagem/SKILL.md", "minha-vaga-triagem/buscar.md",
                        "minha-vaga-triagem/avaliar.md", "minha-vaga-triagem/decidir.md"):
            self.assertIn(arquivo, r)

    def test_as_cinco_skills_existem_e_a_de_alvos_tem_os_seus_procedimentos(self):
        r = skills.conferir()
        for nome in skills.SKILLS:
            self.assertIn(f"{nome}/SKILL.md", r)
        for arquivo in ("onboarding", "alvos", "fatos", "salario", "cv-base", "ajustes"):
            self.assertIn(f"minha-vaga-alvos/{arquivo}.md", r)
        self.assertIn("minha-vaga-fontes/perfil-e-referencia.md", r)

    def test_toda_porta_de_gravacao_e_usada_por_alguma_skill_ou_procedimento(self):
        texto = "".join(a.read_text(encoding="utf-8") for pasta in (RAIZ / ".claude", RAIZ / "produto" / "procedimentos") for a in pasta.rglob("*.md"))
        for sub in ("alvo", "fatos", "cv-base", "referencia-manual", "configurar", "ativar-alvo", "onboarding"):
            self.assertIn(f"gravar.py {sub}", texto, sub)

    def test_as_skills_de_candidaturas_e_a_orquestradora_existem(self):
        r = skills.conferir()
        for arquivo in ("minha-vaga/SKILL.md", "minha-vaga-candidaturas/SKILL.md", "minha-vaga-candidaturas/preparar.md",
                        "minha-vaga-candidaturas/enviar.md", "minha-vaga-candidaturas/acompanhar.md"):
            self.assertIn(arquivo, r)

    def test_a_orquestradora_e_digitavel_e_cobre_toda_acao_que_o_resumo_sugere(self):
        texto = (RAIZ / ".claude" / "skills" / "minha-vaga" / "SKILL.md").read_text(encoding="utf-8")
        campos, _, corpo = skills.ler_cabecalho(texto)
        self.assertNotIn("user-invocable", campos)
        self.assertIn("mcp__claude-in-chrome__*", campos["disallowed-tools"])
        ids = set(re.findall(r'"id": "(\w+)"', (RAIZ / "produto" / "scripts" / "resumo.py").read_text(encoding="utf-8").split("def proxima_acao")[1].split("def texto_da_acao")[0]))
        self.assertEqual(ids, {"onboarding", "enviar", "preparar", "decidir", "encerrar", "acompanhar", "buscar"})
        for id_ in ids:
            self.assertIn(f"`{id_}`", corpo, id_)

    def test_so_a_skill_de_fontes_pode_usar_o_navegador(self):
        fontes, _, _ = skills.ler_cabecalho((RAIZ / ".claude" / "skills" / "minha-vaga-fontes" / "SKILL.md").read_text(encoding="utf-8"))
        triagem, _, _ = skills.ler_cabecalho((RAIZ / ".claude" / "skills" / "minha-vaga-triagem" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertNotIn("disallowed-tools", fontes)
        self.assertIn("mcp__claude-in-chrome__*", triagem["disallowed-tools"])

    def test_a_lista_de_proibidos_do_leitor_e_a_do_script(self):
        texto = (RAIZ / ".claude" / "agents" / "leitor-de-fonte.md").read_text(encoding="utf-8")
        _, _, corpo = skills.ler_cabecalho(texto)
        self.assertEqual(skills._bloco_de_proibidos(corpo), list(proibidos.PROIBIDOS))

    def test_so_o_driver_e_o_leitor_citam_o_navegador(self):
        permitidos = {RAIZ / "produto" / "drivers" / "claude-in-chrome.md", RAIZ / ".claude" / "agents" / "leitor-de-fonte.md"}
        for pasta in (RAIZ / ".claude", RAIZ / "produto"):
            for arquivo in pasta.rglob("*.md"):
                if arquivo in permitidos:
                    continue
                _, _, corpo = skills.ler_cabecalho(arquivo.read_text(encoding="utf-8")) if arquivo.read_text(encoding="utf-8").startswith("---") else ({}, 0, arquivo.read_text(encoding="utf-8"))
                self.assertNotIn("mcp__claude-in-chrome", corpo, str(arquivo))

    def test_o_leitor_nao_tem_bash_e_o_avaliador_nao_navega(self):
        for nome, proibido in (("leitor-de-fonte", "Bash"), ("avaliador-de-vaga", "mcp__")):
            campos, _, _ = skills.ler_cabecalho((RAIZ / ".claude" / "agents" / f"{nome}.md").read_text(encoding="utf-8"))
            self.assertFalse(any(proibido in t for t in skills._lista(campos["tools"])), nome)


class TestCabecalho(unittest.TestCase):
    def test_le_campos_e_corpo(self):
        campos, problemas, corpo = skills.ler_cabecalho(SKILL_OK)
        self.assertEqual((campos["name"], campos["user-invocable"], problemas), ("minha-vaga-triagem", "false", []))
        self.assertIn("# Triagem", corpo)

    def test_cabecalho_ausente_aberto_ou_fora_do_formato(self):
        self.assertTrue(skills.ler_cabecalho("# sem cabeçalho")[1])
        self.assertTrue(skills.ler_cabecalho("---\nname: x\n")[1])
        self.assertTrue(skills.ler_cabecalho("---\nname: x\n  filho: y\n---\n")[1])
        self.assertTrue(skills.ler_cabecalho("---\nname: x\nname: y\n---\n")[1])


class TestSkill(unittest.TestCase):
    def conferir(self, skill, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = montar(tmp, skill=skill, **kw)
            return skills.conferir(raiz)

    def test_skill_correta_passa(self):
        r = self.conferir(SKILL_OK, extras={"buscar.md": "Procedimento de busca."})
        self.assertEqual({a: p for a, p in r.items() if p}, {})

    def test_campo_com_nome_errado_e_apontado(self):
        r = self.conferir(SKILL_OK.replace("user-invocable", "user-invokable"))
        problemas = r["minha-vaga-triagem/SKILL.md"]
        self.assertTrue(any("user-invokable" in p for p in problemas))
        self.assertTrue(any("user-invocable: false" in p for p in problemas))

    def test_especialista_digitavel_ou_sem_bloqueio_do_navegador(self):
        r = self.conferir(SKILL_OK.replace("user-invocable: false\n", "").replace("disallowed-tools: mcp__claude-in-chrome__*\n", ""))
        problemas = " ".join(r["minha-vaga-triagem/SKILL.md"])
        self.assertIn("user-invocable: false", problemas)
        self.assertIn("disallowed-tools", problemas)

    def test_disable_model_invocation_e_proibido(self):
        r = self.conferir(SKILL_OK.replace("---\n\n#", "disable-model-invocation: true\n---\n\n#"))
        self.assertTrue(any("disable-model-invocation" in p for p in r["minha-vaga-triagem/SKILL.md"]))

    def test_procedimento_sem_citacao_no_skill_md(self):
        r = self.conferir(SKILL_OK, extras={"orfao.md": "texto"})
        self.assertTrue(any("não é citado" in p for p in r["minha-vaga-triagem/orfao.md"]))

    def test_link_quebrado(self):
        r = self.conferir(SKILL_OK + "\n[x](sumiu.md)\n", extras={"buscar.md": "ok"})
        self.assertTrue(any("sumiu.md" in p for p in r["minha-vaga-triagem/SKILL.md"]))

    def test_skill_fora_das_cinco(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = montar(tmp)
            pasta = raiz / ".claude" / "skills" / "outra"
            pasta.mkdir(parents=True)
            (pasta / "SKILL.md").write_text(SKILL_OK.replace("minha-vaga-triagem", "outra"), encoding="utf-8")
            self.assertTrue(any("não está entre as cinco" in p for p in skills.conferir(raiz)["outra/SKILL.md"]))

    def test_roteamento_incompleto_da_orquestradora(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = montar(tmp)
            pasta = raiz / ".claude" / "skills" / "minha-vaga"
            pasta.mkdir(parents=True)
            (pasta / "SKILL.md").write_text("---\nname: minha-vaga\ndescription: Orquestra.\n---\n\n| `alvos` | minha-vaga-alvos |\n", encoding="utf-8")
            problemas = " ".join(skills.conferir(raiz)["minha-vaga/SKILL.md"])
            self.assertIn("argumento buscar", problemas)
            self.assertNotIn("argumento alvos", problemas)
            self.assertIn("a skill minha-vaga-alvos, do roteamento, não existe", problemas)


class TestAgentes(unittest.TestCase):
    def conferir(self, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            return skills.conferir(montar(tmp, **kw))

    def test_agentes_corretos_passam(self):
        r = self.conferir(leitor=LEITOR_OK, avaliador=AVALIADOR_OK)
        self.assertEqual({a: p for a, p in r.items() if p}, {})

    def test_leitor_com_bash_ou_sem_tools(self):
        r = self.conferir(leitor=LEITOR_OK.replace("Read, Write", "Read, Write, Bash"))
        self.assertTrue(any("Bash" in p for p in r["agents/leitor-de-fonte.md"]))
        r = self.conferir(leitor=LEITOR_OK.replace("tools: Read, Write, ToolSearch, mcp__claude-in-chrome__*\n", ""))
        self.assertTrue(any("falta tools" in p for p in r["agents/leitor-de-fonte.md"]))

    def test_lista_de_proibidos_diferente(self):
        r = self.conferir(leitor=LEITOR_OK.replace("- `seguir`\n", ""))
        self.assertTrue(any("proibidos.py" in p for p in r["agents/leitor-de-fonte.md"]))

    def test_avaliador_nao_pode_navegar(self):
        r = self.conferir(avaliador=AVALIADOR_OK.replace("Glob, Grep", "Glob, mcp__claude-in-chrome__*"))
        self.assertTrue(any("não navega" in p for p in r["agents/avaliador-de-vaga.md"]))

    def test_campo_de_agente_com_nome_errado(self):
        r = self.conferir(avaliador=AVALIADOR_OK.replace("tools:", "disallowedtools: Bash\ntools:"))
        self.assertTrue(any("disallowedtools" in p for p in r["agents/avaliador-de-vaga.md"]))


class TestComandosECaminhos(unittest.TestCase):
    def test_comando_correto(self):
        self.assertEqual(skills.conferir_comandos("`python produto/scripts/fila.py lote --numero 2 --formato texto`"), [])
        self.assertEqual(skills.conferir_comandos("rode `gravar.py configurar --campo a --valor 1`"), [])

    def test_script_subcomando_e_opcao_inexistentes(self):
        self.assertTrue(skills.conferir_comandos("python produto/scripts/naoexiste.py x"))
        self.assertTrue(skills.conferir_comandos("`fila.py sumir --id 1`"))
        problemas = skills.conferir_comandos("`candidaturas.py enviar --id 1 --quando hoje`")
        self.assertTrue(any("--quando" in p for p in problemas))

    def test_comando_de_script_sem_subcomando(self):
        self.assertEqual(skills.conferir_comandos("`renderizar.py lote --formato texto --dados -`"), [])

    def test_caminhos(self):
        self.assertEqual(skills.conferir_caminhos("veja `produto/procedimentos/cv.md` e `produto/fontes/<fonte>/playbook.md`"), [])
        self.assertTrue(skills.conferir_caminhos("veja `produto/procedimentos/nada.md`"))

    def test_caminhos_da_pasta_claude(self):
        self.assertEqual(skills.conferir_caminhos("leia `.claude/skills/minha-vaga-fontes/acesso.md`"), [])
        self.assertEqual(skills.conferir_caminhos("leia `.claude/skills/minha-vaga-fontes/nada.md`"),
                         ["o caminho .claude/skills/minha-vaga-fontes/nada.md não existe"])

    def test_navegador_so_no_driver_e_no_leitor(self):
        self.assertTrue(skills.conferir_texto("use mcp__claude-in-chrome__navigate"))


if __name__ == "__main__":
    unittest.main()
