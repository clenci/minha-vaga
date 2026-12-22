"""Testes caixa-preta do módulo `resumo`: retomada (R.1) e próxima ação sugerida (R.2).

Escritos a partir do contrato (documentos, schemas e amostras de tela), sem ler o código do módulo.
Cada teste cita a afirmação do contrato de que deriva.
"""
import contextlib
import datetime
import io
import json
import re
import shutil
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import resumo  # noqa: E402

LIMITE_AVISO = 14
LIMITE_ENCERRAR = 45


def data_de(dias_atras):
    """A data de `dias_atras` dias antes de 2026-12-20 (a data fixada pelos testes)."""
    return (datetime.date(2026, 12, 20) - datetime.timedelta(days=dias_atras)).isoformat()


class BaseResumo(apoio.BaseDados):
    """Pasta de dados própria, data fixada em 2026-12-20 e fábricas de cenários."""

    def setUp(self):
        super().setUp()
        armazem.iniciar()
        self.concluir_onboarding()

    # ---- cenários ----
    def concluir_onboarding(self):
        c = armazem.ler_config()
        c["onboarding"] = {"etapa": 6, "concluido_em": "2026-12-01"}
        armazem.gravar_config(c)

    def onboarding(self, etapa, concluido_em=None):
        c = armazem.ler_config()
        c["onboarding"] = {"etapa": etapa, "concluido_em": concluido_em}
        armazem.gravar_config(c)

    def recomecar(self):
        """Apaga os dados e recomeça com o onboarding concluído."""
        shutil.rmtree(self.pasta, ignore_errors=True)
        armazem.iniciar()
        self.concluir_onboarding()

    def avaliada(self, n, dias_na_fila=1, empresa="Empresa A", **mud):
        armazem.gravar_vaga(apoio.vaga(f"linkedin-av{n}", estado="avaliada", empresa=empresa, avaliada_em=data_de(dias_na_fila),
                                       avaliacao=apoio.avaliacao(4), alvo="Liderança de engenharia", **mud))

    def vaga_em(self, estado, n=1, empresa="Empresa A", **mud):
        armazem.gravar_vaga(apoio.vaga(f"linkedin-{estado}{n}", estado=estado, empresa=empresa, alvo="Liderança de engenharia", **mud))

    def enviada(self, n, dias_desde_envio, empresa, titulo="Head de Engenharia", alvo="Liderança de engenharia", **mud):
        armazem.gravar_vaga(apoio.vaga(f"linkedin-env{n}", estado="enviada", empresa=empresa, titulo=titulo, alvo=alvo))
        armazem.gravar_candidatura(apoio.candidatura(f"linkedin-env{n}", alvo=alvo, enviada_em=data_de(dias_desde_envio), **mud))

    def em_processo(self, n, dias_do_avanco, empresa, dias_desde_envio=60, nota=None, **mud):
        self.enviada(n, dias_desde_envio, empresa, estado="avancou",
                     respostas=[{"data": data_de(dias_do_avanco), "tipo": "avanco", "nota": nota}], **mud)

    def busca_ha(self, dias):
        """Registra um evento de busca `dias` dias antes de hoje."""
        self.agora(data_de(dias))
        armazem.anexar_evento("busca", "sistema", "busca")
        self.agora("2026-12-20")

    # ---- leituras ----
    def executar(self, *argv):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            try:
                codigo = resumo.main(list(argv))
            except SystemExit as e:
                codigo = e.code
        return codigo, saida.getvalue(), erro.getvalue()

    def retomar_json(self):
        codigo, saida, erro = self.executar("retomar")
        self.assertEqual(codigo, 0, erro)
        return json.loads(saida)

    def tela(self):
        return resumo.montar_tela_retomada()

    @staticmethod
    def metrica(tela, rotulo):
        valores = [m["valor"] for m in tela["metricas"] if m["rotulo"] == rotulo]
        assert len(valores) == 1, (rotulo, tela["metricas"])
        return valores[0]

    def id_da_acao(self):
        return resumo.proxima_acao()["id"]


# Situações que geram uma ação, da primeira à última da ordem do contrato.
SITUACOES = ["onboarding", "enviar", "preparar", "decidir", "encerrar", "acompanhar"]


