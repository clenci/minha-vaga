import io
import json
import os
import stat
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import candidaturas  # noqa: E402
import confirmacoes  # noqa: E402
import estados  # noqa: E402
import renderizar  # noqa: E402
import silencio  # noqa: E402
import vazios  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"
HOJE = apoio.date_hoje if hasattr(apoio, "date_hoje") else None


def fixture(tela):
    return json.loads((PASTA_TELAS / tela / "entrada.json").read_text(encoding="utf-8"))


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config(onboarding={"etapa": 6, "concluido_em": "2026-12-01"}))
        armazem.gravar_alvo(apoio.alvo())
        self.pdf = Path(self.pasta) / "externo" / "cv-empresa-a.pdf"
        self.pdf.parent.mkdir()
        self.pdf.write_bytes(b"%PDF-1.4 conteudo do cv\n/Type /Page\n")

    def vaga_candidatar(self, id_="linkedin-4482151173", **m):
        dados = {"titulo": "Head de Engenharia", "empresa": "Empresa A", "estado": "candidatar", "alvo": "Liderança de engenharia",
                 "url": "https://www.linkedin.com/jobs/view/4482151173", "decidida_em": "2026-12-19", **m}
        armazem.gravar_vaga(apoio.vaga(id_, **dados))
        return id_

    def preparada(self, id_="linkedin-4482151173", **m):
        self.vaga_candidatar(id_, **m)
        candidaturas.preparar(id_, self.pdf, 2, regime="clt", valor=35000)
        return id_


