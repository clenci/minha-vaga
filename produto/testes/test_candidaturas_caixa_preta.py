"""Testes de caixa-preta do módulo `candidaturas`: escritos a partir do contrato (docs/ e schemas/), sem ler o código.

Cada teste cita no docstring a afirmação do contrato de onde vem. O esperado está escrito literalmente.
"""
import contextlib
import io
import json
import os
import random
import re
import stat
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import candidaturas  # noqa: E402

ALVO = "Liderança de engenharia"
CV_BASE_REL = "cv/lideranca-de-engenharia/base.json"


def dias_atras(n):
    """A data (AAAA-MM-DD) de n dias antes do dia fixo dos testes (2026-12-20)."""
    return (date.fromisoformat(apoio.HOJE) - timedelta(days=n)).isoformat()


class Base(apoio.BaseDados):
    """Pasta de dados própria, um alvo ativo e um PDF de CV fora da pasta de dados."""

    def setUp(self):
        super().setUp()
        armazem.iniciar()
        armazem.gravar_alvo(apoio.alvo(cv_base=CV_BASE_REL))
        externo = Path(self.pasta) / "externo"
        externo.mkdir()
        self.conteudo_pdf = b"%PDF-1.4\n" + random.Random(7).randbytes(300)
        self.pdf = externo / "cv.pdf"
        self.pdf.write_bytes(self.conteudo_pdf)

    # --- fábricas -------------------------------------------------------------------------------------------
    def ident(self, n):
        return f"linkedin-{n}"

    def vaga(self, n, estado="candidatar", **mudancas):
        mudancas.setdefault("empresa", f"Empresa {n}")
        mudancas.setdefault("titulo", f"Vaga {n}")
        armazem.gravar_vaga(apoio.vaga(self.ident(n), estado=estado, alvo=ALVO, **mudancas))
        return self.ident(n)

    def preparada(self, n, regime="clt", valor=35000, **mudancas):
        id_ = self.vaga(n, **mudancas)
        if regime is None:
            candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True)
        else:
            candidaturas.preparar(id_, str(self.pdf), 2, regime=regime, valor=valor)
        return id_

    def enviada(self, n, **kw):
        id_ = self.preparada(n, **kw)
        candidaturas.enviar(id_)
        return id_

    def candidatura(self, n, dias, estado="aberta", **mudancas):
        """Candidatura gravada direto, enviada há `dias` dias (para montar o painel e a regra de silêncio)."""
        id_ = self.vaga(n, estado="enviada")
        armazem.gravar_candidatura(apoio.candidatura(id_, enviada_em=dias_atras(dias), estado=estado, **mudancas))
        return id_

    def esvaziar_candidaturas(self):
        base = Path(self.pasta) / "candidaturas"
        for arquivo in base.glob("*/*"):
            arquivo.unlink()
        for pasta in base.glob("*"):
            pasta.rmdir()

    def aprovar_cv_base(self):
        pasta_cv = RAIZ / "produto" / "testes" / "cv"
        fatos = json.loads((pasta_cv / "fatos.pt-BR.json").read_text(encoding="utf-8"))
        fatos.update({"versao_formato": 1, "origem": {"fonte": "manual", "lido_em": "2026-12-01"}, "confirmado_em": "2026-12-01"})
        armazem.gravar_json(armazem.caminho("fatos.json"), "fatos", fatos)
        base = json.loads((pasta_cv / "base.pt-BR.json").read_text(encoding="utf-8"))
        base.update({"versao_formato": 1, "alvo": ALVO, "idioma": "pt-BR", "gerado_em": "2026-12-01"})
        armazem.gravar_json(armazem.caminho("cv", "lideranca-de-engenharia", "base.json"), "cv_base", base)

    # --- ajudas de leitura ----------------------------------------------------------------------------------
    def cli(self, *args):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            try:
                codigo = candidaturas.main(list(args))
            except SystemExit as e:
                codigo = e.code
        return codigo, saida.getvalue(), erro.getvalue()

    def arquivos(self):
        base = Path(self.pasta)
        return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}

    def eventos(self, id_, tipo=None):
        return [e for e in armazem.ler_eventos(id_) if tipo is None or e["tipo"] == tipo]

    def pdfs_do_preparo(self, id_):
        pasta = Path(self.pasta) / "preparo" / id_
        return sorted(pasta.glob("*.pdf")) if pasta.is_dir() else []

    def cv_enviado(self, id_):
        return Path(self.pasta) / "candidaturas" / id_ / "cv-enviado.pdf"

    @staticmethod
    def metrica(tela, rotulo):
        for m in tela["metricas"]:
            if m["rotulo"].lower() == rotulo.lower():
                return m["valor"]
        raise AssertionError(f"métrica {rotulo!r} ausente em {[m['rotulo'] for m in tela['metricas']]}")

    @staticmethod
    def linha(tela, empresa, bloco="abertas"):
        for l in tela[bloco]["linhas"]:
            if l["empresa"] == empresa:
                return l
        raise AssertionError(f"{empresa!r} ausente em {bloco}: {[l['empresa'] for l in tela.get(bloco, {}).get('linhas', [])]}")

    @staticmethod
    def texto_do_aviso(tela):
        aviso = tela["aviso"]
        return " ".join([aviso["titulo"]] + aviso.get("linhas", []) + [aviso.get("rodape", "")])


