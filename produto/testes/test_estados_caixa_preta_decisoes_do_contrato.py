"""Testes caixa-preta de estados.py para a decisão nova do contrato: o novo avanço.

Contrato: docs/estrutura-tecnica.md, seção 5 (tabela da candidatura e o parágrafo "Novo avanço") e a tabela
"Revisão por testes independentes" (linha "Novo avanço"): `avancou` para `avancou` é transição prevista; cada novo
avanço guarda a sua data e a sua nota; nenhum outro estado, de vaga ou de candidatura, repete o próprio estado.
Os testes só usam a interface pública (python interface.py estados) e o armazém para montar e conferir os dados.
"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import estados  # noqa: E402

ID = "linkedin-7"

AVANCO_1 = {"data": "2026-12-21", "tipo": "avanco", "nota": "Entrevista com RH marcada para 05/01"}
AVANCO_2 = {"data": "2026-12-22", "tipo": "avanco", "nota": "Teste técnico enviado"}
AVANCO_3 = {"data": "2026-12-23", "tipo": "avanco", "nota": "Conversa final com a diretoria"}
NEGATIVA = {"data": "2026-12-24", "tipo": "negativa", "nota": "Escolheram outro perfil"}

# Vagas em cada estado da seção 5, com os campos que o estado exige.
VAGAS_POR_ESTADO = {
    "nova": {},
    "filtrada": {"motivo": "empresa excluída"},
    "avaliada": {},
    "candidatar": {},
    "preparada": {},
    "descartada": {"motivo_descarte": "fora_do_que_busco"},
    "expirada": {"motivo": "prazo de expiração"},
    "enviada": {},
}


def eventos_do(id_):
    return armazem.ler_eventos(id_)


class BaseCandidatura(apoio.BaseDados):
    def candidatura_aberta(self, id_=ID):
        armazem.gravar_candidatura(apoio.candidatura(id_))
        return id_

    def candidatura_em(self, estado, id_=ID, **mais):
        campos = dict(mais)
        if estado in ("recusada", "sem_retorno"):
            campos.setdefault("encerrada_em", "2026-12-21")
            campos.setdefault("motivo_encerramento", "encerrada")
        armazem.gravar_candidatura(apoio.candidatura(id_, estado=estado, **campos))
        return id_

    def avancar(self, id_, respostas, repetir=False):
        return estados.mudar_candidatura(id_, "avancou", campos={"respostas": copy.deepcopy(respostas)}, repetir=repetir)

    def candidatura_com_um_avanco(self, id_=ID):
        self.candidatura_aberta(id_)
        self.avancar(id_, [AVANCO_1])
        return id_


class TestTabelaDeTransicoesSemARepeticao(unittest.TestCase):
    """A tabela só traz as transições que acontecem uma vez; a repetição do avanço é pedida à parte."""

    def test_tabela_da_candidatura_nao_traz_a_repeticao_do_avanco(self):
        """docs/estrutura-tecnica.md, 5: `avancou` vai para `recusada` e `sem_retorno` (a repetição é tratada à parte)."""
        self.assertEqual(set(estados.TRANSICOES["candidatura"]["avancou"]), {"recusada", "sem_retorno"})

    def test_tabela_da_candidatura_tem_as_demais_saidas_do_contrato(self):
        """docs/estrutura-tecnica.md, 5, tabela da candidatura."""
        t = estados.TRANSICOES["candidatura"]
        self.assertEqual(set(t["aberta"]), {"avancou", "recusada", "sem_retorno"})
        self.assertEqual(set(t["recusada"]), set())
        self.assertEqual(set(t["sem_retorno"]), set())

    def test_nenhum_estado_de_vaga_ou_de_candidatura_se_repete_na_tabela(self):
        """docs/estrutura-tecnica.md, 5: "Nenhum outro estado, de vaga ou de candidatura, repete"."""
        for entidade, tabela in estados.TRANSICOES.items():
            for de, destinos in tabela.items():
                self.assertNotIn(de, set(destinos), f"{entidade}: {de} repete na tabela")

    def test_exigir_transicao_de_avancou_para_avancou_pedindo_a_repeticao_e_aceita(self):
        """docs/estrutura-tecnica.md, 5: `avancou` para `avancou` é transição prevista."""
        estados.exigir_transicao("candidatura", "avancou", "avancou", repetir=True)

    def test_exigir_transicao_de_avancou_para_avancou_sem_pedir_a_repeticao_e_recusada(self):
        """docs/estrutura-tecnica.md, 5: a tabela não traz a repetição; ela só vale quando pedida."""
        with self.assertRaises(estados.ErroTransicao) as ctx:
            estados.exigir_transicao("candidatura", "avancou", "avancou")
        mensagem = str(ctx.exception)
        self.assertIn("avancou", mensagem)
        self.assertIn("recusada", mensagem)
        self.assertIn("sem_retorno", mensagem)

    def test_exigir_transicao_de_aberta_para_avancou_continua_aceita(self):
        """docs/estrutura-tecnica.md, 5: `aberta` vai para `avancou`."""
        estados.exigir_transicao("candidatura", "aberta", "avancou")

    def test_exigir_transicao_de_avancou_para_recusada_e_sem_retorno_continua_aceita(self):
        """docs/estrutura-tecnica.md, 5: `avancou` vai para `recusada` e `sem_retorno`."""
        estados.exigir_transicao("candidatura", "avancou", "recusada")
        estados.exigir_transicao("candidatura", "avancou", "sem_retorno")

    def test_exigir_transicao_de_avancou_de_volta_para_aberta_e_recusada_mesmo_pedindo_repeticao(self):
        """docs/estrutura-tecnica.md, 5: de `avancou` só se vai a `avancou`, `recusada` e `sem_retorno`."""
        with self.assertRaises(estados.ErroTransicao):
            estados.exigir_transicao("candidatura", "avancou", "aberta", repetir=True)


class TestNovoAvancoAceitoQuandoPedido(BaseCandidatura):
    def test_o_novo_avanco_pedido_e_aceito_e_o_estado_segue_avancou(self):
        """docs/estrutura-tecnica.md, 5, "Novo avanço": só `avancou` pode repetir, quando a pessoa registra outro avanço."""
        id_ = self.candidatura_com_um_avanco()
        registro = self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "avancou")

    def test_cada_novo_avanco_guarda_a_sua_data_e_a_sua_nota_e_o_primeiro_fica(self):
        """docs/estrutura-tecnica.md, 5: "cada um guarda a sua data e a sua nota"; 4.5: `respostas` com `data`, `tipo` e `nota`."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        respostas = armazem.ler_candidatura(id_)["respostas"]
        self.assertEqual(respostas, [
            {"data": "2026-12-21", "tipo": "avanco", "nota": "Entrevista com RH marcada para 05/01"},
            {"data": "2026-12-22", "tipo": "avanco", "nota": "Teste técnico enviado"},
        ])

    def test_o_registro_devolvido_e_o_que_ficou_gravado(self):
        """docs/estrutura-tecnica.md, 5; interface: `mudar` "devolve o registro atualizado"."""
        id_ = self.candidatura_com_um_avanco()
        devolvido = self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        self.assertEqual(devolvido, armazem.ler_candidatura(id_))

    def test_o_novo_avanco_nao_mexe_nos_outros_campos_da_candidatura(self):
        """docs/estrutura-tecnica.md, 5: o novo avanço só acrescenta a data e a nota; 4.5: campos da candidatura."""
        id_ = self.candidatura_com_um_avanco()
        antes = armazem.ler_candidatura(id_)
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        depois = armazem.ler_candidatura(id_)
        for campo in ("id", "alvo", "enviada_em", "cv_enviado", "pretensao_informada", "encerrada_em", "motivo_encerramento"):
            self.assertEqual(depois[campo], antes[campo], campo)
        self.assertEqual(depois["encerrada_em"], None)

    def test_o_avanco_pode_se_repetir_mais_de_uma_vez(self):
        """docs/estrutura-tecnica.md, 5: cada novo avanço guarda a sua data e a sua nota (sem limite de avanços)."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        self.avancar(id_, [AVANCO_1, AVANCO_2, AVANCO_3], repetir=True)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual([r["nota"] for r in registro["respostas"]],
                         ["Entrevista com RH marcada para 05/01", "Teste técnico enviado", "Conversa final com a diretoria"])
        self.assertEqual([r["data"] for r in registro["respostas"]], ["2026-12-21", "2026-12-22", "2026-12-23"])

    def test_o_primeiro_avanco_a_partir_de_aberta_nao_precisa_pedir_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `aberta` vai para `avancou` pela tabela."""
        id_ = self.candidatura_aberta()
        registro = self.avancar(id_, [AVANCO_1])
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(registro["respostas"], [AVANCO_1])

    def test_o_novo_avanco_pela_funcao_geral_mudar_tambem_e_aceito(self):
        """docs/estrutura-tecnica.md, 5: `avancou` para `avancou` é transição prevista (interface: `mudar(..., repetir)`)."""
        id_ = self.candidatura_com_um_avanco()
        registro = estados.mudar("candidatura", id_, "avancou", campos={"respostas": [AVANCO_1, AVANCO_2]}, repetir=True)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(len(registro["respostas"]), 2)