class TestPreparo(Base):
    def test_preparar_guarda_o_cv_a_pretensao_e_muda_o_estado(self):
        id_ = self.vaga_candidatar()
        v = candidaturas.preparar(id_, self.pdf, 2, regime="clt", valor=35000)
        self.assertEqual((v["estado"], v["paginas_cv"], v["pretensao_informada"]), ("preparada", 2, {"regime": "clt", "valor": 35000}))
        self.assertEqual(v["cv_aprovado"], f"preparo/{id_}/cv-empresa-a.pdf")
        self.assertTrue(armazem.caminho(v["cv_aprovado"]).is_file())
        self.assertEqual(armazem.ler_eventos(id_)[-1]["tipo"], "preparo")

    def test_nao_informar_grava_null(self):
        id_ = self.vaga_candidatar()
        self.assertIsNone(candidaturas.preparar(id_, self.pdf, 2, nao_informar=True)["pretensao_informada"])

    def test_pretensao_precisa_ser_decidida(self):
        id_ = self.vaga_candidatar()
        for kw in ({}, {"regime": "clt"}, {"valor": 35000}, {"nao_informar": True, "regime": "clt", "valor": 1}):
            with self.assertRaises(candidaturas.ErroCandidatura):
                candidaturas.preparar(id_, self.pdf, 2, **kw)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_pdf_inexistente_ou_de_outro_tipo(self):
        id_ = self.vaga_candidatar()
        for caminho in (Path(self.pasta) / "nao-existe.pdf", Path(self.pasta) / "externo"):
            with self.assertRaises(candidaturas.ErroCandidatura):
                candidaturas.preparar(id_, caminho, 2, nao_informar=True)

    def test_so_prepara_vaga_marcada_para_candidatar(self):
        armazem.gravar_vaga(apoio.vaga("a-1", estado="avaliada"))
        with self.assertRaises(estados.ErroTransicao):
            candidaturas.preparar("a-1", self.pdf, 2, nao_informar=True)
        self.assertFalse(armazem.caminho("preparo").exists())

    def test_guardar_o_ajuste_antes_do_pdf_permite_ver_a_ficha(self):
        id_ = self.vaga_candidatar()
        armazem.gravar_json(armazem.caminho("cv", "lideranca-de-engenharia", "base.json"), "cv_base", {
            "versao_formato": 1, "alvo": "Liderança de engenharia", "idioma": "pt-BR", "titulo": "Head", "resumo": "R",
            "experiencias": [{"experiencia_id": "e1"}], "gerado_em": "2026-12-01"})
        r = candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": [{"campo": "resumo", "de": "a", "para": "b"}]})
        self.assertEqual((r["alteracoes"], armazem.ler_vaga(id_)["estado"]), (1, "candidatar"))
        self.assertEqual(candidaturas.tela_ficha_da_vaga(id_)["mudancas"][0]["para"], "b")
        self.assertEqual(armazem.ler_eventos(id_)[-1]["tipo"], "preparo")

    def test_guardar_ajuste_invalido_ou_de_vaga_fora_do_estado(self):
        id_ = self.vaga_candidatar()
        with self.assertRaises(armazem.ErroDados):
            candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": [{"campo": "salario", "para": "x"}]})
        self.assertFalse(armazem.caminho("preparo", id_, "ajuste.json").exists())
        outro = self.vaga_candidatar("linkedin-9", estado="avaliada")
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.guardar_ajuste(outro, {"versao_formato": 1, "alteracoes": []})

    def test_ajuste_do_cv_e_validado_e_guardado(self):
        id_ = self.vaga_candidatar()
        ajuste = Path(self.pasta) / "ajuste-origem.json"
        ajuste.write_text(json.dumps({"versao_formato": 1, "resumo": "Novo resumo.", "alteracoes": [{"campo": "resumo", "de": "a", "para": "b"}]}), encoding="utf-8")
        candidaturas.preparar(id_, self.pdf, 2, nao_informar=True, ajuste=ajuste)
        self.assertTrue(armazem.caminho("preparo", id_, "ajuste.json").is_file())

    def test_tela_pronto_igual_a_amostra_aprovada(self):
        id_ = self.preparada()
        self.assertEqual(candidaturas.montar_tela_pronto(armazem.ler_vaga(id_)), fixture("pronto"))

    def test_tela_pronto_sem_pretensao_e_sem_link(self):
        id_ = self.vaga_candidatar(url=None)
        candidaturas.preparar(id_, self.pdf, 1, nao_informar=True)
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        self.assertEqual([l["rotulo"] for l in tela["linhas"]], ["CV", "Pretensão"])
        self.assertEqual(tela["linhas"][1]["valor"], "Não informar")
        self.assertIn("1 página", tela["linhas"][0]["valor"])

    def test_tela_pronto_so_para_vaga_preparada(self):
        self.vaga_candidatar()
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.montar_tela_pronto(armazem.ler_vaga("linkedin-4482151173"))

    def test_ficha_do_cv(self):
        id_ = self.vaga_candidatar(id_="linkedin-4482151173")
        base = {"versao_formato": 1, "alvo": "Liderança de engenharia", "idioma": "pt-BR", "titulo": "t", "resumo": "r",
                "experiencias": [{"experiencia_id": "e1"}], "gerado_em": "2026-12-20"}
        armazem.gravar_json(armazem.caminho("cv", "lideranca-de-engenharia", "base.json"), "cv_base", base)
        ajuste = {"versao_formato": 1, "alteracoes": [
            {"campo": "resumo", "de": "Líder de engenharia com foco em plataformas e times grandes.", "para": "Líder de engenharia com foco em plataforma, modernização e times grandes."},
            {"campo": "palavras_chave", "para": "Acrescentadas: modernização, gestão de líderes. Os dois termos já estão nos seus fatos."},
            {"campo": "enfase", "para": "A experiência 2 sobe para o segundo lugar nos destaques."}]}
        armazem.gravar_json(armazem.caminho("preparo", id_, "ajuste.json"), "ajuste", ajuste)
        tela = candidaturas.tela_ficha_da_vaga(id_)
        esperado = fixture("ficha_cv")
        esperado["titulo"] = "CV para Head de Engenharia · Empresa A"
        self.assertEqual(tela, esperado)
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("ficha_cv", tela, formato, "pt-BR"))

    def test_ficha_sem_ajuste_ou_sem_cv_base(self):
        id_ = self.vaga_candidatar()
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.tela_ficha_da_vaga(id_)


