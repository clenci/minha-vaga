"""Testes de caixa-preta de `preferencias` (regras globais P.1 a P.3), escritos a partir do contrato.

Cada teste cita a afirmação do contrato de que deriva: `docs/estrutura-tecnica.md` (4.6, 9),
`docs/plano-de-produto.md` (P.1 a P.3, S.2), `produto/schemas/preferencias.json` e a interface
pública do módulo (`python desenvolvimento/interface.py preferencias`).
"""
import json
import random
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(RAIZ / "produto" / "testes"))

import apoio  # noqa: E402
import preferencias  # noqa: E402

HOJE = apoio.HOJE  # 2026-12-20
CAMPOS = {"id", "tipo", "valor", "criada_em", "origem"}
TIPOS_CONTRATO = {"excluir_empresa", "excluir_termo_titulo", "excluir_modalidade", "excluir_fonte", "nota_livre"}
TIPOS_DE_TEXTO = ["excluir_empresa", "excluir_termo_titulo", "excluir_fonte", "nota_livre"]


class Base(apoio.BaseDados):
    def regra(self, tipo, valor):
        """A regra com esse tipo e valor, lida de `listar` (sem depender do retorno de `adicionar`)."""
        achadas = [r for r in preferencias.listar() if r["tipo"] == tipo and r["valor"] == valor]
        self.assertEqual(len(achadas), 1, f"esperava exatamente uma regra {tipo}/{valor}, achei {achadas}")
        return achadas[0]

    def adicionar(self, tipo, valor, origem=None):
        if origem is None:
            preferencias.adicionar(tipo, valor)
        else:
            preferencias.adicionar(tipo, valor, origem)
        return self.regra(tipo, valor)

    def arquivo(self):
        return Path(self.pasta) / "preferencias.json"

    def cli(self, *args):
        """Roda `python produto/scripts/preferencias.py ...` e devolve (código, stdout, stderr)."""
        p = subprocess.run([sys.executable, str(RAIZ / "produto" / "scripts" / "preferencias.py"), *args],
                           cwd=str(RAIZ), capture_output=True, encoding="utf-8",
                           env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        return p.returncode, p.stdout, p.stderr


class TestConstantes(unittest.TestCase):
    def test_tipos_sao_os_cinco_do_contrato(self):
        """docs/estrutura-tecnica.md, 4.6: Tipos: excluir_empresa, excluir_termo_titulo, excluir_modalidade, excluir_fonte e nota_livre."""
        self.assertEqual(set(preferencias.TIPOS), TIPOS_CONTRATO)
        self.assertEqual(len(preferencias.TIPOS), 5)

    def test_modalidades_sao_remoto_hibrido_presencial(self):
        """Interface do módulo: MODALIDADES = ['remoto', 'hibrido', 'presencial']."""
        self.assertEqual(list(preferencias.MODALIDADES), ["remoto", "hibrido", "presencial"])

    def test_erro_do_modulo_e_um_erro_de_dados(self):
        """Interface do módulo: class ErroPreferencia(ErroDados)."""
        import armazem
        self.assertTrue(issubclass(preferencias.ErroPreferencia, armazem.ErroDados))


class TestListar(Base):
    def test_sem_nenhuma_regra_listar_devolve_lista_vazia(self):
        """docs/estrutura-tecnica.md, 4.6: o arquivo é uma lista de regras; sem regras, a lista é vazia."""
        self.assertEqual(preferencias.listar(), [])

    def test_regras_de_sem_regras_devolve_vazio(self):
        """docs/estrutura-tecnica.md, 4.6 e 9 (regras globais): sem regras registradas, nada a aplicar."""
        for tipo in preferencias.TIPOS:
            self.assertEqual(len(preferencias.regras_de(tipo)), 0, tipo)

    def test_cada_regra_listada_tem_os_cinco_campos_do_contrato(self):
        """docs/estrutura-tecnica.md, 4.6: cada regra com id, tipo, valor, criada_em e origem."""
        preferencias.adicionar("excluir_empresa", "Acme")
        regras = preferencias.listar()
        self.assertEqual(len(regras), 1)
        self.assertEqual(set(regras[0]), CAMPOS)

    def test_listar_na_linha_de_comando_devolve_json_com_as_regras(self):
        """interface: `preferencias.py listar` - Saída em JSON; docs/estrutura-tecnica.md, 4.6 (lista de regras)."""
        preferencias.adicionar("excluir_empresa", "Acme")
        codigo, saida, _ = self.cli("listar")
        self.assertEqual(codigo, 0)
        dados = json.loads(saida)
        self.assertIsInstance(dados, list)
        self.assertEqual(len(dados), 1)
        self.assertEqual(set(dados[0]), CAMPOS)
        self.assertEqual(dados[0]["valor"], "Acme")

    def test_listar_na_linha_de_comando_sem_regras_devolve_lista_vazia_em_json(self):
        """interface: Saída em JSON; docs/estrutura-tecnica.md, 4.6."""
        codigo, saida, _ = self.cli("listar")
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(saida), [])