class TestNovoAvancoRecusadoQuandoNaoPedido(BaseCandidatura):
    def test_avancou_para_avancou_sem_pedir_a_repeticao_e_recusado_com_erro_de_transicao(self):
        """docs/estrutura-tecnica.md, 5: a repetição só acontece quando a pessoa registra outro avanço (pedido explícito)."""
        id_ = self.candidatura_com_um_avanco()
        with self.assertRaises(estados.ErroTransicao) as ctx:
            self.avancar(id_, [AVANCO_1, AVANCO_2])
        mensagem = str(ctx.exception)
        self.assertIn("avancou", mensagem)
        self.assertIn("recusada", mensagem)
        self.assertIn("sem_retorno", mensagem)

    def test_o_erro_de_transicao_e_um_erro_de_dados(self):
        """interface de estados: `ErroTransicao(ErroDados)`."""
        self.assertTrue(issubclass(estados.ErroTransicao, armazem.ErroDados))

    def test_recusar_o_avanco_nao_pedido_nao_grava_nada(self):
        """docs/estrutura-tecnica.md, 5 e S.2: sem transição prevista, nada muda e nenhum evento é gravado."""
        id_ = self.candidatura_com_um_avanco()
        registro_antes = armazem.ler_candidatura(id_)
        eventos_antes = eventos_do(id_)
        with self.assertRaises(estados.ErroTransicao):
            self.avancar(id_, [AVANCO_1, AVANCO_2])
        self.assertEqual(armazem.ler_candidatura(id_), registro_antes)
        self.assertEqual(eventos_do(id_), eventos_antes)

    def test_repetir_falso_explicito_e_o_mesmo_que_nao_pedir(self):
        """docs/estrutura-tecnica.md, 5: a tabela não traz a repetição."""
        id_ = self.candidatura_com_um_avanco()
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar("candidatura", id_, "avancou", campos={"respostas": [AVANCO_1, AVANCO_2]}, repetir=False)

    def test_primeiro_avanco_nao_pedido_a_partir_de_avancou_pela_funcao_geral_tambem_e_recusado(self):
        """docs/estrutura-tecnica.md, 5: mesma regra por `mudar`."""
        id_ = self.candidatura_com_um_avanco()
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar("candidatura", id_, "avancou", campos={"respostas": [AVANCO_1, AVANCO_2]})
        self.assertEqual(armazem.ler_candidatura(id_)["respostas"], [AVANCO_1])