class TestAPreparar(Base):
    def test_lista_as_marcadas_antes_das_preparadas_e_diz_se_o_alvo_tem_cv_base(self):
        armazem.gravar_alvo(apoio.alvo(cv_base=""))
        self.preparada("linkedin-1", decidida_em="2026-12-10")
        self.vaga_candidatar("linkedin-3", decidida_em="2026-12-19", empresa="Empresa C")
        self.vaga_candidatar("linkedin-2", decidida_em="2026-12-18", empresa="Empresa B")
        armazem.gravar_vaga(apoio.vaga("linkedin-9"))
        r = candidaturas.a_preparar()
        self.assertEqual([(i["id"], i["estado"]) for i in r], [("linkedin-2", "candidatar"), ("linkedin-3", "candidatar"), ("linkedin-1", "preparada")])
        self.assertFalse(r[0]["cv_base"])
        armazem.gravar_alvo(apoio.alvo(cv_base="cv/base.json"))
        self.assertFalse(candidaturas.a_preparar()[0]["cv_base"], "o caminho sem o arquivo não conta como CV base aprovado")
        arquivo = armazem.caminho("cv/base.json")
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text("{}", encoding="utf-8")
        self.assertTrue(candidaturas.a_preparar()[0]["cv_base"])

    def test_sem_vaga_a_preparar(self):
        self.assertEqual(candidaturas.a_preparar(), [])


class TestAbertas(Base):
    def test_traz_o_id_e_a_situacao_das_abertas_e_deixa_as_encerradas_de_fora(self):
        a = self.preparada("linkedin-1", empresa="Empresa A")
        b = self.preparada("linkedin-2", empresa="Empresa B")
        candidaturas.enviar(a, "2026-12-10")
        candidaturas.enviar(b, "2026-12-18")
        candidaturas.registrar_resposta(b, "negativa", "2026-12-19")
        r = candidaturas.abertas()
        self.assertEqual([(i["id"], i["empresa"], i["dias"], i["estado"]) for i in r], [("linkedin-1", "Empresa A", 10, "aberta")])
        self.assertTrue(r[0]["situacao"])

    def test_sem_candidaturas(self):
        self.assertEqual(candidaturas.abertas(), [])


class TestEnvio(Base):
    def test_envio_cria_a_candidatura_e_congela_o_cv(self):
        id_ = self.preparada()
        r = candidaturas.enviar(id_)
        self.assertEqual((r["estado"], r["enviada_em"], r["pretensao_informada"]), ("aberta", "2026-12-20", {"regime": "clt", "valor": 35000}))
        congelado = armazem.caminho("candidaturas", id_, "cv-enviado.pdf")
        self.assertEqual(congelado.read_bytes(), self.pdf.read_bytes())
        self.assertFalse(os.stat(congelado).st_mode & stat.S_IWRITE)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "enviada")
        evento = armazem.ler_eventos(id_)[-1]
        self.assertEqual((evento["tipo"], evento["criou"]), ("envio", ["candidatura"]))

    def test_o_cv_enviado_nao_muda_depois(self):
        id_ = self.preparada()
        candidaturas.enviar(id_)
        armazem.caminho("preparo", id_, "cv-empresa-a.pdf").write_bytes(b"outro conteudo")
        self.assertEqual(armazem.caminho("candidaturas", id_, "cv-enviado.pdf").read_bytes(), self.pdf.read_bytes())

    def test_data_de_envio_informada(self):
        id_ = self.preparada()
        self.assertEqual(candidaturas.enviar(id_, "2026-12-18")["enviada_em"], "2026-12-18")

    def test_data_futura_ou_invalida_e_recusada(self):
        id_ = self.preparada()
        for data in ("2026-12-25", "ontem"):
            with self.assertRaises(candidaturas.ErroCandidatura):
                candidaturas.enviar(id_, data)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "preparada")
        self.assertFalse(armazem.caminho("candidaturas", id_).exists())

    def test_so_envia_vaga_preparada(self):
        id_ = self.vaga_candidatar()
        with self.assertRaises(estados.ErroTransicao):
            candidaturas.enviar(id_)
        self.assertFalse(armazem.caminho("candidaturas", id_).exists())

    def test_envio_copia_o_ajuste(self):
        id_ = self.vaga_candidatar()
        ajuste = Path(self.pasta) / "a.json"
        ajuste.write_text(json.dumps({"versao_formato": 1, "alteracoes": []}), encoding="utf-8")
        candidaturas.preparar(id_, self.pdf, 2, nao_informar=True, ajuste=ajuste)
        candidaturas.enviar(id_)
        self.assertTrue(armazem.caminho("candidaturas", id_, "ajuste.json").is_file())

    def test_envio_e_corrigivel(self):
        id_ = self.preparada()
        candidaturas.enviar(id_)
        estados.corrigir(id_)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "preparada")
        self.assertIsNone(armazem.ler_candidatura(id_))
        candidaturas.enviar(id_)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "aberta")


