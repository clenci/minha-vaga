"""Testes de caixa-preta de `confirmacoes`: escritos a partir do contrato (docs e schemas), sem ler o código do módulo.

Cada teste cita a afirmação do contrato de que deriva. Os valores esperados estão escritos literalmente.
"""
import re
import sys
import unittest
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import candidaturas  # noqa: E402
import confirmacoes  # noqa: E402
import estados  # noqa: E402
import fila  # noqa: E402

ALVO = "Liderança de engenharia"


def valor(tela, rotulo):
    """O valor da linha de rótulo dado (sem distinguir caixa), ou None se a linha não existe."""
    for linha in tela["linhas"]:
        if linha["rotulo"].strip().lower() == rotulo.lower():
            return linha["valor"]
    return None


def rotulos(tela):
    return [linha["rotulo"].strip().lower() for linha in tela["linhas"]]


def valores(tela):
    return [linha["valor"] for linha in tela["linhas"]]


def todo_o_texto(tela):
    return " | ".join([tela["titulo"]] + [f"{linha['rotulo']}: {linha['valor']}" for linha in tela["linhas"]] + [tela["proximo"]])


class Base(apoio.BaseDados):
    """Dados de um usuário com o onboarding concluído e um alvo ativo. Os registros nascem pelas portas públicas do produto."""

    def setUp(self):
        super().setUp()
        armazem.iniciar()
        cfg = armazem.ler_config()
        cfg["onboarding"] = {"etapa": 6, "concluido_em": "2026-12-01"}
        armazem.gravar_config(cfg)
        armazem.gravar_alvo(apoio.alvo(ALVO))
        self.pdf = Path(self.pasta) / "cv.pdf"
        self.pdf.write_bytes(b"%PDF-1.4 teste")

    def vaga(self, n, estado, empresa="Empresa A", titulo="Head de Engenharia", **extra):
        id_ = f"linkedin-{n}"
        campos = dict(empresa=empresa, titulo=titulo, estado=estado, alvo=ALVO, avaliacao=apoio.avaliacao(),
                      lida_em="2026-12-09", avaliada_em="2026-12-18")
        if estado != "avaliada":
            campos["decidida_em"] = "2026-12-19"
        campos.update(extra)
        armazem.gravar_vaga(apoio.vaga(id_, **campos))
        return id_

    def preparada(self, n, empresa="Empresa A", titulo="Head de Engenharia", regime=None, valor_=None):
        id_ = self.vaga(n, "candidatar", empresa, titulo)
        if regime:
            candidaturas.preparar(id_, str(self.pdf), 2, regime=regime, valor=valor_)
        else:
            candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True)
        return id_

    def enviada(self, n, empresa="Empresa A", titulo="Head de Engenharia", data=None, regime=None, valor_=None):
        """Devolve o registro da candidatura, como `candidaturas.enviar` o entrega."""
        id_ = self.preparada(n, empresa, titulo, regime, valor_)
        return candidaturas.enviar(id_, data=data)

    def na_fila(self, n, empresa="Empresa Z"):
        return self.vaga(n, "avaliada", empresa, f"Cargo {n}")


