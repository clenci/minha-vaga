import copy
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import captura  # noqa: E402
import estados  # noqa: E402
import fontes  # noqa: E402
import preferencias  # noqa: E402

CANDIDATA = {"id_fonte": "4482151173", "titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP",
             "url": "https://www.linkedin.com/jobs/view/4482151173"}


def busca(candidatas=None, resultado="completo", **m):
    d = {"fonte": "linkedin", "resultado": resultado, "candidatas": candidatas if candidatas is not None else [CANDIDATA], "vistas": 25, "erros": []}
    d.update(m)
    return d


def leitura(estado="ok", **meta):
    d = {"fonte": "linkedin", "id_fonte": "4482151173", "estado": estado}
    if estado in ("ok", "incompleta"):
        d["metadados"] = {"modalidade": "hibrido", "dias_presenciais": 2, "local": "São Paulo, SP", "publicada": "há 2 semanas", "salario": None,
                          "candidaturas_na_fonte": 32, **meta}
    return d


class Base(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.gravar_config(apoio.config())
        armazem.gravar_alvo(apoio.alvo())

    def descricao(self, id_="linkedin-4482151173", texto="Responsabilidades e requisitos da vaga."):
        arquivo = armazem.caminho("vagas", id_ + ".md")
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")


class TestBusca(Base):
    def test_candidatas_viram_vagas_novas_e_a_fonte_fica_ok(self):
        r = captura.receber_busca(busca())
        self.assertEqual((r["novas"], r["resultado"], r["estado_da_fonte"]), (["linkedin-4482151173"], "completo", "ok"))
        self.assertEqual(armazem.ler_vaga("linkedin-4482151173")["estado"], "nova")
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "ok")

    def test_repetir_a_busca_nao_duplica(self):
        captura.receber_busca(busca())
        r = captura.receber_busca(busca())
        self.assertEqual((r["novas"], r["ja_vistas"]), ([], 1))

    def test_mesma_vaga_em_outra_fonte_e_duplicada(self):
        captura.receber_busca(busca())
        outra = {"fonte": "gupy", "resultado": "completo", "vistas": 3, "erros": [],
                 "candidatas": [{"id_fonte": "991", "titulo": "Head de Engenharia", "empresa": "Empresa A S.A.", "local": None, "url": None}]}
        r = captura.receber_busca(outra)
        self.assertEqual((r["novas"], len(r["duplicadas"])), ([], 1))

    def test_filtro_da_captura_vale_para_o_que_chega_da_fonte(self):
        preferencias.adicionar("excluir_empresa", "Empresa A")
        r = captura.receber_busca(busca())
        self.assertEqual((r["novas"], len(r["filtradas"])), ([], 1))
        self.assertEqual(armazem.ler_vaga("linkedin-4482151173")["estado"], "filtrada")

    def test_bloqueio_guarda_o_que_ja_veio_e_marca_so_aquela_fonte(self):
        r = captura.receber_busca(busca(resultado="bloqueio", bloqueio="verificacao", erros=["verificação de segurança na consulta 2"]))
        self.assertEqual((r["estado_da_fonte"], r["novas"]), ("verificacao", ["linkedin-4482151173"]))
        e = fontes.estado_de("linkedin")
        self.assertEqual((e["estado"], e["detalhe"]), ("verificacao", "verificação de segurança na consulta 2"))
        self.assertIsNone(fontes.estado_de("gupy"))

    def test_resposta_fora_do_contrato_nao_grava_nada(self):
        with self.assertRaises(captura.ErroDados):
            captura.receber_busca(busca(vistas=-1))
        with self.assertRaises(captura.ErroDados):
            captura.receber_busca(busca(resultado="bloqueio"))
        self.assertEqual(armazem.listar_vagas(), [])
        self.assertEqual(armazem.ler_fontes_estado()["fontes"], [])

    def test_fonte_fora_do_catalogo(self):
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_busca(busca(fonte="monster"))

    def test_alvo_informado_e_usado_no_lugar_dos_ativos(self):
        armazem.gravar_alvo(apoio.alvo("Arquitetura", exclusoes={"empresas": ["Empresa A"]}))
        armazem.gravar_alvo(apoio.alvo("Liderança de engenharia", exclusoes={"empresas": ["Empresa A"]}))
        self.assertEqual(captura.receber_busca(busca(), ["Arquitetura"])["novas"], [])
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_busca(busca(candidatas=[{**CANDIDATA, "id_fonte": "2"}]), ["Inexistente"])


