import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import contrato  # noqa: E402

BUSCA = {"fonte": "linkedin", "resultado": "completo", "vistas": 25, "erros": [],
         "candidatas": [{"id_fonte": "4482151173", "titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP",
                         "url": "https://www.linkedin.com/jobs/view/4482151173"}]}
VAGA = {"fonte": "linkedin", "id_fonte": "4482151173", "estado": "ok",
        "metadados": {"titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP", "modalidade": "hibrido",
                      "dias_presenciais": 2, "publicada": "há 2 semanas", "salario": None, "candidaturas_na_fonte": 32}}
PERFIL = {"estado": "ok", "perfil": {"nome": "Nome Sobrenome", "titulo": "Head de Engenharia", "resumo": "Texto.",
          "experiencias": [{"empresa": "Empresa A", "cargo": "Head", "inicio": "2021-03", "fim": None, "descricao": "x", "resultados": ["a"]}],
          "formacao": [{"curso": "Ciência da Computação", "instituicao": "Instituição X", "conclusao": "2010-12"}],
          "competencias": ["Arquitetura"], "idiomas": [{"idioma": "Inglês", "nivel": "avançado"}]}}
SALARIO = {"fonte": "glassdoor", "estado": "ok", "referencias": [{"cargo": "Head de Engenharia", "local": "São Paulo, SP", "minimo": 30000,
           "maximo": 45000, "regime": "clt", "amostra": 12, "consultada_em": "2026-12-20"}]}


def mudar(base, **m):
    d = copy.deepcopy(base)
    d.update(m)
    return d


class TestContrato(unittest.TestCase):
    def recusa(self, operacao, dados, trecho, direcao="saida"):
        with self.assertRaises(contrato.ErroContrato) as e:
            (contrato.validar_saida if direcao == "saida" else contrato.validar_entrada)(operacao, dados)
        self.assertIn(trecho, str(e.exception))

    def test_respostas_validas_das_cinco_operacoes(self):
        contrato.validar_saida("estado_sessao", {"fonte": "linkedin", "estado": "ok"})
        contrato.validar_saida("buscar", BUSCA)
        contrato.validar_saida("ler_vaga", VAGA)
        contrato.validar_saida("ler_perfil_linkedin", PERFIL)
        contrato.validar_saida("consultar_referencia_salarial", SALARIO)

    def test_entradas_validas(self):
        contrato.validar_entrada("estado_sessao", {"fonte": "linkedin"})
        contrato.validar_entrada("buscar", {"fonte": "linkedin", "limite": 40, "consulta": {"termos": ["Head"], "local": "Brasil", "modalidade": "remoto", "periodo_dias": 30}})
        contrato.validar_entrada("ler_vaga", {"fonte": "gupy", "url": "https://portal.gupy.io/x", "arquivo_saida": "dados/vagas/a.md"})
        contrato.validar_entrada("ler_perfil_linkedin", {})
        contrato.validar_entrada("consultar_referencia_salarial", {"fonte": "glassdoor", "cargo": "Head", "local": "São Paulo"})

    def test_operacao_desconhecida(self):
        self.recusa("candidatar", {}, "Operação desconhecida")

    def test_busca_recusa_campo_ausente_ou_estranho(self):
        self.recusa("buscar", {k: v for k, v in BUSCA.items() if k != "vistas"}, "vistas")
        self.recusa("buscar", mudar(BUSCA, extra=1), "não segue o contrato")
        self.recusa("buscar", mudar(BUSCA, resultado="talvez"), "resultado")

    def test_busca_bloqueio_exige_o_tipo_do_bloqueio(self):
        self.recusa("buscar", mudar(BUSCA, resultado="bloqueio"), "'bloqueio'")
        self.recusa("buscar", mudar(BUSCA, bloqueio="verificacao"), "'bloqueio'")
        contrato.validar_saida("buscar", mudar(BUSCA, resultado="bloqueio", bloqueio="login_necessario"))

    def test_busca_recusa_candidata_repetida_e_vistas_menores(self):
        self.recusa("buscar", mudar(BUSCA, candidatas=BUSCA["candidatas"] * 2, vistas=25), "repete candidatas")
        self.recusa("buscar", mudar(BUSCA, vistas=0), "menos vagas vistas")

    def test_busca_recusa_url_que_nao_e_http(self):
        c = dict(BUSCA["candidatas"][0], url="javascript:alert(1)")
        self.recusa("buscar", mudar(BUSCA, candidatas=[c]), "url")

    def test_ler_vaga_entrada_precisa_de_id_ou_url(self):
        self.recusa("ler_vaga", {"fonte": "gupy", "arquivo_saida": "x.md"}, "id_fonte ou url", "entrada")

    def test_ler_vaga_lida_precisa_de_metadados(self):
        self.recusa("ler_vaga", {k: v for k, v in VAGA.items() if k != "metadados"}, "metadados")
        contrato.validar_saida("ler_vaga", {"fonte": "linkedin", "id_fonte": "1", "estado": "fora_do_ar"})
        self.recusa("ler_vaga", {"fonte": "linkedin", "id_fonte": "1", "estado": "bloqueio"}, "'bloqueio'")

    def test_ler_vaga_modalidade_e_dias_com_valores_validos(self):
        m = dict(VAGA["metadados"], modalidade="semipresencial")
        self.recusa("ler_vaga", mudar(VAGA, metadados=m), "modalidade")
        m = dict(VAGA["metadados"], dias_presenciais=9)
        self.recusa("ler_vaga", mudar(VAGA, metadados=m), "dias_presenciais")

    def test_perfil_exige_perfil_quando_a_leitura_funcionou(self):
        self.recusa("ler_perfil_linkedin", {"estado": "ok"}, "perfil")
        contrato.validar_saida("ler_perfil_linkedin", {"estado": "login_necessario"})

    def test_perfil_datas_em_ano_e_mes(self):
        p = copy.deepcopy(PERFIL)
        p["perfil"]["experiencias"][0]["inicio"] = "mar. de 2021"
        self.recusa("ler_perfil_linkedin", p, "inicio")

    def test_referencia_salarial(self):
        self.recusa("consultar_referencia_salarial", mudar(SALARIO, referencias=[]), "sem nenhuma referência")
        r = dict(SALARIO["referencias"][0], minimo=50000)
        self.recusa("consultar_referencia_salarial", mudar(SALARIO, referencias=[r]), "mínimo maior")
        contrato.validar_saida("consultar_referencia_salarial", {"fonte": "glassdoor", "estado": "sem_dados", "referencias": []})

    def test_estado_da_fonte_revelado_pela_resposta(self):
        self.assertEqual(contrato.estado_da_fonte("buscar", BUSCA), "ok")
        self.assertEqual(contrato.estado_da_fonte("buscar", mudar(BUSCA, resultado="bloqueio", bloqueio="verificacao")), "verificacao")
        self.assertEqual(contrato.estado_da_fonte("ler_vaga", {"fonte": "x", "id_fonte": "1", "estado": "fora_do_ar"}), "ok")
        self.assertEqual(contrato.estado_da_fonte("estado_sessao", {"fonte": "x", "estado": "quebrada"}), "quebrada")
        self.assertIsNone(contrato.estado_da_fonte("consultar_referencia_salarial", {"fonte": "x", "estado": "sem_dados", "referencias": []}))