class TestAdicionar(Base):
    def test_adicionar_cada_um_dos_cinco_tipos(self):
        """docs/estrutura-tecnica.md, 4.6: os cinco tipos são aceitos."""
        for tipo in TIPOS_DE_TEXTO:
            preferencias.adicionar(tipo, f"valor de {tipo}")
        preferencias.adicionar("excluir_modalidade", "presencial")
        regras = preferencias.listar()
        self.assertEqual(len(regras), 5)
        self.assertEqual({r["tipo"] for r in regras}, TIPOS_CONTRATO)

    def test_regra_nova_guarda_tipo_e_valor_informados(self):
        """docs/plano-de-produto.md, P.1: registrar preferência (por exemplo, excluir uma empresa ou um termo de título)."""
        r = self.adicionar("excluir_termo_titulo", "estagio")
        self.assertEqual(r["tipo"], "excluir_termo_titulo")
        self.assertEqual(r["valor"], "estagio")

    def test_origem_padrao_e_manual(self):
        """docs/estrutura-tecnica.md, 4.6: `origem` (`manual` ou o id da vaga cujo descarte a motivou); interface: origem='manual'."""
        r = self.adicionar("excluir_empresa", "Acme")
        self.assertEqual(r["origem"], "manual")

    def test_origem_pode_ser_o_id_da_vaga_que_motivou(self):
        """docs/estrutura-tecnica.md, 4.6: `origem` (... ou o id da vaga cujo descarte a motivou)."""
        r = self.adicionar("excluir_empresa", "Beta", "linkedin-9")
        self.assertEqual(r["origem"], "linkedin-9")

    def test_criada_em_e_a_data_de_hoje(self):
        """docs/estrutura-tecnica.md, 4.6: `criada_em`; schema preferencias.json: data AAAA-MM-DD."""
        r = self.adicionar("excluir_empresa", "Acme")
        self.assertEqual(r["criada_em"], "2026-12-20")
        self.hoje("2027-01-05")
        r2 = self.adicionar("excluir_empresa", "Beta")
        self.assertEqual(r2["criada_em"], "2027-01-05")

    def test_retorno_de_adicionar_descreve_a_regra_criada(self):
        """docs/estrutura-tecnica.md, 4.6 (regra = id, tipo, valor, criada_em, origem) e interface: saída em JSON."""
        r = preferencias.adicionar("excluir_fonte", "gupy", "linkedin-3")
        self.assertEqual(r, self.regra("excluir_fonte", "gupy"))
        self.assertEqual({k: r[k] for k in ("tipo", "valor", "criada_em", "origem")},
                         {"tipo": "excluir_fonte", "valor": "gupy", "criada_em": "2026-12-20", "origem": "linkedin-3"})

    def test_cada_regra_recebe_um_id_diferente(self):
        """docs/estrutura-tecnica.md, 4.6: cada regra tem `id`, que identifica a regra em editar e remover."""
        for i in range(12):
            preferencias.adicionar("excluir_empresa", f"Empresa {i}")
        ids = [r["id"] for r in preferencias.listar()]
        self.assertEqual(len(ids), 12)
        self.assertEqual(len(set(ids)), 12)
        for i in ids:
            self.assertIsInstance(i, str)
            self.assertTrue(i)

    def test_id_de_regra_nova_nunca_repete_o_de_regra_que_existe(self):
        """docs/estrutura-tecnica.md, 4.6: `id` identifica a regra; remover e adicionar não pode gerar dois com o mesmo id."""
        a = self.adicionar("excluir_empresa", "A")
        b = self.adicionar("excluir_empresa", "B")
        c = self.adicionar("excluir_empresa", "C")
        preferencias.remover(b["id"])
        d = self.adicionar("excluir_empresa", "D")
        ids = [r["id"] for r in preferencias.listar()]
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual({a["id"], c["id"]} - set(ids), set())
        self.assertNotIn(d["id"], {a["id"], c["id"]})

    def test_acentos_sobrevivem_ao_registro(self):
        """docs/estrutura-tecnica.md, 4.6: `valor` é texto; os dados são arquivos legíveis em UTF-8 (plano-tecnico.md, 5)."""
        self.adicionar("excluir_empresa", "Itaú Unibanco")
        self.adicionar("nota_livre", "não gosto de plantão")
        self.assertEqual(sorted(preferencias.regras_de("excluir_empresa")), ["Itaú Unibanco"])
        valores = {r["valor"] for r in preferencias.listar()}
        self.assertEqual(valores, {"Itaú Unibanco", "não gosto de plantão"})

    def test_regra_persiste_no_arquivo_de_dados(self):
        """docs/estrutura-tecnica.md, 4.6: regras ficam em `dados/preferencias.json`."""
        self.assertFalse(self.arquivo().exists() and json.loads(self.arquivo().read_text(encoding="utf-8"))["regras"])
        preferencias.adicionar("excluir_empresa", "Acme")
        self.assertTrue(self.arquivo().is_file())
        gravado = json.loads(self.arquivo().read_text(encoding="utf-8"))
        self.assertEqual([(r["tipo"], r["valor"]) for r in gravado["regras"]], [("excluir_empresa", "Acme")])

    def test_arquivo_gravado_segue_o_schema(self):
        """produto/schemas/preferencias.json: versao_formato inteiro >= 1, regras com os cinco campos, sem campo a mais, tipo do enum, data AAAA-MM-DD."""
        preferencias.adicionar("excluir_empresa", "Acme")
        preferencias.adicionar("excluir_modalidade", "remoto", "linkedin-2")
        preferencias.adicionar("nota_livre", "prefiro produto")
        gravado = json.loads(self.arquivo().read_text(encoding="utf-8"))
        self.assertEqual(set(gravado), {"versao_formato", "regras"})
        self.assertIsInstance(gravado["versao_formato"], int)
        self.assertGreaterEqual(gravado["versao_formato"], 1)
        self.assertEqual(len(gravado["regras"]), 3)
        for r in gravado["regras"]:
            self.assertEqual(set(r), CAMPOS)
            for campo in CAMPOS:
                self.assertIsInstance(r[campo], str, campo)
            self.assertIn(r["tipo"], TIPOS_CONTRATO)
            self.assertRegex(r["criada_em"], r"^\d{4}-\d{2}-\d{2}$")

    def test_regra_adicionada_fica_visivel_numa_nova_chamada_da_linha_de_comando(self):
        """docs/estrutura-tecnica.md, 4.6 (arquivo em dados/) e 9 (uma linha de comando que devolve JSON): o registro sobrevive entre processos."""
        codigo, saida, _ = self.cli("adicionar", "--tipo", "excluir_empresa", "--valor", "Acme")
        self.assertEqual(codigo, 0)
        json.loads(saida)
        self.assertIn("Acme", saida)
        codigo, saida, _ = self.cli("listar")
        self.assertEqual([r["valor"] for r in json.loads(saida)], ["Acme"])
        self.assertEqual([r["valor"] for r in preferencias.listar()], ["Acme"])

    def test_adicionar_na_linha_de_comando_aceita_origem(self):
        """interface: `adicionar --tipo TIPO --valor TEXTO [--origem manual|ID]`."""
        codigo, _, _ = self.cli("adicionar", "--tipo", "excluir_fonte", "--valor", "gupy", "--origem", "linkedin-3")
        self.assertEqual(codigo, 0)
        r = self.regra("excluir_fonte", "gupy")
        self.assertEqual(r["origem"], "linkedin-3")
        codigo, _, _ = self.cli("adicionar", "--tipo", "excluir_empresa", "--valor", "Acme")
        self.assertEqual(codigo, 0)
        self.assertEqual(self.regra("excluir_empresa", "Acme")["origem"], "manual")

    def test_cada_modalidade_do_contrato_e_aceita(self):
        """interface: MODALIDADES = ['remoto', 'hibrido', 'presencial']; 4.6: tipo excluir_modalidade."""
        for m in ("remoto", "hibrido", "presencial"):
            self.adicionar("excluir_modalidade", m)
        self.assertEqual(sorted(preferencias.regras_de("excluir_modalidade")), ["hibrido", "presencial", "remoto"])