class TestLeitura(Base):
    ID = "linkedin-4482151173"

    def setUp(self):
        super().setUp()
        captura.receber_busca(busca())

    def test_entrada_da_leitura_aponta_para_o_arquivo_da_descricao(self):
        e = captura.entrada_de_leitura(self.ID)
        self.assertEqual((e["fonte"], e["id_fonte"]), ("linkedin", "4482151173"))
        self.assertTrue(e["arquivo_saida"].endswith("4482151173.md"))
        self.assertIn("vagas", e["arquivo_saida"])

    def test_vaga_lida_guarda_os_dados_e_a_descricao(self):
        self.descricao()
        r = captura.receber_leitura(self.ID, leitura())
        v = armazem.ler_vaga(self.ID)
        self.assertEqual((r["leitura"], r["filtro"]["resultado"]), ("lida", "segue"))
        self.assertEqual((v["modalidade"], v["dias_presenciais"], v["publicada"], v["candidaturas_na_fonte"]), ("hibrido", 2, "há 2 semanas", 32))
        self.assertEqual((v["lida_em"], v["descricao_arquivo"], v["descricao_incompleta"], v["estado"]), ("2026-12-20", f"vagas/{self.ID}.md", False, "nova"))
        self.assertEqual(armazem.ler_eventos(self.ID)[-1]["tipo"], "leitura")

    def test_titulo_e_empresa_da_captura_nao_mudam(self):
        self.descricao()
        captura.receber_leitura(self.ID, leitura(titulo="Outro título", empresa="Outra empresa"))
        v = armazem.ler_vaga(self.ID)
        self.assertEqual((v["titulo"], v["empresa"]), ("Head de Engenharia", "Empresa A"))

    def test_campo_ausente_na_leitura_nao_apaga_o_que_a_busca_trouxe(self):
        self.descricao()
        captura.receber_leitura(self.ID, leitura(local=None))
        self.assertEqual(armazem.ler_vaga(self.ID)["local"], "São Paulo, SP")

    def test_filtro_depois_da_leitura(self):
        armazem.gravar_alvo(apoio.alvo(formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}]))
        self.descricao()
        r = captura.receber_leitura(self.ID, leitura(modalidade="presencial", dias_presenciais=5))
        self.assertEqual(r["filtro"]["resultado"], "filtrada")
        self.assertEqual(armazem.ler_vaga(self.ID)["estado"], "filtrada")

    def test_modalidade_nao_informada_nunca_barra(self):
        armazem.gravar_alvo(apoio.alvo(formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}]))
        self.descricao()
        r = captura.receber_leitura(self.ID, leitura(modalidade="nao_informada", dias_presenciais=None))
        self.assertEqual(r["filtro"]["resultado"], "segue")

    def test_descricao_incompleta_fica_marcada(self):
        self.descricao()
        r = captura.receber_leitura(self.ID, leitura("incompleta"))
        self.assertEqual(r["leitura"], "incompleta")
        self.assertTrue(armazem.ler_vaga(self.ID)["descricao_incompleta"])

    def test_diz_que_leu_mas_nao_ha_arquivo_ou_esta_vazio(self):
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_leitura(self.ID, leitura())
        self.descricao(texto="  \n")
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_leitura(self.ID, leitura())
        v = armazem.ler_vaga(self.ID)
        self.assertEqual((v["lida_em"], v["descricao_arquivo"]), (None, None))

    def test_fora_do_ar_guarda_na_memoria_sem_ficar_na_fila(self):
        r = captura.receber_leitura(self.ID, leitura("fora_do_ar"))
        v = armazem.ler_vaga(self.ID)
        self.assertEqual((r["leitura"], v["estado"], v["motivo"]), ("fora_do_ar", "filtrada", captura.MOTIVO_FORA_DO_AR))
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "ok")
        resultado = captura.receber_busca(busca())
        self.assertEqual(resultado["ja_vistas"], 1)

    def test_bloqueio_nao_muda_a_vaga_e_marca_a_fonte(self):
        r = captura.receber_leitura(self.ID, {"fonte": "linkedin", "id_fonte": "4482151173", "estado": "bloqueio", "bloqueio": "login_necessario"})
        self.assertEqual((r["leitura"], r["estado_da_fonte"]), ("bloqueio", "login_necessario"))
        self.assertEqual(armazem.ler_vaga(self.ID)["lida_em"], None)
        self.assertEqual(fontes.estado_de("linkedin")["estado"], "login_necessario")

    def test_resposta_de_outra_vaga_e_recusada(self):
        self.descricao()
        resposta = leitura()
        resposta["id_fonte"] = "999"
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_leitura(self.ID, resposta)

    def test_so_vaga_nova_e_lida(self):
        self.descricao()
        captura.receber_leitura(self.ID, leitura())
        estados.mudar_vaga(self.ID, "avaliada", {"avaliada_em": "2026-12-20", "alvo": "Liderança de engenharia", "avaliacao": apoio.avaliacao(4)})
        with self.assertRaises(captura.ErroCaptura):
            captura.receber_leitura(self.ID, leitura())
        with self.assertRaises(captura.ErroCaptura):
            captura.entrada_de_leitura(self.ID)

    def test_leitura_nao_pode_ser_desfeita_mas_o_filtro_sim(self):
        armazem.gravar_alvo(apoio.alvo(formatos=[{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": None}]))
        self.descricao()
        captura.receber_leitura(self.ID, leitura(modalidade="presencial", dias_presenciais=5))
        estados.corrigir(self.ID)
        self.assertEqual(armazem.ler_vaga(self.ID)["estado"], "nova")

    def test_linha_de_comando(self):
        self.descricao()
        arquivo = Path(self.pasta) / "r.json"
        arquivo.write_text(json.dumps(leitura()), encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(captura.main(["entrada-leitura", "--id", self.ID]), 0)
            self.assertEqual(captura.main(["leitura", "--id", self.ID, "--saida", str(arquivo)]), 0)
        linhas = saida.getvalue().strip().splitlines()
        self.assertEqual(json.loads(linhas[1])["leitura"], "lida")


if __name__ == "__main__":
    unittest.main()
