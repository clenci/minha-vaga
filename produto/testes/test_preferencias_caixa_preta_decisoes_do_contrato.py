"""Testes caixa-preta de `preferencias`: a regra de preferência duplicada.

Contrato: docs/estrutura-tecnica.md, 4.6 e a tabela "Revisão por testes independentes" (linha "Preferência duplicada").
Duas regras do mesmo tipo e do mesmo valor não existem. "Mesmo valor" não distingue maiúsculas, acentos nem
pontuação e, para empresa, sufixos como Ltda e S.A. Adicionar e editar recusam a repetida, dizendo que nada foi
gravado. A `nota_livre` não tem essa restrição.
"""
import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "produto" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import preferencias  # noqa: E402
from preferencias import ErroPreferencia  # noqa: E402


class BasePreferencias(apoio.BaseDados):
    def arquivo(self):
        return os.path.join(self.pasta, "preferencias.json")

    def eventos_arquivo(self):
        return os.path.join(self.pasta, "eventos.jsonl")

    def bytes_do(self, caminho):
        try:
            with open(caminho, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return b""

    def foto(self):
        """O que está gravado em disco: o arquivo de preferências e o log de eventos."""
        return (self.bytes_do(self.arquivo()), self.bytes_do(self.eventos_arquivo()))

    def valores(self, tipo):
        return [r["valor"] for r in preferencias.listar() if r["tipo"] == tipo]

    def assertRecusaDiz_nada_gravado(self, erro):
        self.assertIn("nada foi gravado", str(erro).lower())

    def chamar_main(self, *argv):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            try:
                codigo = preferencias.main(list(argv))
            except SystemExit as e:
                codigo = e.code
        return codigo, saida.getvalue(), erro.getvalue()


class TestAdicionarRecusaRepetida(BasePreferencias):
    def test_mesmo_tipo_e_mesmo_valor_exato_e_recusado_dizendo_que_nada_foi_gravado(self):
        """estrutura-tecnica.md, 4.6: duas regras do mesmo tipo com o mesmo valor não existem; adicionar recusa a repetida, dizendo que nada foi gravado."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        with self.assertRaises(ErroPreferencia) as ctx:
            preferencias.adicionar("excluir_termo_titulo", "Estágio")
        self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio"])

    def test_nada_e_gravado_depois_da_recusa_nem_arquivo_nem_eventos(self):
        """estrutura-tecnica.md, 4.6: a repetida é recusada e nada é gravado (arquivo de preferências e log de eventos intactos)."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        antes = self.foto()
        with self.assertRaises(ErroPreferencia):
            preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        self.assertEqual(self.foto(), antes)
        self.assertEqual(len(armazem.ler_eventos()), 1)

    def test_recusa_na_primeira_regra_de_cada_tipo_aplicado_por_script(self):
        """estrutura-tecnica.md, 4.6: vale para os quatro tipos aplicados por script (empresa, termo de título, modalidade e fonte)."""
        casos = [("excluir_empresa", "Empresa Alfa"), ("excluir_termo_titulo", "Júnior"),
                 ("excluir_modalidade", "presencial"), ("excluir_fonte", "linkedin")]
        for tipo, valor in casos:
            with self.subTest(tipo=tipo):
                preferencias.adicionar(tipo, valor)
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.adicionar(tipo, valor)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
                self.assertEqual(self.valores(tipo), [valor])

    def test_diferenca_so_de_maiusculas_e_repetida(self):
        """estrutura-tecnica.md, 4.6: o mesmo valor é conferido sem distinguir maiúsculas."""
        for tipo, base, variantes in [
            ("excluir_empresa", "Empresa Alfa", ["EMPRESA ALFA", "empresa alfa", "EmPrEsA aLfA"]),
            ("excluir_termo_titulo", "Gerente", ["GERENTE", "gerente"]),
            ("excluir_fonte", "linkedin", ["LinkedIn", "LINKEDIN"]),
        ]:
            preferencias.adicionar(tipo, base)
            for variante in variantes:
                with self.subTest(tipo=tipo, variante=variante):
                    with self.assertRaises(ErroPreferencia) as ctx:
                        preferencias.adicionar(tipo, variante)
                    self.assertRecusaDiz_nada_gravado(ctx.exception)
            self.assertEqual(self.valores(tipo), [base])

    def test_diferenca_so_de_acentos_e_repetida(self):
        """estrutura-tecnica.md, 4.6: o mesmo valor é conferido sem distinguir acentos."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        preferencias.adicionar("excluir_empresa", "Ação Soluções")
        for tipo, variante in [("excluir_termo_titulo", "Estagio"), ("excluir_termo_titulo", "ESTAGIO"),
                               ("excluir_termo_titulo", "estágio"), ("excluir_empresa", "Acao Solucoes"),
                               ("excluir_empresa", "AÇÃO SOLUÇÕES")]:
            with self.subTest(tipo=tipo, variante=variante):
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.adicionar(tipo, variante)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio"])
        self.assertEqual(self.valores("excluir_empresa"), ["Ação Soluções"])

    def test_diferenca_so_de_pontuacao_e_repetida(self):
        """estrutura-tecnica.md, 4.6: o mesmo valor é conferido sem distinguir pontuação."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        preferencias.adicionar("excluir_termo_titulo", "Tech Líder")
        for variante in ["Estágio.", "estágio!", "Estágio,", "(Estágio)", "Tech, Líder", "Tech Líder."]:
            with self.subTest(variante=variante):
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.adicionar("excluir_termo_titulo", variante)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio", "Tech Líder"])

    def test_empresa_com_e_sem_sufixo_ltda_ou_sa_e_repetida(self):
        """estrutura-tecnica.md, 4.6: para empresa, o mesmo valor também ignora sufixos como Ltda e S.A."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa Ltda")
        for variante in ["Empresa Alfa", "EMPRESA ALFA LTDA", "Empresa Alfa Ltda.", "Empresa Alfa S.A.",
                         "empresa alfa s.a", "Empresa Alfa, Ltda."]:
            with self.subTest(variante=variante):
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.adicionar("excluir_empresa", variante)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Alfa Ltda"])

    def test_empresa_registrada_sem_sufixo_recusa_a_mesma_com_sufixo(self):
        """estrutura-tecnica.md, 4.6: o sufixo é ignorado nos dois sentidos (registrada sem sufixo, nova com Ltda ou S.A.)."""
        preferencias.adicionar("excluir_empresa", "Beta")
        for variante in ["Beta Ltda", "Beta S.A.", "BETA S.A", "Beta Ltda."]:
            with self.subTest(variante=variante):
                with self.assertRaises(ErroPreferencia):
                    preferencias.adicionar("excluir_empresa", variante)
        self.assertEqual(self.valores("excluir_empresa"), ["Beta"])

    def test_acento_maiuscula_pontuacao_e_sufixo_combinados_sao_repetida(self):
        """estrutura-tecnica.md, 4.6: as diferenças ignoradas valem juntas."""
        preferencias.adicionar("excluir_empresa", "Ação Soluções Ltda")
        with self.assertRaises(ErroPreferencia) as ctx:
            preferencias.adicionar("excluir_empresa", "ACAO, SOLUCOES S.A.")
        self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_empresa"), ["Ação Soluções Ltda"])

    def test_sufixo_so_e_ignorado_para_empresa(self):
        """estrutura-tecnica.md, 4.6: "e, para empresa, sufixos como Ltda e S.A." — leitura: para os outros tipos o sufixo faz diferença, então os dois valores coexistem."""
        preferencias.adicionar("excluir_termo_titulo", "Júnior")
        preferencias.adicionar("excluir_termo_titulo", "Júnior Ltda")
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Júnior", "Júnior Ltda"])

    def test_valores_diferentes_do_mesmo_tipo_convivem(self):
        """estrutura-tecnica.md, 4.6: só o mesmo valor é recusado; valores distintos do mesmo tipo são permitidos (inclusive um contido no outro)."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        preferencias.adicionar("excluir_empresa", "Empresa Beta")
        preferencias.adicionar("excluir_empresa", "Alfa")
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        preferencias.adicionar("excluir_termo_titulo", "Estágio de verão")
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Alfa", "Empresa Beta", "Alfa"])
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio", "Estágio de verão"])

    def test_tipos_diferentes_com_o_mesmo_valor_sao_permitidos(self):
        """estrutura-tecnica.md, 4.6: a repetição é de regras do mesmo tipo e valor; tipos diferentes com o mesmo valor convivem."""
        a = preferencias.adicionar("excluir_empresa", "Alfa")
        b = preferencias.adicionar("excluir_termo_titulo", "Alfa")
        c = preferencias.adicionar("excluir_fonte", "Alfa")
        d = preferencias.adicionar("nota_livre", "Alfa")
        ids = {a["id"], b["id"], c["id"], d["id"]}
        self.assertEqual(len(ids), 4)
        regras = preferencias.listar()
        self.assertEqual([(r["tipo"], r["valor"]) for r in regras],
                         [("excluir_empresa", "Alfa"), ("excluir_termo_titulo", "Alfa"),
                          ("excluir_fonte", "Alfa"), ("nota_livre", "Alfa")])

    def test_tipos_diferentes_com_variante_do_valor_tambem_sao_permitidos(self):
        """estrutura-tecnica.md, 4.6: a comparação ignorando maiúsculas e acentos é feita dentro do mesmo tipo."""
        preferencias.adicionar("excluir_empresa", "Estágio")
        preferencias.adicionar("excluir_termo_titulo", "ESTAGIO")
        self.assertEqual(self.valores("excluir_empresa"), ["Estágio"])
        self.assertEqual(self.valores("excluir_termo_titulo"), ["ESTAGIO"])

    def test_origem_diferente_nao_torna_a_regra_diferente(self):
        """estrutura-tecnica.md, 4.6: a identidade da regra é tipo e valor; a origem (manual ou id de vaga) não conta."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        with self.assertRaises(ErroPreferencia) as ctx:
            preferencias.adicionar("excluir_empresa", "Empresa Alfa", origem="linkedin-1")
        self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Alfa"])

    def test_depois_da_recusa_a_regra_original_fica_intacta_e_o_uso_continua(self):
        """estrutura-tecnica.md, 4.6: a recusa não grava nada; a regra original segue como estava e novas regras distintas entram."""
        original = preferencias.adicionar("excluir_empresa", "Empresa Alfa Ltda")
        with self.assertRaises(ErroPreferencia):
            preferencias.adicionar("excluir_empresa", "empresa alfa")
        self.assertEqual(preferencias.listar(), [original])
        nova = preferencias.adicionar("excluir_empresa", "Empresa Beta")
        self.assertEqual(preferencias.listar(), [original, nova])
        self.assertNotEqual(original["id"], nova["id"])

    def test_vazia_na_base_de_dados_a_primeira_regra_entra(self):
        """estrutura-tecnica.md, 4.6: sem regra igual, a regra é gravada normalmente."""
        regra = preferencias.adicionar("excluir_fonte", "linkedin")
        self.assertEqual((regra["tipo"], regra["valor"], regra["origem"]), ("excluir_fonte", "linkedin", "manual"))
        self.assertEqual(preferencias.listar(), [regra])

    def test_regra_removida_deixa_o_valor_livre(self):
        """estrutura-tecnica.md, 4.6: duas regras iguais não existem; com a primeira removida, o valor volta a poder ser registrado."""
        primeira = preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        preferencias.remover(primeira["id"])
        segunda = preferencias.adicionar("excluir_empresa", "EMPRESA ALFA")
        self.assertEqual(preferencias.listar(), [segunda])


class TestEditarRecusaRepetida(BasePreferencias):
    def test_editar_para_o_valor_de_outra_regra_do_mesmo_tipo_e_recusado(self):
        """estrutura-tecnica.md, 4.6: editar recusa a repetida, dizendo que nada foi gravado."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        outra = preferencias.adicionar("excluir_termo_titulo", "Júnior")
        with self.assertRaises(ErroPreferencia) as ctx:
            preferencias.editar(outra["id"], "Estágio")
        self.assertRecusaDiz_nada_gravado(ctx.exception)

    def test_regra_continua_com_o_valor_antigo_depois_da_recusa(self):
        """estrutura-tecnica.md, 4.6: editar recusa a repetida e nada é gravado; a regra continua com o valor antigo."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        segunda = preferencias.adicionar("excluir_empresa", "Empresa Beta")
        with self.assertRaises(ErroPreferencia):
            preferencias.editar(segunda["id"], "Empresa Alfa")
        regras = {r["id"]: r for r in preferencias.listar()}
        self.assertEqual(regras[segunda["id"]]["valor"], "Empresa Beta")
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Alfa", "Empresa Beta"])

    def test_nada_e_gravado_depois_da_edicao_recusada_nem_arquivo_nem_eventos(self):
        """estrutura-tecnica.md, 4.6: editar recusa a repetida dizendo que nada foi gravado (arquivo e log de eventos intactos)."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        outra = preferencias.adicionar("excluir_termo_titulo", "Júnior")
        antes = self.foto()
        n_eventos = len(armazem.ler_eventos())
        with self.assertRaises(ErroPreferencia):
            preferencias.editar(outra["id"], "Estágio")
        self.assertEqual(self.foto(), antes)
        self.assertEqual(len(armazem.ler_eventos()), n_eventos)

    def test_editar_para_variante_de_maiusculas_acentos_e_pontuacao_de_outra_regra_e_recusado(self):
        """estrutura-tecnica.md, 4.6: o mesmo valor ignora maiúsculas, acentos e pontuação também na edição."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        outra = preferencias.adicionar("excluir_termo_titulo", "Júnior")
        for variante in ["ESTÁGIO", "estagio", "Estagio!", "estágio."]:
            with self.subTest(variante=variante):
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.editar(outra["id"], variante)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio", "Júnior"])

    def test_editar_empresa_para_variante_com_sufixo_de_outra_empresa_e_recusado(self):
        """estrutura-tecnica.md, 4.6: para empresa, o mesmo valor também ignora sufixos como Ltda e S.A., na edição."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa Ltda")
        outra = preferencias.adicionar("excluir_empresa", "Empresa Beta")
        for variante in ["Empresa Alfa", "EMPRESA ALFA S.A.", "empresa alfa ltda.", "Empresa Alfa S.A"]:
            with self.subTest(variante=variante):
                with self.assertRaises(ErroPreferencia) as ctx:
                    preferencias.editar(outra["id"], variante)
                self.assertRecusaDiz_nada_gravado(ctx.exception)
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Alfa Ltda", "Empresa Beta"])

    def test_editar_para_o_proprio_valor_atual_nao_e_duplicata_dela_mesma(self):
        """estrutura-tecnica.md, 4.6: editar uma regra para o próprio valor atual é permitido; a regra não é duplicata dela mesma."""
        regra = preferencias.adicionar("excluir_empresa", "Empresa Alfa Ltda")
        editada = preferencias.editar(regra["id"], "Empresa Alfa Ltda")
        self.assertEqual(editada["id"], regra["id"])
        self.assertEqual(editada["valor"], "Empresa Alfa Ltda")
        self.assertEqual(preferencias.listar(), [regra])

    def test_editar_para_o_proprio_valor_atual_com_outras_regras_na_lista(self):
        """estrutura-tecnica.md, 4.6: o próprio valor atual não é duplicata dela mesma, mesmo com outras regras do mesmo tipo."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        alvo = preferencias.adicionar("excluir_termo_titulo", "Júnior")
        preferencias.adicionar("excluir_termo_titulo", "Trainee")
        editada = preferencias.editar(alvo["id"], "Júnior")
        self.assertEqual(editada["valor"], "Júnior")
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio", "Júnior", "Trainee"])

    def test_editar_para_variante_do_proprio_valor_atual_e_permitido(self):
        """estrutura-tecnica.md, 4.6: só outra regra conta como duplicata; trocar o valor por uma variante dele mesmo (maiúsculas, acento, sufixo) é permitido."""
        regra = preferencias.adicionar("excluir_empresa", "Empresa Alfa Ltda")
        preferencias.adicionar("excluir_empresa", "Empresa Beta")
        editada = preferencias.editar(regra["id"], "EMPRESA ALFA S.A.")
        self.assertEqual(editada["valor"], "EMPRESA ALFA S.A.")
        self.assertEqual(self.valores("excluir_empresa"), ["EMPRESA ALFA S.A.", "Empresa Beta"])

    def test_editar_para_valor_novo_continua_funcionando(self):
        """estrutura-tecnica.md, 4.6: valor que não repete nenhuma outra regra do tipo é aceito na edição."""
        regra = preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        preferencias.adicionar("excluir_empresa", "Empresa Beta")
        editada = preferencias.editar(regra["id"], "Empresa Gama")
        self.assertEqual(editada["valor"], "Empresa Gama")
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Gama", "Empresa Beta"])

    def test_valor_deixado_pela_edicao_fica_livre_para_outra_regra(self):
        """estrutura-tecnica.md, 4.6: depois que a regra muda de valor, ninguém mais tem o valor antigo, que pode ser registrado de novo."""
        regra = preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        preferencias.editar(regra["id"], "Empresa Gama")
        nova = preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        self.assertEqual(self.valores("excluir_empresa"), ["Empresa Gama", "Empresa Alfa"])
        self.assertNotEqual(nova["id"], regra["id"])

    def test_editar_para_valor_que_so_existe_em_outro_tipo_e_permitido(self):
        """estrutura-tecnica.md, 4.6: a repetição é só dentro do mesmo tipo; o valor de uma regra de outro tipo não bloqueia a edição."""
        preferencias.adicionar("excluir_empresa", "Alfa")
        termo = preferencias.adicionar("excluir_termo_titulo", "Beta")
        editada = preferencias.editar(termo["id"], "Alfa")
        self.assertEqual(editada["valor"], "Alfa")
        self.assertEqual(self.valores("excluir_empresa"), ["Alfa"])
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Alfa"])

    def test_edicao_recusada_nao_mexe_nas_outras_regras_nem_na_ordem(self):
        """estrutura-tecnica.md, 4.6: a recusa não grava nada; a lista inteira continua como estava."""
        preferencias.adicionar("excluir_empresa", "Empresa Alfa")
        preferencias.adicionar("nota_livre", "contexto")
        alvo = preferencias.adicionar("excluir_empresa", "Empresa Beta")
        preferencias.adicionar("excluir_fonte", "linkedin")
        antes = preferencias.listar()
        with self.assertRaises(ErroPreferencia):
            preferencias.editar(alvo["id"], "empresa alfa ltda")
        self.assertEqual(preferencias.listar(), antes)


class TestNotaLivreNaoTemRestricao(BasePreferencias):
    def test_nota_livre_repetida_pode_ser_adicionada(self):
        """estrutura-tecnica.md, 4.6: a nota_livre não tem a restrição de repetida, porque é contexto e não filtro."""
        a = preferencias.adicionar("nota_livre", "Prefiro times pequenos")
        b = preferencias.adicionar("nota_livre", "Prefiro times pequenos")
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(self.valores("nota_livre"), ["Prefiro times pequenos", "Prefiro times pequenos"])

    def test_nota_livre_repetida_com_variacao_de_maiusculas_acentos_e_pontuacao_tambem(self):
        """estrutura-tecnica.md, 4.6: nenhuma forma de repetição é recusada na nota_livre."""
        preferencias.adicionar("nota_livre", "Atenção ao horário")
        preferencias.adicionar("nota_livre", "ATENCAO AO HORARIO!")
        preferencias.adicionar("nota_livre", "atenção ao horário.")
        self.assertEqual(len(self.valores("nota_livre")), 3)

    def test_adicionar_nota_livre_repetida_grava_arquivo_e_evento(self):
        """estrutura-tecnica.md, 4.6: a nota repetida é gravada de fato (arquivo e log de eventos mudam)."""
        preferencias.adicionar("nota_livre", "contexto")
        antes = self.foto()
        preferencias.adicionar("nota_livre", "contexto")
        depois = self.foto()
        self.assertNotEqual(depois[0], antes[0])
        self.assertNotEqual(depois[1], antes[1])
        gravado = json.loads(depois[0].decode("utf-8"))
        self.assertEqual([r["valor"] for r in gravado["regras"]], ["contexto", "contexto"])

    def test_editar_nota_livre_para_o_valor_de_outra_nota_e_permitido(self):
        """estrutura-tecnica.md, 4.6: a nota_livre não tem a restrição de repetida, nem na edição."""
        preferencias.adicionar("nota_livre", "contexto")
        outra = preferencias.adicionar("nota_livre", "outra nota")
        editada = preferencias.editar(outra["id"], "contexto")
        self.assertEqual(editada["valor"], "contexto")
        self.assertEqual(self.valores("nota_livre"), ["contexto", "contexto"])

    def test_editar_nota_livre_para_variante_de_outra_nota_e_permitido(self):
        """estrutura-tecnica.md, 4.6: nenhuma forma de repetição é recusada na nota_livre, nem na edição."""
        preferencias.adicionar("nota_livre", "Atenção ao horário")
        outra = preferencias.adicionar("nota_livre", "outra nota")
        editada = preferencias.editar(outra["id"], "ATENCAO AO HORARIO!")
        self.assertEqual(editada["valor"], "ATENCAO AO HORARIO!")
        self.assertEqual(len(self.valores("nota_livre")), 2)

    def test_editar_nota_livre_para_o_proprio_valor_funciona(self):
        """estrutura-tecnica.md, 4.6: editar uma regra para o próprio valor atual é permitido, inclusive na nota_livre."""
        nota = preferencias.adicionar("nota_livre", "contexto")
        editada = preferencias.editar(nota["id"], "contexto")
        self.assertEqual(editada["valor"], "contexto")
        self.assertEqual(preferencias.listar(), [nota])

    def test_nota_livre_nao_bloqueia_regras_de_filtro_com_o_mesmo_valor(self):
        """estrutura-tecnica.md, 4.6: a nota_livre é outro tipo; uma regra de filtro com o mesmo valor entra, e uma repetida dela é recusada."""
        preferencias.adicionar("nota_livre", "Estágio")
        preferencias.adicionar("nota_livre", "Estágio")
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        with self.assertRaises(ErroPreferencia):
            preferencias.adicionar("excluir_termo_titulo", "estagio")
        self.assertEqual(self.valores("nota_livre"), ["Estágio", "Estágio"])
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio"])


class TestLinhaDeComando(BasePreferencias):
    def test_adicionar_repetida_pela_linha_de_comando_sai_com_codigo_1_e_erro_em_json(self):
        """preferencias (descrição do módulo): erros saem em JSON, em stderr, com código 1; estrutura-tecnica.md, 4.6: a mensagem diz que nada foi gravado."""
        codigo, saida, erro = self.chamar_main("adicionar", "--tipo", "excluir_empresa", "--valor", "Empresa Alfa Ltda")
        self.assertIn(codigo, (0, None))
        antes = self.foto()
        codigo, saida, erro = self.chamar_main("adicionar", "--tipo", "excluir_empresa", "--valor", "empresa alfa")
        self.assertEqual(codigo, 1)
        self.assertEqual(saida.strip(), "")
        mensagem = json.loads(erro.strip())
        self.assertIn("nada foi gravado", json.dumps(mensagem, ensure_ascii=False).lower())
        self.assertEqual(self.foto(), antes)

    def test_editar_repetida_pela_linha_de_comando_sai_com_codigo_1_e_erro_em_json(self):
        """preferencias (descrição do módulo): erros saem em JSON, em stderr, com código 1; estrutura-tecnica.md, 4.6: a mensagem diz que nada foi gravado."""
        preferencias.adicionar("excluir_termo_titulo", "Estágio")
        outra = preferencias.adicionar("excluir_termo_titulo", "Júnior")
        antes = self.foto()
        codigo, saida, erro = self.chamar_main("editar", "--id", outra["id"], "--valor", "ESTAGIO")
        self.assertEqual(codigo, 1)
        self.assertEqual(saida.strip(), "")
        mensagem = json.loads(erro.strip())
        self.assertIn("nada foi gravado", json.dumps(mensagem, ensure_ascii=False).lower())
        self.assertEqual(self.foto(), antes)
        self.assertEqual(self.valores("excluir_termo_titulo"), ["Estágio", "Júnior"])

    def test_nota_livre_repetida_pela_linha_de_comando_e_aceita(self):
        """estrutura-tecnica.md, 4.6: a nota_livre repetida não é recusada, também pela linha de comando."""
        for _ in range(2):
            codigo, saida, erro = self.chamar_main("adicionar", "--tipo", "nota_livre", "--valor", "contexto")
            self.assertIn(codigo, (0, None))
            self.assertEqual(erro.strip(), "")
        self.assertEqual(self.valores("nota_livre"), ["contexto", "contexto"])


if __name__ == "__main__":
    unittest.main()