class TestTipoInvalido(Base):
    def test_tipo_desconhecido_e_recusado(self):
        """produto/schemas/preferencias.json (enum de tipo) e docs/estrutura-tecnica.md, 4.6 (cinco tipos)."""
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.adicionar("excluir_cor", "azul")

    def test_tipo_recusado_nao_grava_nada(self):
        """docs/estrutura-tecnica.md, 9: uma gravação que falha não deixa nada para trás."""
        preferencias.adicionar("excluir_empresa", "Acme")
        antes = preferencias.listar()
        for tipo in ("excluir_cor", "", "EXCLUIR_EMPRESA", "empresa"):
            with self.assertRaises(preferencias.ErroPreferencia, msg=tipo):
                preferencias.adicionar(tipo, "azul")
        self.assertEqual(preferencias.listar(), antes)

    def test_tipo_recusado_em_pasta_vazia_continua_sem_regras(self):
        """docs/estrutura-tecnica.md, 9: erro não deixa nada gravado."""
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.adicionar("excluir_cor", "azul")
        self.assertEqual(preferencias.listar(), [])

    def test_tipo_desconhecido_na_linha_de_comando_sai_em_json_na_stderr_com_codigo_1(self):
        """interface: Erros saem em JSON, em stderr, com código 1; docs/estrutura-tecnica.md, 9."""
        codigo, saida, erro = self.cli("adicionar", "--tipo", "excluir_cor", "--valor", "azul")
        self.assertEqual(codigo, 1)
        corpo = json.loads(erro)
        self.assertIsInstance(corpo, dict)
        self.assertTrue(corpo)
        self.assertEqual(preferencias.listar(), [])

    def test_erro_da_linha_de_comando_afirma_que_nada_foi_gravado(self):
        """docs/estrutura-tecnica.md, 9: Erros saem em JSON, em stderr, com código 1, ... afirmando que nada foi gravado."""
        _, _, erro = self.cli("adicionar", "--tipo", "excluir_cor", "--valor", "azul")
        self.assertIn("nada foi gravado", erro.lower())