class TestRespostas(Base):
    def setUp(self):
        super().setUp()
        self.id = self.preparada()
        candidaturas.enviar(self.id, "2026-12-10")

    def test_recusa_encerra(self):
        r = candidaturas.registrar_resposta(self.id, "negativa", "2026-12-18", "agradeceram")
        self.assertEqual((r["estado"], r["encerrada_em"], r["motivo_encerramento"]), ("recusada", "2026-12-18", "Recusada"))
        self.assertEqual(r["respostas"], [{"data": "2026-12-18", "tipo": "negativa", "nota": "agradeceram"}])
        self.assertEqual(armazem.ler_eventos(self.id)[-1]["tipo"], "resposta")

    def test_avanco_e_avancos_seguidos(self):
        candidaturas.registrar_resposta(self.id, "avanco", "2026-12-15", "triagem")
        r = candidaturas.registrar_resposta(self.id, "avanco", "2026-12-19", "entrevista em 22/12")
        self.assertEqual((r["estado"], len(r["respostas"]), r["encerrada_em"]), ("avancou", 2, None))

    def test_avanco_e_depois_recusa(self):
        candidaturas.registrar_resposta(self.id, "avanco", "2026-12-15")
        self.assertEqual(candidaturas.registrar_resposta(self.id, "negativa", "2026-12-19")["estado"], "recusada")

    def test_candidatura_encerrada_nao_recebe_resposta(self):
        candidaturas.registrar_resposta(self.id, "negativa", "2026-12-18")
        with self.assertRaises(estados.ErroTransicao):
            candidaturas.registrar_resposta(self.id, "avanco")

    def test_datas_invalidas(self):
        for data in ("2026-12-30", "2026-12-01", "x"):
            with self.assertRaises(candidaturas.ErroCandidatura):
                candidaturas.registrar_resposta(self.id, "avanco", data)
        self.assertEqual(armazem.ler_candidatura(self.id)["estado"], "aberta")

    def test_tipo_invalido_e_candidatura_inexistente(self):
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.registrar_resposta(self.id, "talvez")
        with self.assertRaises(candidaturas.ErroCandidatura):
            candidaturas.registrar_resposta("a-9", "avanco")

    def test_encerrar_sem_retorno(self):
        r = candidaturas.encerrar_sem_retorno(self.id)
        self.assertEqual((r["estado"], r["encerrada_em"], r["motivo_encerramento"]), ("sem_retorno", "2026-12-20", "Sem retorno"))
        self.assertEqual(armazem.ler_eventos(self.id)[-1]["tipo"], "encerramento")

    def test_encerrar_depois_de_avanco_e_permitido_mas_nao_depois_de_recusa(self):
        candidaturas.registrar_resposta(self.id, "avanco", "2026-12-15")
        self.assertEqual(candidaturas.encerrar_sem_retorno(self.id)["estado"], "sem_retorno")
        with self.assertRaises(estados.ErroTransicao):
            candidaturas.encerrar_sem_retorno(self.id)

    def test_resposta_e_corrigivel(self):
        candidaturas.registrar_resposta(self.id, "negativa", "2026-12-18")
        estados.corrigir(self.id)
        r = armazem.ler_candidatura(self.id)
        self.assertEqual((r["estado"], r["respostas"], r["encerrada_em"]), ("aberta", [], None))


def _registro(id_, enviada_em, estado="aberta", respostas=None, **m):
    return apoio.candidatura(id_, enviada_em=enviada_em, estado=estado, respostas=respostas or [], **m)