class TestOutrasRepeticoesSaoRecusadasMesmoQuandoPedidas(BaseCandidatura):
    def conferir_recusa(self, estado):
        id_ = self.candidatura_em(estado)
        registro_antes = armazem.ler_candidatura(id_)
        eventos_antes = eventos_do(id_)
        with self.assertRaises(estados.ErroTransicao) as ctx:
            estados.mudar_candidatura(id_, estado, repetir=True)
        self.assertIn(estado, str(ctx.exception))
        self.assertEqual(armazem.ler_candidatura(id_), registro_antes)
        self.assertEqual(eventos_do(id_), eventos_antes)

    def test_aberta_para_aberta_e_recusada_mesmo_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: "Nenhum outro estado ... repete" (aberta)."""
        self.conferir_recusa("aberta")

    def test_recusada_para_recusada_e_recusada_mesmo_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `recusada` é fim; "Nenhum outro estado ... repete"."""
        self.conferir_recusa("recusada")

    def test_sem_retorno_para_sem_retorno_e_recusada_mesmo_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `sem_retorno` é fim; "Nenhum outro estado ... repete"."""
        self.conferir_recusa("sem_retorno")

    def test_aberta_para_aberta_sem_pedir_tambem_e_recusada(self):
        """docs/estrutura-tecnica.md, 5: `aberta` vai para `avancou`, `recusada` e `sem_retorno`, não para si mesma."""
        id_ = self.candidatura_aberta()
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar_candidatura(id_, "aberta")

    def test_recusada_para_recusada_pela_funcao_geral_mudar_com_repeticao_e_recusada(self):
        """docs/estrutura-tecnica.md, 5: mesma regra por `mudar`."""
        id_ = self.candidatura_em("recusada")
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar("candidatura", id_, "recusada", repetir=True)

    def test_exigir_transicao_recusa_a_repeticao_pedida_dos_demais_estados_da_candidatura(self):
        """docs/estrutura-tecnica.md, 5: só `avancou` pode repetir."""
        for estado in ("aberta", "recusada", "sem_retorno"):
            with self.subTest(estado=estado):
                with self.assertRaises(estados.ErroTransicao):
                    estados.exigir_transicao("candidatura", estado, estado, repetir=True)

    def test_estado_final_da_candidatura_nao_volta_a_avancou_nem_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `recusada` e `sem_retorno` são fim."""
        for estado in ("recusada", "sem_retorno"):
            with self.subTest(estado=estado):
                id_ = self.candidatura_em(estado, id_=f"linkedin-{estado}")
                with self.assertRaises(estados.ErroTransicao):
                    self.avancar(id_, [AVANCO_1], repetir=True)
                self.assertEqual(armazem.ler_candidatura(id_)["estado"], estado)