class TestEditar(Base):
    def test_editar_troca_o_valor(self):
        """docs/plano-de-produto.md, P.3: editar preferências; interface: editar --id ID --valor TEXTO."""
        r = self.adicionar("excluir_empresa", "Acme")
        preferencias.editar(r["id"], "Acme Brasil")
        self.assertEqual(sorted(preferencias.regras_de("excluir_empresa")), ["Acme Brasil"])
        self.assertEqual([x["valor"] for x in preferencias.listar()], ["Acme Brasil"])

    def test_editar_mantem_id_tipo_origem_e_criada_em(self):
        """docs/plano-de-produto.md, P.3: editar muda o valor; id, tipo, criada_em e origem seguem os da regra (4.6)."""
        r = self.adicionar("excluir_empresa", "Acme", "linkedin-7")
        self.hoje("2027-02-10")
        preferencias.editar(r["id"], "Acme Brasil")
        depois = self.regra("excluir_empresa", "Acme Brasil")
        self.assertEqual(depois["id"], r["id"])
        self.assertEqual(depois["tipo"], "excluir_empresa")
        self.assertEqual(depois["origem"], "linkedin-7")
        self.assertEqual(depois["criada_em"], "2026-12-20")

    def test_editar_so_muda_a_regra_indicada(self):
        """docs/plano-de-produto.md, P.3: editar uma preferência não afeta as outras."""
        a = self.adicionar("excluir_empresa", "Acme")
        b = self.adicionar("excluir_empresa", "Beta")
        c = self.adicionar("excluir_termo_titulo", "estagio")
        preferencias.editar(a["id"], "Acme Brasil")
        self.assertEqual(self.regra("excluir_empresa", "Beta"), b)
        self.assertEqual(self.regra("excluir_termo_titulo", "estagio"), c)
        self.assertEqual(len(preferencias.listar()), 3)

    def test_editar_grava_no_arquivo(self):
        """docs/estrutura-tecnica.md, 4.6: regras em `dados/preferencias.json`."""
        r = self.adicionar("nota_livre", "gosto de produto")
        preferencias.editar(r["id"], "gosto de plataforma")
        gravado = json.loads(self.arquivo().read_text(encoding="utf-8"))
        self.assertEqual([x["valor"] for x in gravado["regras"]], ["gosto de plataforma"])

    def test_editar_id_inexistente_e_erro_e_nao_muda_nada(self):
        """interface: erros são ErroPreferencia; docs/estrutura-tecnica.md, 9: falha não deixa nada gravado."""
        self.adicionar("excluir_empresa", "Acme")
        antes = preferencias.listar()
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.editar("nao-existe", "Outra")
        self.assertEqual(preferencias.listar(), antes)

    def test_editar_na_linha_de_comando(self):
        """interface: `editar --id ID --valor TEXTO`, saída em JSON."""
        r = self.adicionar("excluir_empresa", "Acme")
        codigo, saida, _ = self.cli("editar", "--id", r["id"], "--valor", "Acme Brasil")
        self.assertEqual(codigo, 0)
        json.loads(saida)
        self.assertEqual(sorted(preferencias.regras_de("excluir_empresa")), ["Acme Brasil"])

    def test_editar_id_inexistente_na_linha_de_comando_sai_em_json_na_stderr_com_codigo_1(self):
        """interface: Erros saem em JSON, em stderr, com código 1."""
        codigo, _, erro = self.cli("editar", "--id", "nao-existe", "--valor", "x")
        self.assertEqual(codigo, 1)
        self.assertIsInstance(json.loads(erro), dict)