class TestSilencio(unittest.TestCase):
    def dias(self, n, **m):
        from datetime import date, timedelta
        hoje = date(2026, 12, 20)
        return _registro("a-1", (hoje - timedelta(days=n)).isoformat(), **m), hoje

    def test_limiares_de_14_e_45_dias(self):
        for n, esfriou, sugerir in ((13, False, False), (14, True, False), (44, True, False), (45, True, True)):
            r, hoje = self.dias(n)
            self.assertEqual((silencio.esfriou(r, hoje), silencio.sugerir_encerrar(r, hoje)), (esfriou, sugerir), n)

    def test_situacao_da_candidatura_aberta(self):
        r, hoje = self.dias(13)
        self.assertEqual(silencio.situacao(r, hoje), {"rotulo": "Aberta", "papel": "ok"})
        r, hoje = self.dias(22)
        self.assertEqual(silencio.situacao(r, hoje), {"rotulo": "Sem retorno há 22 dias", "papel": "atencao"})

    def test_em_processo_conta_do_ultimo_avanco(self):
        from datetime import date
        r, hoje = self.dias(60, estado="avancou", respostas=[{"data": "2026-12-10", "tipo": "avanco", "nota": "entrevista em 22/12"}])
        self.assertEqual(silencio.situacao(r, hoje), {"rotulo": "Em processo · entrevista em 22/12", "papel": "processo"})
        self.assertFalse(silencio.esfriou(r, hoje))
        self.assertFalse(silencio.sugerir_encerrar(r, hoje))
        r, _ = self.dias(60, estado="avancou", respostas=[{"data": "2026-11-01", "tipo": "avanco", "nota": None}])
        self.assertTrue(silencio.sugerir_encerrar(r, date(2026, 12, 20)))
        self.assertFalse(silencio.esfriou(r, date(2026, 12, 20)))

    def test_encerradas_nao_pedem_atencao(self):
        r, hoje = self.dias(60, estado="recusada", encerrada_em="2026-12-01")
        self.assertFalse(silencio.pede_atencao(r, hoje))
        self.assertEqual(silencio.situacao(r, hoje)["papel"], "neutro")

    def test_datas_do_aviso_e_da_sugestao(self):
        aviso, encerrar = silencio.datas_do_silencio("2026-12-20")
        self.assertEqual((aviso.isoformat(), encerrar.isoformat()), ("2027-01-03", "2027-02-03"))

    def test_faltam_para_encerrar(self):
        r, hoje = self.dias(35)
        self.assertEqual(silencio.faltam_para_encerrar(r, hoje), 10)
        r, hoje = self.dias(50)
        self.assertEqual(silencio.faltam_para_encerrar(r, hoje), 0)


def _cenario_do_painel():
    """As oito candidaturas da amostra aprovada do painel, em 2026-12-20."""
    dados = [
        ("a", "Head de Engenharia", "Empresa J", "2026-12-08", "Liderança de engenharia", "aberta", [], None),
        ("b", "Gerente de Plataforma", "Empresa K", "2026-11-28", "Liderança de engenharia", "aberta", [], None),
        ("c", "Arquiteto Principal", "Empresa L", "2026-11-15", "Arquitetura", "aberta", [], None),
        ("d", "Diretor de Tecnologia", "Empresa M", "2026-12-02", "Liderança de engenharia", "avancou",
         [{"data": "2026-12-12", "tipo": "avanco", "nota": "entrevista em 22/12"}], None),
        ("e", "Arquiteto de Soluções", "Empresa N", "2026-12-16", "Arquitetura", "aberta", [], None),
        ("f", "Head de Dados", "Empresa O", "2026-11-09", "Liderança de engenharia", "recusada", [{"data": "2026-12-10", "tipo": "negativa", "nota": None}], "2026-12-10"),
        ("g", "Gerente de Arquitetura", "Empresa P", "2026-10-27", "Arquitetura", "sem_retorno", [], "2026-12-12"),
        ("h", "Líder Técnico", "Empresa Q", "2026-10-26", "Liderança de engenharia", "recusada", [{"data": "2026-12-05", "tipo": "negativa", "nota": None}], "2026-12-05"),
    ]
    for id_, titulo, empresa, enviada, alvo, estado, respostas, encerrada in dados:
        armazem.gravar_vaga(apoio.vaga(f"x-{id_}", titulo=titulo, empresa=empresa, estado="enviada", alvo=alvo))
        armazem.gravar_candidatura(apoio.candidatura(f"x-{id_}", alvo=alvo, enviada_em=enviada, estado=estado, respostas=respostas,
                                                     encerrada_em=encerrada, motivo_encerramento="Recusada" if estado == "recusada" else ("Sem retorno" if encerrada else None)))


