"""Testes caixa-preta de `candidaturas`: três decisões novas do contrato.

Escritos só a partir dos documentos (docs/estrutura-tecnica.md, seções 5, 9 e "Revisão por testes
independentes") e da interface pública do módulo, sem ler o código nem os testes que já existiam.

1. Novo avanço: `avancou` para `avancou` é transição prevista.
2. Data do encerramento sem retorno: não pode ser futura nem anterior ao envio; sem data vale hoje.
3. Preparo recusado: apaga o que criou e devolve o que sobrescreveu.
4. Última novidade: encerrar sem retorno e registrar uma recusa não podem ter data anterior à data mais recente
   entre o envio e os avanços; só o avanço continua livre para datas antigas.

A data de hoje nos testes é 2026-12-20 (apoio.HOJE).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import candidaturas  # noqa: E402
import estados  # noqa: E402

RAIZ = apoio.RAIZ
ALVO = "Liderança de engenharia"
ENVIO = "2026-12-10"
HOJE = apoio.HOJE  # 2026-12-20

# Palavras que indicam uma orientação ao leitor do erro ("informe", "use hoje" etc.).
VERBOS_DE_ORIENTACAO = ("informe", "use", "escolha", "deixe", "omita", "passe", "registre", "corrija",
                        "digite", "confira", "tente", "hoje")


def fotografia(pasta):
    """Todos os arquivos da pasta (caminho relativo -> bytes)."""
    pasta = Path(pasta)
    return {p.relative_to(pasta).as_posix(): p.read_bytes() for p in sorted(pasta.rglob("*")) if p.is_file()}


def pastas(pasta):
    pasta = Path(pasta)
    return sorted(p.relative_to(pasta).as_posix() for p in pasta.rglob("*") if p.is_dir())


class BaseCandidaturas(apoio.BaseDados):
    def _enviada(self, id_="linkedin-1", enviada_em=ENVIO, estado="aberta", respostas=None):
        """Vaga já enviada e a sua candidatura, gravadas direto (o envio em si não é o foco)."""
        armazem.gravar_vaga(apoio.vaga(id_, estado="enviada", alvo=ALVO))
        armazem.gravar_candidatura(apoio.candidatura(id_, enviada_em=enviada_em, estado=estado,
                                                    respostas=list(respostas or [])))
        return id_

    def _avancou(self, id_="linkedin-1", enviada_em=ENVIO, data="2026-12-12", nota="Entrevista com o RH"):
        return self._enviada(id_, enviada_em, "avancou", [{"data": data, "tipo": "avanco", "nota": nota}])

    def _eventos_de(self, id_, tipo):
        return [e for e in armazem.ler_eventos(id_) if e["tipo"] == tipo and e["entidade"] == "candidatura"]

    def _cli(self, *args):
        return subprocess.run([sys.executable, "produto/scripts/candidaturas.py", *args], cwd=str(RAIZ),
                              capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())


# ---------------------------------------------------------------------------------------------
# 1. Novo avanço
# ---------------------------------------------------------------------------------------------

class TestNovoAvanco(BaseCandidaturas):
    """docs/estrutura-tecnica.md, seção 5: "Novo avanço: só `avancou` pode repetir o próprio estado, e só
    quando a pessoa registra outro avanço no processo; cada um guarda a sua data e a sua nota"."""

    def test_segundo_avanco_continua_em_avancou_com_data_e_nota_de_cada_resposta(self):
        """Seção 5, tabela da candidatura: `avancou` vai para `avancou` (novo avanço)."""
        id_ = self._enviada()
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-12", "Entrevista com o RH")
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "Entrevista técnica na terça")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual(registro["respostas"], [
            {"data": "2026-12-12", "tipo": "avanco", "nota": "Entrevista com o RH"},
            {"data": "2026-12-15", "tipo": "avanco", "nota": "Entrevista técnica na terça"},
        ])
        self.assertIsNone(registro["encerrada_em"])

    def test_terceiro_avanco_tambem_e_permitido_e_todos_ficam_registrados(self):
        """Seção 9, "Candidaturas e silêncio": "Avanços seguidos são permitidos e ficam todos registrados"."""
        id_ = self._enviada()
        for data, nota in (("2026-12-12", "RH"), ("2026-12-15", "Técnica"), ("2026-12-18", "Final")):
            candidaturas.registrar_resposta(id_, "avanco", data, nota)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual([(r["data"], r["tipo"], r["nota"]) for r in registro["respostas"]],
                         [("2026-12-12", "avanco", "RH"), ("2026-12-15", "avanco", "Técnica"),
                          ("2026-12-18", "avanco", "Final")])

    def test_novo_avanco_sem_data_vale_hoje_e_mantem_o_anterior(self):
        """Seção 5: cada avanço guarda a sua data. Sem data informada, a resposta vale hoje (a regra do
        encerramento, seção 9, segue "a regra da resposta")."""
        id_ = self._avancou()
        candidaturas.registrar_resposta(id_, "avanco", None, "Proposta enviada")
        respostas = armazem.ler_candidatura(id_)["respostas"]
        self.assertEqual(len(respostas), 2)
        self.assertEqual(respostas[0], {"data": "2026-12-12", "tipo": "avanco", "nota": "Entrevista com o RH"})
        self.assertEqual(respostas[1], {"data": "2026-12-20", "tipo": "avanco", "nota": "Proposta enviada"})

    def test_cada_avanco_grava_o_seu_evento_de_resposta(self):
        """Seção 9: "Todo script que muda estado grava o evento correspondente" e seção 4.8 (tipo `resposta`);
        o novo avanço é a transição `avancou` para `avancou`."""
        id_ = self._enviada()
        for data in ("2026-12-12", "2026-12-15", "2026-12-18"):
            candidaturas.registrar_resposta(id_, "avanco", data, "x")
        eventos = self._eventos_de(id_, "resposta")
        self.assertEqual(len(eventos), 3)
        self.assertEqual([(e["de"], e["para"]) for e in eventos],
                         [("aberta", "avancou"), ("avancou", "avancou"), ("avancou", "avancou")])

    def test_apos_o_novo_avanco_ainda_e_possivel_recusar(self):
        """Seção 5: `avancou` vai para `avancou`, `recusada` e `sem_retorno`."""
        id_ = self._enviada()
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-12", "RH")
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "Técnica")
        candidaturas.registrar_resposta(id_, "negativa", "2026-12-19", "Escolheram outra pessoa")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "recusada")
        self.assertEqual([r["tipo"] for r in registro["respostas"]], ["avanco", "avanco", "negativa"])
        self.assertEqual(registro["respostas"][2]["data"], "2026-12-19")

    def test_apos_o_novo_avanco_ainda_e_possivel_encerrar_sem_retorno(self):
        """Seção 5: de `avancou` também se vai para `sem_retorno`."""
        id_ = self._enviada()
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-12", "RH")
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "Técnica")
        candidaturas.encerrar_sem_retorno(id_, "2026-12-19")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "sem_retorno")
        self.assertEqual(registro["encerrada_em"], "2026-12-19")
        self.assertEqual(len(registro["respostas"]), 2)

    def test_data_do_novo_avanco_no_futuro_e_recusada_e_nada_muda(self):
        """Seção 9: a data da resposta não pode ser futura (regra citada no encerramento)."""
        id_ = self._avancou()
        antes_arquivos = fotografia(self.pasta)
        antes_eventos = armazem.ler_eventos()
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.registrar_resposta(id_, "avanco", "2026-12-21", "Entrevista")
        self.assertEqual(fotografia(self.pasta), antes_arquivos)
        self.assertEqual(armazem.ler_eventos(), antes_eventos)

    def test_data_do_novo_avanco_anterior_ao_envio_e_recusada_e_nada_muda(self):
        """Seção 9: a data da resposta não pode ser anterior ao envio (regra citada no encerramento)."""
        id_ = self._avancou()
        antes_arquivos = fotografia(self.pasta)
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.registrar_resposta(id_, "avanco", "2026-12-09", "Entrevista")
        self.assertEqual(fotografia(self.pasta), antes_arquivos)

    def test_candidatura_recusada_nao_aceita_novo_avanco(self):
        """Seção 5: "Nenhum outro estado, de vaga ou de candidatura, repete"; `recusada` é fim."""
        id_ = self._enviada(estado="recusada",
                            respostas=[{"data": "2026-12-12", "tipo": "negativa", "nota": None}])
        antes = fotografia(self.pasta)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "x")
        with self.assertRaises(armazem.ErroDados):
            candidaturas.registrar_resposta(id_, "negativa", "2026-12-15", "x")
        self.assertEqual(fotografia(self.pasta), antes)

    def test_candidatura_sem_retorno_nao_aceita_novo_avanco_nem_novo_encerramento(self):
        """Seção 5: `sem_retorno` é fim; nenhum outro estado repete."""
        id_ = self._enviada(estado="sem_retorno")
        with self.assertRaises(armazem.ErroDados):
            candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "x")
        with self.assertRaises(armazem.ErroDados):
            candidaturas.encerrar_sem_retorno(id_, "2026-12-15")

    def test_so_avancou_pode_repetir_o_proprio_estado(self):
        """Seção 5: "só `avancou` pode repetir o próprio estado". Nenhum outro estado repete, nem de vaga."""
        estados.exigir_transicao("candidatura", "avancou", "avancou", repetir=True)  # não levanta
        for estado in ("aberta", "recusada", "sem_retorno"):
            with self.subTest(candidatura=estado):
                with self.assertRaises(estados.ErroTransicao):
                    estados.exigir_transicao("candidatura", estado, estado, repetir=True)
        for estado in ("nova", "filtrada", "avaliada", "candidatar", "preparada", "descartada", "expirada",
                       "enviada"):
            with self.subTest(vaga=estado):
                with self.assertRaises(estados.ErroTransicao):
                    estados.exigir_transicao("vaga", estado, estado, repetir=True)

    def test_novo_avanco_pela_linha_de_comando(self):
        """Seção 9: cada script tem linha de comando. Interface de `candidaturas`: `resposta --id ID --tipo
        negativa|avanco [--data D] [--nota T]`. O segundo avanço sai com código 0 e a candidatura segue em
        `avancou` com as duas respostas."""
        id_ = self._enviada()
        primeiro = self._cli("resposta", "--id", id_, "--tipo", "avanco", "--data", "2026-12-12", "--nota", "RH")
        segundo = self._cli("resposta", "--id", id_, "--tipo", "avanco", "--data", "2026-12-15", "--nota", "Técnica")
        self.assertEqual(primeiro.returncode, 0, primeiro.stderr)
        self.assertEqual(segundo.returncode, 0, segundo.stderr)
        self.assertNotIn("Traceback", segundo.stderr)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual([(r["data"], r["nota"]) for r in registro["respostas"]],
                         [("2026-12-12", "RH"), ("2026-12-15", "Técnica")])