class TestRemover(Base):
    def test_remover_tira_a_regra(self):
        """docs/plano-de-produto.md, P.3: remover preferências; interface: remover --id ID."""
        r = self.adicionar("excluir_empresa", "Acme")
        preferencias.remover(r["id"])
        self.assertEqual(preferencias.listar(), [])
        self.assertEqual(len(preferencias.regras_de("excluir_empresa")), 0)

    def test_remover_so_tira_a_regra_indicada(self):
        """docs/plano-de-produto.md, P.3: remover uma preferência não afeta as outras."""
        a = self.adicionar("excluir_empresa", "Acme")
        b = self.adicionar("excluir_empresa", "Beta")
        c = self.adicionar("excluir_fonte", "gupy")
        preferencias.remover(b["id"])
        restantes = preferencias.listar()
        self.assertEqual(len(restantes), 2)
        self.assertIn(a, restantes)
        self.assertIn(c, restantes)
        self.assertNotIn(b, restantes)

    def test_remover_atualiza_o_arquivo(self):
        """docs/estrutura-tecnica.md, 4.6: regras em `dados/preferencias.json`."""
        a = self.adicionar("excluir_empresa", "Acme")
        self.adicionar("excluir_empresa", "Beta")
        preferencias.remover(a["id"])
        gravado = json.loads(self.arquivo().read_text(encoding="utf-8"))
        self.assertEqual([r["valor"] for r in gravado["regras"]], ["Beta"])

    def test_remover_id_inexistente_e_erro_e_nao_muda_nada(self):
        """interface: erros são ErroPreferencia; docs/estrutura-tecnica.md, 9: falha não deixa nada gravado."""
        self.adicionar("excluir_empresa", "Acme")
        antes = preferencias.listar()
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.remover("nao-existe")
        self.assertEqual(preferencias.listar(), antes)

    def test_remover_duas_vezes_a_mesma_regra_falha_na_segunda(self):
        """docs/plano-de-produto.md, P.3: depois de removida, a regra não existe mais."""
        r = self.adicionar("excluir_empresa", "Acme")
        preferencias.remover(r["id"])
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.remover(r["id"])

    def test_remover_regra_ja_removida_nao_pode_ser_editada(self):
        """docs/plano-de-produto.md, P.3: depois de removida, a regra não existe mais."""
        r = self.adicionar("excluir_empresa", "Acme")
        preferencias.remover(r["id"])
        with self.assertRaises(preferencias.ErroPreferencia):
            preferencias.editar(r["id"], "Acme Brasil")
        self.assertEqual(preferencias.listar(), [])

    def test_remover_na_linha_de_comando(self):
        """interface: `remover --id ID`, saída em JSON."""
        r = self.adicionar("excluir_empresa", "Acme")
        codigo, saida, _ = self.cli("remover", "--id", r["id"])
        self.assertEqual(codigo, 0)
        json.loads(saida)
        self.assertEqual(preferencias.listar(), [])

    def test_remover_id_inexistente_na_linha_de_comando_sai_em_json_na_stderr_com_codigo_1(self):
        """interface: Erros saem em JSON, em stderr, com código 1."""
        codigo, _, erro = self.cli("remover", "--id", "nao-existe")
        self.assertEqual(codigo, 1)
        self.assertIsInstance(json.loads(erro), dict)


