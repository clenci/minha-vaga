import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import estados  # noqa: E402
import fila  # noqa: E402
import renderizar  # noqa: E402

PASTA_TELAS = Path(__file__).resolve().parent / "telas"


def fixture(tela):
    return json.loads((PASTA_TELAS / tela / "entrada.json").read_text(encoding="utf-8"))


def avaliada(id_, nota, avaliada_em="2026-12-18", **mudancas):
    dados = {"estado": "avaliada", "lida_em": "2026-12-17", "avaliada_em": avaliada_em, "alvo": "Liderança de engenharia",
             "avaliacao": apoio.avaliacao(nota), **mudancas}
    return apoio.vaga(id_, **dados)


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_alvo(apoio.alvo())
        armazem.gravar_alvo(apoio.alvo("Arquitetura"))


class TestOrdemELotes(Base):
    def test_maior_nota_primeiro_e_empate_pela_mais_antiga(self):
        for id_, nota, data in (("a-1", 4, "2026-12-18"), ("a-2", 5, "2026-12-19"), ("a-3", 4, "2026-12-15"), ("a-4", 5, "2026-12-10")):
            armazem.gravar_vaga(avaliada(id_, nota, data))
        self.assertEqual([v["id"] for v in fila.fila()], ["a-4", "a-2", "a-3", "a-1"])

    def test_so_vagas_avaliadas_entram_na_fila(self):
        armazem.gravar_vaga(avaliada("a-1", 4))
        armazem.gravar_vaga(apoio.vaga("a-2", estado="nova"))
        armazem.gravar_vaga(avaliada("a-3", 4, estado="candidatar"))
        self.assertEqual([v["id"] for v in fila.fila()], ["a-1"])

    def test_lotes_de_quatro(self):
        for n in range(9):
            armazem.gravar_vaga(avaliada(f"a-{n}", 3, f"2026-12-{10 + n:02d}"))
        self.assertEqual(fila.total_de_lotes(), 3)
        self.assertEqual([len(fila.lote(k)) for k in (1, 2, 3, 4)], [4, 4, 1, 0])

    def test_dias_na_fila(self):
        v = avaliada("a-1", 3, "2026-12-15")
        self.assertEqual(fila.dias_na_fila(v), 5)


class TestAvaliacao(Base):
    def setUp(self):
        super().setUp()
        armazem.gravar_vaga(apoio.vaga("a-1", lida_em="2026-12-19"))

    def test_registra_a_avaliacao_e_a_entrada_na_fila(self):
        v = fila.registrar_avaliacao("a-1", "Arquitetura", apoio.avaliacao(5))
        self.assertEqual((v["estado"], v["alvo"], v["avaliada_em"]), ("avaliada", "Arquitetura", "2026-12-20"))
        self.assertEqual(armazem.ler_eventos("a-1")[-1]["tipo"], "avaliacao")

    def test_vaga_nao_lida_nao_pode_ser_avaliada(self):
        armazem.gravar_vaga(apoio.vaga("a-2"))
        with self.assertRaises(fila.ErroFila):
            fila.registrar_avaliacao("a-2", "Arquitetura", apoio.avaliacao())

    def test_alvo_inexistente_ou_inativo(self):
        armazem.gravar_alvo(apoio.alvo("Inativo", ativo=False))
        for nome in ("Nenhum", "Inativo"):
            with self.assertRaises(fila.ErroFila):
                fila.registrar_avaliacao("a-1", nome, apoio.avaliacao())

    def test_salario_so_quando_a_vaga_informa(self):
        av = apoio.avaliacao(fatores={"modalidade": "Remoto", "nivel": "Compatível", "encaixe": "Alto", "salario": "R$ 30 mil"})
        with self.assertRaises(fila.ErroFila):
            fila.registrar_avaliacao("a-1", "Arquitetura", av)
        armazem.gravar_vaga(apoio.vaga("a-3", lida_em="2026-12-19", salario="R$ 30 mil"))
        fila.registrar_avaliacao("a-3", "Arquitetura", av)

    def test_avaliacao_fora_do_schema_e_recusada_sem_gravar(self):
        for ruim in (apoio.avaliacao(6), apoio.avaliacao(lacunas=[{"vaga_pede": "x", "seu_registro": "y"}] * 4)):
            with self.assertRaises(armazem.ErroDados):
                fila.registrar_avaliacao("a-1", "Arquitetura", ruim)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")


