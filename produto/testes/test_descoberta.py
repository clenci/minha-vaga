import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import descoberta  # noqa: E402
import preferencias  # noqa: E402
import texto  # noqa: E402


def candidata(id_fonte="1", titulo="Head de Engenharia", empresa="Empresa A", local="São Paulo, SP"):
    return {"id_fonte": id_fonte, "titulo": titulo, "empresa": empresa, "local": local, "url": f"https://exemplo.com/{id_fonte}"}


class TestTexto(unittest.TestCase):
    def test_normalizacao(self):
        self.assertEqual(texto.normalizar("  Gerente de Arquitetura – Sênior! "), "gerente de arquitetura senior")

    def test_empresa_sem_sufixo_societario(self):
        self.assertEqual(texto.normalizar_empresa("Empresa A Ltda."), "empresa a")
        self.assertEqual(texto.normalizar_empresa("Empresa A S.A."), "empresa a")
        self.assertEqual(texto.normalizar_empresa("Ltda"), "ltda")

    def test_chave_de_duplicidade(self):
        self.assertEqual(texto.chave_duplicidade("Empresa A Ltda.", "Head de Engenharia"), "empresa a|head de engenharia")
        self.assertEqual(texto.chave_duplicidade("EMPRESA A", "head de engenharia"), texto.chave_duplicidade("Empresa A Ltda", "Head de Engenharia"))


class TestPreferencias(apoio.BaseDados):
    def test_adicionar_listar_editar_remover(self):
        r = preferencias.adicionar("excluir_empresa", "Empresa X")
        self.assertEqual((r["id"], r["origem"], r["criada_em"]), ("r1", "manual", "2026-12-20"))
        r2 = preferencias.adicionar("excluir_termo_titulo", "estágio", origem="linkedin-1")
        self.assertEqual((r2["id"], r2["origem"]), ("r2", "linkedin-1"))
        preferencias.editar("r1", "Empresa Y")
        self.assertEqual([x["valor"] for x in preferencias.listar()], ["Empresa Y", "estágio"])
        preferencias.remover("r1")
        self.assertEqual([x["id"] for x in preferencias.listar()], ["r2"])
        self.assertEqual(preferencias.adicionar("excluir_fonte", "indeed")["id"], "r3")

    def test_mudancas_viram_eventos(self):
        preferencias.adicionar("excluir_empresa", "Empresa X")
        preferencias.remover("r1")
        eventos = armazem.ler_eventos("r1")
        self.assertEqual([e["tipo"] for e in eventos], ["config", "config"])
        self.assertIn("removida", eventos[-1]["detalhe"])

    def test_duplicada_e_recusada_pela_forma_normalizada(self):
        preferencias.adicionar("excluir_empresa", "Empresa X Ltda")
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.adicionar("excluir_empresa", "empresa x")

    def test_tipo_e_valor_invalidos(self):
        for tipo, valor in (("inventado", "x"), ("excluir_empresa", "  "), ("excluir_modalidade", "no-mar")):
            with self.assertRaises(preferencias.ErroPreferencia):
                preferencias.adicionar(tipo, valor)
        self.assertEqual(preferencias.listar(), [])

    def test_regra_inexistente(self):
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.remover("r9")