class TestFormaDasQuatroTelas(Base):
    """interface.md 3.11: molde fixo, com título, linhas de rótulo e valor e uma linha "Próximo:" com uma só ação.
    Schema produto/schemas/telas/confirmacao.json: titulo, linhas (mínimo 1) e proximo."""

    def telas(self):
        env = self.enviada(1, "Empresa A", "Head de Engenharia", regime="clt", valor_=35000)
        tela_envio = confirmacoes.montar_tela_envio(env)
        resp = candidaturas.registrar_resposta("linkedin-1", "avanco", nota="Entrevista dia 10/01")
        tela_resposta = confirmacoes.montar_tela_resposta(resp)
        self.enviada(2, "Empresa B", "CTO", data="2026-10-01")
        enc = candidaturas.encerrar_sem_retorno("linkedin-2")
        tela_enc = confirmacoes.montar_tela_encerramento(enc)
        resultado = estados.corrigir("linkedin-2")
        tela_corr = confirmacoes.montar_tela_correcao(resultado)
        return {"envio": tela_envio, "resposta": tela_resposta, "encerramento": tela_enc, "correcao": tela_corr}

    def test_cada_tela_tem_so_titulo_linhas_e_proximo_e_passa_no_schema(self):
        """confirmacao.json: required titulo, linhas, proximo; additionalProperties false; linhas com minItems 1."""
        for nome, tela in self.telas().items():
            with self.subTest(tela=nome):
                self.assertEqual(sorted(tela), ["linhas", "proximo", "titulo"])
                armazem.validar_dados("telas/confirmacao", tela, nome)
                self.assertGreaterEqual(len(tela["linhas"]), 1)
                for linha in tela["linhas"]:
                    self.assertEqual(sorted(linha), ["rotulo", "valor"])

    def test_proximo_e_uma_so_acao_em_uma_linha(self):
        """interface.md 3.11: uma linha "Próximo:" com uma só ação."""
        for nome, tela in self.telas().items():
            with self.subTest(tela=nome):
                self.assertIsInstance(tela["proximo"], str)
                self.assertTrue(tela["proximo"].strip())
                self.assertNotIn("\n", tela["proximo"])

    def test_titulo_traz_vaga_e_empresa(self):
        """interface.md 3.11: título "sempre com vaga e empresa"."""
        titulos = {nome: tela["titulo"] for nome, tela in self.telas().items()}
        for nome in ("envio", "resposta"):
            self.assertIn("Head de Engenharia", titulos[nome])
            self.assertIn("Empresa A", titulos[nome])
        for nome in ("encerramento", "correcao"):
            self.assertIn("CTO", titulos[nome])
            self.assertIn("Empresa B", titulos[nome])

    def test_as_quatro_telas_se_distinguem_pelo_titulo(self):
        """interface.md 3.11: confirmações de envio, resposta, encerramento e correção são telas distintas do molde."""
        env = self.enviada(1)
        resp = candidaturas.registrar_resposta("linkedin-1", "avanco")
        enc = candidaturas.encerrar_sem_retorno("linkedin-1")
        resultado = estados.corrigir("linkedin-1")
        titulos = {confirmacoes.montar_tela_envio(env)["titulo"], confirmacoes.montar_tela_resposta(resp)["titulo"],
                   confirmacoes.montar_tela_encerramento(enc)["titulo"], confirmacoes.montar_tela_correcao(resultado)["titulo"]}
        self.assertEqual(len(titulos), 4)

    def test_estilo_do_texto_titulo_sem_ponto_final_sem_emoji_sem_por_favor_nem_com_sucesso(self):
        """interface.md 1: "Texto em frase normal, sem emoji, e linguagem direta: título sem ponto final ... sem 'por favor' nem 'com sucesso'"."""
        for nome, tela in self.telas().items():
            with self.subTest(tela=nome):
                self.assertFalse(tela["titulo"].rstrip().endswith("."))
                texto = todo_o_texto(tela).lower()
                self.assertNotIn("por favor", texto)
                self.assertNotIn("com sucesso", texto)
                for car in texto:
                    self.assertFalse(0x2600 <= ord(car) <= 0x27BF or ord(car) >= 0x1F000, f"emoji {car!r}")

    def test_linha_sem_conteudo_some(self):
        """interface.md 1: "Campo sem conteúdo some, em vez de aparecer vazio"."""
        for nome, tela in self.telas().items():
            with self.subTest(tela=nome):
                for linha in tela["linhas"]:
                    self.assertTrue(linha["valor"].strip(), f"linha vazia: {linha['rotulo']}")
                    self.assertTrue(linha["rotulo"].strip())

    def test_montar_a_tela_nao_grava_nada_nem_encerra_candidatura(self):
        """estrutura-tecnica.md 9: "O produto nunca encerra sozinho: a pessoa confirma"; as telas só exibem."""
        self.enviada(1, "Empresa A")
        self.enviada(2, "Empresa B", "CTO", data="2026-11-01")  # 49 dias sem novidade
        resp = candidaturas.registrar_resposta("linkedin-1", "avanco")
        antes_eventos = armazem.ler_eventos()
        antes_b = armazem.ler_candidatura("linkedin-2")
        confirmacoes.montar_tela_envio(armazem.ler_candidatura("linkedin-1"))
        confirmacoes.montar_tela_resposta(resp)
        self.assertEqual(armazem.ler_eventos(), antes_eventos)
        self.assertEqual(armazem.ler_candidatura("linkedin-2"), antes_b)
        self.assertEqual(armazem.ler_candidatura("linkedin-2")["estado"], "aberta")
        self.assertIsNone(armazem.ler_candidatura("linkedin-2")["encerrada_em"])