class TestDecisao(Base):
    def setUp(self):
        super().setUp()
        armazem.gravar_vaga(avaliada("a-1", 5))
        armazem.gravar_vaga(avaliada("a-2", 4))

    def test_candidatar(self):
        v = fila.decidir("a-1", "candidatar")
        self.assertEqual((v["estado"], v["decidida_em"]), ("candidatar", "2026-12-20"))

    def test_candidatar_trocando_o_alvo(self):
        self.assertEqual(fila.decidir("a-1", "candidatar", alvo="Arquitetura")["alvo"], "Arquitetura")

    def test_trocar_para_alvo_inexistente_nao_decide(self):
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-1", "candidatar", alvo="Nenhum")
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")

    def test_descartar_com_motivo_e_nota(self):
        v = fila.decidir("a-1", "descartar", "nivel_ou_escopo", "escopo pequeno")
        self.assertEqual((v["estado"], v["motivo_descarte"], v["motivo_descarte_nota"]), ("descartada", "nivel_ou_escopo", "escopo pequeno"))

    def test_descartar_exige_um_dos_quatro_motivos(self):
        for motivo in (None, "porque sim"):
            with self.assertRaises(fila.ErroFila):
                fila.decidir("a-1", "descartar", motivo)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")

    def test_so_decide_o_que_esta_na_fila(self):
        fila.decidir("a-1", "candidatar")
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-1", "descartar", "fora_do_que_busco")

    def test_decisao_desconhecida(self):
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-1", "guardar")

    def test_falha_de_uma_decisao_nao_cancela_as_outras(self):
        r = fila.decidir_lote([{"id": "a-1", "decisao": "candidatar"}, {"id": "a-9", "decisao": "candidatar"},
                               {"id": "a-2", "decisao": "descartar", "motivo": "fora_do_que_busco"}, {"decisao": "candidatar"}])
        self.assertEqual([d["id"] for d in r["decididas"]], ["a-1", "a-2"])
        self.assertEqual(len(r["erros"]), 2)

    def test_decisao_e_corrigivel(self):
        fila.decidir("a-1", "descartar", "fora_do_que_busco")
        estados.corrigir("a-1")
        v = armazem.ler_vaga("a-1")
        self.assertEqual((v["estado"], v["motivo_descarte"], v["decidida_em"]), ("avaliada", None, None))


class TestExpiracao(Base):
    def test_o_prazo_padrao_e_de_cinco_dias(self):
        armazem.gravar_config(apoio.config())
        self.assertEqual(armazem.ler_config()["expiracao_dias"], 5)

    def test_passou_do_prazo_expira_e_o_ultimo_dia_ainda_vale(self):
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-12-15"))  # 5 dias: ainda vale
        armazem.gravar_vaga(avaliada("a-2", 4, "2026-12-14"))  # 6 dias: expira
        expiradas = fila.expirar()
        self.assertEqual([e["id"] for e in expiradas], ["a-2"])
        self.assertEqual(expiradas[0]["dias"], 6)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")
        v = armazem.ler_vaga("a-2")
        self.assertEqual(v["estado"], "expirada")
        self.assertIn("5 dias", v["motivo"])
        self.assertEqual(armazem.ler_eventos("a-2")[-1]["tipo"], "expiracao")

    def test_o_prazo_vem_da_configuracao(self):
        armazem.gravar_config(apoio.config(expiracao_dias=45))
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-11-10"))
        self.assertEqual(fila.expirar(), [])
        armazem.gravar_config(apoio.config(expiracao_dias=10))
        self.assertEqual([e["id"] for e in fila.expirar()], ["a-1"])

    def test_nao_ha_aviso_antes_de_expirar(self):
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-12-16"))
        self.assertEqual(fila.expirar(), [])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")

    def test_so_a_fila_expira(self):
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-11-01", estado="candidatar"))
        armazem.gravar_vaga(avaliada("a-2", 4, "2026-11-01", estado="preparada"))
        self.assertEqual(fila.expirar(), [])

    def test_vaga_expirada_continua_guardada_e_expirar_de_novo_nao_repete(self):
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-12-01"))
        fila.expirar()
        self.assertEqual(fila.expirar(), [])
        self.assertIsNotNone(armazem.ler_vaga("a-1"))

    def test_expiracao_e_corrigivel(self):
        armazem.gravar_vaga(avaliada("a-1", 4, "2026-12-01"))
        fila.expirar()
        estados.corrigir("a-1")
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")