class TestPainel(Base):
    def test_painel_igual_a_amostra_aprovada(self):
        _cenario_do_painel()
        self.assertEqual(candidaturas.montar_tela_candidaturas(), fixture("candidaturas"))

    def test_painel_passa_no_schema_e_renderiza(self):
        _cenario_do_painel()
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("candidaturas", candidaturas.montar_tela_candidaturas(), formato, "pt-BR"))

    def test_sem_candidaturas_nao_ha_painel(self):
        self.assertIsNone(candidaturas.montar_tela_candidaturas())

    def test_so_encerradas_a_secao_de_abertas_some(self):
        armazem.gravar_vaga(apoio.vaga("x-1", estado="enviada"))
        armazem.gravar_candidatura(apoio.candidatura("x-1", estado="recusada", encerrada_em="2026-12-10", motivo_encerramento="Recusada"))
        tela = candidaturas.montar_tela_candidaturas()
        self.assertNotIn("abertas", tela)
        self.assertNotIn("aviso", tela)
        self.assertEqual(tela["metricas"][0]["valor"], "0")

    def test_encerradas_limitadas_a_dez_com_a_contagem_total(self):
        for n in range(12):
            armazem.gravar_vaga(apoio.vaga(f"x-{n}", estado="enviada"))
            armazem.gravar_candidatura(apoio.candidatura(f"x-{n}", estado="recusada", encerrada_em=f"2026-12-{n + 1:02d}", motivo_encerramento="Recusada", enviada_em="2026-11-01"))
        bloco = candidaturas.montar_tela_candidaturas()["encerradas"]
        self.assertEqual(len(bloco["linhas"]), 10)
        self.assertEqual(bloco["rodape"], "Mostrando as 10 mais recentes de 12 encerradas.")

    def test_candidatura_com_45_dias_vira_pergunta_de_encerramento(self):
        armazem.gravar_vaga(apoio.vaga("x-1", estado="enviada", empresa="Empresa Z"))
        armazem.gravar_candidatura(apoio.candidatura("x-1", enviada_em="2026-11-01"))
        tela = candidaturas.montar_tela_candidaturas()
        self.assertIn("dos 45 dias sem novidade", tela["aviso"]["linhas"][0])
        self.assertEqual(candidaturas.pendentes_de_encerramento(), [{"id": "x-1", "dias": 49}])

    def test_painel_sem_candidaturas_mostra_o_estado_vazio_pela_linha_de_comando(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(candidaturas.main(["painel", "--formato", "texto"]), 0)
        self.assertIn("Nenhuma candidatura registrada", saida.getvalue())


class TestConfirmacoes(Base):
    def test_envio_igual_a_amostra_aprovada(self):
        id_ = self.preparada()
        armazem.gravar_vaga(apoio.vaga("gupy-2", titulo="Gerente de Plataforma", empresa="Empresa B", estado="candidatar", decidida_em="2026-12-19"))
        registro = candidaturas.enviar(id_)
        self.assertEqual(confirmacoes.montar_tela_envio(registro), fixture("confirmacao"))

    def test_envio_sem_pretensao_omite_a_linha(self):
        id_ = self.vaga_candidatar()
        candidaturas.preparar(id_, self.pdf, 2, nao_informar=True)
        tela = confirmacoes.montar_tela_envio(candidaturas.enviar(id_))
        self.assertNotIn("Pretensão", [l["rotulo"] for l in tela["linhas"]])

    def test_resposta_de_avanco_e_de_recusa(self):
        id_ = self.preparada()
        candidaturas.enviar(id_, "2026-12-10")
        t = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta(id_, "avanco", "2026-12-15", "entrevista em 22/12"))
        self.assertEqual([l["valor"] for l in t["linhas"]], ["Avanço no processo", "15/12", "entrevista em 22/12", "Em processo"])
        self.assertEqual(t["proximo"], "registrar a próxima resposta quando houver novidade.")
        t = confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta(id_, "negativa", "2026-12-19"))
        self.assertEqual(t["linhas"][0]["valor"], "Recusa")
        self.assertEqual(t["proximo"], "buscar vagas novas.")

    def test_encerramento(self):
        id_ = self.preparada()
        candidaturas.enviar(id_, "2026-11-05")
        t = confirmacoes.montar_tela_encerramento(candidaturas.encerrar_sem_retorno(id_))
        self.assertEqual([l["valor"] for l in t["linhas"]], ["Sem retorno, encerrada", "20/12", "45 dias desde o envio"])

    def test_correcao_mostra_o_estado_restaurado(self):
        id_ = self.preparada()
        candidaturas.enviar(id_)
        t = confirmacoes.montar_tela_correcao(estados.corrigir(id_))
        self.assertEqual([l["valor"] for l in t["linhas"]], ["O envio", "Pronta para enviar", "Mantido. A correção é um registro a mais."])
        self.assertEqual(t["proximo"], "candidatar-se à vaga da Empresa A e registrar o envio.")

    def test_todas_passam_no_schema_e_renderizam(self):
        id_ = self.preparada()
        r = candidaturas.enviar(id_, "2026-12-10")
        telas_ = [confirmacoes.montar_tela_envio(r), confirmacoes.montar_tela_resposta(candidaturas.registrar_resposta(id_, "avanco", "2026-12-15"))]
        for t in telas_:
            for formato in ("widget", "texto"):
                self.assertTrue(renderizar.renderizar("confirmacao", t, formato, "pt-BR"))