# ---------------------------------------------------------------------------------------------
# 2. Data do encerramento sem retorno
# ---------------------------------------------------------------------------------------------

class TestDataDoEncerramentoSemRetorno(BaseCandidaturas):
    """docs/estrutura-tecnica.md, seção 9: "A data do encerramento sem retorno segue a regra da resposta: não
    pode ser futura nem anterior ao envio. Sem data informada, vale hoje." Tabela "Revisão por testes
    independentes": "Não pode ser futura nem anterior ao envio, como a data da resposta"."""

    PREPARACOES = (("aberta", "_enviada"), ("avancou", "_avancou"))

    def _candidatura(self, estado):
        return self._enviada() if estado == "aberta" else self._avancou()

    # --- o que é aceito ---

    def test_data_de_hoje_e_aceita(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                id_ = self._candidatura(estado)
                candidaturas.encerrar_sem_retorno(id_, "2026-12-20")
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "sem_retorno")
                self.assertEqual(registro["encerrada_em"], "2026-12-20")

    def test_data_do_dia_do_envio_e_aceita_quando_o_envio_e_a_ultima_novidade(self):
        """Seção 9: "Sem avanço, a última novidade é o envio" e "a data igual à da última novidade vale".
        Em candidatura `avancou` com avanço posterior ao envio, o dia do envio é anterior à última novidade e é
        recusado (veja TestUltimaNovidadeLimitaEncerramentoERecusa)."""
        id_ = self._candidatura("aberta")
        candidaturas.encerrar_sem_retorno(id_, ENVIO)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "sem_retorno")
        self.assertEqual(registro["encerrada_em"], ENVIO)

    def test_data_do_dia_do_envio_e_recusada_quando_ha_avanco_posterior(self):
        """Seção 9: "Encerrar sem retorno [...] não pode ter data anterior à última novidade (a data mais recente
        entre o envio e os avanços)". O avanço da candidatura `avancou` é de 2026-12-12; o envio, de 2026-12-10."""
        id_ = self._candidatura("avancou")
        antes = fotografia(self.pasta)
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.encerrar_sem_retorno(id_, ENVIO)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "avancou")
        self.assertEqual(fotografia(self.pasta), antes)

    def test_data_entre_o_envio_e_hoje_e_aceita(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                id_ = self._candidatura(estado)
                candidaturas.encerrar_sem_retorno(id_, "2026-12-15")
                self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-15")

    def test_sem_data_informada_vale_hoje(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                id_ = self._candidatura(estado)
                candidaturas.encerrar_sem_retorno(id_)
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "sem_retorno")
                self.assertEqual(registro["encerrada_em"], "2026-12-20")

    def test_sem_data_informada_vale_o_hoje_do_relogio_e_nao_uma_data_fixa(self):
        self.hoje("2026-12-30")
        id_ = self._enviada()
        candidaturas.encerrar_sem_retorno(id_)
        self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-30")

    def test_encerramento_aceito_grava_o_evento_de_encerramento(self):
        """Seção 9: "Todo script que muda estado grava o evento correspondente" (tipo `encerramento`)."""
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                id_ = self._candidatura(estado)
                candidaturas.encerrar_sem_retorno(id_, "2026-12-18")
                eventos = self._eventos_de(id_, "encerramento")
                self.assertEqual(len(eventos), 1)
                self.assertEqual((eventos[0]["de"], eventos[0]["para"]), (estado, "sem_retorno"))
                self.pasta_limpa_para_o_proximo()

    def pasta_limpa_para_o_proximo(self):
        """Apaga o que o subTest anterior gravou, para o seguinte começar do zero com o mesmo id."""
        for p in sorted(Path(self.pasta).rglob("*"), reverse=True):
            p.unlink() if p.is_file() else p.rmdir()

    # --- o que é recusado ---

    def _confere_recusa(self, estado, data, motivo):
        id_ = self._candidatura(estado)
        arquivos = fotografia(self.pasta)
        pastas_antes = pastas(self.pasta)
        eventos = armazem.ler_eventos()
        registro = armazem.ler_candidatura(id_)
        with self.assertRaises(candidaturas.ErroCandidatura) as ctx:
            candidaturas.encerrar_sem_retorno(id_, data)
        mensagem = str(ctx.exception).lower()
        self.assertIn(motivo, mensagem, f"o erro deve dizer o motivo: {ctx.exception}")
        # A recusa não grava nada: registro, evento, estado.
        self.assertEqual(armazem.ler_candidatura(id_), registro)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], estado)
        self.assertIsNone(armazem.ler_candidatura(id_)["encerrada_em"])
        self.assertEqual(armazem.ler_eventos(), eventos)
        self.assertEqual(fotografia(self.pasta), arquivos)
        self.assertEqual(pastas(self.pasta), pastas_antes)
        # Por último, para a falha de texto não esconder a conferência de que nada foi gravado.
        self.assertTrue(any(v in mensagem for v in VERBOS_DE_ORIENTACAO),
                        f"o erro deve dizer o que fazer: {ctx.exception}")

    def test_data_de_amanha_e_recusada_e_o_erro_diz_o_que_fazer(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_recusa(estado, "2026-12-21", "futura")
                self.pasta_limpa_para_o_proximo()

    def test_data_muito_no_futuro_e_recusada(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_recusa(estado, "2027-12-20", "futura")
                self.pasta_limpa_para_o_proximo()

    def test_data_do_dia_anterior_ao_envio_e_recusada_e_o_erro_diz_o_que_fazer(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_recusa(estado, "2026-12-09", "envio")
                self.pasta_limpa_para_o_proximo()

    def test_data_muito_anterior_ao_envio_e_recusada(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_recusa(estado, "2025-01-01", "envio")
                self.pasta_limpa_para_o_proximo()

    def test_recusa_nao_impede_o_encerramento_correto_depois(self):
        id_ = self._enviada()
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.encerrar_sem_retorno(id_, "2026-12-21")
        candidaturas.encerrar_sem_retorno(id_, "2026-12-20")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")
        self.assertEqual(len(self._eventos_de(id_, "encerramento")), 1)

    def test_o_envio_define_o_limite_inferior_de_cada_candidatura(self):
        """Seção 9: "anterior ao envio" é relativo ao envio da própria candidatura."""
        id_ = self._enviada(enviada_em="2026-12-18")
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.encerrar_sem_retorno(id_, "2026-12-17")
        candidaturas.encerrar_sem_retorno(id_, "2026-12-18")
        self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-18")

    # --- linha de comando ---

    def _confere_erro_na_linha_de_comando(self, estado, data, motivo):
        id_ = self._candidatura(estado)
        antes = fotografia(self.pasta)
        pastas_antes = pastas(self.pasta)
        r = self._cli("encerrar", "--id", id_, "--data", data)
        self.assertEqual(r.returncode, 1, f"stdout={r.stdout!r} stderr={r.stderr!r}")
        self.assertNotIn("Traceback", r.stderr)
        erro = json.loads(r.stderr)
        self.assertIsInstance(erro, dict)
        self.assertIn("erro", erro)
        self.assertIn(motivo, erro["erro"].lower())
        self.assertEqual(r.stdout.strip(), "", "o erro sai só em stderr")
        self.assertEqual(fotografia(self.pasta), antes)
        self.assertEqual(pastas(self.pasta), pastas_antes)
        self.assertTrue(any(v in erro["erro"].lower() for v in VERBOS_DE_ORIENTACAO),
                        f"o erro deve dizer o que fazer: {erro['erro']}")

    def test_linha_de_comando_recusa_data_futura_com_erro_json_em_stderr_e_codigo_1(self):
        """Seção 9: "Erros saem em JSON, em `stderr`, com código 1"."""
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_erro_na_linha_de_comando(estado, "2026-12-21", "futura")
                self.pasta_limpa_para_o_proximo()

    def test_linha_de_comando_recusa_data_anterior_ao_envio_com_erro_json_em_stderr_e_codigo_1(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                self._confere_erro_na_linha_de_comando(estado, "2026-12-09", "envio")
                self.pasta_limpa_para_o_proximo()

    def test_linha_de_comando_aceita_hoje_e_o_dia_do_envio(self):
        for data in ("2026-12-20", ENVIO):
            with self.subTest(data=data):
                id_ = self._enviada()
                r = self._cli("encerrar", "--id", id_, "--data", data)
                self.assertEqual(r.returncode, 0, r.stderr)
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "sem_retorno")
                self.assertEqual(registro["encerrada_em"], data)
                self.pasta_limpa_para_o_proximo()

    def test_linha_de_comando_sem_data_encerra_com_a_data_de_hoje(self):
        id_ = self._enviada()
        r = self._cli("encerrar", "--id", id_)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-20")


# ---------------------------------------------------------------------------------------------
# 2b. Última novidade limita o encerramento sem retorno e a recusa
# ---------------------------------------------------------------------------------------------

def _avanco(data, nota="Entrevista"):
    return {"data": data, "tipo": "avanco", "nota": nota}


class TestUltimaNovidadeLimitaEncerramentoERecusa(BaseCandidaturas):
    """docs/estrutura-tecnica.md, seção 9, "Candidaturas e silêncio": "Encerrar sem retorno e registrar uma recusa
    também não podem ter data anterior à última novidade (a data mais recente entre o envio e os avanços); a data
    igual à da última novidade vale. Só o avanço pode ter data anterior a outro avanço, porque a pessoa pode
    registrar tarde uma resposta antiga." Tabela "Revisão por testes independentes", linha "Encerramento e recusa
    depois de avanço": "Não podem ter data anterior à última novidade. O avanço continua livre para datas antigas".

    O envio é de 2026-12-10 e hoje é 2026-12-20. Cenários (nome do método -> última novidade):
    aberta (sem avanço) -> 2026-12-10; um avanço em 2026-12-15 -> 2026-12-15; dois avanços registrados na ordem
    12-18 e depois 12-14 -> 2026-12-18 (e não o último registrado); dois avanços na ordem 12-14 e depois 12-18 ->
    2026-12-18."""

    def setUp(self):
        super().setUp()
        self._contador = 0

    def _novo_id(self):
        self._contador += 1
        return f"linkedin-{self._contador}"

    # --- os cenários ---

    def _aberta(self):
        return self._enviada(self._novo_id())

    def _um_avanco(self):
        return self._enviada(self._novo_id(), estado="avancou", respostas=[_avanco("2026-12-15")])

    def _dois_avancos_o_mais_recente_registrado_primeiro(self):
        return self._enviada(self._novo_id(), estado="avancou",
                             respostas=[_avanco("2026-12-18"), _avanco("2026-12-14")])

    def _dois_avancos_o_mais_recente_registrado_por_ultimo(self):
        return self._enviada(self._novo_id(), estado="avancou",
                             respostas=[_avanco("2026-12-14"), _avanco("2026-12-18")])

    # (cenário, última novidade, datas recusadas, datas aceitas). Todos os valores vêm do contrato: a data
    # anterior à última novidade é recusada, a igual e a posterior (até hoje) valem.
    CASOS = (
        ("_aberta", "2026-12-10", ("2026-12-09", "2026-12-01"), ("2026-12-10", "2026-12-11", "2026-12-20")),
        ("_um_avanco", "2026-12-15", ("2026-12-10", "2026-12-12", "2026-12-14"),
         ("2026-12-15", "2026-12-16", "2026-12-20")),
        ("_dois_avancos_o_mais_recente_registrado_primeiro", "2026-12-18",
         ("2026-12-10", "2026-12-14", "2026-12-16", "2026-12-17"), ("2026-12-18", "2026-12-19", "2026-12-20")),
        ("_dois_avancos_o_mais_recente_registrado_por_ultimo", "2026-12-18",
         ("2026-12-10", "2026-12-14", "2026-12-16", "2026-12-17"), ("2026-12-18", "2026-12-19", "2026-12-20")),
    )

    # --- as duas operações limitadas ---

    @staticmethod
    def _encerrar(id_, data):
        candidaturas.encerrar_sem_retorno(id_, data)

    @staticmethod
    def _recusar(id_, data):
        candidaturas.registrar_resposta(id_, "negativa", data)

    @staticmethod
    def _cita(texto, data):
        """A mensagem diz a data limite: no formato ISO ou no dia/mês/ano."""
        ano, mes, dia = data.split("-")
        return data in texto or f"{dia}/{mes}/{ano}" in texto

    def _confere_recusa(self, operacao, id_, data, limite):
        registro = armazem.ler_candidatura(id_)
        arquivos = fotografia(self.pasta)
        pastas_antes = pastas(self.pasta)
        eventos = armazem.ler_eventos()
        with self.assertRaises(candidaturas.ErroCandidatura) as ctx:
            operacao(id_, data)
        mensagem = str(ctx.exception)
        # A recusa não grava nada: registro, evento, estado, nem os bytes dos arquivos.
        self.assertEqual(armazem.ler_candidatura(id_), registro)
        self.assertEqual(armazem.ler_eventos(), eventos)
        self.assertEqual(fotografia(self.pasta), arquivos)
        self.assertEqual(pastas(self.pasta), pastas_antes)
        self.assertTrue(any(v in mensagem.lower() for v in VERBOS_DE_ORIENTACAO),
                        f"o erro deve dizer o que fazer: {mensagem}")
        # Por último, para a falha de texto não esconder a conferência de que nada foi gravado.
        self.assertTrue(self._cita(mensagem, limite), f"o erro deve citar a data limite {limite}: {mensagem}")

    # --- encerrar sem retorno ---

    def test_encerrar_com_data_anterior_a_ultima_novidade_e_recusado_e_nada_e_gravado(self):
        for cenario, limite, recusadas, _ in self.CASOS:
            for data in recusadas:
                with self.subTest(cenario=cenario, data=data):
                    id_ = getattr(self, cenario)()
                    self._confere_recusa(self._encerrar, id_, data, limite)

    def test_encerrar_com_data_igual_a_ultima_novidade_vale(self):
        for cenario, limite, _, _ in self.CASOS:
            with self.subTest(cenario=cenario, data=limite):
                id_ = getattr(self, cenario)()
                self._encerrar(id_, limite)
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "sem_retorno")
                self.assertEqual(registro["encerrada_em"], limite)

    def test_encerrar_com_data_posterior_a_ultima_novidade_vale(self):
        for cenario, _, _, aceitas in self.CASOS:
            for data in aceitas:
                with self.subTest(cenario=cenario, data=data):
                    id_ = getattr(self, cenario)()
                    self._encerrar(id_, data)
                    registro = armazem.ler_candidatura(id_)
                    self.assertEqual(registro["estado"], "sem_retorno")
                    self.assertEqual(registro["encerrada_em"], data)

    def test_encerrar_em_avancou_entre_o_envio_e_o_avanco_e_recusado(self):
        """Seção 9: envio em 2026-12-10, avanço em 2026-12-15; 2026-12-12 está entre os dois."""
        id_ = self._um_avanco()
        self._confere_recusa(self._encerrar, id_, "2026-12-12", "2026-12-15")

    def test_encerrar_em_avancou_no_dia_do_avanco_vale(self):
        id_ = self._um_avanco()
        self._encerrar(id_, "2026-12-15")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    def test_encerrar_em_avancou_depois_do_avanco_vale(self):
        id_ = self._um_avanco()
        self._encerrar(id_, "2026-12-16")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    def test_com_dois_avancos_fora_de_ordem_o_limite_e_o_de_data_mais_recente_e_nao_o_ultimo_registrado(self):
        """Avanços registrados na ordem 12-18 e depois 12-14: o último registrado é 12-14, mas a última novidade
        é 12-18. Encerrar em 12-16 (depois do último registrado, antes da data mais recente) é recusado."""
        id_ = self._dois_avancos_o_mais_recente_registrado_primeiro()
        self._confere_recusa(self._encerrar, id_, "2026-12-16", "2026-12-18")
        self._encerrar(id_, "2026-12-18")
        self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-18")

    def test_sem_avanco_a_ultima_novidade_e_o_envio(self):
        """Seção 9: em candidatura aberta, o limite é o envio (2026-12-10)."""
        id_ = self._aberta()
        self._confere_recusa(self._encerrar, id_, "2026-12-09", "2026-12-10")
        self._encerrar(id_, "2026-12-10")
        self.assertEqual(armazem.ler_candidatura(id_)["encerrada_em"], "2026-12-10")

    def test_encerrar_recusado_nao_impede_o_encerramento_correto_depois(self):
        id_ = self._um_avanco()
        self._confere_recusa(self._encerrar, id_, "2026-12-12", "2026-12-15")
        self._encerrar(id_, "2026-12-15")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "sem_retorno")
        self.assertEqual(len(self._eventos_de(id_, "encerramento")), 1)

    # --- resposta negativa (recusa) ---

    def test_recusa_com_data_anterior_a_ultima_novidade_e_recusada_e_nada_e_gravado(self):
        for cenario, limite, recusadas, _ in self.CASOS:
            for data in recusadas:
                with self.subTest(cenario=cenario, data=data):
                    id_ = getattr(self, cenario)()
                    self._confere_recusa(self._recusar, id_, data, limite)

    def test_recusa_com_data_igual_a_ultima_novidade_vale(self):
        for cenario, limite, _, _ in self.CASOS:
            with self.subTest(cenario=cenario, data=limite):
                id_ = getattr(self, cenario)()
                self._recusar(id_, limite)
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "recusada")
                self.assertEqual((registro["respostas"][-1]["tipo"], registro["respostas"][-1]["data"]),
                                 ("negativa", limite))

    def test_recusa_com_data_posterior_a_ultima_novidade_vale(self):
        for cenario, _, _, aceitas in self.CASOS:
            for data in aceitas:
                with self.subTest(cenario=cenario, data=data):
                    id_ = getattr(self, cenario)()
                    self._recusar(id_, data)
                    registro = armazem.ler_candidatura(id_)
                    self.assertEqual(registro["estado"], "recusada")
                    self.assertEqual((registro["respostas"][-1]["tipo"], registro["respostas"][-1]["data"]),
                                     ("negativa", data))

    def test_recusa_em_aberta_o_limite_e_o_envio(self):
        id_ = self._aberta()
        self._confere_recusa(self._recusar, id_, "2026-12-09", "2026-12-10")
        self._recusar(id_, "2026-12-10")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")

    def test_recusa_em_avancou_entre_o_envio_e_o_avanco_e_recusada(self):
        id_ = self._um_avanco()
        self._confere_recusa(self._recusar, id_, "2026-12-12", "2026-12-15")

    def test_recusa_em_avancou_no_dia_do_avanco_vale_e_depois_do_avanco_vale(self):
        for data in ("2026-12-15", "2026-12-16"):
            with self.subTest(data=data):
                id_ = self._um_avanco()
                self._recusar(id_, data)
                self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")

    def test_recusa_com_dois_avancos_fora_de_ordem_usa_a_data_mais_recente_como_limite(self):
        id_ = self._dois_avancos_o_mais_recente_registrado_primeiro()
        self._confere_recusa(self._recusar, id_, "2026-12-16", "2026-12-18")
        self._recusar(id_, "2026-12-18")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")

    def test_recusa_recusada_nao_impede_a_recusa_correta_depois(self):
        id_ = self._um_avanco()
        self._confere_recusa(self._recusar, id_, "2026-12-12", "2026-12-15")
        self._recusar(id_, "2026-12-15")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "recusada")
        self.assertEqual([r["tipo"] for r in registro["respostas"]], ["avanco", "negativa"])

    # --- o avanço continua livre para datas antigas ---

    def test_avanco_com_data_anterior_a_outro_avanco_continua_aceito(self):
        """Seção 9: "Só o avanço pode ter data anterior a outro avanço, porque a pessoa pode registrar tarde uma
        resposta antiga". Já há um avanço em 2026-12-15; registrar outro em 2026-12-12 vale."""
        id_ = self._um_avanco()
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-12", "Conversa com o gestor")
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual([(r["data"], r["tipo"]) for r in registro["respostas"]],
                         [("2026-12-15", "avanco"), ("2026-12-12", "avanco")])

    def test_avanco_no_dia_do_envio_continua_aceito_mesmo_com_avanco_posterior(self):
        id_ = self._um_avanco()
        candidaturas.registrar_resposta(id_, "avanco", ENVIO, "Contato inicial")
        self.assertEqual([r["data"] for r in armazem.ler_candidatura(id_)["respostas"]],
                         ["2026-12-15", ENVIO])

    def test_avanco_antigo_registrado_depois_de_um_mais_novo_nao_baixa_o_limite(self):
        """Avanços registrados na ordem 12-18 e depois 12-14, pela própria interface: o limite segue sendo 12-18."""
        id_ = self._aberta()
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-18", "Entrevista final")
        candidaturas.registrar_resposta(id_, "avanco", "2026-12-14", "Entrevista técnica")
        self._confere_recusa(self._encerrar, id_, "2026-12-16", "2026-12-18")
        self._confere_recusa(self._recusar, id_, "2026-12-17", "2026-12-18")
        self._encerrar(id_, "2026-12-18")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    # --- linha de comando ---

    def _confere_erro_na_linha_de_comando(self, id_, args, limite):
        antes = fotografia(self.pasta)
        pastas_antes = pastas(self.pasta)
        r = self._cli(*args)
        self.assertEqual(r.returncode, 1, f"stdout={r.stdout!r} stderr={r.stderr!r}")
        self.assertNotIn("Traceback", r.stderr)
        erro = json.loads(r.stderr)
        self.assertIsInstance(erro, dict)
        self.assertIn("erro", erro)
        self.assertEqual(r.stdout.strip(), "", "o erro sai só em stderr")
        self.assertEqual(fotografia(self.pasta), antes)
        self.assertEqual(pastas(self.pasta), pastas_antes)
        self.assertTrue(any(v in erro["erro"].lower() for v in VERBOS_DE_ORIENTACAO),
                        f"o erro deve dizer o que fazer: {erro['erro']}")
        self.assertTrue(self._cita(erro["erro"], limite), f"o erro deve citar a data limite {limite}: {erro['erro']}")

    def test_linha_de_comando_resposta_negativa_com_data_anterior_a_ultima_novidade_erro_json_stderr_codigo_1(self):
        """Seção 9: "Erros saem em JSON, em `stderr`, com código 1"."""
        casos = (("_aberta", "2026-12-09", "2026-12-10"), ("_um_avanco", "2026-12-12", "2026-12-15"),
                 ("_dois_avancos_o_mais_recente_registrado_primeiro", "2026-12-16", "2026-12-18"))
        for cenario, data, limite in casos:
            with self.subTest(cenario=cenario, data=data):
                id_ = getattr(self, cenario)()
                self._confere_erro_na_linha_de_comando(
                    id_, ("resposta", "--id", id_, "--tipo", "negativa", "--data", data), limite)

    def test_linha_de_comando_encerrar_com_data_anterior_a_ultima_novidade_erro_json_stderr_codigo_1(self):
        casos = (("_um_avanco", "2026-12-12", "2026-12-15"), ("_um_avanco", "2026-12-10", "2026-12-15"),
                 ("_dois_avancos_o_mais_recente_registrado_primeiro", "2026-12-16", "2026-12-18"))
        for cenario, data, limite in casos:
            with self.subTest(cenario=cenario, data=data):
                id_ = getattr(self, cenario)()
                self._confere_erro_na_linha_de_comando(id_, ("encerrar", "--id", id_, "--data", data), limite)

    def test_linha_de_comando_data_igual_a_ultima_novidade_vale_na_resposta_negativa_e_no_encerramento(self):
        id_ = self._um_avanco()
        r = self._cli("resposta", "--id", id_, "--tipo", "negativa", "--data", "2026-12-15")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")
        id_ = self._um_avanco()
        r = self._cli("encerrar", "--id", id_, "--data", "2026-12-15")
        self.assertEqual(r.returncode, 0, r.stderr)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual((registro["estado"], registro["encerrada_em"]), ("sem_retorno", "2026-12-15"))

    def test_linha_de_comando_avanco_com_data_anterior_a_outro_avanco_continua_aceito(self):
        id_ = self._um_avanco()
        r = self._cli("resposta", "--id", id_, "--tipo", "avanco", "--data", "2026-12-12", "--nota", "Conversa")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        registro = armazem.ler_candidatura(id_)
        self.assertEqual(registro["estado"], "avancou")
        self.assertEqual([r_["data"] for r_ in registro["respostas"]], ["2026-12-15", "2026-12-12"])


