"""Testes de caixa-preta do módulo `descoberta`: memória do que já foi visto (1.4), filtro pelos
alvos (1.5) e entrada manual (1.6).

Escritos a partir do contrato (docs/ e produto/schemas/) e da interface pública do módulo,
sem ler a implementação. Cada teste cita a afirmação do contrato de que deriva.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import descoberta  # noqa: E402
import preferencias  # noqa: E402

SCRIPT = RAIZ / "produto" / "scripts" / "descoberta.py"
ESTADOS = ["nova", "filtrada", "avaliada", "candidatar", "preparada", "descartada", "expirada", "enviada"]

REMOTO_BRASIL = {"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}


def cand(id_fonte, titulo="Head de Engenharia", empresa="Empresa A", local="São Paulo, SP"):
    """Uma candidata no formato da operação `buscar` (docs/estrutura-tecnica.md, 6.1)."""
    return {"id_fonte": str(id_fonte), "titulo": titulo, "empresa": empresa, "local": local,
            "url": f"https://exemplo.com/{id_fonte}"}


def hibrido(local, maximo):
    return {"local": local, "modalidade": "hibrido", "dias_presenciais_max": maximo}


def presencial(local):
    return {"local": local, "modalidade": "presencial", "dias_presenciais_max": None}


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.iniciar()

    def gravar_alvo(self, nome="Liderança de engenharia", **mudancas):
        alvo = apoio.alvo(nome, **mudancas)
        armazem.gravar_alvo(alvo)
        return alvo

    def estado(self, id_):
        v = armazem.ler_vaga(id_)
        return v["estado"] if v else None

    def vaga_lida(self, id_, **mudancas):
        """Uma vaga nova, já lida, com os campos que o filtro de depois da leitura usa."""
        armazem.gravar_vaga(apoio.vaga(id_, lida_em=apoio.HOJE, **mudancas))

    def ids_das_vagas(self):
        return sorted(v["id"] for v in armazem.listar_vagas())

    def cli(self, *args, entrada=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                              encoding="utf-8", input=entrada, env=env, cwd=str(RAIZ))

    def arquivo_temporario(self, nome, conteudo):
        pasta = tempfile.mkdtemp(prefix="minha-vaga-entrada-")
        self.addCleanup(shutil.rmtree, pasta, ignore_errors=True)
        caminho = Path(pasta) / nome
        caminho.write_text(conteudo, encoding="utf-8", newline="\n")
        return str(caminho)


# ---------------------------------------------------------------------------------------------
# 1.3/1.4: o que a captura registra e a memória do que já foi visto
# ---------------------------------------------------------------------------------------------

class TestCapturaEDuplicidade(Base):
    def test_candidata_nova_vira_vaga_nova_com_id_fonte_traco_id_da_fonte(self):
        """docs/estrutura-tecnica.md, 2: «Identidade da vaga: `<fonte>-<id da fonte>`»; 5: vaga capturada nasce `nova`."""
        r = descoberta.ingerir("linkedin", [cand("4482151173", "Head de Engenharia", "Empresa A", "São Paulo, SP")])
        self.assertEqual(r["novas"], ["linkedin-4482151173"])
        v = armazem.ler_vaga("linkedin-4482151173")
        self.assertEqual(v["estado"], "nova")
        self.assertEqual(v["fonte"], "linkedin")
        self.assertEqual(v["id_fonte"], "4482151173")
        self.assertEqual(v["empresa"], "Empresa A")
        self.assertEqual(v["titulo"], "Head de Engenharia")
        self.assertEqual(v["local"], "São Paulo, SP")
        self.assertEqual(v["url"], "https://exemplo.com/4482151173")
        self.assertEqual(v["capturada_em"], "2026-12-20")

    def test_chave_de_duplicidade_e_empresa_barra_titulo_normalizados(self):
        """docs/estrutura-tecnica.md, 2: chave `empresa|titulo` em minúsculas, sem acento, sem pontuação e sem sufixo como «ltda»."""
        descoberta.ingerir("linkedin", [cand(1, "Gerente de Operações", "Ação Gestão Ltda.")])
        self.assertEqual(armazem.ler_vaga("linkedin-1")["chave_duplicidade"], "acao gestao|gerente de operacoes")

    def test_mesma_vaga_em_outra_fonte_e_duplicada_mesmo_com_caixa_acento_pontuacao_e_sufixo(self):
        """docs/plano-de-produto.md, 1.4: «Reconhece a mesma vaga entre fontes por empresa e título, e não só pelo id da fonte»;
        estrutura-tecnica 9: a chave ignora acento, pontuação e sufixo societário (ltda, sa e semelhantes)."""
        variacoes = [
            ("Head de Engenharia", "EMPRESA A"),
            ("head de engenharia", "empresa a"),
            ("Head  de   Engenharia", "Empresa A"),
            ("Head de Engenharia!", "Empresa A."),
            ("Head de Engenharia", "Empresa A Ltda"),
            ("Head de Engenharia", "Empresa A S.A."),
            ("Head de Engenharia", "Empresa A Ltda."),
        ]
        for titulo, empresa in variacoes:
            with self.subTest(titulo=titulo, empresa=empresa):
                self.setUp()  # pasta de dados limpa a cada variação
                descoberta.ingerir("linkedin", [cand(1)])
                r = descoberta.ingerir("gupy", [cand(99, titulo, empresa)])
                self.assertEqual(r["novas"], [])
                self.assertEqual(r["duplicadas"], [{"id": "gupy-99", "igual_a": "linkedin-1"}])

    def test_acento_e_caixa_no_titulo_nao_distinguem_vagas(self):
        """docs/estrutura-tecnica.md, 2: a chave de duplicidade é «sem acento» e em minúsculas."""
        descoberta.ingerir("linkedin", [cand(1, "Gestão de Tecnologia", "Ação")])
        r = descoberta.ingerir("gupy", [cand(2, "GESTAO de   tecnologia", "acao")])
        self.assertEqual(r["duplicadas"], [{"id": "gupy-2", "igual_a": "linkedin-1"}])

    def test_empresa_diferente_ou_titulo_diferente_nao_e_duplicada(self):
        """docs/estrutura-tecnica.md, 2: a chave é a combinação de empresa e título; mudou um, é outra vaga."""
        descoberta.ingerir("linkedin", [cand(1, "Head de Engenharia", "Empresa A")])
        r = descoberta.ingerir("gupy", [cand(2, "Head de Engenharia", "Empresa B"),
                                        cand(3, "Head de Dados", "Empresa A")])
        self.assertEqual(r["novas"], ["gupy-2", "gupy-3"])
        self.assertEqual(r["duplicadas"], [])

    def test_o_mesmo_id_ja_visto_nao_volta_como_novo(self):
        """docs/plano-de-produto.md, 1.4: «Remove vagas já vistas»; interface: `ja_vistas` separa o que já estava na memória."""
        descoberta.ingerir("linkedin", [cand(1), cand(2, "Head de Dados")])
        r = descoberta.ingerir("linkedin", [cand(1), cand(2, "Head de Dados")])
        self.assertEqual(r["novas"], [])
        self.assertEqual(r["ja_vistas"], ["linkedin-1", "linkedin-2"])
        self.assertEqual(self.ids_das_vagas(), ["linkedin-1", "linkedin-2"])

    def test_vaga_repetida_dentro_do_mesmo_lote_entra_uma_vez(self):
        """docs/plano-de-produto.md, 6 (fase 1): «Recebi uma lista de vagas novas, sem duplicadas»."""
        r = descoberta.ingerir("linkedin", [cand(1), cand(2, "Head de Engenharia", "Empresa A"), cand(1)])
        self.assertEqual(r["novas"], ["linkedin-1"])
        self.assertEqual(self.ids_das_vagas(), ["linkedin-1"])

    def test_lote_vazio_nao_registra_nada(self):
        """docs/estrutura-tecnica.md, 6.1: `buscar` pode não trazer candidatas; a busca sem vagas novas é um caso previsto (interface 3.x)."""
        r = descoberta.ingerir("linkedin", [])
        self.assertEqual((r["novas"], r["filtradas"], r["ja_vistas"], r["duplicadas"]), ([], [], [], []))
        self.assertEqual(self.ids_das_vagas(), [])

    def test_a_memoria_considera_todos_os_estados_inclusive_filtrada(self):
        """docs/estrutura-tecnica.md, 5: «A memória do que já foi visto (1.4) considera todos os estados, inclusive `filtrada`»."""
        for e in ESTADOS:
            armazem.gravar_vaga(apoio.vaga(f"linkedin-{e}", estado=e, chave_duplicidade=f"empresa {e}|titulo {e}"))
        memoria = descoberta.memoria()
        for e in ESTADOS:
            with self.subTest(estado=e):
                self.assertIn(f"linkedin-{e}", memoria["ids"])
                self.assertIn(f"empresa {e}|titulo {e}", memoria["chaves"])

    def test_vaga_em_qualquer_estado_nao_volta_pelo_id_nem_por_outra_fonte(self):
        """docs/estrutura-tecnica.md, 5: a memória vale para todos os estados; 1.4: remove «vagas já vistas, decididas ou enviadas»."""
        for e in ESTADOS:
            armazem.gravar_vaga(apoio.vaga(f"linkedin-{e}", estado=e, chave_duplicidade=f"empresa {e}|titulo {e}"))
        for e in ESTADOS:
            with self.subTest(estado=e):
                r = descoberta.ingerir("linkedin", [cand(e, f"Titulo {e}", f"Empresa {e}")])
                self.assertEqual(r["ja_vistas"], [f"linkedin-{e}"])
                self.assertEqual(r["novas"], [])
                r = descoberta.ingerir("gupy", [cand(e, f"Titulo {e}", f"Empresa {e}")])
                self.assertEqual(r["duplicadas"], [{"id": f"gupy-{e}", "igual_a": f"linkedin-{e}"}])
                self.assertEqual(r["novas"], [])

    def test_vaga_ja_decidida_nao_muda_de_estado_ao_reaparecer(self):
        """docs/estrutura-tecnica.md, 5: nenhuma vaga muda de estado fora das transições; `descartada` é fim."""
        armazem.gravar_vaga(apoio.vaga("linkedin-1", estado="descartada", motivo_descarte="fora_do_que_busco",
                                       decidida_em="2026-12-19", chave_duplicidade="empresa a|head de engenharia"))
        descoberta.ingerir("linkedin", [cand(1)])
        descoberta.ingerir("gupy", [cand(2)])
        self.assertEqual(self.estado("linkedin-1"), "descartada")

    def test_memoria_vazia_nao_tem_ids_nem_chaves(self):
        """docs/estrutura-tecnica.md, 9: a memória é o que já foi visto; sem vagas, não há nada visto."""
        memoria = descoberta.memoria()
        self.assertEqual(len(memoria["ids"]), 0)
        self.assertEqual(len(memoria["chaves"]), 0)

    def test_capturar_grava_eventos_de_captura_e_de_busca(self):
        """docs/estrutura-tecnica.md, 4.8: uma linha por mudança de estado, com tipos `busca` e `captura`;
        9: «Todo script que muda estado grava o evento correspondente»."""
        descoberta.ingerir("linkedin", [cand(1), cand(2, "Head de Dados")])
        capturas = [e for e in armazem.ler_eventos() if e["tipo"] == "captura"]
        self.assertEqual(sorted(e["id"] for e in capturas), ["linkedin-1", "linkedin-2"])
        for e in capturas:
            self.assertEqual((e["entidade"], e["de"], e["para"]), ("vaga", None, "nova"))
        buscas = [e for e in armazem.ler_eventos() if e["tipo"] == "busca"]
        self.assertEqual(len(buscas), 1)
        self.assertEqual(buscas[0]["entidade"], "sistema")

    def test_vaga_duplicada_ou_ja_vista_nao_gera_evento_de_captura(self):
        """docs/estrutura-tecnica.md, 4.8: evento é «uma linha por mudança de estado»; quem não entra não muda de estado."""
        descoberta.ingerir("linkedin", [cand(1)])
        antes = len([e for e in armazem.ler_eventos() if e["tipo"] == "captura"])
        descoberta.ingerir("linkedin", [cand(1)])
        descoberta.ingerir("gupy", [cand(2)])
        depois = len([e for e in armazem.ler_eventos() if e["tipo"] == "captura"])
        self.assertEqual(antes, depois)


# ---------------------------------------------------------------------------------------------
# 1.5: filtro na captura (título, empresa e fonte)
# ---------------------------------------------------------------------------------------------

class TestFiltroNaCaptura(Base):
    def test_empresa_excluida_no_alvo_e_barrada_e_fica_filtrada(self):
        """docs/estrutura-tecnica.md, 9: na captura, o filtro aplica `exclusoes.empresas` do alvo;
        5: `filtrada` = barrada, «guardada só para a memória do que já foi visto»."""
        alvo = self.gravar_alvo(exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": []})
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Empresa Ruim"), cand(2, empresa="Empresa Boa")], alvos=[alvo])
        self.assertEqual(r["novas"], ["linkedin-2"])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])
        self.assertTrue(r["filtradas"][0]["motivo"])
        v = armazem.ler_vaga("linkedin-1")
        self.assertEqual(v["estado"], "filtrada")
        self.assertTrue(v["motivo"])

    def test_termo_de_titulo_excluido_no_alvo_e_barrado(self):
        """docs/estrutura-tecnica.md, 9: o filtro da captura aplica `exclusoes.termos_titulo` do alvo."""
        alvo = self.gravar_alvo(exclusoes={"empresas": [], "termos_titulo": ["Estágio"]})
        r = descoberta.ingerir("linkedin", [cand(1, titulo="Estágio em Engenharia"), cand(2, titulo="Head de Engenharia")],
                               alvos=[alvo])
        self.assertEqual(r["novas"], ["linkedin-2"])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])
        self.assertEqual(self.estado("linkedin-1"), "filtrada")

    def test_sem_exclusoes_nada_e_barrado_na_captura(self):
        """interface do módulo: «Só barra o que viola uma regra de forma clara»."""
        alvo = self.gravar_alvo()
        r = descoberta.ingerir("linkedin", [cand(1), cand(2, "Head de Dados", "Empresa B")], alvos=[alvo])
        self.assertEqual(r["novas"], ["linkedin-1", "linkedin-2"])
        self.assertEqual(r["filtradas"], [])

    def test_vaga_filtrada_na_captura_entra_na_memoria(self):
        """docs/estrutura-tecnica.md, 5: a memória considera a vaga `filtrada`; ela não volta nem por id nem por outra fonte."""
        alvo = self.gravar_alvo(exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": []})
        descoberta.ingerir("linkedin", [cand(1, empresa="Empresa Ruim")], alvos=[alvo])
        memoria = descoberta.memoria()
        self.assertIn("linkedin-1", memoria["ids"])
        self.assertIn("empresa ruim|head de engenharia", memoria["chaves"])
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Empresa Ruim")], alvos=[alvo])
        self.assertEqual(r["ja_vistas"], ["linkedin-1"])
        self.assertEqual(r["filtradas"], [])
        r = descoberta.ingerir("gupy", [cand(7, empresa="Empresa Ruim")], alvos=[alvo])
        self.assertEqual(r["duplicadas"], [{"id": "gupy-7", "igual_a": "linkedin-1"}])

    def test_filtro_da_captura_ignora_o_local_e_a_modalidade(self):
        """interface do módulo: «Na captura, só com título, empresa e fonte»; o local só entra «depois da leitura»."""
        alvo = self.gravar_alvo()
        r = descoberta.ingerir("linkedin", [cand(1, local="Tóquio, Japão")], alvos=[alvo])
        self.assertEqual(r["novas"], ["linkedin-1"])
        self.assertEqual(r["filtradas"], [])

    def test_preferencias_do_alvo_nunca_filtram(self):
        """docs/estrutura-tecnica.md, 4.1: `preferencias.termos` são «só avaliação, nunca consulta nem filtro»;
        plano-de-produto 0.1: termos, porte e setor «não filtram a busca»."""
        alvo = self.gravar_alvo(preferencias={"termos": ["Python"], "porte": ["grande"], "setor": ["Fintech"]})
        r = descoberta.ingerir("linkedin", [cand(1, titulo="Head de Engenharia", empresa="Pequena Loja")], alvos=[alvo])
        self.assertEqual(r["novas"], ["linkedin-1"])
        self.assertEqual(r["filtradas"], [])

    def test_regra_global_de_empresa_barra_mesmo_sem_alvo(self):
        """docs/estrutura-tecnica.md, 9: na captura valem as regras globais `excluir_empresa`; «as regras globais valem para todos»."""
        preferencias.adicionar("excluir_empresa", "Banco Chato")
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Banco Chato"), cand(2, empresa="Outra Empresa")])
        self.assertEqual(r["novas"], ["linkedin-2"])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])
        self.assertEqual(self.estado("linkedin-1"), "filtrada")

    def test_regra_global_de_termo_de_titulo_barra(self):
        """docs/estrutura-tecnica.md, 9: regra global `excluir_termo_titulo` aplicada na captura."""
        preferencias.adicionar("excluir_termo_titulo", "Júnior")
        r = descoberta.ingerir("linkedin", [cand(1, titulo="Analista Júnior"), cand(2, titulo="Head de Engenharia")])
        self.assertEqual(r["novas"], ["linkedin-2"])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])

    def test_regra_global_de_fonte_barra_so_aquela_fonte(self):
        """docs/estrutura-tecnica.md, 9: regra global `excluir_fonte` aplicada na captura, sobre a fonte da candidata."""
        preferencias.adicionar("excluir_fonte", "gupy")
        r = descoberta.ingerir("gupy", [cand(1, "Vaga Exclusiva", "Empresa X")])
        self.assertEqual(r["novas"], [])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["gupy-1"])
        self.assertEqual(self.estado("gupy-1"), "filtrada")
        r = descoberta.ingerir("linkedin", [cand(2, "Vaga Exclusiva Dois", "Empresa X")])
        self.assertEqual(r["novas"], ["linkedin-2"])

    def test_regra_global_vale_junto_com_alvos(self):
        """docs/estrutura-tecnica.md, 9: «as regras globais valem para todos» os alvos."""
        alvo = self.gravar_alvo()
        preferencias.adicionar("excluir_empresa", "Banco Chato")
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Banco Chato")], alvos=[alvo])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])

    def test_nota_livre_nao_filtra(self):
        """docs/estrutura-tecnica.md, 4.6: «Os quatro primeiros [tipos] são aplicados por script. `nota_livre` é lida pelo Claude na avaliação»."""
        preferencias.adicionar("nota_livre", "Evitar bancos")
        r = descoberta.ingerir("linkedin", [cand(1, titulo="CTO", empresa="Banco Unido")])
        self.assertEqual(r["novas"], ["linkedin-1"])
        self.assertEqual(r["filtradas"], [])

    def test_regra_global_de_modalidade_nao_barra_na_captura(self):
        """interface do módulo: modalidade só entra no filtro «depois da leitura»; docs/estrutura-tecnica.md, 9."""
        preferencias.adicionar("excluir_modalidade", "presencial")
        r = descoberta.ingerir("linkedin", [cand(1)])
        self.assertEqual(r["novas"], ["linkedin-1"])

    def test_motivo_do_filtro_na_captura_e_texto_quando_barra_e_nada_quando_passa(self):
        """interface do módulo: `motivo_global_na_captura` e `motivo_do_alvo_na_captura` devolvem o motivo (ou nenhum, quando passa)."""
        alvo = self.gravar_alvo(exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": ["Estágio"]})
        preferencias.adicionar("excluir_empresa", "Banco Chato")
        self.assertIsNone(descoberta.motivo_do_alvo_na_captura(cand(1), alvo))
        self.assertTrue(descoberta.motivo_do_alvo_na_captura(cand(2, empresa="Empresa Ruim"), alvo))
        self.assertTrue(descoberta.motivo_do_alvo_na_captura(cand(3, titulo="Estágio em Engenharia"), alvo))
        self.assertIsNone(descoberta.motivo_global_na_captura(cand(4), "linkedin"))
        self.assertTrue(descoberta.motivo_global_na_captura(cand(5, empresa="Banco Chato"), "linkedin"))


class TestVariosAlvosNaCaptura(Base):
    def test_com_varios_alvos_so_barra_quando_todos_barram(self):
        """interface do módulo: «Com vários alvos, a vaga só é barrada quando todos a barram»; estrutura-tecnica 9: idem."""
        a1 = self.gravar_alvo("A1", exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": ["Estágio"]})
        a2 = self.gravar_alvo("A2", exclusoes={"empresas": ["Empresa Ruim", "Outra Ruim"], "termos_titulo": ["Vendas"]})
        r = descoberta.ingerir("linkedin", [
            cand(1, empresa="Empresa Ruim"),                 # os dois barram
            cand(2, titulo="Estágio em Engenharia"),         # só A1 barra
            cand(3, empresa="Outra Ruim"),                   # só A2 barra
            cand(4, titulo="Gerente de Vendas"),             # só A2 barra
            cand(5, titulo="Vendas Estágio"),                # A2 barra por Vendas, A1 por Estágio
            cand(6),                                         # nenhum barra
        ], alvos=[a1, a2])
        self.assertEqual(sorted(f["id"] for f in r["filtradas"]), ["linkedin-1", "linkedin-5"])
        self.assertEqual(r["novas"], ["linkedin-2", "linkedin-3", "linkedin-4", "linkedin-6"])

    def test_um_alvo_sem_exclusoes_salva_a_vaga_que_o_outro_barra(self):
        """interface do módulo: com vários alvos a vaga só é barrada quando todos a barram; um alvo sem exclusões não barra nada."""
        a1 = self.gravar_alvo("A1", exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": []})
        a2 = self.gravar_alvo("A2")
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Empresa Ruim")], alvos=[a1, a2])
        self.assertEqual(r["novas"], ["linkedin-1"])
        self.assertEqual(r["filtradas"], [])

    def test_regra_global_barra_mesmo_que_todos_os_alvos_aceitem(self):
        """interface do módulo: «as regras globais valem para todos»."""
        a1 = self.gravar_alvo("A1")
        a2 = self.gravar_alvo("A2")
        preferencias.adicionar("excluir_empresa", "Banco Chato")
        r = descoberta.ingerir("linkedin", [cand(1, empresa="Banco Chato")], alvos=[a1, a2])
        self.assertEqual([f["id"] for f in r["filtradas"]], ["linkedin-1"])


# ---------------------------------------------------------------------------------------------
# 1.5: formato aceito e filtro depois da leitura
# ---------------------------------------------------------------------------------------------

class TestFormatoAceito(Base):
    def aceita(self, modalidade, local, dias, formatos):
        alvo = apoio.alvo(formatos=formatos)
        vaga = apoio.vaga("linkedin-1", modalidade=modalidade, local=local, dias_presenciais=dias)
        aceita, motivo = descoberta.formato_aceito(vaga, alvo)
        return aceita, motivo

    def test_devolve_aceita_e_motivo(self):
        """interface do módulo: `formato_aceito` «Devolve (aceita, motivo)»."""
        ok = self.aceita("hibrido", "São Paulo, SP", 1, [hibrido("São Paulo, SP", 2)])
        self.assertEqual(ok, (True, None))
        barrada = self.aceita("hibrido", "São Paulo, SP", 3, [hibrido("São Paulo, SP", 2)])
        self.assertIs(barrada[0], False)
        self.assertTrue(barrada[1])

    def test_limite_de_dias_presenciais_um_a_menos_igual_e_um_a_mais(self):
        """docs/estrutura-tecnica.md, 4.1: `dias_presenciais_max` é o máximo de dias presenciais do formato híbrido."""
        formatos = [hibrido("São Paulo, SP", 2)]
        self.assertTrue(self.aceita("hibrido", "São Paulo, SP", 1, formatos)[0])
        self.assertTrue(self.aceita("hibrido", "São Paulo, SP", 2, formatos)[0])
        self.assertFalse(self.aceita("hibrido", "São Paulo, SP", 3, formatos)[0])

    def test_limite_de_dias_para_qualquer_maximo(self):
        """docs/estrutura-tecnica.md, 4.1: aceita até `dias_presenciais_max` dias, inclusive o máximo."""
        for maximo in range(0, 6):
            for dias in range(0, 8):
                with self.subTest(maximo=maximo, dias=dias):
                    aceita = self.aceita("hibrido", "São Paulo, SP", dias, [hibrido("São Paulo, SP", maximo)])[0]
                    self.assertEqual(aceita, dias <= maximo)

    def test_hibrido_sem_maximo_no_formato_aceita_qualquer_numero_de_dias(self):
        """docs/estrutura-tecnica.md, 4.1: `dias_presenciais_max` é «inteiro ou `null`»; sem máximo, não há limite a violar."""
        for dias in (0, 1, 5):
            with self.subTest(dias=dias):
                self.assertTrue(self.aceita("hibrido", "São Paulo, SP", dias, [hibrido("São Paulo, SP", None)])[0])

    def test_vaga_hibrida_sem_dias_informados_nunca_barra(self):
        """interface do módulo: «Dado ausente na vaga nunca barra» (dias presenciais ausentes)."""
        self.assertEqual(self.aceita("hibrido", "São Paulo, SP", None, [hibrido("São Paulo, SP", 2)]), (True, None))

    def test_modalidade_nao_informada_nunca_barra(self):
        """interface do módulo: «dado ausente (modalidade ou local não informados) nunca barra»."""
        for local in ("São Paulo, SP", "Rio de Janeiro, RJ", None):
            with self.subTest(local=local):
                self.assertEqual(self.aceita("nao_informada", local, None, [hibrido("São Paulo, SP", 2)]), (True, None))

    def test_local_nao_informado_nao_barra_quando_o_resto_cabe_no_formato(self):
        """interface do módulo: «dado ausente (modalidade ou local não informados) nunca barra»."""
        self.assertEqual(self.aceita("hibrido", None, 1, [hibrido("São Paulo, SP", 2)]), (True, None))
        self.assertEqual(self.aceita("hibrido", None, None, [hibrido("São Paulo, SP", 2)]), (True, None))
        self.assertEqual(self.aceita("presencial", None, None, [presencial("São Paulo, SP")]), (True, None))

    def test_modalidade_que_o_alvo_nao_aceita_em_nenhum_formato_barra(self):
        """interface do módulo: o filtro barra o que viola os formatos do alvo (pares de local e modalidade)."""
        self.assertFalse(self.aceita("presencial", "São Paulo, SP", None, [REMOTO_BRASIL, hibrido("São Paulo, SP", 2)])[0])
        self.assertFalse(self.aceita("remoto", "São Paulo, SP", None, [presencial("São Paulo, SP")])[0])
        self.assertFalse(self.aceita("hibrido", "São Paulo, SP", 1, [REMOTO_BRASIL])[0])

    def test_modalidade_aceita_no_local_do_formato(self):
        """docs/estrutura-tecnica.md, 4.1: `formatos` são pares de `local` e `modalidade`."""
        self.assertTrue(self.aceita("presencial", "São Paulo, SP", None, [presencial("São Paulo, SP")])[0])
        self.assertTrue(self.aceita("remoto", "São Paulo, SP", None, [REMOTO_BRASIL])[0])

    def test_hibrido_em_local_que_nao_esta_nos_formatos_barra(self):
        """docs/estrutura-tecnica.md, 4.1: o formato híbrido vale para o `local` do par."""
        formatos = [hibrido("São Paulo, SP", 2)]
        self.assertFalse(self.aceita("hibrido", "Rio de Janeiro, RJ", 1, formatos)[0])
        self.assertFalse(self.aceita("hibrido", "Campinas, SP", 1, formatos)[0])

    def test_cada_formato_tem_o_seu_limite_de_dias(self):
        """docs/estrutura-tecnica.md, 4.1: cada par traz o seu `dias_presenciais_max`."""
        formatos = [hibrido("São Paulo, SP", 2), hibrido("Rio de Janeiro, RJ", 4)]
        self.assertFalse(self.aceita("hibrido", "São Paulo, SP", 3, formatos)[0])
        self.assertTrue(self.aceita("hibrido", "Rio de Janeiro, RJ", 4, formatos)[0])
        self.assertFalse(self.aceita("hibrido", "Rio de Janeiro, RJ", 5, formatos)[0])

    def test_local_da_vaga_compara_sem_caixa_nem_acento(self):
        """docs/estrutura-tecnica.md, 2: comparações de texto do produto ignoram caixa e acento (convenção da chave de duplicidade)."""
        formatos = [hibrido("São Paulo, SP", 2)]
        self.assertTrue(self.aceita("hibrido", "SAO PAULO, SP", 1, formatos)[0])

    def test_motivo_do_alvo_na_leitura_acompanha_formato_aceito(self):
        """interface do módulo: `motivo_do_alvo_na_leitura` dá o motivo quando o formato é barrado e nada quando passa."""
        alvo = apoio.alvo(formatos=[hibrido("São Paulo, SP", 2)])
        ok = apoio.vaga("linkedin-1", modalidade="hibrido", local="São Paulo, SP", dias_presenciais=2)
        ruim = apoio.vaga("linkedin-2", modalidade="presencial", local="São Paulo, SP", dias_presenciais=None)
        self.assertIsNone(descoberta.motivo_do_alvo_na_leitura(ok, alvo))
        self.assertTrue(descoberta.motivo_do_alvo_na_leitura(ruim, alvo))


class TestFiltroDepoisDaLeitura(Base):
    def test_vaga_fora_dos_formatos_do_alvo_vira_filtrada(self):
        """interface do módulo: «A vaga lida e barrada vira `filtrada`»; docs/estrutura-tecnica.md, 9: depois da leitura o filtro
        age sobre modalidade, local e dias presenciais contra os `formatos` do alvo."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL, hibrido("São Paulo, SP", 2)])
        self.vaga_lida("linkedin-1", modalidade="presencial", local="Rio de Janeiro, RJ", dias_presenciais=None)
        r = descoberta.filtrar_leitura("linkedin-1")
        self.assertEqual(r["resultado"], "filtrada")
        self.assertTrue(r["motivo"])
        v = armazem.ler_vaga("linkedin-1")
        self.assertEqual(v["estado"], "filtrada")
        self.assertEqual(v["motivo"], r["motivo"])

    def test_vaga_que_cabe_no_alvo_segue_nova(self):
        """interface do módulo: o filtro «Só barra o que viola uma regra de forma clara»."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL, hibrido("São Paulo, SP", 2)])
        self.vaga_lida("linkedin-1", modalidade="hibrido", local="São Paulo, SP", dias_presenciais=2)
        r = descoberta.filtrar_leitura("linkedin-1")
        self.assertEqual(r["resultado"], "segue")
        self.assertIsNone(r["motivo"])
        self.assertEqual(self.estado("linkedin-1"), "nova")

    def test_limite_de_dias_presenciais_no_filtro_um_a_menos_igual_e_um_a_mais(self):
        """docs/estrutura-tecnica.md, 9: o filtro compara os dias presenciais com os `formatos` do alvo."""
        self.gravar_alvo(formatos=[hibrido("São Paulo, SP", 2)])
        for dias, esperado in ((1, "segue"), (2, "segue"), (3, "filtrada")):
            with self.subTest(dias=dias):
                id_ = f"linkedin-{dias}"
                self.vaga_lida(id_, modalidade="hibrido", local="São Paulo, SP", dias_presenciais=dias)
                self.assertEqual(descoberta.filtrar_leitura(id_)["resultado"], esperado)

    def test_dado_ausente_nunca_barra_depois_da_leitura(self):
        """interface do módulo: «dado ausente (modalidade ou local não informados) nunca barra»;
        docs/estrutura-tecnica.md, 9: «Dado ausente nunca barra»."""
        self.gravar_alvo(formatos=[hibrido("São Paulo, SP", 2)])
        self.vaga_lida("linkedin-1", modalidade="nao_informada", local="Rio de Janeiro, RJ", dias_presenciais=None)
        self.vaga_lida("linkedin-2", modalidade="hibrido", local=None, dias_presenciais=1)
        self.vaga_lida("linkedin-3", modalidade="hibrido", local="São Paulo, SP", dias_presenciais=None)
        for id_ in ("linkedin-1", "linkedin-2", "linkedin-3"):
            with self.subTest(vaga=id_):
                self.assertEqual(descoberta.filtrar_leitura(id_)["resultado"], "segue")
                self.assertEqual(self.estado(id_), "nova")

    def test_com_varios_alvos_so_barra_quando_todos_barram(self):
        """interface do módulo: «Com vários alvos, a vaga só é barrada quando todos a barram»."""
        self.gravar_alvo("A1", formatos=[REMOTO_BRASIL])
        self.gravar_alvo("A2", formatos=[presencial("São Paulo, SP")])
        self.vaga_lida("linkedin-1", modalidade="remoto", local="Brasil", dias_presenciais=None)
        self.vaga_lida("linkedin-2", modalidade="presencial", local="São Paulo, SP", dias_presenciais=None)
        self.vaga_lida("linkedin-3", modalidade="hibrido", local="Rio de Janeiro, RJ", dias_presenciais=1)
        self.assertEqual(descoberta.filtrar_leitura("linkedin-1")["resultado"], "segue")
        self.assertEqual(descoberta.filtrar_leitura("linkedin-2")["resultado"], "segue")
        self.assertEqual(descoberta.filtrar_leitura("linkedin-3")["resultado"], "filtrada")
        self.assertEqual(self.estado("linkedin-1"), "nova")
        self.assertEqual(self.estado("linkedin-2"), "nova")
        self.assertEqual(self.estado("linkedin-3"), "filtrada")

    def test_regra_global_de_modalidade_barra_mesmo_que_o_alvo_aceite(self):
        """docs/estrutura-tecnica.md, 9: depois da leitura vale `excluir_modalidade`; «as regras globais valem para todos»."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        preferencias.adicionar("excluir_modalidade", "remoto")
        self.vaga_lida("linkedin-1", modalidade="remoto", local="Brasil", dias_presenciais=None)
        r = descoberta.filtrar_leitura("linkedin-1")
        self.assertEqual(r["resultado"], "filtrada")
        self.assertTrue(r["motivo"])
        self.assertEqual(self.estado("linkedin-1"), "filtrada")

    def test_regra_global_de_modalidade_nao_barra_modalidade_nao_informada(self):
        """interface do módulo: modalidade não informada «nunca barra»."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        preferencias.adicionar("excluir_modalidade", "remoto")
        self.vaga_lida("linkedin-1", modalidade="nao_informada", local="Brasil", dias_presenciais=None)
        self.assertEqual(descoberta.filtrar_leitura("linkedin-1")["resultado"], "segue")

    def test_motivo_global_na_leitura(self):
        """interface do módulo: `motivo_global_na_leitura` devolve o motivo da regra global, ou nada."""
        preferencias.adicionar("excluir_modalidade", "presencial")
        barrada = apoio.vaga("linkedin-1", modalidade="presencial", local="São Paulo, SP", dias_presenciais=None)
        livre = apoio.vaga("linkedin-2", modalidade="hibrido", local="São Paulo, SP", dias_presenciais=1)
        sem_dado = apoio.vaga("linkedin-3", modalidade="nao_informada", local=None, dias_presenciais=None)
        self.assertTrue(descoberta.motivo_global_na_leitura(barrada))
        self.assertIsNone(descoberta.motivo_global_na_leitura(livre))
        self.assertIsNone(descoberta.motivo_global_na_leitura(sem_dado))

    def test_so_vaga_nova_pode_virar_filtrada(self):
        """docs/estrutura-tecnica.md, 5: `filtrada` só vem de `nova`; «nenhuma vaga muda de estado fora dessas transições»."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        for e in ("avaliada", "candidatar", "descartada"):
            with self.subTest(estado=e):
                id_ = f"linkedin-{e}"
                self.vaga_lida(id_, estado=e, modalidade="presencial", local="Rio de Janeiro, RJ", dias_presenciais=None)
                r = descoberta.filtrar_leitura(id_)
                self.assertNotEqual(r["resultado"], "filtrada")
                self.assertEqual(self.estado(id_), e)

    def test_filtrar_vaga_inexistente_e_erro(self):
        """docs/estrutura-tecnica.md, 9: erros do produto saem como erro de dados, não como vaga inventada."""
        with self.assertRaises(descoberta.ErroDescoberta):
            descoberta.filtrar_leitura("linkedin-9999")

    def test_sem_alvo_ativo_nao_ha_o_que_violar(self):
        """interface do módulo: o filtro «Só barra o que viola uma regra de forma clara»; sem alvos nem regras, nada é violado."""
        self.vaga_lida("linkedin-1", modalidade="presencial", local="Rio de Janeiro, RJ", dias_presenciais=None)
        self.assertEqual(descoberta.filtrar_leitura("linkedin-1")["resultado"], "segue")
        self.assertEqual(self.estado("linkedin-1"), "nova")

    def test_filtrar_grava_o_evento_de_filtro(self):
        """docs/estrutura-tecnica.md, 4.8: evento `filtro` por mudança de estado, com `de` e `para`;
        9: «Todo script que muda estado grava o evento correspondente»."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        self.vaga_lida("linkedin-1", modalidade="presencial", local="Rio de Janeiro, RJ", dias_presenciais=None)
        descoberta.filtrar_leitura("linkedin-1")
        eventos = [e for e in armazem.ler_eventos("linkedin-1") if e["tipo"] == "filtro"]
        self.assertEqual(len(eventos), 1)
        self.assertEqual((eventos[0]["entidade"], eventos[0]["de"], eventos[0]["para"]), ("vaga", "nova", "filtrada"))

    def test_filtrar_quando_segue_nao_grava_evento(self):
        """docs/estrutura-tecnica.md, 4.8: evento é «uma linha por mudança de estado»; quem segue `nova` não mudou."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        self.vaga_lida("linkedin-1", modalidade="remoto", local="Brasil", dias_presenciais=None)
        descoberta.filtrar_leitura("linkedin-1")
        self.assertEqual([e for e in armazem.ler_eventos("linkedin-1") if e["tipo"] == "filtro"], [])

    def test_vaga_filtrada_na_captura_ou_na_leitura_grava_filtro_com_motivo(self):
        """docs/estrutura-tecnica.md, 4.4: `motivo` guarda, para `filtrada`, «o motivo do filtro»."""
        preferencias.adicionar("excluir_empresa", "Banco Chato")
        descoberta.ingerir("linkedin", [cand(1, empresa="Banco Chato")])
        filtros = [e for e in armazem.ler_eventos("linkedin-1") if e["tipo"] == "filtro"]
        self.assertEqual(len(filtros), 1)
        self.assertEqual((filtros[0]["de"], filtros[0]["para"]), ("nova", "filtrada"))
        self.assertTrue(armazem.ler_vaga("linkedin-1")["motivo"])