class TestOrdemDaProximaAcao(BaseResumo):
    """docs/estrutura-tecnica.md, 9 (Retomada): 'A próxima ação é uma só, nesta ordem: concluir o onboarding, enviar a vaga pronta,
    preparar a vaga a candidatar, decidir a fila, decidir se encerra uma candidatura de 45 dias, acompanhar as que esfriaram
    e, por fim, buscar vagas novas.'"""

    def montar(self, situacoes):
        self.recomecar()
        if "onboarding" in situacoes:
            self.onboarding(3)
        if "enviar" in situacoes:
            self.vaga_em("preparada", empresa="Empresa Pronta")
        if "preparar" in situacoes:
            self.vaga_em("candidatar", empresa="Empresa Preparar")
        if "decidir" in situacoes:
            self.avaliada(1)
        if "encerrar" in situacoes:
            self.enviada(1, 50, "Empresa Encerrar")
        if "acompanhar" in situacoes:
            self.enviada(2, 20, "Empresa Esfriou")
        return self.id_da_acao()

    def test_sem_nada_pendente_a_acao_e_buscar_vagas_novas(self):
        """R.2; 'por fim, buscar vagas novas': sem pendência, a ação é a de buscar, e é uma ação diferente de todas as outras."""
        id_busca = self.montar([])
        for situacao in SITUACOES:
            self.assertNotEqual(self.montar([situacao]), id_busca, situacao)
        self.assertTrue(self.montar([]))

    def test_cada_situacao_tem_a_sua_acao(self):
        """R.2: sete situações, sete ações distintas (uma por posição da ordem)."""
        ids = [self.montar([s]) for s in SITUACOES] + [self.montar([])]
        self.assertEqual(len(set(ids)), 7, ids)

    def test_a_primeira_situacao_da_ordem_vence_todas_as_seguintes(self):
        """'A próxima ação é uma só, nesta ordem': com várias situações ao mesmo tempo, vale a primeira da ordem."""
        for i, situacao in enumerate(SITUACOES):
            sozinha = self.montar([situacao])
            com_as_seguintes = self.montar(SITUACOES[i:])
            self.assertEqual(com_as_seguintes, sozinha, f"{situacao} deveria vencer {SITUACOES[i + 1:]}")

    def test_a_acao_e_uma_so_com_titulo_e_frase(self):
        """R.2 'Próxima ação sugerida, uma só'; schemas/telas/retomada.json: proxima_acao tem `titulo` e `frase`."""
        for situacoes in [[s] for s in SITUACOES] + [[]]:
            self.montar(situacoes)
            acao = resumo.proxima_acao()
            self.assertIsInstance(acao, dict)
            self.assertTrue(acao["id"])
            self.assertIsInstance(acao["titulo"], str)
            self.assertTrue(acao["titulo"].strip(), situacoes)
            self.assertIsInstance(acao["frase"], str)
            self.assertTrue(acao["frase"].strip(), situacoes)

    def test_busca_recente_nao_muda_a_acao_de_buscar(self):
        """'por fim, buscar vagas novas': a ação de buscar vale mesmo quando houve busca hoje ou ontem."""
        sem_busca = self.montar([])
        self.busca_ha(0)
        self.assertEqual(self.id_da_acao(), sem_busca)
        self.recomecar()
        self.busca_ha(1)
        self.assertEqual(self.id_da_acao(), sem_busca)

    def test_candidatura_encerrada_nao_gera_acao(self):
        """docs/estrutura-tecnica.md, 5 (Candidatura): `recusada` e `sem_retorno` são fim. Só as abertas pedem acompanhamento."""
        sem_nada = self.montar([])
        self.enviada(1, 100, "Empresa R", estado="recusada", encerrada_em=data_de(60), motivo_encerramento="Recusou",
                     respostas=[{"data": data_de(60), "tipo": "negativa", "nota": None}])
        self.enviada(2, 100, "Empresa S", estado="sem_retorno", encerrada_em=data_de(50), motivo_encerramento="Silêncio")
        self.assertEqual(self.id_da_acao(), sem_nada)

    def test_vagas_fora_da_fila_e_do_funil_nao_geram_acao(self):
        """docs/estrutura-tecnica.md, 5 (Vaga): `nova`, `filtrada`, `descartada` e `expirada` não esperam decisão nem preparo."""
        sem_nada = self.montar([])
        self.vaga_em("nova")
        self.vaga_em("filtrada", motivo="Empresa excluída")
        self.vaga_em("descartada", motivo_descarte="fora_do_que_busco")
        self.vaga_em("expirada", motivo="Sem decisão")
        self.assertEqual(self.id_da_acao(), sem_nada)


class TestOnboarding(BaseResumo):
    """docs/estrutura-tecnica.md, 3: `onboarding` tem `etapa` (de 1 a 6, a próxima a fazer) e `concluido_em`."""

    def test_onboarding_sem_data_de_conclusao_e_a_acao_de_onboarding_em_qualquer_etapa(self):
        """'concluir o onboarding' é a primeira da ordem: vale em todas as etapas, mesmo com vaga pronta para enviar."""
        self.vaga_em("preparada")
        depois = self.id_da_acao()
        ids = set()
        for etapa in range(1, 7):
            self.onboarding(etapa)
            ids.add(self.id_da_acao())
        self.assertEqual(len(ids), 1, ids)
        self.assertNotIn(depois, ids)

    def test_onboarding_concluido_libera_as_outras_acoes(self):
        """'concluir o onboarding' só vale enquanto não concluído (`concluido_em` nulo)."""
        self.onboarding(1)
        incompleto = self.id_da_acao()
        self.onboarding(6, "2026-12-19")
        self.assertNotEqual(self.id_da_acao(), incompleto)

    def test_resumo_mostra_quantas_etapas_faltam(self):
        """docs/interface.md, 3.6: 'o resumo de retomada mostra quantas etapas faltam'. Com `etapa` = a próxima a fazer, faltam 7 - etapa."""
        for etapa, faltam in ((2, 5), (3, 4), (5, 2)):
            self.onboarding(etapa)
            acao = resumo.proxima_acao()
            texto = acao["titulo"] + " " + acao.get("detalhe", "")
            self.assertIn(str(faltam), re.findall(r"\d+", texto), f"etapa {etapa}: {texto!r}")

    def test_primeira_vez_sem_pasta_de_dados_e_a_acao_de_onboarding(self):
        """docs/interface.md, 3.12: 'Primeira vez: não existe dados/ nem alvo' -> definir os alvos (o início do onboarding)."""
        self.onboarding(1)
        id_onboarding = self.id_da_acao()
        shutil.rmtree(self.pasta, ignore_errors=True)
        self.assertFalse(Path(self.pasta).exists())
        self.assertEqual(self.id_da_acao(), id_onboarding)

    def test_retomar_na_primeira_vez_nao_falha_e_aponta_os_alvos(self):
        """docs/interface.md, 3.12: primeira vez -> ação sugerida 'Definir os alvos'."""
        shutil.rmtree(self.pasta, ignore_errors=True)
        codigo, saida, erro = self.executar("retomar")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual(erro, "")
        self.assertIn("alvos", saida.lower())


