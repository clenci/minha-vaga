"""Testes caixa-preta de `candidaturas`: três decisões novas do contrato.

Escritos só a partir dos documentos (docs/estrutura-tecnica.md, seções 5, 9 e "Revisão por testes
independentes") e da interface pública do módulo, sem ler o código nem os testes que já existiam.

1. Novo avanço: `avancou` para `avancou` é transição prevista.
2. Data do encerramento sem retorno: não pode ser futura nem anterior ao envio; sem data vale hoje.
3. Preparo recusado: apaga o que criou e devolve o que sobrescreveu.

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

    def test_data_do_dia_do_envio_e_aceita(self):
        for estado, _ in self.PREPARACOES:
            with self.subTest(estado=estado):
                id_ = self._candidatura(estado)
                candidaturas.encerrar_sem_retorno(id_, ENVIO)
                registro = armazem.ler_candidatura(id_)
                self.assertEqual(registro["estado"], "sem_retorno")
                self.assertEqual(registro["encerrada_em"], ENVIO)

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
