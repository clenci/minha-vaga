import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import estados  # noqa: E402


class TestArmazem(apoio.BaseDados):
    def test_iniciar_cria_a_configuracao_padrao_uma_vez(self):
        self.assertTrue(armazem.iniciar())
        self.assertFalse(armazem.iniciar())
        config = armazem.ler_config()
        self.assertEqual(config["expiracao_dias"], 5)
        self.assertEqual(config["versao_formato"], 1)

    def test_sem_dados_a_configuracao_e_a_padrao(self):
        self.assertFalse(armazem.existe_dados())
        self.assertEqual(armazem.ler_config()["idioma"], "pt-BR")

    def test_dado_invalido_e_recusado_sem_gravar_nada(self):
        v = apoio.vaga(estado="inexistente")
        with self.assertRaises(armazem.ErroDados) as ctx:
            armazem.gravar_vaga(v)
        mensagem = str(ctx.exception)
        self.assertIn("dados/vagas/linkedin-1.json", mensagem)
        self.assertIn("$.estado", mensagem)
        self.assertIn("nada foi gravado", mensagem)
        self.assertFalse(armazem.caminho("vagas", "linkedin-1.json").exists())

    def test_dado_invalido_nao_substitui_o_arquivo_existente(self):
        armazem.gravar_vaga(apoio.vaga())
        with self.assertRaises(armazem.ErroDados):
            armazem.gravar_vaga(apoio.vaga(estado="inexistente"))
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")

    def test_escrita_atomica_nao_deixa_temporarios(self):
        armazem.gravar_vaga(apoio.vaga())
        armazem.gravar_vaga(apoio.vaga(titulo="Outro"))
        restos = [p.name for p in armazem.caminho("vagas").iterdir()]
        self.assertEqual(restos, ["linkedin-1.json"])
        self.assertEqual(armazem.ler_vaga("linkedin-1")["titulo"], "Outro")

    def test_versao_do_formato_e_gravada(self):
        v = apoio.vaga()
        del v["versao_formato"]
        self.assertEqual(armazem.gravar_vaga(v)["versao_formato"], 1)

    def test_json_corrompido_diz_o_arquivo(self):
        arquivo = armazem.caminho("vagas", "linkedin-9.json")
        arquivo.parent.mkdir(parents=True)
        arquivo.write_text("{ nao e json", encoding="utf-8")
        with self.assertRaises(armazem.ErroDados) as ctx:
            armazem.ler_vaga("linkedin-9")
        self.assertIn("dados/vagas/linkedin-9.json", str(ctx.exception))

    def test_alvos_vagas_e_candidaturas_sao_listados(self):
        armazem.gravar_alvo(apoio.alvo())
        armazem.gravar_alvo(apoio.alvo("Arquitetura", ativo=False))
        armazem.gravar_vaga(apoio.vaga("linkedin-1"))
        armazem.gravar_vaga(apoio.vaga("gupy-2"))
        armazem.gravar_candidatura(apoio.candidatura("linkedin-1"))
        self.assertEqual(len(armazem.listar_alvos()), 2)
        self.assertEqual([a["nome"] for a in armazem.listar_alvos(apenas_ativos=True)], ["Liderança de engenharia"])
        self.assertEqual(len(armazem.listar_vagas()), 2)
        self.assertEqual(len(armazem.listar_candidaturas()), 1)

    def test_eventos_sao_acrescentados_e_filtrados_por_id(self):
        armazem.anexar_evento("captura", "vaga", "linkedin-1", None, "nova")
        armazem.anexar_evento("busca", "sistema", "busca-1", None, None, "4 fontes")
        self.assertEqual(len(armazem.ler_eventos()), 2)
        self.assertEqual([e["id"] for e in armazem.ler_eventos("linkedin-1")], ["linkedin-1"])
        self.assertEqual(armazem.ler_eventos()[0]["ts"], "2026-12-20T12:00:00Z")

    def test_evento_invalido_e_recusado(self):
        with self.assertRaises(armazem.ErroDados):
            armazem.anexar_evento("inventado", "vaga", "linkedin-1", None, "nova")
        self.assertEqual(armazem.ler_eventos(), [])

    def test_preferencias_comecam_vazias(self):
        self.assertEqual(armazem.ler_preferencias()["regras"], [])