# ---------------------------------------------------------------------------------------------
# 3. Preparo recusado
# ---------------------------------------------------------------------------------------------

AJUSTE_GUARDADO = {"versao_formato": 1, "resumo": "Resumo guardado antes da aprovação.",
                   "palavras_chave": ["plataforma"],
                   "alteracoes": [{"campo": "resumo", "de": "Resumo base", "para": "Resumo guardado antes da aprovação."}]}
AJUSTE_NOVO = {"versao_formato": 1, "resumo": "Outro resumo, passado no preparo recusado.",
               "palavras_chave": ["dados"],
               "alteracoes": [{"campo": "resumo", "de": "Resumo base", "para": "Outro resumo, passado no preparo recusado."}]}
AJUSTE_INVALIDO = {"versao_formato": 1, "alteracoes": [{"campo": "campo-que-nao-existe", "para": "x"}]}

PDF_ANTIGO = b"%PDF-1.4 conteudo ANTIGO do cv aprovado antes"
PDF_NOVO = b"%PDF-1.4 conteudo NOVO que o preparo recusado tentou gravar"
NOME_PDF = "cv-fulano-empresa-a.pdf"


class TestPreparoRecusado(BaseCandidaturas):
    """docs/estrutura-tecnica.md, seção 9, "Gravação e correção": "Uma gravação que falha na validação não deixa
    nada para trás. No preparo de uma vaga, isso inclui os arquivos: o que a chamada criou é apagado, e o que ela
    sobrescreveu (um PDF de mesmo nome ou o rascunho do ajuste) volta ao que era." Tabela "Revisão por testes
    independentes": "Preparo recusado: Apaga o que criou e devolve o que sobrescreveu"."""

    ID = "linkedin-1"

    def setUp(self):
        super().setUp()
        self.externa = tempfile.mkdtemp(prefix="minha-vaga-externa-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.externa, ignore_errors=True))
        armazem.gravar_alvo(apoio.alvo())
        armazem.gravar_vaga(apoio.vaga(self.ID, estado="candidatar", alvo=ALVO, avaliada_em="2026-12-18",
                                      decidida_em="2026-12-19"))
        self.pdf_novo = Path(self.externa) / NOME_PDF
        self.pdf_novo.write_bytes(PDF_NOVO)
        self.ajuste_novo = self._arquivo_json("ajuste-novo.json", AJUSTE_NOVO)
        self.ajuste_invalido = self._arquivo_json("ajuste-invalido.json", AJUSTE_INVALIDO)
        self.pasta_preparo = Path(self.pasta) / "preparo" / self.ID

    def _arquivo_json(self, nome, dados):
        caminho = Path(self.externa) / nome
        caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return str(caminho)

    def _guardar_rascunho(self):
        candidaturas.guardar_ajuste(self.ID, AJUSTE_GUARDADO)

    def _pdf_existente(self):
        self.pasta_preparo.mkdir(parents=True, exist_ok=True)
        (self.pasta_preparo / NOME_PDF).write_bytes(PDF_ANTIGO)

    def _eventos_de_mudanca_de_estado(self):
        return [e for e in armazem.ler_eventos(self.ID) if e.get("para") is not None]

    def _pedidos_recusados(self, com_ajuste):
        """Os preparos que o contrato manda recusar na validação (seção 4.4 e vaga.json: regime `clt` ou `pj`,
        valor número a partir de 0, páginas inteiro a partir de 1)."""
        ajuste = self.ajuste_novo if com_ajuste else None
        pdf = str(self.pdf_novo)
        pedidos = {
            "regime inválido": dict(pdf=pdf, paginas=2, regime="freelancer", valor=30000, ajuste=ajuste),
            "valor negativo": dict(pdf=pdf, paginas=2, regime="clt", valor=-1, ajuste=ajuste),
            "valor que não é número": dict(pdf=pdf, paginas=2, regime="pj", valor="trinta mil", ajuste=ajuste),
            "zero páginas": dict(pdf=pdf, paginas=0, regime="clt", valor=30000, ajuste=ajuste),
            "páginas negativas": dict(pdf=pdf, paginas=-2, regime="pj", valor=30000, ajuste=ajuste),
        }
        if com_ajuste:
            pedidos["ajuste fora do contrato"] = dict(pdf=pdf, paginas=2, regime="clt", valor=30000,
                                                      ajuste=self.ajuste_invalido)
        return pedidos

    def _confere_recusa_sem_efeitos(self, pedido, tinha_pasta_do_preparo):
        vaga_antes = armazem.ler_vaga(self.ID)
        arquivos = fotografia(self.pasta)
        eventos_antes = armazem.ler_eventos()
        mudancas_antes = self._eventos_de_mudanca_de_estado()
        with self.assertRaises(armazem.ErroDados) as ctx:
            candidaturas.preparar(self.ID, **pedido)
        self.assertIn("nada foi gravado", str(ctx.exception).lower())
        # A vaga continua em `candidatar`, igual ao que era, e nenhum evento de mudança de estado nasce.
        vaga = armazem.ler_vaga(self.ID)
        self.assertEqual(vaga["estado"], "candidatar")
        self.assertEqual(vaga, vaga_antes)
        self.assertEqual(self._eventos_de_mudanca_de_estado(), mudancas_antes)
        self.assertEqual(armazem.ler_eventos(), eventos_antes)
        # Todos os arquivos de dados exatamente como estavam (bytes), sem arquivo novo nem faltando.
        self.assertEqual(fotografia(self.pasta), arquivos)
        self.assertEqual(self.pasta_preparo.is_dir(), tinha_pasta_do_preparo)

    # --- preparo recusado sem nada guardado antes ---

    def test_preparo_recusado_nao_deixa_pasta_de_preparo_nem_pdf_nem_ajuste(self):
        """Seção 9: "o que a chamada criou é apagado"."""
        for descricao, pedido in self._pedidos_recusados(com_ajuste=False).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=False)
                self.assertFalse((self.pasta_preparo / NOME_PDF).exists())
                self.assertFalse((self.pasta_preparo / "ajuste.json").exists())

    def test_preparo_recusado_com_ajuste_novo_nao_deixa_ajuste_nem_pdf(self):
        """Seção 9: o ajuste que a chamada trouxe também não fica."""
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=False)
                self.assertFalse((self.pasta_preparo / NOME_PDF).exists())
                self.assertFalse((self.pasta_preparo / "ajuste.json").exists())

    def test_preparo_recusado_nao_cria_nenhuma_pasta_nova_em_dados(self):
        """Seção 9: "o que a chamada criou é apagado", e pasta também é o que a chamada criou."""
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                pastas_antes = pastas(self.pasta)
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.preparar(self.ID, **pedido)
                self.assertEqual(pastas(self.pasta), pastas_antes)

    # --- preparo recusado sobre um rascunho e um PDF de mesmo nome ---

    def test_preparo_recusado_devolve_o_rascunho_do_ajuste_e_o_pdf_de_mesmo_nome_byte_a_byte(self):
        """Seção 9: "o que ela sobrescreveu (um PDF de mesmo nome ou o rascunho do ajuste) volta ao que era"."""
        self._guardar_rascunho()
        self._pdf_existente()
        ajuste_antes = (self.pasta_preparo / "ajuste.json").read_bytes()
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=True)
                self.assertEqual((self.pasta_preparo / NOME_PDF).read_bytes(), PDF_ANTIGO)
                self.assertEqual((self.pasta_preparo / "ajuste.json").read_bytes(), ajuste_antes)
                self.assertEqual(json.loads(ajuste_antes.decode("utf-8")), AJUSTE_GUARDADO)

    def test_preparo_recusado_devolve_o_pdf_de_mesmo_nome_quando_nao_havia_rascunho(self):
        self._pdf_existente()
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=True)
                self.assertEqual((self.pasta_preparo / NOME_PDF).read_bytes(), PDF_ANTIGO)
                self.assertFalse((self.pasta_preparo / "ajuste.json").exists())

    def test_preparo_recusado_devolve_o_rascunho_quando_nao_havia_pdf_e_apaga_o_pdf_criado(self):
        self._guardar_rascunho()
        ajuste_antes = (self.pasta_preparo / "ajuste.json").read_bytes()
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=True)
                self.assertFalse((self.pasta_preparo / NOME_PDF).exists())
                self.assertEqual((self.pasta_preparo / "ajuste.json").read_bytes(), ajuste_antes)

    def test_preparo_recusado_sem_passar_ajuste_nao_apaga_o_rascunho_guardado(self):
        """Seção 9: o rascunho guardado antes (`ajuste`) sobrevive a um preparo recusado que nem o tocou."""
        self._guardar_rascunho()
        self._pdf_existente()
        ajuste_antes = (self.pasta_preparo / "ajuste.json").read_bytes()
        for descricao, pedido in self._pedidos_recusados(com_ajuste=False).items():
            with self.subTest(descricao):
                self._confere_recusa_sem_efeitos(pedido, tinha_pasta_do_preparo=True)
                self.assertEqual((self.pasta_preparo / "ajuste.json").read_bytes(), ajuste_antes)
                self.assertEqual((self.pasta_preparo / NOME_PDF).read_bytes(), PDF_ANTIGO)

    # --- depois, o preparo correto funciona ---

    def test_depois_do_preparo_recusado_o_preparo_correto_da_mesma_vaga_funciona(self):
        """Seção 9: `preparar` "leva a vaga de `candidatar` a `preparada` num evento só. Os campos `cv_aprovado`,
        `paginas_cv` e `pretensao_informada` ficam na vaga, e o PDF em `dados/preparo/<id>/`"."""
        self._guardar_rascunho()
        self._pdf_existente()
        for descricao, pedido in self._pedidos_recusados(com_ajuste=True).items():
            with self.subTest(descricao):
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.preparar(self.ID, **pedido)
        candidaturas.preparar(self.ID, str(self.pdf_novo), 2, regime="clt", valor=30000, ajuste=self.ajuste_novo)
        vaga = armazem.ler_vaga(self.ID)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertEqual(vaga["paginas_cv"], 2)
        self.assertEqual(vaga["pretensao_informada"], {"regime": "clt", "valor": 30000})
        self.assertTrue(vaga["cv_aprovado"])
        self.assertEqual((self.pasta_preparo / NOME_PDF).read_bytes(), PDF_NOVO)
        mudancas = self._eventos_de_mudanca_de_estado()
        self.assertEqual(len(mudancas), 1)
        self.assertEqual((mudancas[0]["tipo"], mudancas[0]["de"], mudancas[0]["para"]),
                         ("preparo", "candidatar", "preparada"))

    def test_depois_do_preparo_recusado_o_preparo_correto_sem_pretensao_funciona(self):
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(self.ID, str(self.pdf_novo), 0, nao_informar=True)
        candidaturas.preparar(self.ID, str(self.pdf_novo), 3, nao_informar=True)
        vaga = armazem.ler_vaga(self.ID)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertEqual(vaga["paginas_cv"], 3)
        self.assertIsNone(vaga["pretensao_informada"])
        self.assertEqual((self.pasta_preparo / NOME_PDF).read_bytes(), PDF_NOVO)

    def test_limite_de_paginas_uma_pagina_e_aceita_e_zero_e_recusada(self):
        """vaga.json: `paginas_cv` é inteiro com mínimo 1. Zero recusa, um aceita."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(self.ID, str(self.pdf_novo), 0, regime="clt", valor=30000)
        self.assertEqual(armazem.ler_vaga(self.ID)["estado"], "candidatar")
        candidaturas.preparar(self.ID, str(self.pdf_novo), 1, regime="clt", valor=30000)
        self.assertEqual(armazem.ler_vaga(self.ID)["estado"], "preparada")
        self.assertEqual(armazem.ler_vaga(self.ID)["paginas_cv"], 1)

    def test_limite_de_valor_zero_e_aceito_e_menos_um_e_recusado(self):
        """vaga.json: `pretensao_informada.valor` é número com mínimo 0. Zero aceita, menos um recusa."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(self.ID, str(self.pdf_novo), 2, regime="pj", valor=-1)
        self.assertEqual(armazem.ler_vaga(self.ID)["estado"], "candidatar")
        candidaturas.preparar(self.ID, str(self.pdf_novo), 2, regime="pj", valor=0)
        vaga = armazem.ler_vaga(self.ID)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertEqual(vaga["pretensao_informada"], {"regime": "pj", "valor": 0})


if __name__ == "__main__":
    unittest.main()