# ======================================================================================================================
# Preparar (fase 4)
# ======================================================================================================================
class TestPreparar(Base):
    def test_preparar_leva_a_vaga_de_candidatar_a_preparada_e_guarda_os_tres_campos(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': `preparar` leva a vaga de `candidatar` a `preparada`;
        `cv_aprovado`, `paginas_cv` e `pretensao_informada` ficam na vaga."""
        id_ = self.vaga(1)
        candidaturas.preparar(id_, str(self.pdf), 3, regime="pj", valor=40000)
        vaga = armazem.ler_vaga(id_)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertEqual(vaga["paginas_cv"], 3)
        self.assertEqual(vaga["pretensao_informada"], {"regime": "pj", "valor": 40000})
        self.assertTrue(vaga["cv_aprovado"])

    def test_o_pdf_aprovado_fica_em_dados_preparo_da_vaga_com_o_mesmo_conteudo(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': o PDF fica em `dados/preparo/<id>/`."""
        id_ = self.vaga(1)
        candidaturas.preparar(id_, str(self.pdf), 2, regime="clt", valor=30000)
        pdfs = self.pdfs_do_preparo(id_)
        self.assertEqual(len(pdfs), 1)
        self.assertEqual(pdfs[0].read_bytes(), self.conteudo_pdf)

    def test_preparar_grava_um_unico_evento_de_preparo_de_candidatar_para_preparada(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': leva a vaga a `preparada` 'num evento só';
        4.8: tipo de evento `preparo`."""
        id_ = self.vaga(1)
        candidaturas.preparar(id_, str(self.pdf), 2, regime="clt", valor=30000)
        eventos = self.eventos(id_)
        self.assertEqual([(e["tipo"], e["entidade"], e["de"], e["para"]) for e in eventos],
                         [("preparo", "vaga", "candidatar", "preparada")])

    def test_nao_informar_deixa_a_pretensao_nula(self):
        """docs/estrutura-tecnica.md, 4.5: `pretensao_informada` é `null` quando a pessoa escolheu não informar."""
        id_ = self.vaga(1)
        candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True)
        vaga = armazem.ler_vaga(id_)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertIsNone(vaga["pretensao_informada"])

    def test_pretensao_aceita_clt_e_pj(self):
        """docs/estrutura-tecnica.md, 4.5: `pretensao_informada` tem `regime` (clt ou pj) e `valor`."""
        for n, regime in ((1, "clt"), (2, "pj")):
            id_ = self.vaga(n)
            candidaturas.preparar(id_, str(self.pdf), 2, regime=regime, valor=12345)
            self.assertEqual(armazem.ler_vaga(id_)["pretensao_informada"], {"regime": regime, "valor": 12345}, regime)

    def test_sem_decidir_a_pretensao_o_preparo_e_recusado_e_a_vaga_nao_muda(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': `preparar` recebe 'a decisão sobre a pretensão
        (informar o regime e o valor, ou não informar)'. Sem decisão não fecha o preparo."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 2)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")
        self.assertEqual(self.eventos(id_), [])

    def test_informar_e_nao_informar_ao_mesmo_tempo_e_recusado(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': informar o regime e o valor, OU não informar."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 2, regime="clt", valor=30000, nao_informar=True)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_regime_sem_valor_ou_valor_sem_regime_e_recusado(self):
        """docs/estrutura-tecnica.md, 4.5: `pretensao_informada` tem `regime` e `valor`, os dois."""
        for nome, kw in (("regime sem valor", {"regime": "clt"}), ("valor sem regime", {"valor": 30000})):
            with self.subTest(nome):
                id_ = self.vaga(1)
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.preparar(id_, str(self.pdf), 2, **kw)
                self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_regime_fora_de_clt_e_pj_e_recusado(self):
        """docs/estrutura-tecnica.md, 4.5 e schemas/candidatura.json: `regime` é `clt` ou `pj`."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 2, regime="mei", valor=30000)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_valor_negativo_e_recusado_mas_zero_e_aceito(self):
        """schemas/vaga.json: `pretensao_informada.valor` tem mínimo 0 (limites: -1 recusa, 0 aceita)."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 2, regime="clt", valor=-1)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")
        candidaturas.preparar(id_, str(self.pdf), 2, regime="clt", valor=0)
        self.assertEqual(armazem.ler_vaga(id_)["pretensao_informada"], {"regime": "clt", "valor": 0})

    def test_paginas_do_cv_tem_minimo_um(self):
        """schemas/vaga.json: `paginas_cv` tem mínimo 1 (limites: 0 recusa, 1 aceita)."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 0, nao_informar=True)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")
        candidaturas.preparar(id_, str(self.pdf), 1, nao_informar=True)
        self.assertEqual(armazem.ler_vaga(id_)["paginas_cv"], 1)

    def test_pdf_inexistente_nao_prepara_a_vaga(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': `preparar` recebe o PDF aprovado; sem o arquivo
        não há CV aprovado."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf.with_name("nao-existe.pdf")), 2, nao_informar=True)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")
        self.assertEqual(self.pdfs_do_preparo(id_), [])

    def test_so_a_vaga_em_candidatar_pode_ser_preparada(self):
        """docs/estrutura-tecnica.md, seção 5: `preparada` só vem de `candidatar`; 'nenhuma vaga muda de estado fora
        dessas transições'."""
        for estado in ("nova", "avaliada", "descartada", "expirada", "preparada", "enviada"):
            with self.subTest(estado):
                id_ = self.vaga({"nova": 1, "avaliada": 2, "descartada": 3, "expirada": 4, "preparada": 5, "enviada": 6}[estado],
                                estado=estado)
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True)
                self.assertEqual(armazem.ler_vaga(id_)["estado"], estado)

    def test_vaga_inexistente_nao_e_preparada(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': `preparar` age sobre uma vaga existente."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar("linkedin-999", str(self.pdf), 2, nao_informar=True)

    def test_preparo_recusado_por_dado_invalido_nao_deixa_nada_para_tras(self):
        """docs/estrutura-tecnica.md, 'Gravação e correção': 'Uma gravação que falha na validação não deixa nada para
        trás'."""
        id_ = self.vaga(1)
        antes = self.arquivos()
        with self.assertRaises(armazem.ErroDados):
            candidaturas.preparar(id_, str(self.pdf), 2, regime="mei", valor=30000)
        self.assertEqual(self.arquivos() - antes, set())
        self.assertEqual(self.eventos(id_), [])

    def test_preparar_guarda_o_ajuste_da_vaga_junto_do_pdf(self):
        """docs/estrutura-tecnica.md, 4.5 e 'Apoio das skills': o ajuste leve da vaga fica guardado em
        `dados/preparo/<id>/` (e vai para a candidatura no envio)."""
        id_ = self.vaga(1)
        ajuste = {"versao_formato": 1, "resumo": "Novo resumo", "alteracoes": [{"campo": "resumo", "de": "Antigo", "para": "Novo resumo"}]}
        arquivo = Path(self.pasta) / "externo" / "ajuste.json"
        arquivo.write_text(json.dumps(ajuste), encoding="utf-8")
        candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True, ajuste=str(arquivo))
        guardado = Path(self.pasta) / "preparo" / id_ / "ajuste.json"
        self.assertTrue(guardado.is_file())
        self.assertEqual(json.loads(guardado.read_text(encoding="utf-8")), ajuste)