class TestConfirmacaoDeEnvio(Base):
    """interface.md 3.11, Envio: "data, CV guardado, pretensão informada (some se não houver) e as datas do aviso
    de silêncio e da sugestão de encerrar"."""

    def test_amostra_aprovada_da_tela_de_envio(self):
        """produto/testes/telas/confirmacao/esperado.texto.md: título e linhas da amostra aprovada."""
        reg = self.enviada(1, "Empresa A", "Head de Engenharia", regime="clt", valor_=35000)
        tela = confirmacoes.montar_tela_envio(reg)
        self.assertEqual(tela["titulo"], "Candidatura registrada: Head de Engenharia · Empresa A")
        self.assertEqual(valor(tela, "Enviada em"), "20/12")
        self.assertEqual(valor(tela, "Pretensão"), "R$ 35.000 CLT")
        self.assertEqual(valor(tela, "Silêncio"), "Aviso em 03/01 · sugestão de encerrar em 03/02")
        self.assertIn("guardado como foi enviado", valor(tela, "CV"))

    def test_data_do_envio_e_a_do_registro(self):
        """interface.md 3.11, Envio: "data". estrutura-tecnica.md 9: `enviar` aceita data passada."""
        for enviada_em, esperado in (("2026-12-20", "20/12"), ("2026-12-01", "01/12"), ("2026-11-30", "30/11")):
            with self.subTest(enviada_em=enviada_em):
                reg = self.enviada(int(enviada_em[-2:]) + 100 * int(enviada_em[5:7]), data=enviada_em)
                self.assertEqual(valor(confirmacoes.montar_tela_envio(reg), "Enviada em"), esperado)

    def test_datas_do_silencio_aviso_aos_14_dias_e_sugestao_aos_45(self):
        """estrutura-tecnica.md 9: "aviso aos 14 dias e sugestão de encerrar aos 45"; interface 3.11 mostra as duas datas."""
        casos = (("2026-12-20", "03/01", "03/02"),   # vira o ano
                 ("2026-12-01", "15/12", "15/01"),
                 ("2026-01-01", "15/01", "15/02"),
                 ("2025-12-31", "14/01", "14/02"),
                 ("2024-02-15", "29/02", "31/03"),   # ano bissexto: 15/02 + 14 = 29/02; + 45 = 31/03
                 ("2026-03-17", "31/03", "01/05"))
        for n, (enviada_em, aviso, encerrar) in enumerate(casos, start=1):
            with self.subTest(enviada_em=enviada_em):
                reg = self.enviada(n, data=enviada_em)
                self.assertEqual(valor(confirmacoes.montar_tela_envio(reg), "Silêncio"),
                                 f"Aviso em {aviso} · sugestão de encerrar em {encerrar}")

    def test_pretensao_informada_mostra_valor_e_regime(self):
        """interface.md 3.11, Envio: "pretensão informada"; estrutura-tecnica.md 4.5: `regime` e `valor`."""
        for n, (regime, v, esperado) in enumerate((("clt", 35000, "R$ 35.000 CLT"), ("pj", 48000, "R$ 48.000 PJ")), start=1):
            with self.subTest(regime=regime):
                reg = self.enviada(n, regime=regime, valor_=v)
                self.assertEqual(valor(confirmacoes.montar_tela_envio(reg), "Pretensão"), esperado)

    def test_sem_pretensao_informada_a_linha_some(self):
        """interface.md 3.11, Envio: "pretensão informada (some se não houver)"; 4.5: `null` quando a pessoa escolheu não informar."""
        reg = self.enviada(1)
        self.assertIsNone(reg["pretensao_informada"])
        tela = confirmacoes.montar_tela_envio(reg)
        self.assertNotIn("pretensão", rotulos(tela))
        self.assertNotIn("pretensao", rotulos(tela))
        self.assertFalse(any("R$" in v for v in valores(tela)))
        self.assertIsNotNone(valor(tela, "Enviada em"))
        self.assertIsNotNone(valor(tela, "Silêncio"))

    def test_mostra_o_cv_guardado(self):
        """interface.md 3.11, Envio: "CV guardado"; candidaturas.py: "O CV enviado é guardado como foi enviado"."""
        tela = confirmacoes.montar_tela_envio(self.enviada(1))
        self.assertIsNotNone(valor(tela, "CV"))
        self.assertIn("guardado", valor(tela, "CV"))

    def test_tela_de_envio_so_tem_as_linhas_previstas(self):
        """interface.md 3.11, Envio: data, CV, pretensão (se houver) e silêncio; nada além disso."""
        com = confirmacoes.montar_tela_envio(self.enviada(1, regime="pj", valor_=40000))
        sem = confirmacoes.montar_tela_envio(self.enviada(2))
        self.assertEqual(len(com["linhas"]), 4)
        self.assertEqual(len(sem["linhas"]), 3)