class TestSilencioNaRetomada(BaseResumo):
    """docs/estrutura-tecnica.md, 9 (Candidaturas e silêncio) e 12 (Revisão por testes independentes): aviso aos 14 dias, sugestão de
    encerrar aos 45, contados do último registro."""

    def test_aberta_ate_13_dias_nao_pede_atencao(self):
        """'aviso aos 14 dias': 13 dias ainda não esfriou."""
        sem_nada = self.id_da_acao()
        self.enviada(1, LIMITE_AVISO - 1, "Empresa K")
        self.assertEqual(self.id_da_acao(), sem_nada)
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "0")

    def test_aberta_com_14_dias_pede_atencao_e_vira_acao_de_acompanhar(self):
        """'Pedem atenção: abertas com 14 dias ou mais sem retorno'; 'acompanhar as que esfriaram'."""
        sem_nada = self.id_da_acao()
        self.enviada(1, LIMITE_AVISO, "Empresa K")
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "1")
        self.assertNotEqual(self.id_da_acao(), sem_nada)

    def test_aberta_com_44_dias_ainda_so_esfriou_e_com_45_pede_para_encerrar(self):
        """'sugestão de encerrar aos 45 dias': 44 -> acompanhar; 45 e 46 -> decidir se encerra."""
        sem_nada = self.id_da_acao()
        self.enviada(1, 20, "Empresa Ref")
        acompanhar = self.id_da_acao()
        self.recomecar()
        self.enviada(1, 44, "Empresa K")
        self.assertEqual(self.id_da_acao(), acompanhar)
        for dias in (45, 46):
            self.recomecar()
            self.enviada(1, dias, "Empresa K")
            self.assertNotEqual(self.id_da_acao(), acompanhar, dias)
            self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "1")
        self.assertNotIn(self.id_da_acao(), (acompanhar, sem_nada))

    def test_em_processo_nao_esfria_aos_14_dias_mas_pede_encerrar_aos_45(self):
        """'Pedem atenção: abertas com 14 dias ou mais sem retorno, e qualquer aberta (inclusive em processo) com 45 dias ou mais
        sem novidade'. A candidatura em processo só é sugerida para encerrar aos 45 dias."""
        sem_nada = self.id_da_acao()
        self.em_processo(1, 14, "Empresa M")
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "0")
        self.assertEqual(self.id_da_acao(), sem_nada)
        self.recomecar()
        self.em_processo(1, 44, "Empresa M")
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "0")
        self.assertEqual(self.id_da_acao(), sem_nada)
        self.recomecar()
        self.em_processo(1, 45, "Empresa M")
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "1")
        self.assertNotEqual(self.id_da_acao(), sem_nada)
        encerrar_em_processo = self.id_da_acao()
        self.recomecar()
        self.enviada(1, 45, "Empresa K")
        self.assertEqual(self.id_da_acao(), encerrar_em_processo)

    def test_a_contagem_parte_da_resposta_de_avanco_mais_recente_e_nao_da_ultima_da_lista(self):
        """docs/estrutura-tecnica.md, 12: 'Última resposta de avanço: a de data mais recente, e não a última da lista'."""
        sem_nada = self.id_da_acao()
        self.enviada(1, 80, "Empresa M", estado="avancou", respostas=[
            {"data": data_de(2), "tipo": "avanco", "nota": None},
            {"data": data_de(46), "tipo": "avanco", "nota": None}])
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "0")
        self.assertEqual(self.id_da_acao(), sem_nada)

    def test_a_resposta_de_avanco_zera_a_contagem_desde_o_envio(self):
        """'contados do último registro, que é o envio ou a data mais recente entre as respostas de avanço'."""
        sem_nada = self.id_da_acao()
        self.enviada(1, 60, "Empresa M", estado="avancou", respostas=[{"data": data_de(3), "tipo": "avanco", "nota": None}])
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "0")
        self.assertEqual(self.id_da_acao(), sem_nada)

    def test_o_produto_nunca_encerra_sozinho(self):
        """'O produto nunca encerra sozinho: a pessoa confirma.' Retomar com candidatura de 100 dias não a altera."""
        self.enviada(1, 100, "Empresa K")
        arquivo = Path(armazem.dados_dir()) / "candidaturas" / "linkedin-env1" / "registro.json"
        antes = arquivo.read_text(encoding="utf-8")
        for formato in ("json", "texto", "widget"):
            codigo, _, erro = self.executar("retomar", "--formato", formato)
            self.assertEqual(codigo, 0, erro)
        self.assertEqual(arquivo.read_text(encoding="utf-8"), antes)
        registro = json.loads(antes)
        self.assertEqual(registro["estado"], "aberta")
        self.assertIsNone(registro["encerrada_em"])
        self.assertEqual([e for e in armazem.ler_eventos() if e["tipo"] == "encerramento"], [])

    def test_quanto_falta_para_os_45_dias_nunca_fica_negativo(self):
        """docs/estrutura-tecnica.md, 12: 'Quanto falta para os 45 dias: mínimo 0'. O aviso não mostra número negativo."""
        for dias in (45, 46, 100):
            self.recomecar()
            self.enviada(1, dias, "Empresa K")
            tela = self.tela()
            texto = json.dumps(tela.get("avisos", []), ensure_ascii=False)
            self.assertNotRegex(texto, r"-\s?\d", f"{dias} dias: {texto}")