# ======================================================================================================================
# Ajuste e ficha do CV (fase 4)
# ======================================================================================================================
class TestAjusteEFicha(Base):
    def test_guardar_ajuste_nao_fecha_o_preparo(self):
        """candidaturas.guardar_ajuste (descrição): guarda o rascunho do ajuste antes da aprovação; 'só `preparar`
        fecha o preparo'; docs/estrutura-tecnica.md, 'Apoio das skills'."""
        id_ = self.vaga(1)
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": []})
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")
        self.assertEqual([e for e in self.eventos(id_) if e["para"] is not None], [])
        self.assertTrue((Path(self.pasta) / "preparo" / id_ / "ajuste.json").is_file())

    def test_ajuste_fora_do_schema_e_recusado_e_nada_e_gravado(self):
        """schemas/ajuste.json: campos fora da lista não são permitidos; 'Uma gravação que falha na validação não
        deixa nada para trás' (estrutura-tecnica.md, 'Gravação e correção')."""
        id_ = self.vaga(1)
        antes = self.arquivos()
        with self.assertRaises(armazem.ErroDados):
            candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "campo_inventado": 1})
        self.assertEqual(self.arquivos() - antes, set())

    def test_alteracao_com_campo_fora_dos_quatro_permitidos_e_recusada(self):
        """schemas/ajuste.json: `alteracoes[].campo` é resumo, titulo, palavras_chave ou enfase."""
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": [{"campo": "salario", "para": "x"}]})

    def test_ajuste_de_vaga_inexistente_e_recusado(self):
        """docs/estrutura-tecnica.md, 'Apoio das skills': o ajuste é de uma vaga existente."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.guardar_ajuste("linkedin-999", {"versao_formato": 1, "alteracoes": []})

    def test_a_ficha_mostra_so_o_que_mudou_em_de_para(self):
        """docs/interface.md, 3.8: 'O que muda em relação ao CV base: só os campos que mudaram, cada um em de, para'."""
        self.aprovar_cv_base()
        id_ = self.vaga(1)
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "resumo": "Resumo novo", "alteracoes": [
            {"campo": "resumo", "de": "Resumo antigo", "para": "Resumo novo"},
            {"campo": "palavras_chave", "para": "python, liderança"}]})
        tela = candidaturas.tela_ficha_da_vaga(id_)
        self.assertEqual(len(tela["mudancas"]), 2)
        resumo = [m for m in tela["mudancas"] if m.get("de") == "Resumo antigo"]
        self.assertEqual(len(resumo), 1)
        self.assertEqual(resumo[0]["para"], "Resumo novo")
        palavras = [m for m in tela["mudancas"] if "python" in m["para"]]
        self.assertEqual(len(palavras), 1)

    def test_a_ficha_sem_alteracoes_diz_que_nada_mudou(self):
        """docs/interface.md, 3.8: só os campos que mudaram aparecem; sem mudança, nenhum campo de de/para."""
        self.aprovar_cv_base()
        id_ = self.vaga(1)
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": []})
        tela = candidaturas.tela_ficha_da_vaga(id_)
        self.assertEqual([m for m in tela["mudancas"] if "de" in m], [])

    def test_a_ficha_afirma_sempre_que_nao_ha_fatos_novos(self):
        """docs/interface.md, 3.8: 'A linha "Fatos novos: nenhum" aparece sempre, como garantia de que nada foi inventado'."""
        self.aprovar_cv_base()
        for n, alteracoes in ((1, []), (2, [{"campo": "resumo", "de": "a", "para": "b"}])):
            with self.subTest(alteracoes=len(alteracoes)):
                id_ = self.vaga(n)
                candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": alteracoes})
                tela = candidaturas.tela_ficha_da_vaga(id_)
                self.assertEqual(tela["fatos_novos"]["rotulo"].lower(), "nenhum")

    def test_o_cabecalho_da_ficha_traz_vaga_empresa_alvo_idioma_e_o_selo_do_cv_base_aprovado(self):
        """docs/interface.md, 3.8: 'Cabeçalho: vaga, empresa, alvo, idioma e selo do CV base aprovado'."""
        self.aprovar_cv_base()
        id_ = self.vaga(1, titulo="Head de Engenharia", empresa="Empresa Zeta")
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": []})
        tela = candidaturas.tela_ficha_da_vaga(id_)
        self.assertIn("Head de Engenharia", tela["titulo"])
        self.assertIn("Empresa Zeta", tela["titulo"])
        self.assertIn(ALVO, tela["subtitulo"])
        self.assertIn("pt-BR", tela["subtitulo"])
        self.assertIn("aprovado", tela["cv_base"]["rotulo"].lower())
        self.assertEqual(tela["cv_base"]["papel"], "ok")

    def test_a_ficha_exige_o_ajuste_guardado(self):
        """candidaturas.guardar_ajuste (descrição): guarda o rascunho 'para a ficha poder mostrá-lo'; sem ajuste não
        há o que mostrar."""
        self.aprovar_cv_base()
        id_ = self.vaga(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.tela_ficha_da_vaga(id_)

    def test_a_ficha_exige_cv_base_aprovado_do_alvo(self):
        """candidaturas.a_preparar (descrição): 'sem ele [CV base aprovado], o preparo não começa'."""
        id_ = self.vaga(1)
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": []})
        with self.assertRaises(armazem.ErroDados):
            candidaturas.tela_ficha_da_vaga(id_)

    def test_ficha_pela_linha_de_comando_em_texto_traz_os_fatos_novos(self):
        """docs/interface.md, 3.8 e `candidaturas.py ficha --id ID [--formato ...]`."""
        self.aprovar_cv_base()
        id_ = self.vaga(1)
        candidaturas.guardar_ajuste(id_, {"versao_formato": 1, "alteracoes": [{"campo": "resumo", "de": "Resumo antigo", "para": "Resumo novo"}]})
        codigo, saida, erro = self.cli("ficha", "--id", id_, "--formato", "texto")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("Fatos novos", saida)
        self.assertIn("Resumo antigo", saida)
        self.assertIn("Resumo novo", saida)


# ======================================================================================================================
# A preparar (lista para a skill)
# ======================================================================================================================
class TestAPreparar(Base):
    def test_lista_as_marcadas_para_candidatar_e_as_ja_preparadas_e_nenhuma_outra(self):
        """candidaturas.a_preparar (descrição): 'As vagas marcadas para candidatar (CV por fazer) e as já preparadas
        (esperando o envio)'."""
        a = self.vaga(1, estado="candidatar")
        b = self.preparada(2)
        self.vaga(3, estado="avaliada")
        self.vaga(4, estado="descartada")
        self.vaga(5, estado="nova")
        self.enviada(6)
        self.assertEqual({v["id"] for v in candidaturas.a_preparar()}, {a, b})

    def test_ordena_da_mais_antiga_a_mais_nova_pela_data_da_decisao(self):
        """candidaturas.a_preparar (descrição): 'da mais antiga à mais nova'."""
        self.vaga(1, decidida_em="2026-12-10")
        self.vaga(2, decidida_em="2026-12-01")
        self.vaga(3, decidida_em="2026-12-15")
        self.assertEqual([v["id"] for v in candidaturas.a_preparar()], ["linkedin-2", "linkedin-1", "linkedin-3"])

    def test_sem_vagas_a_preparar_devolve_lista_vazia(self):
        """candidaturas.a_preparar: lista; sem vaga marcada, vazia."""
        self.assertEqual(candidaturas.a_preparar(), [])

    def test_diz_se_o_alvo_tem_cv_base_aprovado(self):
        """candidaturas.a_preparar (descrição): '`cv_base` diz se o alvo da vaga já tem CV base aprovado';
        docs/estrutura-tecnica.md, 4.3: o CV base fica em `dados/cv/<alvo>/base.json`."""
        self.vaga(1)
        self.assertIs(candidaturas.a_preparar()[0]["cv_base"], False)
        self.aprovar_cv_base()
        self.assertIs(candidaturas.a_preparar()[0]["cv_base"], True)

    def test_traz_o_alvo_da_vaga(self):
        """docs/estrutura-tecnica.md, 'Apoio das skills': `a-preparar` lista as vagas 'com o alvo'."""
        self.vaga(1)
        self.assertEqual(candidaturas.a_preparar()[0]["alvo"], ALVO)

    def test_a_vaga_preparada_sai_da_lista_depois_do_envio(self):
        """candidaturas.a_preparar: só 'esperando o envio'; depois do envio a vaga é `enviada`."""
        id_ = self.preparada(1)
        self.assertEqual([v["id"] for v in candidaturas.a_preparar()], [id_])
        candidaturas.enviar(id_)
        self.assertEqual(candidaturas.a_preparar(), [])

    def test_pela_linha_de_comando_a_lista_sai_em_json(self):
        """candidaturas.py (uso): `a-preparar`; 'Saída em JSON, exceto a tela pronta'."""
        self.vaga(1)
        codigo, saida, erro = self.cli("a-preparar")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual([v["id"] for v in json.loads(saida)], ["linkedin-1"])