class TestTodaRepeticaoDeVagaERecusada(apoio.BaseDados):
    def gravar_vaga_em(self, estado):
        id_ = f"linkedin-{estado}"
        armazem.gravar_vaga(apoio.vaga(id_, estado=estado, **VAGAS_POR_ESTADO[estado]))
        return id_

    def test_nenhum_estado_de_vaga_repete_mesmo_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: "Nenhum outro estado, de vaga ou de candidatura, repete"."""
        for estado in VAGAS_POR_ESTADO:
            with self.subTest(estado=estado):
                id_ = self.gravar_vaga_em(estado)
                registro_antes = armazem.ler_vaga(id_)
                eventos_antes = eventos_do(id_)
                with self.assertRaises(estados.ErroTransicao) as ctx:
                    estados.mudar("vaga", id_, estado, repetir=True)
                self.assertIn(estado, str(ctx.exception))
                self.assertEqual(armazem.ler_vaga(id_), registro_antes)
                self.assertEqual(eventos_do(id_), eventos_antes)

    def test_nenhum_estado_de_vaga_repete_pela_funcao_da_vaga(self):
        """docs/estrutura-tecnica.md, 5: "Nenhum outro estado, de vaga ou de candidatura, repete"."""
        for estado in VAGAS_POR_ESTADO:
            with self.subTest(estado=estado):
                id_ = self.gravar_vaga_em(estado)
                with self.assertRaises(estados.ErroTransicao):
                    estados.mudar_vaga(id_, estado)
                self.assertEqual(armazem.ler_vaga(id_)["estado"], estado)

    def test_exigir_transicao_recusa_a_repeticao_de_todo_estado_de_vaga_pedida_ou_nao(self):
        """docs/estrutura-tecnica.md, 5: "Nenhum outro estado, de vaga ou de candidatura, repete"."""
        for estado in VAGAS_POR_ESTADO:
            for repetir in (False, True):
                with self.subTest(estado=estado, repetir=repetir):
                    with self.assertRaises(estados.ErroTransicao):
                        estados.exigir_transicao("vaga", estado, estado, repetir=repetir)

    def test_o_pedido_de_repeticao_nao_libera_outras_transicoes_da_vaga(self):
        """docs/estrutura-tecnica.md, 5: "nenhuma vaga muda de estado fora dessas transições"."""
        id_ = self.gravar_vaga_em("nova")
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar("vaga", id_, "candidatar", repetir=True)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "nova")

    def test_vaga_avaliada_continua_indo_para_candidatar_pela_tabela(self):
        """docs/estrutura-tecnica.md, 5: `avaliada` vai para `candidatar`, `descartada`, `expirada`."""
        id_ = self.gravar_vaga_em("avaliada")
        registro = estados.mudar_vaga(id_, "candidatar")
        self.assertEqual(registro["estado"], "candidatar")


class TestRegistroEEventosDoNovoAvanco(BaseCandidatura):
    def test_cada_avanco_grava_um_evento_a_mais_com_de_e_para(self):
        """docs/estrutura-tecnica.md, 4.8 e 5: toda mudança grava o evento; o novo avanço tem `de` e `para` `avancou`."""
        id_ = self.candidatura_aberta()
        self.assertEqual(eventos_do(id_), [])
        self.avancar(id_, [AVANCO_1])
        self.assertEqual(len(eventos_do(id_)), 1)
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        self.assertEqual(len(eventos_do(id_)), 2)
        self.avancar(id_, [AVANCO_1, AVANCO_2, AVANCO_3], repetir=True)
        eventos = eventos_do(id_)
        self.assertEqual(len(eventos), 3)
        self.assertEqual([(e["de"], e["para"]) for e in eventos],
                         [("aberta", "avancou"), ("avancou", "avancou"), ("avancou", "avancou")])

    def test_os_eventos_dos_avancos_sao_da_candidatura_e_do_tipo_resposta(self):
        """docs/estrutura-tecnica.md, 4.8: evento com `entidade`, `id` e `tipo` (`resposta` para a resposta da empresa)."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        for evento in eventos_do(id_):
            self.assertEqual(evento["entidade"], "candidatura")
            self.assertEqual(evento["id"], id_)
            self.assertEqual(evento["tipo"], "resposta")

    def test_o_evento_do_novo_avanco_guarda_o_registro_anterior_para_poder_ser_desfeito(self):
        """docs/estrutura-tecnica.md, 4.8: quando a mudança pode ser desfeita, o evento leva `antes` (o registro como estava)."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        ultimo = eventos_do(id_)[-1]
        self.assertEqual(ultimo["antes"]["estado"], "avancou")
        self.assertEqual(ultimo["antes"]["respostas"], [AVANCO_1])

    def test_o_evento_do_novo_avanco_leva_o_instante_da_mudanca(self):
        """docs/estrutura-tecnica.md, S.2 e 4.8: toda mudança é registrada na hora, com `ts`."""
        id_ = self.candidatura_aberta()
        self.agora("2026-12-21")
        self.avancar(id_, [AVANCO_1])
        self.agora("2026-12-22")
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        eventos = eventos_do(id_)
        self.assertTrue(eventos[0]["ts"].startswith("2026-12-21"))
        self.assertTrue(eventos[1]["ts"].startswith("2026-12-22"))

    def test_o_novo_avanco_nao_apaga_nem_muda_o_historico_anterior(self):
        """docs/estrutura-tecnica.md, 4.8 e S.4: o log só cresce; os eventos anteriores ficam como estavam."""
        id_ = self.candidatura_com_um_avanco()
        antes = eventos_do(id_)
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        depois = eventos_do(id_)
        self.assertEqual(depois[:len(antes)], antes)
        self.assertEqual(len(depois), len(antes) + 1)

    def test_o_avanco_recusado_nao_deixa_evento(self):
        """docs/estrutura-tecnica.md, 5: sem transição prevista, nada acontece, então nada é registrado."""
        id_ = self.candidatura_com_um_avanco()
        with self.assertRaises(estados.ErroTransicao):
            self.avancar(id_, [AVANCO_1, AVANCO_2])
        self.assertEqual(len(eventos_do(id_)), 1)

    def test_os_eventos_de_uma_candidatura_nao_se_misturam_com_os_de_outra(self):
        """docs/estrutura-tecnica.md, 4.8: cada evento leva o `id` da candidatura."""
        a = self.candidatura_com_um_avanco("linkedin-1")
        b = self.candidatura_aberta("linkedin-2")
        self.avancar(a, [AVANCO_1, AVANCO_2], repetir=True)
        self.assertEqual(len(eventos_do(a)), 2)
        self.assertEqual(eventos_do(b), [])


class TestCorrigirOSegundoAvanco(BaseCandidatura):
    def test_corrigir_o_segundo_avanco_volta_ao_estado_anterior_com_os_campos_do_primeiro(self):
        """docs/estrutura-tecnica.md, S.4 e 4.8: a correção restaura o estado anterior da última mudança."""
        id_ = self.candidatura_com_um_avanco()
        depois_do_primeiro = armazem.ler_candidatura(id_)
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        estados.corrigir(id_)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(registro["respostas"], [AVANCO_1])
        self.assertEqual(registro, depois_do_primeiro)

    def test_a_correcao_e_um_evento_a_mais_e_o_historico_anterior_fica_intacto(self):
        """docs/estrutura-tecnica.md, S.4: "A correção é um evento a mais no log ... sem apagar o histórico"."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        antes = eventos_do(id_)
        estados.corrigir(id_)
        depois = eventos_do(id_)
        self.assertEqual(len(depois), len(antes) + 1)
        self.assertEqual(depois[:len(antes)], antes)
        self.assertEqual(depois[-1]["tipo"], "correcao")
        self.assertEqual(depois[-1]["entidade"], "candidatura")
        self.assertEqual(depois[-1]["id"], id_)

    def test_o_evento_de_correcao_do_segundo_avanco_tem_de_e_para_avancou(self):
        """docs/estrutura-tecnica.md, 4.8: o evento `correcao` guarda o `de` e o `para` da correção."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        estados.corrigir(id_)
        evento = eventos_do(id_)[-1]
        self.assertEqual((evento["de"], evento["para"]), ("avancou", "avancou"))

    def test_corrigir_devolve_o_que_foi_desfeito(self):
        """interface: `corrigir` "desfaz a última mudança de uma vaga ou candidatura" (S.4)."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        resultado = estados.corrigir(id_)
        self.assertEqual(resultado["id"], id_)
        self.assertEqual(resultado["entidade"], "candidatura")

    def test_corrigir_o_primeiro_avanco_volta_para_aberta_sem_respostas(self):
        """docs/estrutura-tecnica.md, S.4: a correção restaura o estado anterior (`aberta`, sem respostas)."""
        id_ = self.candidatura_aberta()
        antes = armazem.ler_candidatura(id_)
        self.avancar(id_, [AVANCO_1])
        estados.corrigir(id_)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "aberta")
        self.assertEqual(registro["respostas"], [])
        self.assertEqual(registro, antes)

    def test_corrigir_o_terceiro_avanco_volta_ao_registro_com_dois_avancos(self):
        """docs/estrutura-tecnica.md, S.4: a correção desfaz só a última mudança."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        self.avancar(id_, [AVANCO_1, AVANCO_2, AVANCO_3], repetir=True)
        estados.corrigir(id_)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(registro["respostas"], [AVANCO_1, AVANCO_2])

    def test_depois_de_corrigir_o_segundo_avanco_um_novo_avanco_pedido_e_aceito(self):
        """docs/estrutura-tecnica.md, 5: `avancou` para `avancou` continua prevista após a correção."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        estados.corrigir(id_)
        registro = self.avancar(id_, [AVANCO_1, AVANCO_3], repetir=True)
        self.assertEqual(registro["respostas"], [AVANCO_1, AVANCO_3])

    def test_corrigir_o_avanco_nao_toca_nos_outros_campos_da_candidatura(self):
        """docs/estrutura-tecnica.md, S.4: restaura o registro como estava."""
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        estados.corrigir(id_)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["alvo"], "Liderança de engenharia")
        self.assertEqual(registro["enviada_em"], apoio.HOJE)
        self.assertEqual(registro["pretensao_informada"], {"regime": "clt", "valor": 35000})
        self.assertIsNone(registro["encerrada_em"])