class TestMetricas(BaseResumo):
    """docs/interface.md, 3.1: cartões de métrica (a decidir, candidaturas abertas, última busca); amostra `retomada`: A decidir,
    Candidaturas abertas, Pedem atenção e Última busca."""

    def test_os_quatro_cartoes_na_ordem_da_amostra(self):
        """Amostra aprovada de `retomada`: rótulos 'A decidir', 'Candidaturas abertas', 'Pedem atenção' e 'Última busca'."""
        rotulos = [m["rotulo"] for m in self.tela()["metricas"]]
        self.assertEqual(rotulos, ["A decidir", "Candidaturas abertas", "Pedem atenção", "Última busca"])

    def test_a_decidir_conta_so_as_vagas_avaliadas_na_fila(self):
        """`avaliada` = 'Na fila de decisão' (estrutura-tecnica 5). Vaga em outro estado não conta."""
        self.assertEqual(self.metrica(self.tela(), "A decidir"), "0")
        for n in range(1, 4):
            self.avaliada(n)
        self.vaga_em("nova")
        self.vaga_em("filtrada")
        self.vaga_em("candidatar")
        self.vaga_em("preparada")
        self.vaga_em("descartada")
        self.vaga_em("expirada")
        self.assertEqual(self.metrica(self.tela(), "A decidir"), "3")

    def test_candidaturas_abertas_inclui_em_processo_e_exclui_encerradas(self):
        """docs/estrutura-tecnica.md, 9 e 12: 'Aberta é a não encerrada e inclui as em processo'; `recusada` e `sem_retorno` são encerradas."""
        self.assertEqual(self.metrica(self.tela(), "Candidaturas abertas"), "0")
        self.enviada(1, 3, "Empresa A")
        self.assertEqual(self.metrica(self.tela(), "Candidaturas abertas"), "1")
        self.em_processo(2, 3, "Empresa B")
        self.assertEqual(self.metrica(self.tela(), "Candidaturas abertas"), "2")
        self.enviada(3, 30, "Empresa C", estado="recusada", encerrada_em=data_de(5), motivo_encerramento="Recusou",
                     respostas=[{"data": data_de(5), "tipo": "negativa", "nota": None}])
        self.enviada(4, 60, "Empresa D", estado="sem_retorno", encerrada_em=data_de(5), motivo_encerramento="Silêncio")
        self.assertEqual(self.metrica(self.tela(), "Candidaturas abertas"), "2")

    def test_pedem_atencao_soma_as_que_esfriaram_e_as_de_45_dias(self):
        """docs/estrutura-tecnica.md, 12 (Pedem atenção)."""
        self.enviada(1, 5, "Empresa A")
        self.enviada(2, 14, "Empresa B")
        self.enviada(3, 30, "Empresa C")
        self.enviada(4, 45, "Empresa D")
        self.em_processo(5, 10, "Empresa E")
        self.em_processo(6, 45, "Empresa F")
        self.assertEqual(self.metrica(self.tela(), "Pedem atenção"), "4")

    def test_metricas_sao_textos(self):
        """schemas/telas/retomada.json: `rotulo` e `valor` são strings; de 1 a 4 métricas."""
        self.avaliada(1)
        metricas = self.tela()["metricas"]
        self.assertTrue(1 <= len(metricas) <= 4)
        for m in metricas:
            self.assertIsInstance(m["rotulo"], str)
            self.assertIsInstance(m["valor"], str)


class TestUltimaBusca(BaseResumo):
    """`ultima_busca`: 'Dias desde a última busca, ou None se nunca houve.' Eventos de tipo `busca` (estrutura-tecnica 4.8)."""

    def test_sem_busca_registrada_e_none(self):
        self.assertIsNone(resumo.ultima_busca())

    def test_conta_os_dias_desde_o_evento_de_busca(self):
        for dias in (0, 1, 3, 30):
            self.recomecar()
            self.busca_ha(dias)
            self.assertEqual(resumo.ultima_busca(), dias, dias)

    def test_vale_a_busca_mais_recente(self):
        self.busca_ha(10)
        self.busca_ha(2)
        self.busca_ha(7)
        self.assertEqual(resumo.ultima_busca(), 2)

    def test_so_o_evento_de_busca_conta(self):
        """Outros eventos (captura, avaliação) não são busca."""
        armazem.anexar_evento("captura", "sistema", "captura")
        armazem.anexar_evento("config", "sistema", "config")
        self.assertIsNone(resumo.ultima_busca())

    def test_os_dias_crescem_com_a_data_de_hoje(self):
        self.busca_ha(0)
        self.hoje("2026-12-25")
        self.assertEqual(resumo.ultima_busca(), 5)

    def test_a_metrica_acompanha_a_ultima_busca(self):
        """Amostra `retomada`: 'Última busca' = 'há 2 dias' quando a busca foi há 2 dias."""
        self.busca_ha(2)
        self.assertEqual(self.metrica(self.tela(), "Última busca"), "há 2 dias")
        self.recomecar()
        self.assertNotEqual(self.metrica(self.tela(), "Última busca"), "há 2 dias")