class TestRegrasDe(Base):
    def test_regras_de_devolve_so_as_regras_do_tipo(self):
        """docs/estrutura-tecnica.md, 9 (filtro 1.5): o filtro usa as regras globais por tipo (excluir_empresa, excluir_termo_titulo, excluir_fonte, excluir_modalidade)."""
        self.adicionar("excluir_empresa", "Acme")
        self.adicionar("excluir_empresa", "Beta")
        self.adicionar("excluir_termo_titulo", "estagio")
        self.adicionar("excluir_fonte", "gupy")
        self.adicionar("excluir_modalidade", "presencial")
        self.adicionar("nota_livre", "gosto de produto")
        self.assertEqual(len(preferencias.regras_de("excluir_empresa")), 2)
        for tipo, esperado in (("excluir_termo_titulo", "estagio"), ("excluir_fonte", "gupy"),
                               ("excluir_modalidade", "presencial"), ("nota_livre", "gosto de produto")):
            achadas = preferencias.regras_de(tipo)
            self.assertEqual(len(achadas), 1, tipo)
            self.assertIn(esperado, repr(achadas), tipo)

    def test_regras_de_traz_os_valores_do_tipo_e_nao_os_de_outros(self):
        """docs/estrutura-tecnica.md, 9 (filtro 1.5): cada tipo de regra global age sobre seu campo."""
        self.adicionar("excluir_empresa", "Acme")
        self.adicionar("excluir_termo_titulo", "estagio")
        texto = repr(preferencias.regras_de("excluir_empresa"))
        self.assertIn("Acme", texto)
        self.assertNotIn("estagio", texto)

    def test_regras_de_reflete_adicao_edicao_e_remocao(self):
        """docs/plano-de-produto.md, P.2: a aplicação usa as preferências vigentes (P.1 registrar, P.3 editar e remover)."""
        r = self.adicionar("excluir_fonte", "gupy")
        self.assertIn("gupy", repr(preferencias.regras_de("excluir_fonte")))
        preferencias.editar(r["id"], "catho")
        texto = repr(preferencias.regras_de("excluir_fonte"))
        self.assertIn("catho", texto)
        self.assertNotIn("gupy", texto)
        preferencias.remover(r["id"])
        self.assertEqual(len(preferencias.regras_de("excluir_fonte")), 0)

    def test_nota_livre_e_guardada_como_regra(self):
        """docs/estrutura-tecnica.md, 4.6: `nota_livre` é lida pelo Claude na avaliação, portanto precisa ficar registrada."""
        self.adicionar("nota_livre", "prefiro empresas de produto")
        self.assertEqual(len(preferencias.regras_de("nota_livre")), 1)
        self.assertEqual([r["tipo"] for r in preferencias.listar()], ["nota_livre"])


class TestInvariantes(Base):
    def test_sequencia_aleatoria_de_operacoes_confere_com_o_modelo(self):
        """docs/plano-de-produto.md, P.1 a P.3 e docs/estrutura-tecnica.md, 4.6: o que `listar` mostra é exatamente o que foi
        adicionado, editado e removido, e os ids nunca se repetem. Semente fixa; o modelo é só a contabilidade do teste."""
        rng = random.Random(20261220)
        modelo = {}  # id -> (tipo, valor)
        for n in range(60):
            acao = rng.choice(["adicionar", "adicionar", "editar", "remover"])
            if acao == "adicionar" or not modelo:
                tipo = rng.choice(TIPOS_DE_TEXTO)
                valor = f"valor-{n}"
                preferencias.adicionar(tipo, valor)
                novos = [r for r in preferencias.listar() if r["valor"] == valor]
                self.assertEqual(len(novos), 1)
                self.assertNotIn(novos[0]["id"], modelo)
                modelo[novos[0]["id"]] = (tipo, valor)
            elif acao == "editar":
                id_ = rng.choice(sorted(modelo))
                novo = f"editado-{n}"
                preferencias.editar(id_, novo)
                modelo[id_] = (modelo[id_][0], novo)
            else:
                id_ = rng.choice(sorted(modelo))
                preferencias.remover(id_)
                del modelo[id_]
            regras = preferencias.listar()
            self.assertEqual(len({r["id"] for r in regras}), len(regras))
            self.assertEqual({r["id"]: (r["tipo"], r["valor"]) for r in regras}, modelo)
        gravado = json.loads(self.arquivo().read_text(encoding="utf-8"))
        self.assertEqual({r["id"]: (r["tipo"], r["valor"]) for r in gravado["regras"]}, modelo)


if __name__ == "__main__":
    unittest.main()