def _vagas_do_lote_aprovado():
    """As quatro vagas da amostra aprovada da tela de lote, mais cinco de nota 1 para formar 3 lotes."""
    ia = {"modalidade": "Híbrido, 2 dias", "nivel": "Compatível", "encaixe": "Alto"}
    vagas = [
        avaliada("linkedin-4482151173", 5, "2026-12-18", titulo="Head de Engenharia", empresa="Empresa A", fonte="linkedin", publicada="2026-12-18",
                 candidaturas_na_fonte=32, url="https://www.linkedin.com/jobs/view/4482151173"),
        avaliada("gupy-2231", 4, "2026-12-18", titulo="Gerente de Plataforma", empresa="Empresa B", fonte="gupy", publicada="2026-12-15",
                 salario="R$ 30 mil a R$ 38 mil", url="https://portal.gupy.io/vagas/2231"),
        avaliada("catho-9981", 3, "2026-12-18", titulo="Arquiteto Principal", empresa="Empresa C", fonte="catho",
                 url="https://www.catho.com.br/vagas/arquiteto-principal/9981", alvo="Arquitetura"),
        avaliada("indeed-ab12cd34", 2, "2026-12-18", titulo="Líder de Dados", empresa="Empresa D", fonte="indeed", publicada="2026-12-10",
                 candidaturas_na_fonte=1, url="https://br.indeed.com/viewjob?jk=ab12cd34"),
    ]
    vagas[0]["avaliacao"] = apoio.avaliacao(5, resumo="Liderar seis times de engenharia de uma plataforma de pagamentos em expansão.", fatores=ia,
        encaixa=["Liderança de times grandes, como no seu registro.", "Termos do seu alvo presentes: plataforma e modernização.", "Porte grande, o que você prefere."],
        lacunas=[{"vaga_pede": "experiência em pagamentos instantâneos", "seu_registro": "crédito e meios de pagamento, sem pagamentos instantâneos"}],
        atencao=[], leitura="Vale candidatar. O escopo bate com o seu alvo, e a lacuna é de domínio, não de capacidade.")
    vagas[1]["avaliacao"] = apoio.avaliacao(4, resumo="Gerenciar a plataforma interna de desenvolvimento de uma empresa de varejo.",
        fatores={"modalidade": "Remoto", "nivel": "Compatível", "encaixe": "Médio", "salario": "R$ 30 mil a R$ 38 mil"},
        encaixa=["Modalidade remota, como você prefere."], lacunas=[], atencao=["A descrição não cita o tamanho do time."],
        leitura="Boa opção, com escopo um pouco menor que o do seu último cargo.")
    vagas[2]["avaliacao"] = apoio.avaliacao(3, resumo="Definir a arquitetura de referência de um banco digital.",
        fatores={"modalidade": "Não informada", "nivel": "Compatível", "encaixe": "Médio"}, encaixa=[],
        lacunas=[{"vaga_pede": "certificação AWS", "seu_registro": "nenhuma certificação"},
                 {"vaga_pede": "5 anos com arquitetura orientada a eventos", "seu_registro": "3 anos"}],
        atencao=["A descrição não informa a modalidade nem o local."], leitura="Confirme a modalidade antes de preparar o CV.")
    vagas[3]["avaliacao"] = apoio.avaliacao(2, resumo="Liderar um time pequeno de engenharia de dados em uma consultoria.",
        fatores={"modalidade": "Remoto", "nivel": "Abaixo do seu", "encaixe": "Baixo"}, encaixa=[], lacunas=[],
        atencao=["O escopo é de coordenação de um time de 4 pessoas."], leitura="")
    extras = [avaliada(f"extra-{n}", 1, "2026-12-18") for n in range(4)]
    return vagas + extras


