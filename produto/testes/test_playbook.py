import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import fontes  # noqa: E402
import playbook  # noqa: E402
import proibidos  # noqa: E402

DRIVER = Path(__file__).resolve().parents[1] / "drivers" / "claude-in-chrome.md"

MODELO = """# Fonte de teste

## Identificação
Registrado. Não exige login.

## Consultas
Endereço por termo.

## Extratores
Lista e vaga.

## Controles de leitura

| Controle | Texto visível | Seletor | Efeito |
|---|---|---|---|
| ver_mais | Ver mais | `button.mais` | Expande a descrição |
| proxima | Próxima página | `a.proxima` | Carrega a página seguinte |

## Leitura de vaga
Abrir e ler o texto.

## Limites
40 vagas por execução.

## Problemas conhecidos
Nenhum.

## Amostras
vaga.txt
"""


def sem(texto, secao):
    import re
    return re.sub(rf"^## {secao}\n.*?(?=^## |\Z)", "", texto, flags=re.S | re.M)


class TestProibidos(unittest.TestCase):
    def test_controles_de_candidatura_salvar_conectar_seguir_enviar_alerta_e_mensagem(self):
        for texto in ("Candidatar-se", "Candidatura simplificada", "CANDIDATE-SE", "Easy Apply", "Apply now", "Salvar vaga", "Save",
                      "Conectar", "Connect", "Seguir empresa", "Follow", "Enviar mensagem", "Send message", "Submit", "Criar alerta",
                      "Ative um alerta para vagas semelhantes", "Message", "Enviar currículo"):
            self.assertIsNotNone(proibidos.casa(texto), texto)

    def test_controles_de_leitura_sao_permitidos(self):
        for texto in ("Ver mais", "… mais", "Próxima página", "Mostrar mais resultados", "Ver detalhes da vaga", "Abrir painel de detalhe",
                      "Descrição completa", "Sobre a vaga", "Resultados", "Descendente", "Reenviar"):
            self.assertIsNone(proibidos.casa(texto), texto)

    def test_ignora_acento_e_caixa(self):
        self.assertEqual(proibidos.casa("  SALVÁR   VAGA "), "salvar")

    def test_linha_de_comando_sai_com_codigo_1_quando_proibido(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(proibidos.main(["verificar", "--texto", "Ver mais"]), 0)
            self.assertEqual(proibidos.main(["verificar", "--texto", "Candidatar-se"]), 1)
        linhas = [json.loads(l) for l in saida.getvalue().splitlines()]
        self.assertEqual([l["permitido"] for l in linhas], [True, False])


class TestPlaybook(unittest.TestCase):
    def test_playbook_completo_e_valido(self):
        self.assertEqual(playbook.conferir_playbook(MODELO), [])

    def test_secao_ausente_ou_vazia(self):
        self.assertIn("falta a seção 'Limites'", playbook.conferir_playbook(sem(MODELO, "Limites")))
        vazio = MODELO.replace("40 vagas por execução.\n", "\n")
        self.assertIn("a seção 'Limites' está vazia", playbook.conferir_playbook(vazio))

    def test_controle_proibido_reprova_o_playbook(self):
        ruim = MODELO.replace("| Ver mais |", "| Candidatar-se |")
        problemas = playbook.conferir_playbook(ruim)
        self.assertEqual(len(problemas), 1)
        self.assertIn("termo proibido 'candidat'", problemas[0])

    def test_controle_sem_seletor_ou_efeito(self):
        ruim = MODELO.replace("| `button.mais` |", "|  |")
        self.assertTrue(any("seletor e de efeito" in p for p in playbook.conferir_playbook(ruim)))

    def test_fonte_sem_controles_diz_nenhum(self):
        sem_tabela = MODELO.split("| Controle")[0] + "Nenhum controle: a fonte usa só endereços.\n\n## Leitura de vaga" + MODELO.split("## Leitura de vaga")[1]
        self.assertEqual(playbook.conferir_playbook(sem_tabela), [])
        sem_nada = MODELO.split("| Controle")[0] + "Texto qualquer.\n\n## Leitura de vaga" + MODELO.split("## Leitura de vaga")[1]
        self.assertTrue(any("nem a palavra 'nenhum'" in p for p in playbook.conferir_playbook(sem_nada)))

    def test_tabela_com_colunas_erradas(self):
        ruim = MODELO.replace("| Controle | Texto visível | Seletor | Efeito |", "| Nome | Texto | Seletor | Efeito |")
        self.assertTrue(any("colunas" in p for p in playbook.conferir_playbook(ruim)))

    def test_identificacao_precisa_dizer_a_origem(self):
        ruim = MODELO.replace("Registrado. Não exige login.", "Não exige login.")
        self.assertTrue(any("origem" in p for p in playbook.conferir_playbook(ruim)))

    def test_fonte_do_catalogo_sem_playbook(self):
        import tempfile
        original = fontes.PASTA
        with tempfile.TemporaryDirectory() as vazia:
            (Path(vazia) / "catalogo.json").write_bytes((original / "catalogo.json").read_bytes())
            fontes.PASTA = Path(vazia)
            try:
                self.assertIn("não existe", playbook.conferir("linkedin")["linkedin"][0])
            finally:
                fontes.PASTA = original

    def test_fonte_fora_do_catalogo(self):
        with self.assertRaises(fontes.ErroFontes):
            playbook.conferir("monster")


class TestPlaybooksDoProduto(unittest.TestCase):
    """Os playbooks reais do repositório. Cada fonte do catálogo que já tem playbook precisa estar conferida."""

    def test_todo_playbook_existente_passa_na_conferencia(self):
        for f in fontes.catalogo():
            if (fontes.PASTA / f["id"] / "playbook.md").is_file():
                self.assertEqual(playbook.conferir(f["id"])[f["id"]], [], f["id"])

    def test_nenhuma_pasta_de_fonte_fora_do_catalogo(self):
        ids = {f["id"] for f in fontes.catalogo()}
        pastas = {p.name for p in fontes.PASTA.iterdir() if p.is_dir()}
        self.assertEqual(pastas - ids, set())


class TestDriver(unittest.TestCase):
    def setUp(self):
        self.texto = DRIVER.read_text(encoding="utf-8")

    def test_mapeia_as_seis_acoes_abstratas(self):
        for acao in ("abrir(endereco)", "esperar(segundos)", "rolar(alvo, vezes)", "extrair(extrator)", "revelar(controle)", "fechar_aba()"):
            self.assertIn(acao, self.texto)

    def test_declara_os_quatro_estados_da_fonte(self):
        for estado in ("`ok`", "`login_necessario`", "`verificacao`", "`quebrada`"):
            self.assertIn(estado, self.texto)

    def test_manda_conferir_a_lista_de_proibidos_antes_de_revelar(self):
        self.assertIn("lista de proibidos", self.texto)
        self.assertIn("proibidos.py", self.texto)

    def test_so_o_driver_cita_as_ferramentas_do_navegador(self):
        raiz = Path(__file__).resolve().parents[1]
        for arquivo in list((raiz / "fontes").rglob("*.md")):
            self.assertNotIn("mcp__claude-in-chrome", arquivo.read_text(encoding="utf-8"), arquivo.name)


if __name__ == "__main__":
    unittest.main()