# ---------------------------------------------------------------------------------------------
# 1.6: entrada manual
# ---------------------------------------------------------------------------------------------

class TestEntradaManual(Base):
    def test_registra_vaga_manual_nova_com_id_manual_hash(self):
        """docs/estrutura-tecnica.md, 9: «A entrada manual (1.6) recebe o id `manual-<hash>`»; 5: nasce `nova`."""
        r = descoberta.registrar_manual("Diretor de Tecnologia", "Empresa Z", url="https://exemplo.com/z", local="Campinas, SP")
        self.assertEqual(r["resultado"], "registrada")
        self.assertRegex(r["id"], r"^manual-[0-9A-Za-z]+$")
        self.assertEqual(r["estado"], "nova")
        v = armazem.ler_vaga(r["id"])
        self.assertEqual(v["estado"], "nova")
        self.assertEqual(v["fonte"], "manual")
        self.assertEqual(v["titulo"], "Diretor de Tecnologia")
        self.assertEqual(v["empresa"], "Empresa Z")
        self.assertEqual(v["url"], "https://exemplo.com/z")
        self.assertEqual(v["local"], "Campinas, SP")
        self.assertEqual(v["chave_duplicidade"], "empresa z|diretor de tecnologia")

    def test_url_e_local_sao_opcionais(self):
        """docs/plano-de-produto.md, 1.6: colar «o link ou o texto» de uma vaga; interface: `url`, `local` e `descricao` são opcionais."""
        r = descoberta.registrar_manual("Diretor", "Empresa Z")
        self.assertEqual(r["resultado"], "registrada")
        v = armazem.ler_vaga(r["id"])
        self.assertIsNone(v["url"])
        self.assertIsNone(v["local"])

    def test_o_mesmo_titulo_e_empresa_geram_o_mesmo_id(self):
        """docs/estrutura-tecnica.md, 9: o id é `manual-<hash>`; um hash é função da entrada, não um sorteio."""
        r1 = descoberta.registrar_manual("Diretor", "Empresa Z")
        r2 = descoberta.registrar_manual("Diretor", "Empresa Z")
        self.assertEqual(r1["id"], r2["id"])

    def test_entradas_diferentes_geram_ids_diferentes(self):
        """docs/estrutura-tecnica.md, 2: a identidade identifica a vaga; vagas diferentes não podem compartilhar o id."""
        r1 = descoberta.registrar_manual("Diretor", "Empresa Z")
        r2 = descoberta.registrar_manual("Gerente", "Empresa Z")
        r3 = descoberta.registrar_manual("Diretor", "Empresa Y")
        self.assertEqual(len({r1["id"], r2["id"], r3["id"]}), 3)

    def test_repetir_a_mesma_vaga_manual_e_duplicada_e_nao_cria_outra(self):
        """docs/estrutura-tecnica.md, 9: a entrada manual «passa pela checagem de duplicidade»."""
        descoberta.registrar_manual("Diretor", "Empresa Z")
        antes = self.ids_das_vagas()
        r = descoberta.registrar_manual("DIRETOR", "empresa z ltda")
        self.assertEqual(r["resultado"], "duplicada")
        self.assertEqual(self.ids_das_vagas(), antes)

    def test_vaga_manual_igual_a_uma_capturada_e_duplicada(self):
        """docs/estrutura-tecnica.md, 9: a entrada manual passa pela checagem de duplicidade; 2: a chave reconhece a mesma vaga entre fontes."""
        descoberta.ingerir("linkedin", [cand(1, "Head de Engenharia", "Empresa A")])
        r = descoberta.registrar_manual("Head de Engenharia", "Empresa A Ltda")
        self.assertEqual(r["resultado"], "duplicada")
        self.assertEqual(self.ids_das_vagas(), ["linkedin-1"])

    def test_vaga_manual_igual_a_uma_filtrada_ou_descartada_tambem_e_duplicada(self):
        """docs/estrutura-tecnica.md, 5: a memória considera todos os estados, inclusive `filtrada`."""
        armazem.gravar_vaga(apoio.vaga("linkedin-1", estado="filtrada", motivo="Empresa excluída",
                                       chave_duplicidade="empresa a|head de engenharia"))
        armazem.gravar_vaga(apoio.vaga("linkedin-2", estado="descartada", motivo_descarte="fora_do_que_busco",
                                       chave_duplicidade="empresa b|head de dados"))
        self.assertEqual(descoberta.registrar_manual("Head de Engenharia", "Empresa A")["resultado"], "duplicada")
        self.assertEqual(descoberta.registrar_manual("Head de Dados", "Empresa B")["resultado"], "duplicada")
        self.assertEqual(self.ids_das_vagas(), ["linkedin-1", "linkedin-2"])

    def test_entrada_manual_nao_passa_pelos_filtros(self):
        """docs/estrutura-tecnica.md, 9: a entrada manual «não passa pelo filtro»; interface: «Os filtros não se aplicam»."""
        self.gravar_alvo(exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": ["Estágio"]})
        preferencias.adicionar("excluir_empresa", "Empresa Ruim")
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        preferencias.adicionar("excluir_fonte", "manual")
        r = descoberta.registrar_manual("Estágio em Engenharia", "Empresa Ruim")
        self.assertEqual(r["resultado"], "registrada")
        self.assertEqual(r["estado"], "nova")
        self.assertEqual(self.estado(r["id"]), "nova")

    def test_entrada_manual_grava_evento_de_captura(self):
        """docs/estrutura-tecnica.md, 4.8: toda mudança de estado vira evento; a vaga manual nasce `nova` (tipo `captura`)."""
        r = descoberta.registrar_manual("Diretor", "Empresa Z")
        eventos = [e for e in armazem.ler_eventos(r["id"]) if e["tipo"] == "captura"]
        self.assertEqual(len(eventos), 1)
        self.assertEqual((eventos[0]["entidade"], eventos[0]["de"], eventos[0]["para"]), ("vaga", None, "nova"))

    def test_vaga_manual_entra_na_memoria(self):
        """docs/plano-de-produto.md, 1.4: a memória remove «vagas já vistas»; a manual também foi vista."""
        r = descoberta.registrar_manual("Diretor", "Empresa Z")
        memoria = descoberta.memoria()
        self.assertIn(r["id"], memoria["ids"])
        self.assertIn("empresa z|diretor", memoria["chaves"])
        out = descoberta.ingerir("linkedin", [cand(5, "Diretor", "Empresa Z")])
        self.assertEqual(out["duplicadas"], [{"id": "linkedin-5", "igual_a": r["id"]}])

    def test_url_invalida_e_recusada_e_nada_e_gravado(self):
        """docs/estrutura-tecnica.md, 9: «Erros saem em JSON ... afirmando que nada foi gravado»; schema vaga.json: `url` começa com http(s)://."""
        with self.assertRaises(armazem.ErroDados):
            descoberta.registrar_manual("Diretor", "Empresa Z", url="ftp://exemplo.com")
        self.assertEqual(self.ids_das_vagas(), [])

    def test_descricao_informada_fica_em_markdown_ao_lado_da_vaga(self):
        """docs/estrutura-tecnica.md, 4.4: «O Markdown guarda só a descrição integral» em `dados/vagas/<id>.md`."""
        arquivo = self.arquivo_temporario("descricao.md", "Descrição da vaga colada.\nSegunda linha.")
        p = self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z", "--descricao", arquivo)
        self.assertEqual(p.returncode, 0, p.stderr)
        id_ = json.loads(p.stdout)["id"]
        md = Path(self.pasta) / "vagas" / f"{id_}.md"
        self.assertTrue(md.is_file())
        self.assertEqual(md.read_text(encoding="utf-8"), "Descrição da vaga colada.\nSegunda linha.")
        v = armazem.ler_vaga(id_)
        self.assertTrue(v["descricao_arquivo"].endswith(f"{id_}.md"))

    def test_sem_descricao_nao_ha_arquivo_de_descricao(self):
        """docs/estrutura-tecnica.md, 4.4: `descricao_arquivo` é o caminho do `.md`; sem descrição não há `.md`."""
        r = descoberta.registrar_manual("Diretor", "Empresa Z")
        self.assertIsNone(armazem.ler_vaga(r["id"])["descricao_arquivo"])
        self.assertFalse((Path(self.pasta) / "vagas" / f"{r['id']}.md").exists())


# ---------------------------------------------------------------------------------------------
# Linha de comando
# ---------------------------------------------------------------------------------------------

class TestLinhaDeComando(Base):
    def candidatas_em_arquivo(self, candidatas):
        return self.arquivo_temporario("candidatas.json", json.dumps(candidatas, ensure_ascii=False))

    def assertErroEmJson(self, p):
        """Erros saem em JSON, em stderr, com código 1 (interface do módulo e estrutura-tecnica 9)."""
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(p.stdout.strip(), "")
        try:
            corpo = json.loads(p.stderr)
        except ValueError:
            self.fail("stderr não é JSON (primeira linha: %r)" % (p.stderr.strip().splitlines() or [""])[0][:60])
        self.assertIn("erro", corpo)

    def test_ingerir_le_um_arquivo_e_responde_em_json(self):
        """interface do módulo: `ingerir --fonte F --candidatas arq.json`; «Saída em JSON»."""
        arq = self.candidatas_em_arquivo([cand(1), cand(2, "Head de Dados", "Empresa B")])
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", arq)
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual(saida["fonte"], "linkedin")
        self.assertEqual(saida["novas"], ["linkedin-1", "linkedin-2"])
        self.assertEqual(self.ids_das_vagas(), ["linkedin-1", "linkedin-2"])

    def test_ingerir_le_da_entrada_padrao_com_hifen(self):
        """interface do módulo: `--candidatas arq.json|-` (o hífen lê da entrada padrão)."""
        p = self.cli("ingerir", "--fonte", "gupy", "--candidatas", "-", entrada=json.dumps([cand(7)]))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["novas"], ["gupy-7"])

    def test_ingerir_com_alvo_por_nome_aplica_as_exclusoes_dele(self):
        """interface do módulo: `--alvo NOME`; estrutura-tecnica 9: o filtro da captura usa as exclusões do alvo."""
        self.gravar_alvo("A1", exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": []})
        arq = self.candidatas_em_arquivo([cand(1, empresa="Empresa Ruim"), cand(2, empresa="Empresa Boa")])
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", arq, "--alvo", "A1")
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual(saida["novas"], ["linkedin-2"])
        self.assertEqual([f["id"] for f in saida["filtradas"]], ["linkedin-1"])

    def test_ingerir_com_varios_alvos_so_barra_quando_todos_barram(self):
        """interface do módulo: `--alvo NOME ...` repetível; «a vaga só é barrada quando todos a barram»."""
        self.gravar_alvo("A1", exclusoes={"empresas": ["Empresa Ruim"], "termos_titulo": []})
        self.gravar_alvo("A2", exclusoes={"empresas": ["Empresa Ruim", "Outra Ruim"], "termos_titulo": []})
        arq = self.candidatas_em_arquivo([cand(1, empresa="Empresa Ruim"), cand(2, empresa="Outra Ruim")])
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", arq, "--alvo", "A1", "--alvo", "A2")
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual([f["id"] for f in saida["filtradas"]], ["linkedin-1"])
        self.assertEqual(saida["novas"], ["linkedin-2"])

    def test_alvo_inexistente_e_erro_em_json_e_nada_e_gravado(self):
        """estrutura-tecnica 9: «Erros saem em JSON, em `stderr`, com código 1, ... afirmando que nada foi gravado»."""
        arq = self.candidatas_em_arquivo([cand(1)])
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", arq, "--alvo", "NaoExiste")
        self.assertErroEmJson(p)
        self.assertEqual(self.ids_das_vagas(), [])

    def test_arquivo_de_candidatas_inexistente_e_erro_em_json(self):
        """estrutura-tecnica 9: erros saem em JSON, em `stderr`, com código 1."""
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", str(Path(self.pasta) / "nao-existe.json"))
        self.assertErroEmJson(p)

    def test_json_invalido_nas_candidatas_e_erro_em_json(self):
        """estrutura-tecnica 9: erros saem em JSON, em `stderr`, com código 1."""
        p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", "-", entrada="isto não é json")
        self.assertErroEmJson(p)
        self.assertEqual(self.ids_das_vagas(), [])

    def test_json_valido_que_nao_e_lista_de_candidatas_e_erro_em_json(self):
        """estrutura-tecnica 6.1: `candidatas` é uma lista; entrada fora disso é erro, e erro sai em JSON, em `stderr`, com código 1."""
        for entrada in ('{"a": 1}', '"texto"', "[1, 2]"):
            with self.subTest(entrada=entrada):
                p = self.cli("ingerir", "--fonte", "linkedin", "--candidatas", "-", entrada=entrada)
                self.assertErroEmJson(p)
                self.assertEqual(self.ids_das_vagas(), [])

    def test_filtrar_por_id_responde_em_json(self):
        """interface do módulo: `filtrar --id ID`, saída em JSON."""
        self.gravar_alvo(formatos=[REMOTO_BRASIL])
        self.vaga_lida("linkedin-1", modalidade="presencial", local="Rio de Janeiro, RJ", dias_presenciais=None)
        p = self.cli("filtrar", "--id", "linkedin-1")
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual(saida["id"], "linkedin-1")
        self.assertEqual(saida["resultado"], "filtrada")
        self.assertEqual(self.estado("linkedin-1"), "filtrada")

    def test_filtrar_vaga_inexistente_e_erro_em_json(self):
        """estrutura-tecnica 9: erros saem em JSON, em `stderr`, com código 1."""
        self.assertErroEmJson(self.cli("filtrar", "--id", "linkedin-9999"))

    def test_manual_registra_e_responde_em_json(self):
        """interface do módulo: `manual --titulo T --empresa E [--url U] [--local L]`, saída em JSON."""
        p = self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z", "--url", "https://exemplo.com/z",
                     "--local", "Campinas, SP")
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual(saida["resultado"], "registrada")
        self.assertEqual(saida["estado"], "nova")
        self.assertEqual(armazem.ler_vaga(saida["id"])["local"], "Campinas, SP")

    def test_manual_repetido_responde_duplicada(self):
        """docs/estrutura-tecnica.md, 9: a entrada manual passa pela checagem de duplicidade."""
        self.assertEqual(json.loads(self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z").stdout)["resultado"],
                         "registrada")
        p = self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["resultado"], "duplicada")
        self.assertEqual(len(self.ids_das_vagas()), 1)

    def test_manual_com_url_invalida_e_erro_em_json_e_nada_e_gravado(self):
        """estrutura-tecnica 9: erro em JSON, código 1, nada gravado; schema vaga.json: `url` começa com http(s)://."""
        p = self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z", "--url", "ftp://exemplo.com")
        self.assertErroEmJson(p)
        self.assertEqual(self.ids_das_vagas(), [])

    def test_manual_com_arquivo_de_descricao_inexistente_e_erro_em_json(self):
        """interface do módulo: `--descricao ARQ` é um arquivo; arquivo que não existe é erro, em JSON, código 1."""
        p = self.cli("manual", "--titulo", "Diretor", "--empresa", "Empresa Z",
                     "--descricao", str(Path(self.pasta) / "nao-existe.md"))
        self.assertErroEmJson(p)
        self.assertEqual(self.ids_das_vagas(), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