class TestTelaDoLote(Base):
    def test_tela_igual_a_amostra_aprovada(self):
        for v in _vagas_do_lote_aprovado():
            armazem.gravar_vaga(v)
        self.assertEqual(fila.montar_tela_lote(1), fixture("lote"))

    def test_tela_passa_no_schema_e_renderiza(self):
        for v in _vagas_do_lote_aprovado():
            armazem.gravar_vaga(v)
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("lote", fila.montar_tela_lote(1), formato, "pt-BR"))

    def test_campos_sem_conteudo_somem(self):
        armazem.gravar_vaga(avaliada("a-1", 4, publicada="há 2 dias", url=None))
        card = fila.montar_tela_lote(1)["vagas"][0]
        for ausente in ("publicada", "candidaturas_na_fonte", "encaixa", "lacunas", "atencao", "url"):
            if ausente != "encaixa":
                self.assertNotIn(ausente, card)
        self.assertEqual([f["rotulo"] for f in card["fatores"]], ["Modalidade", "Nível", "Encaixe"])

    def test_lote_inexistente(self):
        with self.assertRaises(fila.ErroFila):
            fila.montar_tela_lote(1)

    def test_papel_da_nota(self):
        from telas import papel_da_nota
        self.assertEqual([papel_da_nota(n) for n in (5, 4, 3, 2, 1)], ["ok", "ok", "atencao", "erro", "erro"])


class TestConfirmacaoDoLote(Base):
    def setUp(self):
        super().setUp()
        for n, nota in enumerate((5, 4, 3, 2, 1), 1):
            armazem.gravar_vaga(avaliada(f"a-{n}", nota, titulo=f"Cargo {n}", empresa=f"Empresa {n}"))

    def confirmar(self, decisoes):
        return fila.montar_tela_confirmacao_lote(fila.decidir_lote(decisoes))

    def test_candidatar_e_descartar(self):
        t = self.confirmar([{"id": "a-1", "decisao": "candidatar"}, {"id": "a-2", "decisao": "candidatar"},
                            {"id": "a-4", "decisao": "descartar", "motivo": "fora_do_que_busco"}])
        self.assertEqual(t["titulo"], "Decisões do lote: 2 a candidatar, 1 descartada")
        self.assertEqual([l["rotulo"] for l in t["linhas"]], ["A candidatar", "Descartadas", "Na fila"])
        self.assertEqual(t["linhas"][0]["valor"], "Cargo 1 · Empresa 1; Cargo 2 · Empresa 2")
        self.assertEqual(t["linhas"][1]["valor"], "Cargo 4 · Empresa 4 (fora do que busco)")
        self.assertEqual(t["linhas"][2]["valor"], "2 vagas")
        self.assertEqual(t["proximo"], "preparar o CV da Empresa 1.")

    def test_linha_de_tipo_sem_decisao_some(self):
        t = self.confirmar([{"id": "a-5", "decisao": "descartar", "motivo": "local_ou_modalidade"}])
        self.assertEqual([l["rotulo"] for l in t["linhas"]], ["Descartadas", "Na fila"])
        self.assertEqual(t["proximo"], "decidir o próximo lote.")

    def test_sem_mais_vagas_na_fila_o_proximo_e_buscar(self):
        t = self.confirmar([{"id": f"a-{n}", "decisao": "descartar", "motivo": "nivel_ou_escopo"} for n in range(1, 6)])
        self.assertEqual(t["linhas"][-1]["valor"], "0 vagas")
        self.assertEqual(t["proximo"], "buscar vagas novas.")

    def test_passa_no_schema_e_renderiza(self):
        t = self.confirmar([{"id": "a-1", "decisao": "candidatar"}])
        for formato in ("widget", "texto"):
            self.assertTrue(renderizar.renderizar("confirmacao", t, formato, "pt-BR"))