class TestTransicoes(apoio.BaseDados):
    def test_tabela_da_vaga(self):
        for de, para in [("nova", "avaliada"), ("nova", "filtrada"), ("avaliada", "candidatar"), ("avaliada", "descartada"),
                         ("avaliada", "expirada"), ("candidatar", "preparada"), ("preparada", "enviada")]:
            estados.exigir_transicao("vaga", de, para)

    def test_transicao_fora_da_tabela_e_recusada(self):
        for de, para in [("nova", "enviada"), ("avaliada", "enviada"), ("filtrada", "avaliada"), ("descartada", "candidatar"),
                         ("expirada", "avaliada"), ("enviada", "preparada"), ("candidatar", "descartada")]:
            with self.assertRaises(estados.ErroTransicao, msg=f"{de}->{para}"):
                estados.exigir_transicao("vaga", de, para)

    def test_estados_finais_nao_tem_saida(self):
        for final in ("filtrada", "descartada", "expirada", "enviada"):
            self.assertEqual(estados.TRANSICOES["vaga"][final], set())
        for final in ("recusada", "sem_retorno"):
            self.assertEqual(estados.TRANSICOES["candidatura"][final], set())

    def test_tabela_da_candidatura(self):
        for para in ("avancou", "recusada", "sem_retorno"):
            estados.exigir_transicao("candidatura", "aberta", para)
        estados.exigir_transicao("candidatura", "avancou", "sem_retorno")
        with self.assertRaises(estados.ErroTransicao):
            estados.exigir_transicao("candidatura", "recusada", "aberta")

    def test_avanco_repetido_so_com_permissao(self):
        with self.assertRaises(estados.ErroTransicao):
            estados.exigir_transicao("candidatura", "avancou", "avancou")
        estados.exigir_transicao("candidatura", "avancou", "avancou", repetir=True)

    def test_mensagem_diz_o_estado_e_as_saidas(self):
        with self.assertRaises(estados.ErroTransicao) as ctx:
            estados.exigir_transicao("vaga", "avaliada", "enviada")
        self.assertIn("'avaliada'", str(ctx.exception))
        self.assertIn("candidatar", str(ctx.exception))

    def test_toda_mudanca_grava_o_evento(self):
        armazem.gravar_vaga(apoio.vaga(estado="avaliada", avaliada_em="2026-12-18"))
        estados.mudar_vaga("linkedin-1", "descartada", {"decidida_em": "2026-12-20", "motivo_descarte": "fora_do_que_busco"})
        vaga = armazem.ler_vaga("linkedin-1")
        self.assertEqual(vaga["estado"], "descartada")
        self.assertEqual(vaga["motivo_descarte"], "fora_do_que_busco")
        evento = armazem.ler_eventos("linkedin-1")[-1]
        self.assertEqual((evento["tipo"], evento["de"], evento["para"], evento["entidade"]), ("decisao", "avaliada", "descartada", "vaga"))
        self.assertEqual(evento["antes"]["estado"], "avaliada")
        self.assertIsNone(evento["antes"]["motivo_descarte"])

    def test_mudanca_recusada_nao_grava_nem_registra(self):
        armazem.gravar_vaga(apoio.vaga(estado="nova"))
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar_vaga("linkedin-1", "enviada")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "nova")
        self.assertEqual(armazem.ler_eventos(), [])

    def test_vaga_inexistente(self):
        with self.assertRaises(estados.ErroTransicao):
            estados.mudar_vaga("linkedin-9", "avaliada")