class TestFilaNaProximaAcao(BaseResumo):
    """Amostra aprovada `retomada`: 'Decidir as 8 vagas avaliadas', 'A mais antiga espera há 3 dias.', frase 'tenho vagas para decidir?'."""

    def test_titulo_com_a_contagem_e_a_mais_antiga(self):
        for n, dias in enumerate([3, 3, 2, 2, 1, 1, 0, 0]):
            self.avaliada(n, dias)
        acao = resumo.proxima_acao()
        self.assertEqual(acao["titulo"], "Decidir as 8 vagas avaliadas")
        self.assertEqual(acao["detalhe"], "A mais antiga espera há 3 dias.")
        self.assertEqual(acao["frase"], "tenho vagas para decidir?")

    def test_a_espera_e_a_da_vaga_mais_antiga(self):
        self.avaliada(1, 1)
        self.avaliada(2, 4)
        self.avaliada(3, 2)
        self.assertRegex(resumo.proxima_acao()["detalhe"], r"\b4 dias\b")


class TestExpiracaoNaRetomada(BaseResumo):
    """docs/estrutura-tecnica.md, 9 (Fila, decisão e expiração): 'A expiração roda na abertura da sessão (`resumo.py retomar`)...
    a vaga expira quando os dias na fila passam do prazo, não quando o igualam.'"""

    def estados(self):
        return {v["id"]: v["estado"] for v in armazem.listar_vagas()}

    def test_no_prazo_fica_e_um_dia_depois_expira(self):
        """Prazo padrão de 5 dias: 5 dias na fila ainda vale, 6 expira."""
        self.avaliada(5, 5)
        self.avaliada(6, 6)
        self.avaliada(9, 9)
        self.avaliada(0, 0)
        self.retomar_json()
        self.assertEqual(self.estados(), {"linkedin-av5": "avaliada", "linkedin-av6": "expirada",
                                          "linkedin-av9": "expirada", "linkedin-av0": "avaliada"})

    def test_o_prazo_vem_da_configuracao(self):
        """`config.expiracao_dias` é o prazo da fila."""
        c = armazem.ler_config()
        c["expiracao_dias"] = 10
        armazem.gravar_config(c)
        self.avaliada(10, 10)
        self.avaliada(11, 11)
        self.avaliada(6, 6)
        self.retomar_json()
        self.assertEqual(self.estados(), {"linkedin-av10": "avaliada", "linkedin-av11": "expirada", "linkedin-av6": "avaliada"})

    def test_a_contagem_parte_de_avaliada_em(self):
        """'A contagem parte de `avaliada_em`': capturada há muito tempo, avaliada hoje, não expira."""
        self.avaliada(1, 0, capturada_em=data_de(60), lida_em=data_de(60))
        self.retomar_json()
        self.assertEqual(self.estados(), {"linkedin-av1": "avaliada"})

    def test_so_a_vaga_avaliada_expira(self):
        """Transição `avaliada` -> `expirada` (estrutura-tecnica 5): vaga em outro estado não expira, por mais antiga que seja."""
        for estado in ("candidatar", "preparada", "nova", "descartada", "filtrada"):
            self.vaga_em(estado, avaliada_em=data_de(30), capturada_em=data_de(30))
        antes = self.estados()
        self.retomar_json()
        self.assertEqual(self.estados(), antes)

    def test_a_vaga_expirada_continua_guardada_com_a_descricao_e_o_motivo(self):
        """'A vaga continua guardada, com a descrição'; `motivo` para `expirada` é o motivo do prazo (estrutura-tecnica 4.4)."""
        self.avaliada(9, 9, descricao_arquivo="dados/vagas/linkedin-av9.md")
        descricao = Path(armazem.dados_dir()) / "vagas" / "linkedin-av9.md"
        descricao.write_text("Descrição integral da vaga.\n", encoding="utf-8")
        self.retomar_json()
        vaga = armazem.ler_vaga("linkedin-av9")
        self.assertEqual(vaga["estado"], "expirada")
        self.assertIsInstance(vaga["motivo"], str)
        self.assertTrue(vaga["motivo"].strip())
        self.assertEqual(descricao.read_text(encoding="utf-8"), "Descrição integral da vaga.\n")

    def test_grava_um_evento_de_expiracao_por_vaga(self):
        """'grava um evento `expiracao` por vaga' (de avaliada para expirada)."""
        self.avaliada(8, 8)
        self.avaliada(9, 9)
        self.avaliada(1, 1)
        self.retomar_json()
        eventos = [e for e in armazem.ler_eventos() if e["tipo"] == "expiracao"]
        self.assertEqual(sorted(e["id"] for e in eventos), ["linkedin-av8", "linkedin-av9"])
        for e in eventos:
            self.assertEqual((e["entidade"], e["de"], e["para"]), ("vaga", "avaliada", "expirada"))

    def test_retomar_de_novo_nao_expira_nem_registra_de_novo(self):
        self.avaliada(9, 9)
        self.retomar_json()
        self.retomar_json()
        self.assertEqual(len([e for e in armazem.ler_eventos() if e["tipo"] == "expiracao"]), 1)

    def test_a_expiracao_roda_em_qualquer_formato_da_retomada(self):
        """`retomar [--formato widget|texto|json]` expira o que passou do prazo, seja qual for o formato."""
        for formato in ("json", "texto", "widget"):
            self.recomecar()
            self.avaliada(9, 9)
            codigo, _, erro = self.executar("retomar", "--formato", formato)
            self.assertEqual(codigo, 0, erro)
            self.assertEqual(self.estados(), {"linkedin-av9": "expirada"}, formato)

    def test_a_pessoa_e_avisada_na_hora_e_a_vaga_sai_da_contagem(self):
        """'a pessoa é avisada naquele momento': a retomada que expira cita a vaga expirada; a vaga sai de 'A decidir'."""
        self.avaliada(9, 9, empresa="Empresa Velha")
        self.avaliada(1, 1, empresa="Empresa Nova")
        tela = self.retomar_json()
        avisos = json.dumps(tela.get("avisos", []), ensure_ascii=False)
        self.assertIn("Empresa Velha", avisos)
        self.assertNotIn("Empresa Nova", avisos)
        self.assertEqual(self.metrica(tela, "A decidir"), "1")

    def test_o_aviso_de_expiracao_aparece_so_na_retomada_em_que_expirou(self):
        """O aviso é dado 'quando a vaga expira': na retomada seguinte a vaga já expirada não é anunciada de novo."""
        self.avaliada(9, 9, empresa="Empresa Velha")
        self.retomar_json()
        segunda = self.retomar_json()
        self.assertNotIn("Empresa Velha", json.dumps(segunda.get("avisos", []), ensure_ascii=False))

    def test_o_aviso_aparece_tambem_no_texto(self):
        self.avaliada(9, 9, empresa="Empresa Velha")
        codigo, saida, erro = self.executar("retomar", "--formato", "texto")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("Empresa Velha", saida)

    def test_retomar_nao_mexe_nas_candidaturas_nem_nas_vagas_fora_da_fila(self):
        self.enviada(1, 20, "Empresa K")
        self.vaga_em("preparada")
        arquivos = sorted(p for p in Path(armazem.dados_dir()).rglob("*") if p.is_file() and "eventos" not in p.name)
        antes = {p: p.read_bytes() for p in arquivos}
        self.retomar_json()
        self.assertEqual({p: p.read_bytes() for p in arquivos}, antes)