class TestAvaliarLote(Base):
    def setUp(self):
        super().setUp()
        for n in (1, 2, 3):
            armazem.gravar_vaga(apoio.vaga(f"a-{n}", lida_em="2026-12-19"))

    def gravar(self, nome, conteudo):
        arquivo = armazem.caminho("brutos", nome)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(conteudo), encoding="utf-8")
        return armazem._relativo(arquivo)

    def test_registra_cada_vaga_e_uma_falha_nao_cancela_as_outras(self):
        resposta = [{"id": "a-1", "alvo": "Arquitetura", "nota": 5, "arquivo": self.gravar("avaliacao-a-1.json", apoio.avaliacao(5))},
                    {"id": "a-2", "erro": "a descrição está vazia"},
                    {"id": "a-3", "alvo": "Arquitetura", "nota": 4, "arquivo": "dados/brutos/avaliacao-a-3.json"}]
        r = fila.avaliar_lote(resposta)
        self.assertEqual(r["registradas"], [{"id": "a-1", "estado": "avaliada", "nota": 5, "alvo": "Arquitetura"}])
        self.assertEqual([e["id"] for e in r["erros"]], ["a-2", "a-3"])
        self.assertIn("a descrição está vazia", r["erros"][0]["erro"])
        self.assertEqual(armazem.ler_vaga("a-3")["estado"], "nova")

    def test_avaliacao_fora_do_formato_nao_grava(self):
        ruim = apoio.avaliacao(5)
        ruim["nota"] = 9
        r = fila.avaliar_lote([{"id": "a-1", "alvo": "Arquitetura", "arquivo": self.gravar("avaliacao-a-1.json", ruim)}])
        self.assertEqual((r["registradas"], len(r["erros"])), ([], 1))
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")

    def test_resposta_incompleta_e_apontada(self):
        r = fila.avaliar_lote([{"id": "a-1"}])
        self.assertIn("resposta incompleta", r["erros"][0]["erro"])

    def test_ids_do_lote_seguem_a_ordem_da_tela(self):
        armazem.gravar_vaga(avaliada("b-1", 3))
        armazem.gravar_vaga(avaliada("b-2", 5))
        self.assertEqual(fila.ids_do_lote(1), {"numero": 1, "total_de_lotes": 1, "ids": ["b-2", "b-1"]})
        self.assertEqual(fila.ids_do_lote(2)["ids"], [])


class TestLinhaDeComando(Base):
    def rodar(self, *args):
        saida = io.StringIO()
        with redirect_stdout(saida):
            codigo = fila.main(list(args))
        return codigo, saida.getvalue()

    def test_avaliar_lote_decidir_expirar(self):
        armazem.gravar_vaga(apoio.vaga("a-1", lida_em="2026-12-19"))
        arquivo = Path(self.pasta) / "avaliacao.json"
        arquivo.write_text(json.dumps(apoio.avaliacao(5)), encoding="utf-8")
        codigo, saida = self.rodar("avaliar", "--id", "a-1", "--alvo", "Arquitetura", "--avaliacao", str(arquivo))
        self.assertEqual((codigo, json.loads(saida)["estado"]), (0, "avaliada"))
        codigo, saida = self.rodar("lote", "--formato", "texto")
        self.assertIn("Lote 1 de 1 · 1 vaga", saida)
        decisoes = Path(self.pasta) / "decisoes.json"
        decisoes.write_text(json.dumps([{"id": "a-1", "decisao": "candidatar"}]), encoding="utf-8")
        codigo, saida = self.rodar("decidir", "--decisoes", str(decisoes), "--formato", "texto")
        self.assertIn("Decisões do lote: 1 a candidatar", saida)
        self.assertEqual(self.rodar("expirar")[1].strip(), "[]")


if __name__ == "__main__":
    unittest.main()