class TestIngestao(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        self.alvo = apoio.alvo(exclusoes={"empresas": ["Empresa X"], "termos_titulo": ["estágio", "júnior"]})
        armazem.gravar_alvo(self.alvo)

    def ingerir(self, candidatas, fonte="linkedin", alvos=None):
        return descoberta.ingerir(fonte, candidatas, [self.alvo] if alvos is None else alvos)

    def test_vaga_nova_e_registrada_com_evento(self):
        r = self.ingerir([candidata()])
        self.assertEqual(r["novas"], ["linkedin-1"])
        vaga = armazem.ler_vaga("linkedin-1")
        self.assertEqual((vaga["estado"], vaga["chave_duplicidade"], vaga["capturada_em"]), ("nova", "empresa a|head de engenharia", "2026-12-20"))
        self.assertEqual(vaga["modalidade"], "nao_informada")
        self.assertEqual([e["tipo"] for e in armazem.ler_eventos("linkedin-1")], ["captura"])

    def test_candidata_sem_campo_obrigatorio_nao_grava_nenhuma_do_lote(self):
        completa, sem_empresa = candidata("1"), candidata("2")
        del sem_empresa["empresa"]
        with self.assertRaisesRegex(descoberta.ErroDescoberta, "candidata 2 não tem empresa.*Nada foi gravado"):
            self.ingerir([completa, sem_empresa])
        self.assertIsNone(armazem.ler_vaga("linkedin-1"))
        self.assertEqual(armazem.ler_eventos("linkedin-1"), [])

    def test_memoria_remove_vaga_ja_vista_em_qualquer_estado(self):
        self.ingerir([candidata("1"), candidata("2", titulo="Gerente de Plataforma", empresa="Empresa B")])
        r = self.ingerir([candidata("1"), candidata("2", titulo="Gerente de Plataforma", empresa="Empresa B"), candidata("3", titulo="Outro", empresa="Empresa C")])
        self.assertEqual((r["ja_vistas"], r["novas"]), (["linkedin-1", "linkedin-2"], ["linkedin-3"]))

    def test_vaga_filtrada_tambem_fica_na_memoria(self):
        self.ingerir([candidata("1", empresa="Empresa X")])
        r = self.ingerir([candidata("1", empresa="Empresa X")])
        self.assertEqual(r["ja_vistas"], ["linkedin-1"])
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "filtrada")

    def test_mesma_vaga_em_outra_fonte_e_reconhecida(self):
        self.ingerir([candidata("1", empresa="Empresa A Ltda.")])
        r = self.ingerir([candidata("77", empresa="EMPRESA A", titulo="head de engenharia")], fonte="gupy")
        self.assertEqual(r["duplicadas"], [{"id": "gupy-77", "igual_a": "linkedin-1"}])
        self.assertIsNone(armazem.ler_vaga("gupy-77"))

    def test_duplicidade_dentro_do_mesmo_lote(self):
        r = self.ingerir([candidata("1"), candidata("2")])
        self.assertEqual((r["novas"], len(r["duplicadas"])), (["linkedin-1"], 1))

    def test_empresa_excluida_no_alvo(self):
        r = self.ingerir([candidata("1", empresa="Empresa X Brasil")])
        self.assertEqual(r["filtradas"][0]["id"], "linkedin-1")
        vaga = armazem.ler_vaga("linkedin-1")
        self.assertEqual(vaga["estado"], "filtrada")
        self.assertIn("Empresa X", vaga["motivo"])
        self.assertEqual([e["tipo"] for e in armazem.ler_eventos("linkedin-1")], ["captura", "filtro"])

    def test_termo_de_titulo_excluido_respeita_palavra_inteira(self):
        r = self.ingerir([candidata("1", titulo="Vaga de Estágio em Dados"), candidata("2", titulo="Engenheiro Júnior", empresa="Empresa B"),
                          candidata("3", titulo="Head de Estagiários Sênior", empresa="Empresa C")])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1", "linkedin-2"])
        self.assertEqual(r["novas"], ["linkedin-3"])

    def test_regras_globais_valem_para_todos(self):
        preferencias.adicionar("excluir_empresa", "Empresa G")
        preferencias.adicionar("excluir_termo_titulo", "vendas")
        preferencias.adicionar("excluir_fonte", "indeed")
        r = self.ingerir([candidata("1", empresa="Empresa G"), candidata("2", titulo="Gerente de Vendas", empresa="Empresa B")])
        self.assertEqual(len(r["filtradas"]), 2)
        r = self.ingerir([candidata("3", titulo="Outro", empresa="Empresa C")], fonte="indeed")
        self.assertIn("Fonte excluída", r["filtradas"][0]["motivo"])

    def test_com_varios_alvos_so_barra_quando_todos_barram(self):
        outro = apoio.alvo("Arquitetura", exclusoes={"empresas": ["Empresa B"]})
        r = self.ingerir([candidata("1", empresa="Empresa X"), candidata("2", empresa="Empresa X")], alvos=[self.alvo, outro])
        self.assertEqual(r["filtradas"], [])
        both = apoio.alvo("Arquitetura", exclusoes={"empresas": ["Empresa X"]})
        r = self.ingerir([candidata("5", empresa="Empresa X", titulo="Outro")], alvos=[self.alvo, both])
        self.assertEqual(len(r["filtradas"]), 1)

    def test_sem_alvos_so_valem_as_regras_globais(self):
        r = self.ingerir([candidata("1", empresa="Empresa X")], alvos=[])
        self.assertEqual(r["novas"], ["linkedin-1"])

    def test_a_busca_vira_evento_com_o_resumo(self):
        descoberta.ingerir("linkedin", [candidata("1")], [self.alvo], vistas=25)
        evento = [e for e in armazem.ler_eventos() if e["tipo"] == "busca"][0]
        self.assertIn("1 novas", evento["detalhe"])
        self.assertIn("25 vistas", evento["detalhe"])

    def test_busca_sem_novidade(self):
        self.ingerir([candidata("1")])
        r = self.ingerir([candidata("1")])
        self.assertEqual((r["novas"], r["filtradas"]), ([], []))