class TestEstadosVazios(unittest.TestCase):
    def test_fonte_bloqueada_igual_a_amostra_aprovada(self):
        self.assertEqual(vazios.fonte_bloqueada("Catho", "login_necessario", 3, 9), fixture("estado"))

    def test_todas_as_situacoes_passam_no_schema_e_renderizam(self):
        casos = [vazios.primeira_vez(), vazios.busca_sem_novas(25, 4), vazios.fila_vazia(), vazios.sem_candidaturas(),
                 vazios.sem_candidaturas({"titulo": "Head de Engenharia", "empresa": "Empresa A"}),
                 vazios.fonte_bloqueada("Indeed", "verificacao", 2, 1), vazios.fonte_bloqueada("Gupy", "quebrada", 1, 0),
                 vazios.fonte_bloqueada("LinkedIn", "login_necessario", 0, 0), vazios.erro_nos_dados("dados/vagas/x.json", "estado", True)]
        for caso in casos:
            for formato in ("widget", "texto"):
                self.assertTrue(renderizar.renderizar("estado", caso, formato, "pt-BR"))

    def test_textos_da_fonte_conforme_o_estado(self):
        self.assertIn("resolva a verificação", vazios.fonte_bloqueada("Indeed", "verificacao", 2, 1)["texto"])
        self.assertEqual(vazios.fonte_bloqueada("Gupy", "quebrada", 1, 0)["selo"]["papel"], "erro")
        self.assertIn("A outra fonte rodou normalmente, com nenhuma vaga nova", vazios.fonte_bloqueada("Gupy", "quebrada", 1, 0)["texto"])
        self.assertIn("Nenhuma outra fonte estava ativa", vazios.fonte_bloqueada("LinkedIn", "login_necessario", 0, 0)["texto"])

    def test_erro_nos_dados_diz_arquivo_e_campo_sem_termo_tecnico(self):
        msg = "O arquivo dados/vagas/linkedin-1.json não passou na validação, e nada foi gravado: $.estado: valor fora da lista permitida"
        t = vazios.de_excecao(msg)
        self.assertIn("dados/vagas/linkedin-1.json", t["titulo"])
        self.assertIn("estado", t["texto"])
        self.assertIn("Nada foi gravado", t["texto"])
        self.assertIn("Corrija o campo estado", t["acao"])
        self.assertIn("refazer", vazios.de_excecao(msg, derivado=True)["acao"])

    def test_sem_candidaturas_aponta_a_vaga_marcada(self):
        self.assertIn("Diga \"preparar Empresa A\"", vazios.sem_candidaturas({"titulo": "Head", "empresa": "Empresa A"})["acao"])
        self.assertNotIn("acao", vazios.sem_candidaturas())


if __name__ == "__main__":
    unittest.main()