class TestTelaDaRetomada(BaseResumo):
    """Amostra aprovada `retomada` (produto/testes/telas/retomada) e schemas/telas/retomada.json."""

    def cenario_da_amostra(self):
        for n, dias in enumerate([3, 3, 2, 2, 1, 1, 0, 0]):
            self.avaliada(n, dias)
        self.enviada(1, 4, "Empresa N", "Arquiteto de Soluções", "Arquitetura")
        self.enviada(2, 22, "Empresa K", "Gerente de Plataforma", "Liderança de engenharia")
        self.enviada(3, 12, "Empresa J", "Head de Engenharia", "Liderança de engenharia")
        self.em_processo(4, 18, "Empresa M", dias_desde_envio=18, titulo="Diretor de Tecnologia", alvo="Liderança de engenharia")
        self.enviada(5, 35, "Empresa L", "Arquiteto Principal", "Arquitetura")
        self.busca_ha(2)

    def test_a_tela_reproduz_a_amostra_aprovada(self):
        """Com os dados da amostra, título, métricas, próxima ação e tabela de candidaturas saem como na amostra aprovada."""
        self.cenario_da_amostra()
        tela = self.tela()
        self.assertEqual(tela["titulo"], "Onde você parou")
        self.assertEqual(tela["metricas"], [
            {"rotulo": "A decidir", "valor": "8"},
            {"rotulo": "Candidaturas abertas", "valor": "5"},
            {"rotulo": "Pedem atenção", "valor": "2", "destaque": True},
            {"rotulo": "Última busca", "valor": "há 2 dias"}])
        self.assertEqual(tela["proxima_acao"], {"titulo": "Decidir as 8 vagas avaliadas", "detalhe": "A mais antiga espera há 3 dias.",
                                                "frase": "tenho vagas para decidir?"})
        self.assertEqual(tela["candidaturas"]["linhas"], [
            {"vaga": "Arquiteto Principal", "empresa": "Empresa L", "alvo": "Arquitetura", "dias": 35,
             "situacao": "Sem retorno há 35 dias", "papel": "atencao"},
            {"vaga": "Gerente de Plataforma", "empresa": "Empresa K", "alvo": "Liderança de engenharia", "dias": 22,
             "situacao": "Sem retorno há 22 dias", "papel": "atencao"},
            {"vaga": "Diretor de Tecnologia", "empresa": "Empresa M", "alvo": "Liderança de engenharia", "dias": 18,
             "situacao": "Em processo", "papel": "processo"},
            {"vaga": "Head de Engenharia", "empresa": "Empresa J", "alvo": "Liderança de engenharia", "dias": 12,
             "situacao": "Aberta", "papel": "ok"},
            {"vaga": "Arquiteto de Soluções", "empresa": "Empresa N", "alvo": "Arquitetura", "dias": 4,
             "situacao": "Aberta", "papel": "ok"}])

    def test_o_aviso_de_esfriadas_cita_as_empresas_com_os_dias(self):
        """Amostra: aviso 'atencao' '2 candidaturas esfriaram', com 'Empresa K (22 dias) e Empresa L (35 dias)'."""
        self.cenario_da_amostra()
        avisos = self.tela()["avisos"]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["titulo"], "2 candidaturas esfriaram")
        self.assertEqual(avisos[0]["papel"], "atencao")
        texto = " ".join(avisos[0]["linhas"])
        self.assertIn("Empresa K (22 dias)", texto)
        self.assertIn("Empresa L (35 dias)", texto)
        self.assertIn("14 dias", texto)
        self.assertNotIn("Empresa M", texto)
        self.assertNotIn("Empresa J", texto)

    def test_o_texto_traz_as_linhas_da_amostra(self):
        """Amostra `retomada`, versão texto."""
        self.cenario_da_amostra()
        codigo, saida, erro = self.executar("retomar", "--formato", "texto")
        self.assertEqual(codigo, 0, erro)
        for linha in ("**Onde você parou**",
                      "- A decidir: 8",
                      "- Candidaturas abertas: 5",
                      "- Pedem atenção: 2",
                      "- Última busca: há 2 dias",
                      '**Próxima ação:** Decidir as 8 vagas avaliadas. A mais antiga espera há 3 dias. Diga: "tenho vagas para decidir?".',
                      "**2 candidaturas esfriaram**",
                      "| Vaga | Alvo | Dias | Situação |",
                      "|---|---|---|---|",
                      "| Arquiteto Principal (Empresa L) | Arquitetura | 35 | Sem retorno há 35 dias |",
                      "| Gerente de Plataforma (Empresa K) | Liderança de engenharia | 22 | Sem retorno há 22 dias |",
                      "| Diretor de Tecnologia (Empresa M) | Liderança de engenharia | 18 | Em processo |",
                      "| Head de Engenharia (Empresa J) | Liderança de engenharia | 12 | Aberta |",
                      "| Arquiteto de Soluções (Empresa N) | Arquitetura | 4 | Aberta |"):
            self.assertIn(linha, saida)

    def test_o_widget_traz_o_titulo_as_metricas_e_a_proxima_acao(self):
        """interface.md, 1: toda tela tem versão widget; amostra `retomada`."""
        self.cenario_da_amostra()
        codigo, saida, erro = self.executar("retomar", "--formato", "widget")
        self.assertEqual(codigo, 0, erro)
        for trecho in ("Onde você parou", "A decidir", "Candidaturas abertas", "Pedem atenção", "Última busca", "há 2 dias",
                       "Decidir as 8 vagas avaliadas", "Empresa K", "Empresa L", "Sem retorno há 35 dias"):
            self.assertIn(trecho, saida)

    def test_widget_escapa_html_e_texto_nao(self):
        """estrutura-tecnica 8: '`{{campo}}` com escape de HTML no widget e sem escape no texto'."""
        self.enviada(1, 3, "Empresa K", titulo="Gerente <zzz> & Cia")
        _, widget, _ = self.executar("retomar", "--formato", "widget")
        self.assertNotIn("<zzz>", widget)
        self.assertIn("&lt;zzz&gt;", widget)
        _, texto, _ = self.executar("retomar", "--formato", "texto")
        self.assertIn("Gerente <zzz> & Cia", texto)

    def test_sem_candidaturas_abertas_nao_ha_bloco_de_candidaturas(self):
        """estrutura-tecnica 8: bloco com título 'fica ausente quando vazio'; schema: `linhas` com ao menos 1 item."""
        self.enviada(1, 30, "Empresa C", estado="recusada", encerrada_em=data_de(5), motivo_encerramento="Recusou",
                     respostas=[{"data": data_de(5), "tipo": "negativa", "nota": None}])
        self.assertNotIn("candidaturas", self.tela())

    def test_sem_candidatura_esfriada_nao_ha_aviso(self):
        """Bloco ausente quando vazio: sem aviso a dar, a chave `avisos` não existe (ou fica vazia)."""
        self.enviada(1, 3, "Empresa A")
        self.assertFalse(self.tela().get("avisos"))

    def test_candidaturas_da_mais_antiga_para_a_mais_recente(self):
        """interface.md, 3.10: 'da mais antiga para a mais recente' (e a amostra de retomada, em ordem decrescente de dias)."""
        self.enviada(1, 4, "Empresa D")
        self.enviada(2, 30, "Empresa B")
        self.enviada(3, 9, "Empresa C")
        self.enviada(4, 60, "Empresa A")
        dias = [l["dias"] for l in self.tela()["candidaturas"]["linhas"]]
        self.assertEqual(dias, [60, 30, 9, 4])

    def test_situacao_e_selo_de_cada_candidatura(self):
        """interface.md, 3.10: Aberta (verde) < 14 dias; 'Sem retorno há N dias' (amarelo) a partir de 14; Em processo (azul)."""
        self.enviada(1, 13, "Empresa A")
        self.enviada(2, 14, "Empresa B")
        self.em_processo(3, 20, "Empresa C")
        linhas = {l["empresa"]: l for l in self.tela()["candidaturas"]["linhas"]}
        self.assertEqual((linhas["Empresa A"]["situacao"], linhas["Empresa A"]["papel"]), ("Aberta", "ok"))
        self.assertEqual((linhas["Empresa B"]["situacao"], linhas["Empresa B"]["papel"]), ("Sem retorno há 14 dias", "atencao"))
        self.assertEqual((linhas["Empresa C"]["situacao"], linhas["Empresa C"]["papel"]), ("Em processo", "processo"))

    def test_em_processo_mostra_o_proximo_passo_informado(self):
        """interface.md, 3.10: 'Em processo ... com o próximo passo quando informado' (a nota da resposta guarda o próximo passo)."""
        self.em_processo(1, 5, "Empresa C", nota="entrevista dia 22")
        linha = self.tela()["candidaturas"]["linhas"][0]
        self.assertTrue(linha["situacao"].startswith("Em processo"))
        self.assertIn("entrevista dia 22", linha["situacao"])
        self.assertEqual(linha["papel"], "processo")

    def test_a_tela_segue_o_schema_da_retomada(self):
        """schemas/telas/retomada.json: campos, tipos e `papel` dentro dos valores permitidos, sem campo extra."""
        self.cenario_da_amostra()
        self.avaliada(77, 30)
        tela = self.retomar_json()
        schema = json.loads((RAIZ / "produto" / "schemas" / "telas" / "retomada.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(tela), set(schema["properties"]))
        self.assertTrue(set(schema["required"]) <= set(tela))
        papeis = set(schema["definicoes"]["aviso"]["properties"]["papel"]["enum"])
        for aviso in tela.get("avisos", []):
            self.assertLessEqual(set(aviso), set(schema["definicoes"]["aviso"]["properties"]))
            self.assertIn(aviso["papel"], papeis)
            self.assertIsInstance(aviso["titulo"], str)
        for m in tela["metricas"]:
            self.assertLessEqual(set(m), {"rotulo", "valor", "destaque"})
        self.assertLessEqual(set(tela["proxima_acao"]), {"titulo", "detalhe", "frase"})
        for linha in tela["candidaturas"]["linhas"]:
            self.assertEqual(set(linha), {"vaga", "empresa", "alvo", "dias", "situacao", "papel"})
            self.assertIsInstance(linha["dias"], int)
            self.assertGreaterEqual(linha["dias"], 0)
            self.assertIn(linha["papel"], papeis)


class TestLinhaDeComando(BaseResumo):
    """Descrição do módulo: 'Uso: resumo.py retomar [--formato widget|texto|json]; resumo.py proxima. Saída em JSON, exceto a tela
    pronta. Erros saem em JSON, em stderr, com código 1.'"""

    def test_retomar_sem_formato_imprime_a_tela_em_json(self):
        self.avaliada(1, 2)
        self.enviada(1, 20, "Empresa K")
        codigo, saida, erro = self.executar("retomar")
        self.assertEqual((codigo, erro), (0, ""))
        self.assertEqual(json.loads(saida), self.tela())

    def test_formato_json_e_o_mesmo_que_o_padrao(self):
        self.avaliada(1, 2)
        self.assertEqual(self.executar("retomar", "--formato", "json"), self.executar("retomar"))

    def test_texto_e_widget_nao_sao_json(self):
        self.avaliada(1, 2)
        for formato in ("texto", "widget"):
            codigo, saida, erro = self.executar("retomar", "--formato", formato)
            self.assertEqual((codigo, erro), (0, ""), formato)
            with self.assertRaises(ValueError):
                json.loads(saida)
        self.assertNotIn("<", self.executar("retomar", "--formato", "texto")[1])
        self.assertIn("<", self.executar("retomar", "--formato", "widget")[1])

    def test_proxima_imprime_a_acao_em_json(self):
        self.avaliada(1, 2)
        codigo, saida, erro = self.executar("proxima")
        self.assertEqual((codigo, erro), (0, ""))
        self.assertEqual(json.loads(saida), resumo.proxima_acao())

    def test_proxima_nao_expira_nada(self):
        """Só `retomar` expira (a expiração 'roda na abertura da sessão (`resumo.py retomar`)')."""
        self.avaliada(9, 9)
        self.executar("proxima")
        self.assertEqual(armazem.ler_vaga("linkedin-av9")["estado"], "avaliada")

    def test_erro_nos_dados_sai_em_json_no_stderr_com_codigo_1(self):
        """Erros saem em JSON, em stderr, com código 1; a mensagem diz o arquivo (interface.md, 1 e 3.12) e não é técnica."""
        (Path(armazem.dados_dir()) / "config.json").write_text("{ não é json", encoding="utf-8")
        for comando in (["retomar"], ["retomar", "--formato", "texto"], ["proxima"]):
            codigo, saida, erro = self.executar(*comando)
            self.assertEqual(codigo, 1, comando)
            self.assertEqual(saida, "", comando)
            corpo = json.loads(erro)
            self.assertIsInstance(corpo, dict)
            mensagem = " ".join(str(v) for v in corpo.values())
            self.assertIn("config.json", mensagem)
            self.assertNotIn("Traceback", erro)


class TestTextoDaAcao(BaseResumo):
    """`texto_da_acao`: 'A ação como complemento de frase, para o Próximo: das confirmações.'"""

    def test_devolve_um_texto_para_cada_acao_possivel(self):
        textos = {}
        cenarios = {
            "onboarding": lambda: self.onboarding(3),
            "enviar": lambda: self.vaga_em("preparada", empresa="Empresa Pronta"),
            "preparar": lambda: self.vaga_em("candidatar", empresa="Empresa Preparar"),
            "decidir": lambda: self.avaliada(1),
            "encerrar": lambda: self.enviada(1, 50, "Empresa Encerrar"),
            "acompanhar": lambda: self.enviada(2, 20, "Empresa Esfriou"),
            "buscar": lambda: None,
        }
        for nome, montar in cenarios.items():
            self.recomecar()
            montar()
            texto = resumo.texto_da_acao(resumo.proxima_acao())
            self.assertIsInstance(texto, str, nome)
            self.assertTrue(texto.strip(), nome)
            textos[nome] = texto
        self.assertEqual(len(set(textos.values())), len(textos), textos)

    def test_a_acao_de_uma_vaga_cita_a_empresa(self):
        """Amostra/plano: a ação de enviar e a de preparar falam da vaga da empresa (ex.: 'enviei a da Empresa A')."""
        self.vaga_em("preparada", empresa="Empresa Pronta")
        self.assertIn("Empresa Pronta", resumo.texto_da_acao(resumo.proxima_acao()))
        self.recomecar()
        self.vaga_em("candidatar", empresa="Empresa Preparar")
        self.assertIn("Empresa Preparar", resumo.texto_da_acao(resumo.proxima_acao()))


if __name__ == "__main__":
    unittest.main()