class TestFiltroDepoisDaLeitura(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        self.alvo = apoio.alvo()  # remoto no Brasil e híbrido em São Paulo, até 2 dias
        armazem.gravar_alvo(self.alvo)

    def filtrar(self, **mudancas):
        armazem.gravar_vaga(apoio.vaga("linkedin-1", **mudancas))
        return descoberta.filtrar_leitura("linkedin-1")

    def test_remoto_passa(self):
        self.assertEqual(self.filtrar(modalidade="remoto", local="Brasil")["resultado"], "segue")

    def test_hibrido_dentro_do_limite_de_dias_passa(self):
        self.assertEqual(self.filtrar(modalidade="hibrido", local="São Paulo, SP", dias_presenciais=2)["resultado"], "segue")

    def test_hibrido_acima_do_limite_e_barrado(self):
        r = self.filtrar(modalidade="hibrido", local="São Paulo, SP", dias_presenciais=4)
        self.assertEqual(r["resultado"], "filtrada")
        self.assertIn("fora dos formatos", r["motivo"])

    def test_presencial_em_outra_cidade_e_barrado(self):
        self.assertEqual(self.filtrar(modalidade="presencial", local="Campinas, SP")["resultado"], "filtrada")

    def test_presencial_exige_par_presencial_ou_hibrido_na_cidade(self):
        # o par híbrido não aceita presencial integral
        self.assertEqual(self.filtrar(modalidade="presencial", local="São Paulo, SP")["resultado"], "filtrada")
        armazem.gravar_alvo({**self.alvo, "formatos": [{"local": "São Paulo, SP", "modalidade": "presencial", "dias_presenciais_max": None}]})
        armazem.gravar_vaga(apoio.vaga("linkedin-2", modalidade="presencial", local="São Paulo, SP"))
        self.assertEqual(descoberta.filtrar_leitura("linkedin-2")["resultado"], "segue")

    def test_dado_ausente_nunca_barra(self):
        self.assertEqual(self.filtrar(modalidade="nao_informada", local=None)["resultado"], "segue")
        self.assertEqual(self.filtrar(modalidade="hibrido", local=None, dias_presenciais=None)["resultado"], "segue")

    def test_modalidade_excluida_nas_preferencias_globais(self):
        preferencias.adicionar("excluir_modalidade", "presencial")
        armazem.gravar_alvo({**self.alvo, "formatos": [{"local": "Campinas, SP", "modalidade": "presencial", "dias_presenciais_max": None}]})
        r = self.filtrar(modalidade="presencial", local="Campinas, SP")
        self.assertEqual(r["resultado"], "filtrada")
        self.assertIn("Modalidade excluída", r["motivo"])

    def test_com_varios_alvos_basta_um_aceitar(self):
        armazem.gravar_alvo(apoio.alvo("Arquitetura", formatos=[{"local": "Campinas, SP", "modalidade": "presencial", "dias_presenciais_max": None}]))
        self.assertEqual(self.filtrar(modalidade="presencial", local="Campinas, SP")["resultado"], "segue")

    def test_alvo_inativo_nao_conta(self):
        armazem.gravar_alvo(apoio.alvo("Arquitetura", ativo=False, formatos=[{"local": "Campinas, SP", "modalidade": "presencial", "dias_presenciais_max": None}]))
        self.assertEqual(self.filtrar(modalidade="presencial", local="Campinas, SP")["resultado"], "filtrada")

    def test_filtrada_grava_motivo_e_evento(self):
        self.filtrar(modalidade="presencial", local="Campinas, SP")
        vaga = armazem.ler_vaga("linkedin-1")
        self.assertEqual(vaga["estado"], "filtrada")
        self.assertTrue(vaga["motivo"])
        self.assertEqual(armazem.ler_eventos("linkedin-1")[-1]["tipo"], "filtro")

    def test_so_vale_para_vaga_nova(self):
        r = self.filtrar(estado="avaliada", modalidade="presencial", local="Campinas, SP")
        self.assertEqual(r["resultado"], "ignorada")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "avaliada")