class TestConsultas(apoio.BaseDados):
    def test_uma_consulta_por_formato_com_os_cargos_e_o_periodo(self):
        alvo = apoio.alvo(preferencias={"termos": ["plataforma", "modernização"], "porte": ["grande"]})
        config = apoio.config(periodo_publicacao_dias=60)
        c = contrato.montar_consultas(alvo, config, "linkedin")
        self.assertEqual(len(c), 2)
        self.assertEqual(c[0]["consulta"], {"termos": ["Head de Engenharia", "Gerente de Engenharia"], "local": "Brasil", "modalidade": "remoto", "periodo_dias": 60})
        self.assertEqual(c[1]["consulta"]["modalidade"], "hibrido")
        self.assertEqual({x["limite"] for x in c}, {40})

    def test_termos_de_apoio_nunca_entram_na_busca(self):
        alvo = apoio.alvo(preferencias={"termos": ["plataforma"]})
        texto = json.dumps(contrato.montar_consultas(alvo, apoio.config(), "gupy"), ensure_ascii=False)
        self.assertNotIn("plataforma", texto)

    def test_linha_de_comando(self):
        from armazem import gravar_alvo, gravar_config
        gravar_config(apoio.config())
        gravar_alvo(apoio.alvo())
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(contrato.main(["consultas", "--fonte", "linkedin"]), 0)
        self.assertEqual(json.loads(saida.getvalue())[0]["alvo"], "Liderança de engenharia")
        arquivo = Path(self.pasta) / "r.json"
        arquivo.write_text(json.dumps(BUSCA), encoding="utf-8")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(contrato.main(["validar", "--operacao", "buscar", "--direcao", "saida", "--arquivo", str(arquivo)]), 0)
        self.assertTrue(json.loads(saida.getvalue())["valida"])


if __name__ == "__main__":
    unittest.main()