class TestCorrecao(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_vaga(apoio.vaga(estado="avaliada", avaliada_em="2026-12-18"))
        armazem.anexar_evento("avaliacao", "vaga", "linkedin-1", "nova", "avaliada", None, {"estado": "nova"})

    def test_correcao_restaura_estado_e_campos(self):
        estados.mudar_vaga("linkedin-1", "descartada", {"decidida_em": "2026-12-20", "motivo_descarte": "nivel_ou_escopo"})
        resultado = estados.corrigir("linkedin-1")
        vaga = armazem.ler_vaga("linkedin-1")
        self.assertEqual(vaga["estado"], "avaliada")
        self.assertIsNone(vaga["decidida_em"])
        self.assertIsNone(vaga["motivo_descarte"])
        self.assertEqual((resultado["desfeito"], resultado["de"], resultado["para"]), ("decisao", "descartada", "avaliada"))

    def test_correcao_e_um_evento_a_mais_e_nada_se_apaga(self):
        estados.mudar_vaga("linkedin-1", "candidatar", {"decidida_em": "2026-12-20"})
        antes = armazem.ler_eventos("linkedin-1")
        estados.corrigir("linkedin-1")
        depois = armazem.ler_eventos("linkedin-1")
        self.assertEqual(depois[:len(antes)], antes)
        self.assertEqual(len(depois), len(antes) + 1)
        self.assertEqual(depois[-1]["tipo"], "correcao")
        self.assertEqual((depois[-1]["de"], depois[-1]["para"]), ("candidatar", "avaliada"))

    def test_so_uma_correcao_seguida(self):
        estados.mudar_vaga("linkedin-1", "candidatar", {"decidida_em": "2026-12-20"})
        estados.corrigir("linkedin-1")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-1")

    def test_nova_mudanca_depois_da_correcao_pode_ser_corrigida(self):
        estados.mudar_vaga("linkedin-1", "descartada", {"decidida_em": "2026-12-20", "motivo_descarte": "fora_do_que_busco"})
        estados.corrigir("linkedin-1")
        estados.mudar_vaga("linkedin-1", "candidatar", {"decidida_em": "2026-12-20"})
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "avaliada")
        self.assertEqual(len(armazem.ler_eventos("linkedin-1")), 5)

    def test_captura_nao_pode_ser_desfeita(self):
        armazem.gravar_vaga(apoio.vaga("gupy-2"))
        armazem.anexar_evento("captura", "vaga", "gupy-2", None, "nova")
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("gupy-2")

    def test_sem_registro(self):
        with self.assertRaises(estados.ErroTransicao):
            estados.corrigir("linkedin-99")

    def test_correcao_do_envio_guarda_a_candidatura_de_lado(self):
        estados.mudar_vaga("linkedin-1", "candidatar", {"decidida_em": "2026-12-20"})
        estados.mudar_vaga("linkedin-1", "preparada")
        armazem.gravar_candidatura(apoio.candidatura())
        estados.mudar_vaga("linkedin-1", "enviada", criou=["candidatura"])
        estados.corrigir("linkedin-1")
        self.assertEqual(armazem.ler_vaga("linkedin-1")["estado"], "preparada")
        self.assertIsNone(armazem.ler_candidatura("linkedin-1"))
        guardada = list(armazem.caminho("candidaturas-corrigidas").iterdir())
        self.assertEqual(len(guardada), 1)
        self.assertTrue((guardada[0] / "registro.json").is_file())

    def test_correcao_de_resposta_restaura_a_candidatura(self):
        armazem.gravar_candidatura(apoio.candidatura())
        resposta = {"data": "2026-12-20", "tipo": "negativa", "nota": None}
        estados.mudar_candidatura("linkedin-1", "recusada", {"respostas": [resposta], "encerrada_em": "2026-12-20", "motivo_encerramento": "recusada"})
        estados.corrigir("linkedin-1")
        c = armazem.ler_candidatura("linkedin-1")
        self.assertEqual((c["estado"], c["respostas"], c["encerrada_em"]), ("aberta", [], None))


class TestLinhaDeComando(apoio.BaseDados):
    def test_iniciar_e_eventos(self):
        import io
        from contextlib import redirect_stdout
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(armazem.main(["iniciar"]), 0)
        self.assertTrue(json.loads(saida.getvalue())["criado"])

    def test_limpar_brutos_apaga_so_os_textos_da_execucao(self):
        import io
        from contextlib import redirect_stdout
        armazem.gravar_vaga(apoio.vaga())
        pasta = armazem.pasta_brutos()
        (pasta / "linkedin").mkdir(parents=True)
        (pasta / "a.txt").write_text("x", encoding="utf-8")
        (pasta / "linkedin" / "b.txt").write_text("y", encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(armazem.main(["limpar-brutos"]), 0)
        self.assertEqual(json.loads(saida.getvalue()), {"apagados": 2})
        self.assertEqual([p for p in pasta.rglob("*") if p.is_file()], [])
        self.assertEqual(len(armazem.listar_vagas()), 1)
        self.assertEqual(armazem.limpar_brutos(), 0)

    def test_limpar_brutos_sem_a_pasta_nao_falha(self):
        self.assertEqual(armazem.limpar_brutos(), 0)


if __name__ == "__main__":
    unittest.main()