class TestEntradaManual(apoio.BaseDados):
    def test_registra_com_descricao(self):
        r = descoberta.registrar_manual("Head de Engenharia", "Empresa A", url="https://exemplo.com/v/1", local="São Paulo, SP", descricao="Texto da vaga.")
        self.assertEqual(r["resultado"], "registrada")
        vaga = armazem.ler_vaga(r["id"])
        self.assertEqual((vaga["fonte"], vaga["estado"], vaga["lida_em"]), ("manual", "nova", "2026-12-20"))
        self.assertEqual(armazem.caminho("vagas", r["id"] + ".md").read_text(encoding="utf-8"), "Texto da vaga.")
        self.assertEqual(armazem.ler_eventos(r["id"])[0]["detalhe"], "entrada manual")

    def test_nao_aplica_o_filtro(self):
        armazem.gravar_alvo(apoio.alvo(exclusoes={"empresas": ["Empresa X"]}))
        r = descoberta.registrar_manual("Head de Engenharia", "Empresa X")
        self.assertEqual(armazem.ler_vaga(r["id"])["estado"], "nova")

    def test_vaga_ja_conhecida_nao_duplica(self):
        descoberta.ingerir("linkedin", [candidata("1")], [])
        r = descoberta.registrar_manual("Head de Engenharia", "Empresa A Ltda")
        self.assertEqual((r["resultado"], r["id"], r["estado"]), ("duplicada", "linkedin-1", "nova"))
        self.assertEqual(len(armazem.listar_vagas()), 1)

    def test_id_estavel_para_a_mesma_entrada(self):
        a = descoberta.registrar_manual("Cargo", "Empresa A", url="https://x.com/1")
        self.assertTrue(a["id"].startswith("manual-"))


class TestLinhaDeComando(apoio.BaseDados):
    def test_ingerir_e_filtrar(self):
        armazem.gravar_alvo(apoio.alvo())
        arquivo = Path(self.pasta) / "candidatas.json"
        arquivo.write_text(json.dumps([candidata("1"), candidata("2", titulo="Outro", empresa="Empresa B")]), encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(descoberta.main(["ingerir", "--fonte", "linkedin", "--alvo", "Liderança de engenharia", "--candidatas", str(arquivo), "--vistas", "10"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["novas"], ["linkedin-1", "linkedin-2"])
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(descoberta.main(["filtrar", "--id", "linkedin-1"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["resultado"], "segue")

    def test_alvo_inexistente_e_erro(self):
        arquivo = Path(self.pasta) / "c.json"
        arquivo.write_text("[]", encoding="utf-8")
        self.assertEqual(descoberta.main(["ingerir", "--fonte", "linkedin", "--alvo", "Nenhum", "--candidatas", str(arquivo)]), 1)


if __name__ == "__main__":
    unittest.main()