# ======================================================================================================================
# Tela "tudo pronto"
# ======================================================================================================================
class TestPronto(Base):
    def valores(self, tela):
        return " | ".join(l["valor"] for l in tela["linhas"])

    def test_mostra_cv_aprovado_com_paginas_pretensao_e_link_da_vaga(self):
        """docs/interface.md, 3.9: 'Tela "tudo pronto": o CV aprovado (PDF e número de páginas), a pretensão, o link
        da vaga original'."""
        id_ = self.preparada(1, regime="clt", valor=35000)
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        valores = self.valores(tela)
        self.assertIn("PDF", valores)
        self.assertIn("2 páginas", valores)
        self.assertRegex(valores, r"35[. ]?000")
        self.assertIn("CLT", valores)
        self.assertIn("exemplo.com/linkedin-1", valores)

    def test_pretensao_em_pj_aparece_como_pj(self):
        """docs/interface.md, 3.9: a tela mostra a pretensão decidida (regime e valor)."""
        id_ = self.preparada(1, regime="pj", valor=48000)
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        valores = self.valores(tela)
        self.assertIn("PJ", valores)
        self.assertRegex(valores, r"48[. ]?000")

    def test_pretensao_nao_informada_aparece_como_nao_informar(self):
        """docs/interface.md, 3.9: pretensão 'ou "não informar"'."""
        id_ = self.preparada(1, regime=None)
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        self.assertIn("não informar", self.valores(tela).lower())

    def test_avisa_que_o_produto_nao_envia_nada(self):
        """docs/interface.md, 3.9: 'o aviso de que o produto não envia nada'; plano-de-produto.md, S.1."""
        id_ = self.preparada(1)
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        self.assertIn("não envia", tela["aviso"])

    def test_o_titulo_traz_a_vaga_e_a_empresa(self):
        """docs/interface.md, 3.11 (molde fixo): título 'sempre com vaga e empresa'."""
        id_ = self.preparada(1, titulo="Head de Engenharia", empresa="Empresa Zeta")
        tela = candidaturas.montar_tela_pronto(armazem.ler_vaga(id_))
        self.assertIn("Head de Engenharia", tela["titulo"])
        self.assertIn("Empresa Zeta", tela["titulo"])

    def test_pronto_pela_linha_de_comando_em_texto_e_em_json(self):
        """candidaturas.py (uso): `pronto --id ID [--formato widget|texto|json]`."""
        id_ = self.preparada(1)
        codigo, saida, erro = self.cli("pronto", "--id", id_, "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("não envia", json.loads(saida)["aviso"])
        codigo, saida, erro = self.cli("pronto", "--id", id_, "--formato", "texto")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("não envia", saida)

    def test_so_a_vaga_preparada_tem_tela_pronto_e_o_erro_sai_em_json_no_stderr_com_codigo_1(self):
        """candidaturas.py (uso): 'Erros saem em JSON, em stderr, com código 1'; a tela é da vaga `preparada`."""
        for n, estado in ((1, "candidatar"), (2, "avaliada"), (3, "enviada")):
            with self.subTest(estado):
                id_ = self.vaga(n, estado=estado)
                codigo, saida, erro = self.cli("pronto", "--id", id_, "--formato", "json")
                self.assertEqual(codigo, 1)
                self.assertEqual(saida, "")
                self.assertIn("erro", json.loads(erro))


# ======================================================================================================================
# Enviar (fase 5)
# ======================================================================================================================
class TestEnviar(Base):
    def test_enviar_cria_o_registro_da_candidatura_com_os_dados_da_vaga_preparada(self):
        """docs/estrutura-tecnica.md, 4.5 e 'Candidaturas e silêncio': `enviar` cria o registro da candidatura com o
        mesmo id, o alvo, a data, a pretensão informada e o estado `aberta`, sem respostas nem encerramento."""
        id_ = self.preparada(1, regime="clt", valor=35000)
        candidaturas.enviar(id_)
        r = armazem.ler_candidatura(id_)
        self.assertEqual(r["id"], id_)
        self.assertEqual(r["alvo"], ALVO)
        self.assertEqual(r["enviada_em"], "2026-12-20")
        self.assertEqual(r["pretensao_informada"], {"regime": "clt", "valor": 35000})
        self.assertEqual(r["estado"], "aberta")
        self.assertEqual(r["respostas"], [])
        self.assertIsNone(r["encerrada_em"])
        self.assertIsNone(r["motivo_encerramento"])

    def test_a_vaga_passa_a_enviada(self):
        """docs/estrutura-tecnica.md, seção 5: `preparada` vai para `enviada`."""
        id_ = self.preparada(1)
        candidaturas.enviar(id_)
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "enviada")

    def test_pretensao_nao_informada_continua_nula_na_candidatura(self):
        """docs/estrutura-tecnica.md, 4.5: `pretensao_informada` é `null` quando a pessoa escolheu não informar."""
        id_ = self.preparada(1, regime=None)
        candidaturas.enviar(id_)
        self.assertIsNone(armazem.ler_candidatura(id_)["pretensao_informada"])

    def test_a_data_informada_vale_como_data_de_envio(self):
        """candidaturas.py (uso): `enviar --id ID [--data AAAA-MM-DD]`; docs/interface.md, 3.11: 'data de envio'."""
        id_ = self.preparada(1)
        candidaturas.enviar(id_, data="2026-12-01")
        self.assertEqual(armazem.ler_candidatura(id_)["enviada_em"], "2026-12-01")

    def test_data_de_envio_hoje_e_aceita_e_amanha_e_recusada(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'A data de envio não pode ser futura' (limites:
        hoje aceita, hoje+1 recusa)."""
        a = self.preparada(1)
        b = self.preparada(2)
        candidaturas.enviar(a, data="2026-12-20")
        with self.assertRaises(armazem.ErroDados):
            candidaturas.enviar(b, data="2026-12-21")
        self.assertEqual(armazem.ler_vaga(b)["estado"], "preparada")
        self.assertFalse((Path(self.pasta) / "candidaturas" / b).exists())
        self.assertEqual(self.eventos(b, "envio"), [])

    def test_data_em_formato_errado_e_recusada(self):
        """candidaturas.py (uso): a data é AAAA-MM-DD."""
        id_ = self.preparada(1)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.enviar(id_, data="20/12/2026")
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "preparada")

    def test_so_a_vaga_preparada_pode_ser_enviada(self):
        """docs/estrutura-tecnica.md, seção 5, e 7.7 (skill `enviar`): 'só aceita vaga preparada'."""
        for n, estado in ((1, "nova"), (2, "avaliada"), (3, "candidatar"), (4, "descartada"), (5, "expirada")):
            with self.subTest(estado):
                id_ = self.vaga(n, estado=estado)
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.enviar(id_)
                self.assertEqual(armazem.ler_vaga(id_)["estado"], estado)
                self.assertFalse((Path(self.pasta) / "candidaturas" / id_).exists())

    def test_enviar_duas_vezes_e_recusado_e_o_primeiro_registro_fica_intacto(self):
        """docs/estrutura-tecnica.md, seção 5: `enviada` é o fim da vida da vaga; `enviar` não tem como repetir."""
        id_ = self.preparada(1)
        candidaturas.enviar(id_, data="2026-12-10")
        antes = armazem.ler_candidatura(id_)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.enviar(id_, data="2026-12-15")
        self.assertEqual(armazem.ler_candidatura(id_), antes)
        self.assertEqual(len(self.eventos(id_, "envio")), 1)

    def test_vaga_inexistente_nao_pode_ser_enviada(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': `enviar` registra o envio de uma vaga."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.enviar("linkedin-999")

    def test_o_cv_enviado_e_copia_exata_do_pdf_aprovado(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': congela o CV como
        `dados/candidaturas/<id>/cv-enviado.pdf`; plano-de-produto.md, 5.3: 'exatamente como foi enviado'."""
        id_ = self.enviada(1)
        self.assertEqual(self.cv_enviado(id_).read_bytes(), self.conteudo_pdf)

    def test_o_cv_enviado_e_somente_leitura(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': o CV congelado é 'somente leitura'."""
        id_ = self.enviada(1)
        modo = self.cv_enviado(id_).stat().st_mode
        self.assertEqual(modo & (stat.S_IWRITE | stat.S_IWGRP | stat.S_IWOTH), 0)

    def test_o_cv_enviado_nao_muda_se_o_pdf_do_preparo_for_alterado_depois(self):
        """plano-de-produto.md, 5.3: 'Guardar o CV exatamente como foi enviado, sem alteração posterior'."""
        id_ = self.enviada(1)
        copia = self.pdfs_do_preparo(id_)[0]
        os.chmod(copia, 0o666)
        copia.write_bytes(b"conteudo alterado depois do envio")
        self.assertEqual(self.cv_enviado(id_).read_bytes(), self.conteudo_pdf)

    def test_o_cv_enviado_nao_muda_com_resposta_nem_com_encerramento(self):
        """docs/estrutura-tecnica.md, 4.5: `cv-enviado.pdf` 'nunca é alterado depois do envio'."""
        id_ = self.enviada(1)
        candidaturas.registrar_resposta(id_, "avanco", nota="Entrevista")
        candidaturas.encerrar_sem_retorno(id_)
        self.assertEqual(self.cv_enviado(id_).read_bytes(), self.conteudo_pdf)

    def test_o_registro_aponta_para_o_cv_congelado(self):
        """docs/estrutura-tecnica.md, 4.5: `cv_enviado` é o caminho do PDF congelado."""
        id_ = self.enviada(1)
        self.assertEqual(armazem.ler_candidatura(id_)["cv_enviado"], f"candidaturas/{id_}/cv-enviado.pdf")

    def test_o_ajuste_da_vaga_acompanha_a_candidatura(self):
        """docs/estrutura-tecnica.md, 4.5: `ajuste.json` fica na pasta da candidatura, junto do `cv-enviado.pdf`."""
        id_ = self.vaga(1)
        ajuste = {"versao_formato": 1, "resumo": "Novo", "alteracoes": [{"campo": "resumo", "de": "Antigo", "para": "Novo"}]}
        arquivo = Path(self.pasta) / "externo" / "ajuste.json"
        arquivo.write_text(json.dumps(ajuste), encoding="utf-8")
        candidaturas.preparar(id_, str(self.pdf), 2, nao_informar=True, ajuste=str(arquivo))
        candidaturas.enviar(id_)
        copia = Path(self.pasta) / "candidaturas" / id_ / "ajuste.json"
        self.assertTrue(copia.is_file())
        self.assertEqual(json.loads(copia.read_text(encoding="utf-8")), ajuste)

    def test_enviar_grava_o_evento_de_envio_de_preparada_para_enviada(self):
        """docs/estrutura-tecnica.md, 4.8 e seção 9: 'Todo script que muda estado grava o evento correspondente';
        tipo `envio`."""
        id_ = self.preparada(1)
        candidaturas.enviar(id_)
        envios = self.eventos(id_, "envio")
        self.assertEqual([(e["de"], e["para"]) for e in envios], [("preparada", "enviada")])

    def test_enviar_so_registra_e_a_candidatura_nao_tem_resposta_nem_encerramento(self):
        """plano-de-produto.md, S.1 / candidaturas (descrição): `enviar` só registra o que a pessoa já fez; nenhum
        efeito além do registro (sem resposta, sem encerramento, sem evento de outro tipo)."""
        id_ = self.preparada(1)
        candidaturas.enviar(id_)
        self.assertEqual([e["tipo"] for e in self.eventos(id_)], ["preparo", "envio"])


# ======================================================================================================================
# Respostas e encerramento (fase 6)
# ======================================================================================================================
class TestRespostaEEncerramento(Base):
    def test_avanco_leva_a_candidatura_a_avancou_e_registra_a_resposta(self):
        """docs/estrutura-tecnica.md, seção 5: `aberta` vai para `avancou`; 4.5: `respostas` guarda data, tipo e nota."""
        id_ = self.candidatura(1, 10)
        candidaturas.registrar_resposta(id_, "avanco", nota="Entrevista dia 10/01")
        r = armazem.ler_candidatura(id_)
        self.assertEqual(r["estado"], "avancou")
        self.assertEqual(r["respostas"], [{"data": "2026-12-20", "tipo": "avanco", "nota": "Entrevista dia 10/01"}])

    def test_a_data_da_resposta_e_a_informada(self):
        """docs/interface.md, 3.10: 'gravada com a data de hoje ou outra informada'."""
        id_ = self.candidatura(1, 30)
        candidaturas.registrar_resposta(id_, "avanco", data="2026-12-05")
        self.assertEqual(armazem.ler_candidatura(id_)["respostas"][0]["data"], "2026-12-05")

    def test_resposta_sem_nota_guarda_nota_vazia(self):
        """docs/estrutura-tecnica.md, 4.5: `nota` é texto livre e opcional (schemas/candidatura.json aceita null)."""
        id_ = self.candidatura(1, 10)
        candidaturas.registrar_resposta(id_, "avanco")
        self.assertIsNone(armazem.ler_candidatura(id_)["respostas"][0]["nota"])

    def test_avancos_seguidos_sao_permitidos_e_todos_ficam_registrados(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'Avanços seguidos são permitidos e ficam todos
        registrados'."""
        id_ = self.candidatura(1, 40)
        for data, nota in (("2026-12-01", "triagem"), ("2026-12-10", "entrevista técnica"), ("2026-12-18", "final")):
            candidaturas.registrar_resposta(id_, "avanco", data=data, nota=nota)
        r = armazem.ler_candidatura(id_)
        self.assertEqual(r["estado"], "avancou")
        self.assertEqual([(x["data"], x["nota"]) for x in r["respostas"]],
                         [("2026-12-01", "triagem"), ("2026-12-10", "entrevista técnica"), ("2026-12-18", "final")])

    def test_resposta_negativa_encerra_como_recusada(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'Resposta negativa encerra como `recusada`'."""
        id_ = self.candidatura(1, 10)
        candidaturas.registrar_resposta(id_, "negativa", nota="Perfil não aderente")
        r = armazem.ler_candidatura(id_)
        self.assertEqual(r["estado"], "recusada")
        self.assertEqual(r["respostas"][0]["tipo"], "negativa")
        self.assertEqual(r["respostas"][0]["nota"], "Perfil não aderente")
        self.assertEqual(r["encerrada_em"], "2026-12-20")

    def test_resposta_negativa_depois_de_avanco_tambem_recusa(self):
        """docs/estrutura-tecnica.md, seção 5: `avancou` vai para `recusada`."""
        id_ = self.candidatura(1, 30)
        candidaturas.registrar_resposta(id_, "avanco", data="2026-12-10")
        candidaturas.registrar_resposta(id_, "negativa")
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "recusada")
        self.assertEqual(len(armazem.ler_candidatura(id_)["respostas"]), 2)

    def test_tipo_de_resposta_invalido_e_recusado_e_nada_muda(self):
        """docs/estrutura-tecnica.md, 4.5: `tipo` é `negativa` ou `avanco`."""
        id_ = self.candidatura(1, 10)
        antes = armazem.ler_candidatura(id_)
        with self.assertRaises(armazem.ErroDados):
            candidaturas.registrar_resposta(id_, "talvez")
        self.assertEqual(armazem.ler_candidatura(id_), antes)

    def test_resposta_de_candidatura_inexistente_e_recusada(self):
        """docs/estrutura-tecnica.md, 'Apoio das skills': a resposta é de uma candidatura existente."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.registrar_resposta("linkedin-999", "negativa")

    def test_candidatura_recusada_ou_encerrada_nao_recebe_mais_resposta(self):
        """docs/estrutura-tecnica.md, seção 5: `recusada` e `sem_retorno` não vão para nenhum outro estado (fim)."""
        for n, estado in ((1, "recusada"), (2, "sem_retorno")):
            for tipo in ("avanco", "negativa"):
                with self.subTest(estado=estado, tipo=tipo):
                    id_ = self.candidatura(n, 60, estado=estado, encerrada_em=dias_atras(5), motivo_encerramento="x")
                    antes = armazem.ler_candidatura(id_)
                    with self.assertRaises(armazem.ErroDados):
                        candidaturas.registrar_resposta(id_, tipo)
                    self.assertEqual(armazem.ler_candidatura(id_), antes)

    def test_a_resposta_grava_evento_da_candidatura_com_o_estado_anterior_e_o_novo(self):
        """docs/estrutura-tecnica.md, 4.8: tipo `resposta`, entidade `candidatura`, com `de` e `para`."""
        id_ = self.candidatura(1, 10)
        candidaturas.registrar_resposta(id_, "avanco")
        candidaturas.registrar_resposta(id_, "negativa")
        eventos = self.eventos(id_, "resposta")
        self.assertEqual([(e["entidade"], e["de"], e["para"]) for e in eventos],
                         [("candidatura", "aberta", "avancou"), ("candidatura", "avancou", "recusada")])

    def test_a_resposta_nao_mexe_na_vaga(self):
        """docs/estrutura-tecnica.md, seção 5: `enviada` é onde 'a vida passa para a candidatura'; a vaga fica."""
        id_ = self.candidatura(1, 10)
        candidaturas.registrar_resposta(id_, "negativa")
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "enviada")

    def test_encerrar_sem_retorno_leva_aberta_a_sem_retorno_com_a_data_de_hoje(self):
        """docs/estrutura-tecnica.md, seção 5: `aberta` vai para `sem_retorno`; 4.5: `encerrada_em`."""
        id_ = self.candidatura(1, 50)
        candidaturas.encerrar_sem_retorno(id_)
        r = armazem.ler_candidatura(id_)
        self.assertEqual(r["estado"], "sem_retorno")
        self.assertEqual(r["encerrada_em"], "2026-12-20")

    def test_encerrar_sem_retorno_tambem_vale_para_a_que_avancou(self):
        """docs/estrutura-tecnica.md, seção 5: `avancou` vai para `sem_retorno`."""
        id_ = self.candidatura(1, 80, estado="avancou", respostas=[{"data": dias_atras(60), "tipo": "avanco", "nota": None}])
        candidaturas.encerrar_sem_retorno(id_)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    def test_encerrar_grava_evento_de_encerramento(self):
        """docs/estrutura-tecnica.md, 4.8: tipo de evento `encerramento`."""
        id_ = self.candidatura(1, 50)
        candidaturas.encerrar_sem_retorno(id_)
        self.assertEqual([(e["entidade"], e["de"], e["para"]) for e in self.eventos(id_, "encerramento")],
                         [("candidatura", "aberta", "sem_retorno")])

    def test_candidatura_ja_encerrada_nao_se_encerra_de_novo(self):
        """docs/estrutura-tecnica.md, seção 5: `recusada` e `sem_retorno` são o fim."""
        for n, estado in ((1, "recusada"), (2, "sem_retorno")):
            with self.subTest(estado):
                id_ = self.candidatura(n, 60, estado=estado, encerrada_em=dias_atras(5), motivo_encerramento="x")
                antes = armazem.ler_candidatura(id_)
                with self.assertRaises(armazem.ErroDados):
                    candidaturas.encerrar_sem_retorno(id_)
                self.assertEqual(armazem.ler_candidatura(id_), antes)

    def test_encerrar_candidatura_inexistente_e_recusado(self):
        """docs/estrutura-tecnica.md, 'Apoio das skills': o encerramento é de uma candidatura existente."""
        with self.assertRaises(armazem.ErroDados):
            candidaturas.encerrar_sem_retorno("linkedin-999")

    def test_o_produto_nunca_encerra_sozinho(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'O produto nunca encerra sozinho: a pessoa
        confirma'; plano-de-produto.md, 6.3. Consultar painel, pendentes e abertas não muda nada."""
        id_ = self.candidatura(1, 100)
        antes = armazem.ler_candidatura(id_)
        candidaturas.montar_tela_candidaturas()
        candidaturas.pendentes_de_encerramento()
        candidaturas.abertas()
        candidaturas.a_preparar()
        self.cli("painel", "--formato", "json")
        self.cli("pendentes")
        self.assertEqual(armazem.ler_candidatura(id_), antes)
        self.assertEqual(self.eventos(id_, "encerramento"), [])

    def test_a_vaga_nao_vira_candidatura_sozinha_o_produto_nunca_envia(self):
        """plano-de-produto.md, S.1: o produto nunca se candidata. Preparar uma vaga não cria candidatura."""
        id_ = self.preparada(1)
        self.assertEqual(armazem.listar_candidaturas(), [])
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "preparada")


# ======================================================================================================================
# Regra de silêncio e "abertas"
# ======================================================================================================================
class TestSilencio(Base):
    def test_limites_de_14_e_45_dias_no_painel_e_nos_pendentes(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'aviso aos 14 dias e sugestão de encerrar aos 45';
        docs/interface.md, 3.10 (tabela de situações). Limites: 13 / 14 / 15 e 44 / 45 / 46."""
        casos = [  # dias, situação, papel, pedem atenção, pendente de encerramento
            (13, "Aberta", "ok", "0", False),
            (14, "Sem retorno há 14 dias", "atencao", "1", False),
            (15, "Sem retorno há 15 dias", "atencao", "1", False),
            (44, "Sem retorno há 44 dias", "atencao", "1", False),
            (45, "Sem retorno há 45 dias", "atencao", "1", True),
            (46, "Sem retorno há 46 dias", "atencao", "1", True),
        ]
        for dias, situacao, papel, atencao, pendente in casos:
            with self.subTest(dias=dias):
                self.esvaziar_candidaturas()
                id_ = self.candidatura(1, dias)
                tela = candidaturas.montar_tela_candidaturas()
                linha = self.linha(tela, "Empresa 1")
                self.assertEqual(linha["situacao"], situacao)
                self.assertEqual(linha["papel"], papel)
                self.assertEqual(linha["dias"], dias)
                self.assertEqual(self.metrica(tela, "Pedem atenção"), atencao)
                self.assertEqual([p["id"] for p in candidaturas.pendentes_de_encerramento()], [id_] if pendente else [])

    def test_pendentes_so_considera_abertas_e_nao_as_ja_encerradas(self):
        """candidaturas.pendentes_de_encerramento (descrição): candidaturas que chegaram aos 45 dias, para a pessoa
        decidir 'se encerra ou mantém aberta'; encerradas já foram decididas."""
        self.candidatura(1, 90, estado="recusada", encerrada_em=dias_atras(60), motivo_encerramento="x",
                         respostas=[{"data": dias_atras(60), "tipo": "negativa", "nota": None}])
        self.candidatura(2, 90, estado="sem_retorno", encerrada_em=dias_atras(40), motivo_encerramento="x")
        self.assertEqual(candidaturas.pendentes_de_encerramento(), [])

    def test_pendentes_aceita_o_dia_de_referencia(self):
        """candidaturas.pendentes_de_encerramento(hoje=...): 45 dias contados do envio até `hoje`
        (envio em 2026-12-20: 2027-02-02 são 44 dias, 2027-02-03 são 45)."""
        id_ = self.candidatura(1, 0)
        self.assertEqual(candidaturas.pendentes_de_encerramento(date(2027, 2, 2)), [])
        self.assertEqual([p["id"] for p in candidaturas.pendentes_de_encerramento(date(2027, 2, 3))], [id_])

    def test_em_processo_continua_em_processo_e_so_pede_atencao_aos_45_dias_sem_novidade(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': a em processo 'continua "Em processo", mas passa a ser
        sugerida para encerrar ao fim de 45 dias sem novidade'; os dias contam do último registro. Limites 44/45."""
        for dias_sem_novidade, atencao, pendente in ((44, "0", False), (45, "1", True), (46, "1", True)):
            with self.subTest(dias_sem_novidade=dias_sem_novidade):
                self.esvaziar_candidaturas()
                id_ = self.candidatura(1, 60, estado="avancou",
                                       respostas=[{"data": dias_atras(dias_sem_novidade), "tipo": "avanco", "nota": None}])
                tela = candidaturas.montar_tela_candidaturas()
                linha = self.linha(tela, "Empresa 1")
                self.assertEqual(linha["situacao"], "Em processo")
                self.assertEqual(linha["papel"], "processo")
                self.assertEqual(self.metrica(tela, "Pedem atenção"), atencao)
                self.assertEqual([p["id"] for p in candidaturas.pendentes_de_encerramento()], [id_] if pendente else [])

    def test_os_dias_contam_da_data_mais_recente_entre_os_avancos_qualquer_que_seja_a_ordem_de_registro(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'data mais recente entre as respostas de avanço (a
        ordem em que foram registradas não importa, porque a pessoa pode informar uma data passada)'."""
        antiga, recente = dias_atras(60), dias_atras(10)
        for nome, ordem in (("antiga primeiro", (antiga, recente)), ("recente primeiro", (recente, antiga))):
            with self.subTest(nome):
                self.esvaziar_candidaturas()
                self.candidatura(1, 80, estado="avancou", respostas=[{"data": d, "tipo": "avanco", "nota": None} for d in ordem])
                self.assertEqual(candidaturas.pendentes_de_encerramento(), [])
                self.assertEqual(self.metrica(candidaturas.montar_tela_candidaturas(), "Pedem atenção"), "0")

    def test_avanco_registrado_com_data_passada_nao_adianta_o_silencio_alem_da_data_mais_recente(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': a data mais recente entre os avanços é a que vale:
        com o último avanço há 46 dias, a candidatura já está nos 45 dias, mesmo com outro avanço mais antigo."""
        antiga, recente = dias_atras(70), dias_atras(46)
        for nome, ordem in (("antiga primeiro", (antiga, recente)), ("recente primeiro", (recente, antiga))):
            with self.subTest(nome):
                self.esvaziar_candidaturas()
                id_ = self.candidatura(1, 80, estado="avancou", respostas=[{"data": d, "tipo": "avanco", "nota": None} for d in ordem])
                self.assertEqual([p["id"] for p in candidaturas.pendentes_de_encerramento()], [id_])

    def test_registrar_avanco_com_data_de_hoje_reinicia_a_contagem(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': os dias contam do último registro (o envio ou a data
        mais recente de avanço)."""
        id_ = self.candidatura(1, 60)
        self.assertEqual([p["id"] for p in candidaturas.pendentes_de_encerramento()], [id_])
        candidaturas.registrar_resposta(id_, "avanco")
        self.assertEqual(candidaturas.pendentes_de_encerramento(), [])

    def test_em_processo_mostra_o_proximo_passo_quando_informado(self):
        """docs/interface.md, 3.10: 'Em processo: Houve avanço, com o próximo passo quando informado'; a nota guarda o
        próximo passo, como a data de uma entrevista."""
        self.candidatura(1, 40, estado="avancou",
                         respostas=[{"data": dias_atras(20), "tipo": "avanco", "nota": "Entrevista dia 10/01"}])
        linha = self.linha(candidaturas.montar_tela_candidaturas(), "Empresa 1")
        self.assertIn("Em processo", linha["situacao"])
        self.assertIn("Entrevista dia 10/01", linha["situacao"])

    def test_abertas_inclui_as_em_processo_e_em_processo_e_um_subconjunto(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': '"Aberta" é a candidatura ainda não encerrada, e inclui
        as em processo: a métrica "Em processo" é um subconjunto de "Abertas"'."""
        self.candidatura(1, 5)
        self.candidatura(2, 30, estado="avancou", respostas=[{"data": dias_atras(10), "tipo": "avanco", "nota": None}])
        self.candidatura(3, 40, estado="recusada", encerrada_em=dias_atras(2), motivo_encerramento="x",
                         respostas=[{"data": dias_atras(2), "tipo": "negativa", "nota": None}])
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual(self.metrica(tela, "Abertas"), "2")
        self.assertEqual(self.metrica(tela, "Em processo"), "1")
        self.assertEqual(self.metrica(tela, "Encerradas"), "1")

    def test_funcao_abertas_traz_id_e_inclui_as_em_processo_sem_as_encerradas(self):
        """candidaturas.abertas (descrição): 'As candidaturas abertas (e em processo) com o id, para a skill achar a que
        a pessoa citou pela empresa'."""
        a = self.candidatura(1, 5)
        b = self.candidatura(2, 30, estado="avancou", respostas=[{"data": dias_atras(10), "tipo": "avanco", "nota": None}])
        self.candidatura(3, 40, estado="sem_retorno", encerrada_em=dias_atras(2), motivo_encerramento="x")
        self.candidatura(4, 40, estado="recusada", encerrada_em=dias_atras(2), motivo_encerramento="x")
        itens = candidaturas.abertas()
        self.assertEqual({i["id"] for i in itens}, {a, b})
        self.assertEqual({i["empresa"] for i in itens}, {"Empresa 1", "Empresa 2"})

    def test_a_coluna_dias_conta_desde_o_envio(self):
        """plano-de-produto.md, 6.1: 'Painel de candidaturas abertas, com dias desde o envio'."""
        self.candidatura(1, 60, estado="avancou", respostas=[{"data": dias_atras(10), "tipo": "avanco", "nota": None}])
        self.assertEqual(self.linha(candidaturas.montar_tela_candidaturas(), "Empresa 1")["dias"], 60)

    def test_o_painel_ordena_as_abertas_da_mais_antiga_para_a_mais_recente(self):
        """docs/interface.md, 3.10 e estrutura-tecnica.md: 'abertas da mais antiga para a mais recente'."""
        self.candidatura(1, 5)
        self.candidatura(2, 30)
        self.candidatura(3, 10)
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual([l["empresa"] for l in tela["abertas"]["linhas"]], ["Empresa 2", "Empresa 3", "Empresa 1"])


# ======================================================================================================================
# Aviso de silêncio
# ======================================================================================================================
class TestAvisoDeSilencio(Base):
    def test_sem_candidatura_esfriada_nao_ha_aviso(self):
        """docs/interface.md, 3.10 e estrutura-tecnica.md 7.x: bloco com título 'fica ausente quando vazio'."""
        self.candidatura(1, 13)
        self.assertNotIn("aviso", candidaturas.montar_tela_candidaturas())

    def test_o_aviso_e_amarelo_e_cita_a_empresa_e_quanto_falta_para_os_45_dias(self):
        """docs/interface.md, 3.10: 'Aviso de silêncio: bloco amarelo com as candidaturas que esfriaram e quanto falta
        para os 45 dias'. 14 dias: faltam 31; 30: faltam 15; 44: falta 1."""
        for dias, esperado in ((14, r"\b31 dias\b"), (30, r"\b15 dias\b"), (44, r"\b1 dia\b")):
            with self.subTest(dias=dias):
                self.esvaziar_candidaturas()
                self.candidatura(1, dias)
                tela = candidaturas.montar_tela_candidaturas()
                self.assertEqual(tela["aviso"]["papel"], "atencao")
                texto = self.texto_do_aviso(tela)
                self.assertIn("Empresa 1", texto)
                self.assertRegex(texto, esperado)

    def test_passados_os_45_dias_o_que_falta_nunca_e_negativo(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': '"Quanto falta para os 45 dias" tem mínimo 0: passados
        os 45 dias, vale 0 e nunca fica negativo'."""
        for dias in (45, 46, 60, 200):
            with self.subTest(dias=dias):
                self.esvaziar_candidaturas()
                self.candidatura(1, dias)
                texto = self.texto_do_aviso(candidaturas.montar_tela_candidaturas())
                self.assertNotRegex(texto, r"-\s?\d")
                self.assertIn("Empresa 1", texto)

    def test_o_aviso_cobre_todas_as_candidaturas_que_esfriaram(self):
        """docs/interface.md, 3.10: o aviso lista 'as candidaturas que esfriaram' (todas, não só uma)."""
        self.candidatura(1, 14)
        self.candidatura(2, 30)
        self.candidatura(3, 50)
        self.candidatura(4, 5)
        texto = self.texto_do_aviso(candidaturas.montar_tela_candidaturas())
        for empresa in ("Empresa 1", "Empresa 2", "Empresa 3"):
            self.assertIn(empresa, texto)
        self.assertNotIn("Empresa 4", texto)


# ======================================================================================================================
# Painel
# ======================================================================================================================
class TestPainel(Base):
    def test_sem_nenhuma_candidatura_o_painel_devolve_none(self):
        """candidaturas.montar_tela_candidaturas (descrição): 'Devolve None quando não há nenhuma candidatura (a tela de
        estado vazio cuida disso)'."""
        self.assertIsNone(candidaturas.montar_tela_candidaturas())

    def test_as_quatro_metricas_do_painel(self):
        """docs/interface.md, 3.10: 'Métricas: abertas, em processo, pedem atenção e encerradas'."""
        self.candidatura(1, 5)
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual([m["rotulo"].lower() for m in tela["metricas"]], ["abertas", "em processo", "pedem atenção", "encerradas"])

    def test_situacoes_das_encerradas(self):
        """docs/interface.md, 3.10 (tabela): 'Recusada' (cinza) e 'Sem retorno, encerrada' (cinza)."""
        self.candidatura(1, 30, estado="recusada", encerrada_em=dias_atras(3), motivo_encerramento="x",
                         respostas=[{"data": dias_atras(3), "tipo": "negativa", "nota": None}])
        self.candidatura(2, 60, estado="sem_retorno", encerrada_em=dias_atras(2), motivo_encerramento="x")
        tela = candidaturas.montar_tela_candidaturas()
        recusada = self.linha(tela, "Empresa 1", "encerradas")
        sem_retorno = self.linha(tela, "Empresa 2", "encerradas")
        self.assertIn("Recusada", recusada["situacao"])
        self.assertIn("Sem retorno", sem_retorno["situacao"])
        self.assertEqual(recusada["papel"], "neutro")
        self.assertEqual(sem_retorno["papel"], "neutro")

    def test_sem_encerradas_a_secao_some_e_sem_abertas_tambem(self):
        """docs/interface.md, 3.10: 'Sem encerradas, a seção some'; estrutura-tecnica.md: bloco 'fica ausente quando
        vazio'."""
        self.candidatura(1, 5)
        self.assertNotIn("encerradas", candidaturas.montar_tela_candidaturas())
        self.esvaziar_candidaturas()
        self.candidatura(2, 30, estado="sem_retorno", encerrada_em=dias_atras(2), motivo_encerramento="x")
        self.assertNotIn("abertas", candidaturas.montar_tela_candidaturas())

    def monta_encerradas(self, quantas):
        """`i` maior = enviada e encerrada mais recentemente (as duas ordens coincidem)."""
        for i in range(quantas):
            self.candidatura(i + 1, 100 - i * 3, estado="sem_retorno", encerrada_em=dias_atras(50 - i * 3), motivo_encerramento="x")

    def test_o_painel_mostra_as_dez_encerradas_mais_recentes_com_a_contagem_total_no_rodape(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'as dez encerradas mais recentes, com a contagem total
        no rodapé quando há mais'; docs/interface.md, 3.10: 'as mais recentes primeiro, no máximo 10, com a contagem
        total'."""
        self.monta_encerradas(12)
        tela = candidaturas.montar_tela_candidaturas()
        empresas = [l["empresa"] for l in tela["encerradas"]["linhas"]]
        self.assertEqual(empresas, [f"Empresa {i}" for i in range(12, 2, -1)])
        self.assertIn("12", tela["encerradas"]["rodape"])
        self.assertEqual(self.metrica(tela, "Encerradas"), "12")

    def test_com_dez_encerradas_ou_menos_nao_ha_rodape(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': rodapé 'quando há mais' de dez (limite: 10 sem
        rodapé)."""
        self.monta_encerradas(10)
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual(len(tela["encerradas"]["linhas"]), 10)
        self.assertFalse(tela["encerradas"].get("rodape"))

    def test_com_onze_encerradas_aparecem_dez_e_o_rodape_diz_onze(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': limite de dez (um a mais: 11 → rodapé)."""
        self.monta_encerradas(11)
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual(len(tela["encerradas"]["linhas"]), 10)
        self.assertIn("11", tela["encerradas"]["rodape"])

    def test_painel_pela_linha_de_comando_em_json_e_em_texto(self):
        """candidaturas.py (uso): `painel [--formato widget|texto|json]`."""
        self.candidatura(1, 5)
        codigo, saida, erro = self.cli("painel", "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual(self.metrica(json.loads(saida), "Abertas"), "1")
        codigo, saida, erro = self.cli("painel", "--formato", "texto")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("Candidaturas", saida)
        self.assertIn("Empresa 1", saida)

    def test_pendentes_e_abertas_pela_linha_de_comando_saem_em_json(self):
        """candidaturas.py (uso): `pendentes` e `abertas`; 'Saída em JSON'."""
        a = self.candidatura(1, 50)
        b = self.candidatura(2, 5)
        codigo, saida, erro = self.cli("pendentes")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual([p["id"] for p in json.loads(saida)], [a])
        codigo, saida, erro = self.cli("abertas")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual({p["id"] for p in json.loads(saida)}, {a, b})


# ======================================================================================================================
# Linha de comando: preparar, enviar, resposta e encerrar (confirmações e erros)
# ======================================================================================================================
class TestLinhaDeComando(Base):
    def test_preparar_pela_linha_de_comando_nao_informar(self):
        """candidaturas.py (uso): `preparar --id ID --pdf ARQ --paginas N (--regime clt|pj --valor N | --nao-informar)`."""
        id_ = self.vaga(1)
        codigo, saida, erro = self.cli("preparar", "--id", id_, "--pdf", str(self.pdf), "--paginas", "2", "--nao-informar")
        self.assertEqual(codigo, 0, erro)
        json.loads(saida)
        vaga = armazem.ler_vaga(id_)
        self.assertEqual(vaga["estado"], "preparada")
        self.assertIsNone(vaga["pretensao_informada"])

    def test_preparar_pela_linha_de_comando_com_regime_e_valor(self):
        """candidaturas.py (uso): `--regime clt|pj --valor N`."""
        id_ = self.vaga(1)
        codigo, _, erro = self.cli("preparar", "--id", id_, "--pdf", str(self.pdf), "--paginas", "2", "--regime", "pj", "--valor", "40000")
        self.assertEqual(codigo, 0, erro)
        self.assertEqual(armazem.ler_vaga(id_)["pretensao_informada"], {"regime": "pj", "valor": 40000})

    def test_preparar_sem_decisao_da_pretensao_sai_com_erro_em_json_no_stderr_e_codigo_1(self):
        """candidaturas.py (uso): 'Erros saem em JSON, em stderr, com código 1'."""
        id_ = self.vaga(1)
        codigo, saida, erro = self.cli("preparar", "--id", id_, "--pdf", str(self.pdf), "--paginas", "2")
        self.assertEqual(codigo, 1)
        self.assertEqual(saida, "")
        self.assertIn("erro", json.loads(erro))
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_preparar_com_ajuste_inexistente_sai_com_erro_em_json_e_a_vaga_nao_muda(self):
        """candidaturas.py (uso): `[--ajuste ARQ]`; 'Erros saem em JSON, em stderr, com código 1'. Arquivo que não
        existe é erro de entrada, não falha do programa."""
        id_ = self.vaga(1)
        codigo, saida, erro = self.cli("preparar", "--id", id_, "--pdf", str(self.pdf), "--paginas", "2", "--nao-informar",
                                       "--ajuste", str(self.pdf.with_name("nao-existe.json")))
        self.assertEqual(codigo, 1)
        self.assertIn("erro", json.loads(erro))
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "candidatar")

    def test_enviar_confirma_com_as_datas_do_aviso_e_da_sugestao_de_encerrar(self):
        """docs/interface.md, 3.11: 'Envio: data, CV guardado, pretensão informada (some se não houver) e as datas do
        aviso de silêncio e da sugestão de encerrar'. Envio em 2026-12-10: aviso aos 14 dias (24/12) e sugestão aos 45
        (24/01)."""
        id_ = self.preparada(1)
        codigo, saida, erro = self.cli("enviar", "--id", id_, "--data", "2026-12-10", "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        tela = json.loads(saida)
        valores = " | ".join(l["valor"] for l in tela["linhas"])
        self.assertIn("10/12", valores)
        self.assertIn("24/12", valores)
        self.assertIn("24/01", valores)
        self.assertIn("Empresa 1", tela["titulo"])
        self.assertTrue(tela["proximo"])

    def test_a_confirmacao_do_envio_esconde_a_pretensao_quando_nao_foi_informada(self):
        """docs/interface.md, 3.11: 'pretensão informada (some se não houver)'."""
        com = self.preparada(1, regime="clt", valor=35000)
        sem = self.preparada(2, regime=None)
        _, saida_com, _ = self.cli("enviar", "--id", com, "--formato", "json")
        _, saida_sem, _ = self.cli("enviar", "--id", sem, "--formato", "json")
        rotulos_com = [l["rotulo"].lower() for l in json.loads(saida_com)["linhas"]]
        rotulos_sem = [l["rotulo"].lower() for l in json.loads(saida_sem)["linhas"]]
        self.assertTrue(any("pretensão" in r for r in rotulos_com))
        self.assertFalse(any("pretensão" in r for r in rotulos_sem))

    def test_enviar_com_data_futura_pela_linha_de_comando_sai_com_erro_e_nao_registra(self):
        """docs/estrutura-tecnica.md, 'Candidaturas e silêncio': 'A data de envio não pode ser futura'; candidaturas.py:
        'Erros saem em JSON, em stderr, com código 1'."""
        id_ = self.preparada(1)
        codigo, saida, erro = self.cli("enviar", "--id", id_, "--data", "2027-01-01", "--formato", "json")
        self.assertEqual(codigo, 1)
        self.assertEqual(saida, "")
        self.assertIn("erro", json.loads(erro))
        self.assertEqual(armazem.ler_vaga(id_)["estado"], "preparada")

    def test_a_confirmacao_da_resposta_traz_nota_e_situacao_resultante(self):
        """docs/interface.md, 3.11: 'Resposta: tipo, data, nota e a situação resultante'."""
        id_ = self.candidatura(1, 10)
        codigo, saida, erro = self.cli("resposta", "--id", id_, "--tipo", "avanco", "--nota", "Entrevista dia 10/01", "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        valores = " | ".join(l["valor"] for l in json.loads(saida)["linhas"])
        self.assertIn("Entrevista dia 10/01", valores)
        self.assertIn("20/12", valores)
        self.assertIn("Em processo", valores)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "avancou")

    def test_resposta_negativa_pela_linha_de_comando_mostra_recusada(self):
        """docs/interface.md, 3.10: 'Registrar resposta: "Recusou", "Avançou no processo"'; 3.11: situação resultante."""
        id_ = self.candidatura(1, 10)
        codigo, saida, erro = self.cli("resposta", "--id", id_, "--tipo", "negativa", "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        valores = " | ".join(l["valor"] for l in json.loads(saida)["linhas"])
        self.assertIn("Recusada", valores)

    def test_resposta_com_tipo_invalido_e_rejeitada_pela_linha_de_comando(self):
        """candidaturas.py (uso): `--tipo negativa|avanco`."""
        id_ = self.candidatura(1, 10)
        codigo, _, _ = self.cli("resposta", "--id", id_, "--tipo", "talvez")
        self.assertNotEqual(codigo, 0)
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "aberta")

    def test_encerrar_pela_linha_de_comando_confirma_e_muda_o_estado(self):
        """candidaturas.py (uso): `encerrar --id ID [--data D]`; docs/interface.md, 3.10: 'Encerrar como sem retorno'."""
        id_ = self.candidatura(1, 50)
        codigo, saida, erro = self.cli("encerrar", "--id", id_, "--formato", "json")
        self.assertEqual(codigo, 0, erro)
        self.assertIn("Empresa 1", json.loads(saida)["titulo"])
        self.assertEqual(armazem.ler_candidatura(id_)["estado"], "sem_retorno")

    def test_encerrar_candidatura_inexistente_sai_com_erro_em_json_e_codigo_1(self):
        """candidaturas.py (uso): 'Erros saem em JSON, em stderr, com código 1'."""
        codigo, saida, erro = self.cli("encerrar", "--id", "linkedin-999", "--formato", "json")
        self.assertEqual(codigo, 1)
        self.assertEqual(saida, "")
        self.assertIn("erro", json.loads(erro))

    def test_ciclo_completo_preparar_enviar_responder_e_encerrar_pelo_painel(self):
        """plano-de-produto.md, fases 4 a 6: preparar, enviar, acompanhar e encerrar; o painel acompanha cada passo."""
        id_ = self.vaga(1)
        self.cli("preparar", "--id", id_, "--pdf", str(self.pdf), "--paginas", "2", "--regime", "clt", "--valor", "35000")
        self.assertIsNone(candidaturas.montar_tela_candidaturas())
        self.cli("enviar", "--id", id_, "--data", "2026-11-01", "--formato", "json")
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual((self.metrica(tela, "Abertas"), self.metrica(tela, "Pedem atenção")), ("1", "1"))
        self.assertEqual(self.linha(tela, "Empresa 1")["dias"], 49)
        self.cli("encerrar", "--id", id_, "--formato", "json")
        tela = candidaturas.montar_tela_candidaturas()
        self.assertEqual((self.metrica(tela, "Abertas"), self.metrica(tela, "Encerradas")), ("0", "1"))
        self.assertEqual(candidaturas.abertas(), [])
        self.assertEqual(candidaturas.pendentes_de_encerramento(), [])


if __name__ == "__main__":
    unittest.main()