class TestProximaAcaoDaConfirmacao(Base):
    """interface.md 3.11: "uma linha 'Próximo:' com uma só ação, calculada por script".
    estrutura-tecnica.md 9, Retomada: ordem "concluir o onboarding, enviar a vaga pronta, preparar a vaga a candidatar,
    decidir a fila, decidir se encerra uma candidatura de 45 dias, acompanhar as que esfriaram e, por fim, buscar vagas novas"."""

    def proximo(self, registro, **kw):
        return confirmacoes.montar_tela_envio(registro, **kw)["proximo"].lower()

    def test_sem_nada_pendente_a_acao_e_buscar_vagas_novas(self):
        self.assertIn("buscar", self.proximo(self.enviada(1)))

    def test_onboarding_incompleto_vem_antes_de_tudo(self):
        reg = self.enviada(1)
        self.preparada(2, "Gama", "Cargo 2")
        cfg = armazem.ler_config()
        cfg["onboarding"] = {"etapa": 3, "concluido_em": None}
        armazem.gravar_config(cfg)
        p = self.proximo(reg)
        self.assertIn("onboarding", p)
        self.assertNotIn("gama", p)

    def test_vaga_pronta_para_enviar_vem_antes_de_preparar(self):
        reg = self.enviada(1)
        self.vaga(2, "candidatar", "Beta", "Cargo 2")
        self.preparada(3, "Gama", "Cargo 3")
        p = self.proximo(reg)
        self.assertIn("gama", p)
        self.assertNotIn("beta", p)

    def test_vaga_a_preparar_nomeia_a_empresa(self):
        reg = self.enviada(1)
        self.vaga(2, "candidatar", "Beta", "Cargo 2")
        self.assertIn("beta", self.proximo(reg))

    def test_preparar_vem_antes_de_decidir_a_fila(self):
        reg = self.enviada(1)
        self.vaga(2, "candidatar", "Beta", "Cargo 2")
        self.na_fila(3, "Zeta")
        p = self.proximo(reg)
        self.assertIn("beta", p)
        self.assertNotIn("decidir", p)

    def test_fila_a_decidir_vem_antes_de_encerrar(self):
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-11-01")  # 49 dias
        self.na_fila(3, "Zeta")
        p = self.proximo(reg)
        self.assertIn("decidir", p)
        self.assertNotIn("encerr", p)

    def test_candidatura_de_45_dias_pede_decidir_se_encerra(self):
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-11-01")
        p = self.proximo(reg)
        self.assertIn("encerr", p)
        self.assertIn("beta", p)

    def test_encerrar_vem_antes_de_acompanhar_as_que_esfriaram(self):
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-11-01")   # 49 dias
        self.enviada(3, "Gama", "Cargo 3", data="2026-12-01")   # 19 dias
        p = self.proximo(reg)
        self.assertIn("encerr", p)
        self.assertNotIn("acompanh", p)

    def test_limite_dos_14_dias_para_acompanhar(self):
        """6.3: aviso aos 14 dias. Com 13 dias nada esfriou; com 14, sim."""
        for envio, esperado, ausente in (("2026-12-07", "buscar", "acompanh"), ("2026-12-06", "acompanh", "buscar")):
            with self.subTest(envio=envio):
                reg = self.enviada(int(envio[-2:]), "Beta", "Cargo B", data=envio)
                p = self.proximo(reg)
                self.assertIn(esperado, p)
                self.assertNotIn(ausente, p)

    def test_limite_dos_45_dias_para_encerrar_com_hoje_informado(self):
        """6.3: sugestão de encerrar aos 45 dias. Enviada em 06/12: em 19/01 tem 44 dias, em 20/01 tem 45."""
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-12-06")
        antes = self.proximo(reg, hoje=date(2027, 1, 19))
        depois = self.proximo(reg, hoje=date(2027, 1, 20))
        self.assertIn("acompanh", antes)
        self.assertNotIn("encerr", antes)
        self.assertIn("encerr", depois)
        self.assertIn("beta", depois)

    def test_candidatura_em_processo_sem_novidade_por_45_dias_tambem_pede_encerrar(self):
        """6.3: "A candidatura em processo ... passa a ser sugerida para encerrar ao fim de 45 dias sem novidade"."""
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-10-01")
        candidaturas.registrar_resposta("linkedin-2", "avanco", data="2026-12-06")
        self.assertIn("acompanh", self.proximo(reg, hoje=date(2027, 1, 19)))
        self.assertIn("encerr", self.proximo(reg, hoje=date(2027, 1, 20)))

    def test_candidatura_encerrada_nao_gera_acao_de_acompanhar(self):
        reg = self.enviada(1)
        self.enviada(2, "Beta", "Cargo 2", data="2026-10-01")
        candidaturas.encerrar_sem_retorno("linkedin-2")
        self.assertIn("buscar", self.proximo(reg))