class TestSaidasDepoisDoNovoAvanco(BaseCandidatura):
    def candidatura_com_dois_avancos(self):
        id_ = self.candidatura_com_um_avanco()
        self.avancar(id_, [AVANCO_1, AVANCO_2], repetir=True)
        return id_

    def test_depois_do_novo_avanco_a_candidatura_pode_ser_recusada(self):
        """docs/estrutura-tecnica.md, 5: `avancou` vai para `recusada`."""
        id_ = self.candidatura_com_dois_avancos()
        registro = estados.mudar_candidatura(
            id_, "recusada",
            campos={"respostas": [AVANCO_1, AVANCO_2, NEGATIVA], "encerrada_em": "2026-12-24",
                    "motivo_encerramento": "negativa"})
        self.assertEqual(registro["estado"], "recusada")
        self.assertEqual(registro["respostas"], [AVANCO_1, AVANCO_2, NEGATIVA])
        evento = eventos_do(id_)[-1]
        self.assertEqual((evento["de"], evento["para"]), ("avancou", "recusada"))
        self.assertEqual(len(eventos_do(id_)), 3)

    def test_depois_do_novo_avanco_a_candidatura_pode_ir_para_sem_retorno(self):
        """docs/estrutura-tecnica.md, 5: `avancou` vai para `sem_retorno`."""
        id_ = self.candidatura_com_dois_avancos()
        registro = estados.mudar_candidatura(
            id_, "sem_retorno", campos={"encerrada_em": "2026-12-25", "motivo_encerramento": "silencio"})
        self.assertEqual(registro["estado"], "sem_retorno")
        self.assertEqual(registro["respostas"], [AVANCO_1, AVANCO_2])
        evento = eventos_do(id_)[-1]
        self.assertEqual((evento["de"], evento["para"]), ("avancou", "sem_retorno"))

    def test_a_saida_depois_do_novo_avanco_nao_precisa_pedir_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: a repetição só vale para `avancou` para `avancou`."""
        id_ = self.candidatura_com_dois_avancos()
        registro = estados.mudar_candidatura(
            id_, "recusada",
            campos={"encerrada_em": "2026-12-24", "motivo_encerramento": "negativa"}, repetir=False)
        self.assertEqual(registro["estado"], "recusada")

    def test_depois_de_recusada_o_avanco_nao_volta_nem_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `recusada` é fim."""
        id_ = self.candidatura_com_dois_avancos()
        estados.mudar_candidatura(
            id_, "recusada",
            campos={"encerrada_em": "2026-12-24", "motivo_encerramento": "negativa"})
        with self.assertRaises(estados.ErroTransicao):
            self.avancar(id_, [AVANCO_1, AVANCO_2, AVANCO_3], repetir=True)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")

    def test_depois_de_sem_retorno_o_avanco_nao_volta_nem_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `sem_retorno` é fim."""
        id_ = self.candidatura_com_dois_avancos()
        estados.mudar_candidatura(
            id_, "sem_retorno", campos={"encerrada_em": "2026-12-25", "motivo_encerramento": "silencio"})
        with self.assertRaises(estados.ErroTransicao):
            self.avancar(id_, [AVANCO_1, AVANCO_2, AVANCO_3], repetir=True)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    def test_depois_do_novo_avanco_a_candidatura_nao_volta_para_aberta_nem_pedindo_a_repeticao(self):
        """docs/estrutura-tecnica.md, 5: `avancou` não vai para `aberta`."""
        id_ = self.candidatura_com_dois_avancos()
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar_candidatura(id_, "aberta", repetir=True)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "avancou")

    def test_corrigir_a_recusa_depois_do_novo_avanco_volta_ao_registro_com_os_dois_avancos(self):
        """docs/estrutura-tecnica.md, S.4: a correção desfaz só a última mudança (a recusa)."""
        id_ = self.candidatura_com_dois_avancos()
        com_dois = armazem.ler_candidatura(id_)
        estados.mudar_candidatura(
            id_, "recusada",
            campos={"respostas": [AVANCO_1, AVANCO_2, NEGATIVA], "encerrada_em": "2026-12-24",
                    "motivo_encerramento": "negativa"})
        estados.corrigir(id_)
        self.assertEqual(armazem.ler_candidatura(id_), com_dois)


if __name__ == "__main__":
    unittest.main()