class TestConfirmacaoDeResposta(Base):
    """interface.md 3.11, Resposta: "tipo, data, nota e a situação resultante"."""

    def test_avanco_mostra_tipo_data_nota_e_situacao_em_processo(self):
        """interface.md 3.10: situação "Em processo" quando houve avanço; a nota guarda o próximo passo."""
        self.enviada(1, data="2026-12-01")
        reg = candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-15", nota="Entrevista dia 10/01")
        tela = confirmacoes.montar_tela_resposta(reg)
        self.assertIsNotNone(valor(tela, "Tipo"))
        self.assertEqual(valor(tela, "Data"), "15/12")
        self.assertEqual(valor(tela, "Nota"), "Entrevista dia 10/01")
        self.assertEqual(valor(tela, "Situação"), "Em processo")

    def test_recusa_mostra_situacao_recusada(self):
        """interface.md 3.10: "Recusada: resposta negativa registrada"."""
        self.enviada(1, data="2026-12-01")
        reg = candidaturas.registrar_resposta("linkedin-1", "negativa", data="2026-12-10")
        tela = confirmacoes.montar_tela_resposta(reg)
        self.assertEqual(valor(tela, "Data"), "10/12")
        self.assertEqual(valor(tela, "Situação"), "Recusada")

    def test_tipo_de_avanco_e_de_recusa_sao_diferentes_e_legiveis(self):
        """estrutura-tecnica.md 4.5: tipos `negativa` e `avanco`; interface.md 1: erro e texto nunca técnicos."""
        self.enviada(1, data="2026-12-01")
        self.enviada(2, "Empresa B", "CTO", data="2026-12-01")
        av = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta("linkedin-1", "avanco"))
        ng = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta("linkedin-2", "negativa"))
        self.assertNotEqual(valor(av, "Tipo"), valor(ng, "Tipo"))
        self.assertNotIn(valor(av, "Tipo"), ("avanco", "negativa"))
        self.assertNotIn(valor(ng, "Tipo"), ("avanco", "negativa"))

    def test_sem_nota_a_linha_da_nota_some(self):
        """interface.md 1: "Campo sem conteúdo some"; 4.5: a nota é texto livre e opcional."""
        self.enviada(1, data="2026-12-01")
        tela = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-05"))
        self.assertNotIn("nota", rotulos(tela))
        self.assertEqual(valor(tela, "Data"), "05/12")

    def test_a_nota_de_recusa_tambem_aparece(self):
        self.enviada(1, data="2026-12-01")
        tela = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta("linkedin-1", "negativa", nota="Escolheram outro perfil"))
        self.assertEqual(valor(tela, "Nota"), "Escolheram outro perfil")

    def test_avancos_seguidos_a_situacao_continua_em_processo(self):
        """estrutura-tecnica.md 9: "Avanços seguidos são permitidos e ficam todos registrados"."""
        self.enviada(1, data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-05", nota="Triagem")
        reg = candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-12", nota="Entrevista técnica")
        tela = confirmacoes.montar_tela_resposta(reg)
        self.assertEqual(valor(tela, "Situação"), "Em processo")
        self.assertEqual(valor(tela, "Nota"), "Entrevista técnica")
        self.assertEqual(valor(tela, "Data"), "12/12")

    def test_confirma_a_resposta_recem_registrada_mesmo_com_data_mais_antiga(self):
        """estrutura-tecnica.md 9: a pessoa pode informar data passada e "a ordem em que foram registradas não importa"
        para o silêncio; a confirmação mostra o registro que acabou de ser feito."""
        self.enviada(1, data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-15", nota="Segunda fase")
        reg = candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-08", nota="Primeira fase, informada depois")
        tela = confirmacoes.montar_tela_resposta(reg)
        self.assertEqual(valor(tela, "Data"), "08/12")
        self.assertEqual(valor(tela, "Nota"), "Primeira fase, informada depois")

    def test_resposta_no_dia_do_envio(self):
        """Limite: a resposta no mesmo dia do envio é aceita (a data da resposta não é anterior ao envio)."""
        self.enviada(1)
        tela = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta("linkedin-1", "avanco"))
        self.assertEqual(valor(tela, "Data"), "20/12")


class TestConfirmacaoDeEncerramento(Base):
    """interface.md 3.10: "Sem retorno, encerrada | cinza | Encerrada por silêncio"; "Encerrar como sem retorno" pede a confirmação da pessoa."""

    def test_mostra_a_situacao_sem_retorno_encerrada_e_a_data(self):
        self.enviada(1, "Empresa D", "VP", data="2026-10-01")
        reg = candidaturas.encerrar_sem_retorno("linkedin-1", data="2026-11-20")
        tela = confirmacoes.montar_tela_encerramento(reg)
        self.assertIn("Sem retorno, encerrada", valores(tela))
        self.assertIn("20/11", " ".join(valores(tela)))
        self.assertIn("VP", tela["titulo"])
        self.assertIn("Empresa D", tela["titulo"])

    def test_encerrar_sem_informar_data_usa_hoje(self):
        self.enviada(1, "Empresa D", "VP", data="2026-10-01")
        tela = confirmacoes.montar_tela_encerramento(candidaturas.encerrar_sem_retorno("linkedin-1"))
        self.assertIn("20/12", " ".join(valores(tela)))

    def test_candidatura_em_processo_encerrada_mostra_a_mesma_situacao(self):
        """6.3: a candidatura em processo, sem novidade por 45 dias, é encerrada como "sem retorno"."""
        self.enviada(1, "Empresa D", "VP", data="2026-10-01")
        candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-10-20")
        tela = confirmacoes.montar_tela_encerramento(candidaturas.encerrar_sem_retorno("linkedin-1"))
        self.assertIn("Sem retorno, encerrada", valores(tela))

    def test_a_confirmacao_nao_repete_a_pretensao_nem_o_silencio_do_envio(self):
        """interface.md 3.11: cada tela traz as linhas do seu momento; o encerramento não é a tela do envio."""
        self.enviada(1, "Empresa D", "VP", data="2026-10-01", regime="clt", valor_=35000)
        tela = confirmacoes.montar_tela_encerramento(candidaturas.encerrar_sem_retorno("linkedin-1"))
        self.assertNotIn("R$ 35.000 CLT", valores(tela))
        self.assertNotIn("silêncio", rotulos(tela))


class TestConfirmacaoDeCorrecao(Base):
    """interface.md 3.11, Correção: "O script grava um evento de correção, sem apagar o histórico, e a confirmação
    mostra o estado restaurado". Descrição do módulo: "O que foi desfeito e o estado restaurado. O histórico fica,
    e a correção é um registro a mais"."""

    def corrigida(self, id_):
        resultado = estados.corrigir(id_)
        return confirmacoes.montar_tela_correcao(resultado)

    def test_desfazer_encerramento_restaura_aberta(self):
        self.enviada(1, "Empresa D", "VP", data="2026-10-01")
        candidaturas.encerrar_sem_retorno("linkedin-1")
        tela = self.corrigida("linkedin-1")
        self.assertIn("Aberta", valores(tela))
        self.assertIn("encerramento", todo_o_texto(tela).lower())
        self.assertIn("VP", tela["titulo"])
        self.assertIn("Empresa D", tela["titulo"])

    def test_desfazer_recusa_restaura_aberta(self):
        """Exemplo da própria interface 3.11: "errei, a Empresa B não recusou"."""
        self.enviada(1, "Empresa B", "CTO", data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "negativa", data="2026-12-10")
        tela = self.corrigida("linkedin-1")
        self.assertIn("Aberta", valores(tela))
        self.assertIn("resposta", todo_o_texto(tela).lower())
        self.assertIn("Empresa B", tela["titulo"])

    def test_desfazer_o_segundo_avanco_mantem_em_processo(self):
        """4.5/9: avanços seguidos; desfazer o último deixa a candidatura no estado anterior, "Em processo"."""
        self.enviada(1, data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-05")
        candidaturas.registrar_resposta("linkedin-1", "avanco", data="2026-12-10")
        tela = self.corrigida("linkedin-1")
        self.assertIn("Em processo", valores(tela))

    def test_desfazer_decisao_da_vaga_volta_para_a_fila_de_decisao(self):
        """estrutura-tecnica.md 5: `avaliada` significa "Na fila de decisão"."""
        id_ = self.na_fila(1, "Empresa F")
        fila.decidir(id_, "candidatar")
        tela = self.corrigida(id_)
        self.assertIn("Na fila de decisão", valores(tela))
        self.assertIn("decisão", todo_o_texto(tela).lower())
        self.assertIn("Empresa F", tela["titulo"])

    def test_desfazer_descarte_tambem_volta_para_a_fila_de_decisao(self):
        id_ = self.na_fila(1, "Empresa F")
        fila.decidir(id_, "descartar", motivo="fora_do_que_busco")
        tela = self.corrigida(id_)
        self.assertIn("Na fila de decisão", valores(tela))

    def test_desfazer_preparo_mostra_o_preparo_e_o_titulo_da_vaga(self):
        id_ = self.preparada(1, "Empresa G", "Diretor")
        tela = self.corrigida(id_)
        self.assertIn("preparo", todo_o_texto(tela).lower())
        self.assertIn("Diretor", tela["titulo"])
        self.assertIn("Empresa G", tela["titulo"])

    def test_desfazer_envio_mostra_o_envio_e_o_titulo_da_vaga(self):
        """estrutura-tecnica.md 9: corrigir um envio move `dados/candidaturas/<id>`; a tela ainda nomeia vaga e empresa."""
        reg = self.enviada(1, "Empresa H", "Gerente")
        tela = self.corrigida(reg["id"])
        self.assertIn("envio", todo_o_texto(tela).lower())
        self.assertIn("Gerente", tela["titulo"])
        self.assertIn("Empresa H", tela["titulo"])

    def test_diz_que_o_historico_fica_e_que_a_correcao_e_um_registro_a_mais(self):
        """Descrição do módulo e interface.md 3.11: "sem apagar o histórico"; "a correção é um registro a mais"."""
        self.enviada(1, data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "negativa", data="2026-12-10")
        texto = todo_o_texto(self.corrigida("linkedin-1")).lower()
        self.assertIn("histórico", texto)
        self.assertIn("registro a mais", texto)

    def test_montar_a_tela_de_correcao_nao_grava_outro_evento(self):
        """S.4: a correção é um evento a mais; montar a tela não é outra correção."""
        self.enviada(1, data="2026-12-01")
        candidaturas.registrar_resposta("linkedin-1", "negativa", data="2026-12-10")
        resultado = estados.corrigir("linkedin-1")
        antes = armazem.ler_eventos()
        confirmacoes.montar_tela_correcao(resultado)
        confirmacoes.montar_tela_correcao(resultado)
        self.assertEqual(armazem.ler_eventos(), antes)
        self.assertEqual(armazem.ler_candidatura("linkedin-1")["estado"], "aberta")


class TestRotulosDeEstado(unittest.TestCase):
    """estrutura-tecnica.md 5 (estados) e interface.md 3.10 (situações): os rótulos exibidos."""

    def test_candidatura_tem_os_quatro_estados_com_os_rotulos_do_painel(self):
        self.assertEqual(confirmacoes.ESTADO_DA_CANDIDATURA,
                         {"aberta": "Aberta", "avancou": "Em processo", "recusada": "Recusada", "sem_retorno": "Sem retorno, encerrada"})

    def test_vaga_tem_os_oito_estados_da_tabela(self):
        esperados = {"nova", "filtrada", "avaliada", "candidatar", "preparada", "descartada", "expirada", "enviada"}
        self.assertEqual(set(confirmacoes.ESTADO_DA_VAGA), esperados)
        for rotulo in confirmacoes.ESTADO_DA_VAGA.values():
            self.assertTrue(rotulo.strip())
        self.assertEqual(confirmacoes.ESTADO_DA_VAGA["avaliada"], "Na fila de decisão")

    def test_rotulos_de_vaga_sao_todos_diferentes(self):
        rotulos_ = list(confirmacoes.ESTADO_DA_VAGA.values())
        self.assertEqual(len(set(rotulos_)), len(rotulos_))

    def test_o_que_pode_ser_desfeito_sao_tipos_de_evento_e_nao_inclui_captura(self):
        """estrutura-tecnica.md 4.8 (tipos de evento) e 9: "a captura não pode ser desfeita"; a correção não se desfaz em cadeia."""
        tipos = {"busca", "captura", "filtro", "leitura", "avaliacao", "decisao", "expiracao", "preparo", "envio", "resposta",
                 "encerramento", "correcao", "config"}
        self.assertTrue(set(confirmacoes.DESFEITO) <= tipos)
        for nao in ("captura", "busca", "correcao", "config"):
            self.assertNotIn(nao, confirmacoes.DESFEITO)
        for sim in ("decisao", "preparo", "envio", "resposta", "encerramento"):
            self.assertIn(sim, confirmacoes.DESFEITO)
        for rotulo in confirmacoes.DESFEITO.values():
            self.assertTrue(rotulo.strip())


class TestErrosNaoTecnicos(Base):
    """interface.md 1: "Erro nunca é técnico. A mensagem diz o arquivo, o campo e o que fazer, sem trecho de código"."""

    TECNICOS = (TypeError, KeyError, IndexError, AttributeError)

    def verificar(self, funcao, *args):
        try:
            funcao(*args)
        except Exception as e:  # noqa: BLE001
            self.assertNotIsInstance(e, self.TECNICOS, f"{type(e).__name__}: {e}")
            self.assertTrue(str(e).strip())
        else:
            self.fail("Esperava um erro legível para o registro de uma vaga que não existe")

    def test_registro_de_vaga_inexistente_nas_tres_confirmacoes_de_candidatura(self):
        reg = apoio.candidatura("linkedin-999", respostas=[{"data": "2026-12-20", "tipo": "avanco", "nota": None}],
                                estado="sem_retorno", encerrada_em="2026-12-20", motivo_encerramento="Sem retorno")
        for funcao in (confirmacoes.montar_tela_envio, confirmacoes.montar_tela_resposta, confirmacoes.montar_tela_encerramento):
            with self.subTest(funcao=funcao.__name__):
                self.verificar(funcao, reg)

    def test_correcao_de_vaga_inexistente(self):
        resultado = {"id": "linkedin-999", "entidade": "vaga", "desfeito": "decisao", "de": "candidatar", "para": "avaliada",
                     "desfeito_em": "2026-12-20T12:00:00Z"}
        self.verificar(confirmacoes.montar_tela_correcao, resultado)


if __name__ == "__main__":
    unittest.main()
