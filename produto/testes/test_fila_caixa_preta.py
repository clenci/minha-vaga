"""Testes de caixa-preta da fila de decisão (fila.py).

Escritos a partir do contrato (docs/ e schemas/) e da interface pública do módulo, sem ler a implementação.
Cada teste cita a afirmação do contrato de que deriva. O esperado está escrito literalmente, nunca calculado
pela própria função testada.
"""
import datetime
import json
import math
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import fila  # noqa: E402

RAIZ = apoio.RAIZ
ALVO = "Liderança de engenharia"
MOTIVOS = ("fora_do_que_busco", "salario_abaixo_do_piso", "local_ou_modalidade", "nivel_ou_escopo")


def data(dias_atras):
    """A data (AAAA-MM-DD) de `dias_atras` dias antes de 2026-12-20, a data fixada dos testes."""
    return (datetime.date(2026, 12, 20) - datetime.timedelta(days=dias_atras)).isoformat()


class BaseFila(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        armazem.iniciar()
        armazem.gravar_alvo(apoio.alvo(ALVO))

    def avaliada(self, id_, nota=4, dias=1, **mudancas):
        """Grava uma vaga que está na fila: avaliada há `dias` dias."""
        v = apoio.vaga(id_, estado="avaliada", avaliada_em=data(dias), alvo=ALVO,
                       avaliacao=apoio.avaliacao(nota), **mudancas)
        armazem.gravar_vaga(v)
        return v

    def lida(self, id_, **mudancas):
        """Grava uma vaga já lida e ainda sem avaliação (estado nova, com leitura)."""
        v = apoio.vaga(id_, estado="nova", lida_em=data(1), **mudancas)
        armazem.gravar_vaga(v)
        return v

    def ids_fila(self):
        return [v["id"] for v in fila.fila()]

    def prazo(self, dias):
        armazem.gravar_config(apoio.config(expiracao_dias=dias))

    def eventos(self, id_, tipo):
        return [e for e in armazem.ler_eventos(id_) if e["tipo"] == tipo]


class TestOrdemDaFila(BaseFila):
    def test_maior_nota_primeiro(self):
        """docs/estrutura-tecnica.md, 9: "Ordem: nota maior primeiro"."""
        self.avaliada("a-1", nota=3, dias=1)
        self.avaliada("a-2", nota=5, dias=1)
        self.avaliada("a-3", nota=1, dias=1)
        self.avaliada("a-4", nota=4, dias=1)
        self.assertEqual(self.ids_fila(), ["a-2", "a-4", "a-1", "a-3"])

    def test_nota_vence_a_antiguidade(self):
        """Idem: a nota vem antes da data. Uma vaga nota 5 recente passa na frente de uma nota 4 antiga."""
        self.avaliada("a-1", nota=4, dias=4)
        self.avaliada("a-2", nota=5, dias=0)
        self.assertEqual(self.ids_fila(), ["a-2", "a-1"])

    def test_empate_de_nota_a_avaliada_ha_mais_tempo_vem_primeiro(self):
        """docs/estrutura-tecnica.md, 9: "no empate, a avaliada há mais tempo"."""
        self.avaliada("a-1", nota=4, dias=1)
        self.avaliada("a-2", nota=4, dias=4)
        self.avaliada("a-3", nota=4, dias=2)
        self.assertEqual(self.ids_fila(), ["a-2", "a-3", "a-1"])

    def test_empate_de_nota_a_mais_antiga_e_a_que_expira_antes(self):
        """Interface do módulo: "em empate, a mais antiga primeiro (é a que expira antes)"."""
        self.avaliada("a-1", nota=2, dias=3)
        self.avaliada("a-2", nota=2, dias=5)
        primeira = fila.fila()[0]
        self.assertEqual(primeira["id"], "a-2")
        self.prazo(5)
        self.assertEqual([x["id"] for x in fila.expirar(datetime.date(2026, 12, 22))], ["a-2"])

    def test_ordenar_recebe_uma_lista_de_vagas(self):
        """Interface: `ordenar(vagas)`. Mesma ordem da fila: nota maior primeiro, no empate a mais antiga."""
        vs = [apoio.vaga("o-1", estado="avaliada", avaliada_em=data(1), avaliacao=apoio.avaliacao(3)),
              apoio.vaga("o-2", estado="avaliada", avaliada_em=data(2), avaliacao=apoio.avaliacao(5)),
              apoio.vaga("o-3", estado="avaliada", avaliada_em=data(6), avaliacao=apoio.avaliacao(3))]
        self.assertEqual([v["id"] for v in fila.ordenar(vs)], ["o-2", "o-3", "o-1"])

    def test_so_vaga_avaliada_esta_na_fila(self):
        """docs/estrutura-tecnica.md, 5: o estado `avaliada` é "Na fila de decisão". Os outros estados não entram."""
        self.avaliada("a-1")
        self.lida("n-1")
        armazem.gravar_vaga(apoio.vaga("f-1", estado="filtrada", motivo="x"))
        for id_, estado in (("c-1", "candidatar"), ("d-1", "descartada"), ("x-1", "expirada")):
            extra = {"motivo_descarte": "fora_do_que_busco"} if estado == "descartada" else {}
            armazem.gravar_vaga(apoio.vaga(id_, estado=estado, avaliada_em=data(1), alvo=ALVO,
                                           avaliacao=apoio.avaliacao(5), **extra))
        self.assertEqual(self.ids_fila(), ["a-1"])

    def test_fila_vazia(self):
        """docs/interface.md, 3.12: "Fila vazia: Nenhuma vaga avaliada aguardando"."""
        self.assertEqual(fila.fila(), [])
        self.assertEqual(fila.total_de_lotes(), 0)
        self.assertEqual(fila.lote(1), [])

    def test_invariante_ordem_com_vagas_aleatorias(self):
        """docs/estrutura-tecnica.md, 9: nota maior primeiro e, no empate, a mais antiga primeiro (semente fixa)."""
        rnd = random.Random(20261220)
        for i in range(40):
            self.avaliada(f"r-{i}", nota=rnd.randint(1, 5), dias=rnd.randint(0, 4))
        chaves = [(v["avaliacao"]["nota"], v["avaliada_em"]) for v in fila.fila()]
        self.assertEqual(len(chaves), 40)
        for (n1, d1), (n2, d2) in zip(chaves, chaves[1:]):
            self.assertTrue(n1 > n2 or (n1 == n2 and d1 <= d2), f"fora de ordem: {(n1, d1)} antes de {(n2, d2)}")


class TestLotes(BaseFila):
    def test_o_lote_tem_4_vagas(self):
        """docs/estrutura-tecnica.md, 9: "O lote é de 4 vagas"; constante TAMANHO_LOTE."""
        self.assertEqual(fila.TAMANHO_LOTE, 4)
        for i in range(1, 7):
            self.avaliada(f"a-{i}", nota=5)
        self.assertEqual(len(fila.lote(1)), 4)
        self.assertEqual(len(fila.lote(2)), 2)

    def test_total_de_lotes_nos_limites(self):
        """Lotes de 4: 0 vagas, 0 lotes; 1 a 4, um lote; 5 a 8, dois; 9, três (um a menos, igual, um a mais)."""
        esperado = {0: 0, 1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 3}
        self.assertEqual(fila.total_de_lotes(), 0)
        for n in range(1, 10):
            self.avaliada(f"a-{n}", nota=3)
            self.assertEqual(fila.total_de_lotes(), esperado[n], f"com {n} vagas")

    def test_os_lotes_seguem_a_ordem_da_fila_sem_repetir_nem_perder_vaga(self):
        """docs/interface.md, 3.2 e docs/estrutura-tecnica.md, 9: o lote é a fila ordenada, de 4 em 4."""
        rnd = random.Random(7)
        for i in range(11):
            self.avaliada(f"l-{i}", nota=rnd.randint(1, 5), dias=rnd.randint(0, 4))
        todos = self.ids_fila()
        lotes = [[v["id"] for v in fila.lote(k)] for k in (1, 2, 3)]
        self.assertEqual([len(x) for x in lotes], [4, 4, 3])
        self.assertEqual(lotes[0] + lotes[1] + lotes[2], todos)
        self.assertEqual(fila.total_de_lotes(), 3)

    def test_lote_alem_do_ultimo_nao_traz_vaga(self):
        """O lote só traz vagas da fila: depois do último não sobra nenhuma."""
        self.avaliada("a-1")
        self.assertEqual(fila.lote(2), [])

    def test_ids_do_lote_seguem_a_ordem_da_tela(self):
        """docs/estrutura-tecnica.md, 7.7: `lote-ids` dá os ids "na ordem em que a tela os numera"."""
        for i, nota in enumerate((3, 5, 4, 2, 5, 1), start=1):
            self.avaliada(f"a-{i}", nota=nota, dias=i % 3, titulo=f"Cargo {i}", empresa=f"Empresa {i}")
        for numero in (1, 2):
            ids = fila.ids_do_lote(numero)["ids"]
            tela = fila.montar_tela_lote(numero)
            titulos_da_tela = [v["titulo"] for v in sorted(tela["vagas"], key=lambda v: v["numero"])]
            self.assertEqual(titulos_da_tela, ["Cargo " + i.split("-")[1] for i in ids])
        self.assertEqual(fila.ids_do_lote(1)["ids"], [v["id"] for v in fila.lote(1)])
        self.assertEqual(fila.ids_do_lote(2)["ids"], [v["id"] for v in fila.lote(2)])

    def test_ids_do_lote_informa_o_total_de_lotes(self):
        """Interface do módulo: o lote K de N. 5 vagas são 2 lotes de 4 (4 e 1)."""
        for i in range(1, 6):
            self.avaliada(f"a-{i}")
        r = fila.ids_do_lote(1)
        self.assertEqual(len(r["ids"]), 4)
        self.assertEqual(r["total_de_lotes"], 2)
        self.assertEqual(len(fila.ids_do_lote(2)["ids"]), 1)


class TestTelaDoLote(BaseFila):
    def test_quadro_resumo_e_um_cartao_por_vaga_na_mesma_ordem(self):
        """docs/interface.md, 3.2: "quadro-resumo no topo e um cartão por vaga, sempre na mesma ordem"."""
        self.avaliada("a-1", nota=3, titulo="Cargo 1", empresa="Empresa 1")
        self.avaliada("a-2", nota=5, titulo="Cargo 2", empresa="Empresa 2")
        tela = fila.montar_tela_lote(1)
        self.assertEqual([q["titulo"] for q in tela["quadro"]], ["Cargo 2", "Cargo 1"])
        self.assertEqual([v["titulo"] for v in tela["vagas"]], ["Cargo 2", "Cargo 1"])
        self.assertEqual([q["empresa"] for q in tela["quadro"]], ["Empresa 2", "Empresa 1"])
        self.assertEqual([q["numero"] for q in tela["quadro"]], [1, 2])
        self.assertEqual([v["numero"] for v in tela["vagas"]], [1, 2])

    def test_tela_tem_no_maximo_4_vagas(self):
        """docs/interface.md, 3.2: "Tamanho: 4 vagas por lote"."""
        for i in range(1, 8):
            self.avaliada(f"a-{i}")
        tela = fila.montar_tela_lote(1)
        self.assertEqual(len(tela["vagas"]), 4)
        self.assertEqual(len(tela["quadro"]), 4)
        self.assertEqual(len(fila.montar_tela_lote(2)["vagas"]), 3)

    def test_cartao_traz_nota_alvo_resumo_leitura_e_link(self):
        """docs/interface.md, 3.2: título, selo da nota, alvo, `avaliacao.resumo`, "Minha leitura" e link da vaga."""
        av = apoio.avaliacao(5, resumo="Resumo único desta vaga.", leitura="Leitura única desta vaga.")
        armazem.gravar_vaga(apoio.vaga("a-1", estado="avaliada", avaliada_em=data(1), alvo=ALVO, avaliacao=av,
                                       titulo="Cargo X", empresa="Empresa X", url="https://exemplo.com/vaga-x"))
        v = fila.montar_tela_lote(1)["vagas"][0]
        self.assertEqual(v["titulo"], "Cargo X")
        self.assertEqual(v["empresa"], "Empresa X")
        self.assertEqual(v["alvo"], ALVO)
        self.assertIn("5", v["nota_rotulo"])
        self.assertEqual(v["resumo"], "Resumo único desta vaga.")
        self.assertEqual(v["leitura"], "Leitura única desta vaga.")
        self.assertEqual(v["url"], "https://exemplo.com/vaga-x")

    def test_salario_some_quando_a_vaga_nao_informa(self):
        """docs/interface.md, 3.2: "O salário some quando a vaga não informa"; fatores na ordem modalidade, nível, salário, encaixe."""
        self.avaliada("a-1")
        rotulos = [f["rotulo"].lower() for f in fila.montar_tela_lote(1)["vagas"][0]["fatores"]]
        self.assertEqual(rotulos, ["modalidade", "nível", "encaixe"])

    def test_salario_aparece_quando_a_vaga_informa(self):
        """docs/interface.md, 3.2: fatores "modalidade, nível, salário e encaixe"."""
        fatores = {"modalidade": "Remoto", "nivel": "Compatível", "encaixe": "Alto", "salario": "Acima do piso"}
        armazem.gravar_vaga(apoio.vaga("a-1", estado="avaliada", avaliada_em=data(1), alvo=ALVO, salario="R$ 30 mil",
                                       avaliacao=apoio.avaliacao(4, fatores=fatores)))
        fs = fila.montar_tela_lote(1)["vagas"][0]["fatores"]
        self.assertEqual([f["rotulo"].lower() for f in fs], ["modalidade", "nível", "salário", "encaixe"])
        self.assertEqual([f["valor"] for f in fs], ["Remoto", "Compatível", "Acima do piso", "Alto"])

    def test_campo_vazio_nao_aparece(self):
        """docs/estrutura-tecnica.md, 4.4: "Campo vazio é omitido na tela". Atenção "só quando houver"."""
        armazem.gravar_vaga(apoio.vaga("a-1", estado="avaliada", avaliada_em=data(1), alvo=ALVO,
                                       avaliacao=apoio.avaliacao(4, encaixa=[], lacunas=[], atencao=[])))
        v = fila.montar_tela_lote(1)["vagas"][0]
        self.assertFalse(v.get("atencao"))
        self.assertFalse(v.get("lacunas"))
        self.assertFalse(v.get("encaixa"))

    def test_lacuna_atencao_e_encaixa_aparecem_quando_ha(self):
        """docs/interface.md, 3.2: "O que encaixa", "Lacuna" (a vaga pede X / no seu registro: Y) e "Atenção"."""
        av = apoio.avaliacao(4, encaixa=["Liderança de times grandes."], atencao=["Viagens frequentes."],
                             lacunas=[{"vaga_pede": "Go", "seu_registro": "Python"}])
        armazem.gravar_vaga(apoio.vaga("a-1", estado="avaliada", avaliada_em=data(1), alvo=ALVO, avaliacao=av))
        v = fila.montar_tela_lote(1)["vagas"][0]
        self.assertEqual(v["encaixa"]["itens"], ["Liderança de times grandes."])
        self.assertEqual(v["atencao"]["itens"], ["Viagens frequentes."])
        self.assertEqual(v["lacunas"]["itens"], [{"vaga_pede": "Go", "seu_registro": "Python"}])

    def test_tela_de_lote_inexistente_e_erro(self):
        """Erro de entrada: não há tela para um lote sem vagas (a fila está vazia)."""
        with self.assertRaises(fila.ErroFila):
            fila.montar_tela_lote(1)
        self.avaliada("a-1")
        with self.assertRaises(fila.ErroFila):
            fila.montar_tela_lote(2)


class TestDias(BaseFila):
    def test_dias_na_fila_contam_da_avaliacao(self):
        """docs/estrutura-tecnica.md, 4.4: "`avaliada_em` marca a entrada na fila e é de onde conta o prazo"."""
        for dias in (0, 1, 5, 6, 30):
            v = apoio.vaga("d-1", estado="avaliada", avaliada_em=data(dias), avaliacao=apoio.avaliacao(3))
            self.assertEqual(fila.dias_na_fila(v), dias)

    def test_dias_na_fila_nao_dependem_da_captura_nem_da_leitura(self):
        """Idem: a contagem parte de `avaliada_em`, e não de `capturada_em` nem de `lida_em`."""
        v = apoio.vaga("d-1", estado="avaliada", capturada_em=data(40), lida_em=data(30), avaliada_em=data(2),
                       avaliacao=apoio.avaliacao(3))
        self.assertEqual(fila.dias_na_fila(v), 2)

    def test_dias_na_fila_com_data_de_referencia(self):
        """Interface: `dias_na_fila(vaga, hoje)`. De 2026-12-18 a 2026-12-25 são 7 dias."""
        v = apoio.vaga("d-1", estado="avaliada", avaliada_em="2026-12-18", avaliacao=apoio.avaliacao(3))
        self.assertEqual(fila.dias_na_fila(v, datetime.date(2026, 12, 25)), 7)
        self.assertEqual(fila.dias_na_fila(v, datetime.date(2026, 12, 18)), 0)


class TestRegistrarAvaliacao(BaseFila):
    def test_avaliacao_leva_a_vaga_para_a_fila(self):
        """docs/estrutura-tecnica.md, 5: `nova` vai para `avaliada`; 4.4: `avaliada_em` marca a entrada na fila."""
        self.lida("a-1")
        fila.registrar_avaliacao("a-1", ALVO, apoio.avaliacao(4))
        v = armazem.ler_vaga("a-1")
        self.assertEqual(v["estado"], "avaliada")
        self.assertEqual(v["avaliada_em"], "2026-12-20")
        self.assertEqual(v["alvo"], ALVO)
        self.assertEqual(v["avaliacao"]["nota"], 4)
        self.assertEqual(self.ids_fila(), ["a-1"])

    def test_avaliacao_grava_evento(self):
        """docs/estrutura-tecnica.md, 4.8 e 5: toda mudança de estado grava o evento (tipo `avaliacao`, de nova para avaliada)."""
        self.lida("a-1")
        fila.registrar_avaliacao("a-1", ALVO, apoio.avaliacao(4))
        ev = self.eventos("a-1", "avaliacao")
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["de"], ev[0]["para"]), ("nova", "avaliada"))

    def test_avaliacao_so_vale_para_vaga_ja_lida(self):
        """docs/estrutura-tecnica.md, 9: "A avaliação só é aceita para vaga já lida"."""
        armazem.gravar_vaga(apoio.vaga("a-1", estado="nova", lida_em=None))
        with self.assertRaises(fila.ErroFila):
            fila.registrar_avaliacao("a-1", ALVO, apoio.avaliacao(4))
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")
        self.assertEqual(fila.fila(), [])

    def test_avaliacao_so_vale_para_alvo_ativo(self):
        """docs/estrutura-tecnica.md, 9: a avaliação é aceita só "com alvo ativo" (inativo "não entra na busca", 4.1)."""
        armazem.gravar_alvo(apoio.alvo("Alvo parado", ativo=False))
        self.lida("a-1")
        for nome in ("Alvo parado", "Alvo que não existe"):
            with self.assertRaises(fila.ErroFila):
                fila.registrar_avaliacao("a-1", nome, apoio.avaliacao(4))
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")

    def test_vaga_inexistente(self):
        """Erro de entrada: avaliar uma vaga que não existe."""
        with self.assertRaises(fila.ErroFila):
            fila.registrar_avaliacao("zz-9", ALVO, apoio.avaliacao(4))

    def test_nota_vai_de_1_a_5(self):
        """docs/estrutura-tecnica.md, 4.4: `avaliacao.nota` é "inteiro de 1 a 5" (limites: 0 e 6 recusados, 1 e 5 aceitos)."""
        for i, nota in enumerate((1, 5), start=1):
            self.lida(f"ok-{i}")
            fila.registrar_avaliacao(f"ok-{i}", ALVO, apoio.avaliacao(nota))
            self.assertEqual(armazem.ler_vaga(f"ok-{i}")["avaliacao"]["nota"], nota)
        for i, nota in enumerate((0, 6, -1), start=1):
            self.lida(f"mau-{i}")
            with self.assertRaises(Exception):
                fila.registrar_avaliacao(f"mau-{i}", ALVO, apoio.avaliacao(nota))
            self.assertEqual(armazem.ler_vaga(f"mau-{i}")["estado"], "nova")
            self.assertIsNone(armazem.ler_vaga(f"mau-{i}")["avaliacao"])

    def test_no_maximo_3_lacunas(self):
        """docs/estrutura-tecnica.md, 4.4: `avaliacao.lacunas` é "lista de até 3" (3 aceita, 4 recusada)."""
        lacunas = [{"vaga_pede": f"Pede {i}", "seu_registro": "Tem"} for i in range(4)]
        self.lida("a-3")
        fila.registrar_avaliacao("a-3", ALVO, apoio.avaliacao(4, lacunas=lacunas[:3]))
        self.assertEqual(len(armazem.ler_vaga("a-3")["avaliacao"]["lacunas"]), 3)
        self.lida("a-4")
        with self.assertRaises(Exception):
            fila.registrar_avaliacao("a-4", ALVO, apoio.avaliacao(4, lacunas=lacunas))
        self.assertEqual(armazem.ler_vaga("a-4")["estado"], "nova")

    def test_fator_salario_so_quando_a_vaga_informa_salario(self):
        """docs/estrutura-tecnica.md, 9: avaliação "sem o fator de salário quando a vaga não informa salário"."""
        fatores = {"modalidade": "Remoto", "nivel": "Compatível", "encaixe": "Alto", "salario": "Acima do piso"}
        self.lida("sem-1")
        with self.assertRaises(fila.ErroFila):
            fila.registrar_avaliacao("sem-1", ALVO, apoio.avaliacao(4, fatores=fatores))
        self.assertEqual(armazem.ler_vaga("sem-1")["estado"], "nova")
        self.lida("com-1", salario="R$ 30 mil")
        fila.registrar_avaliacao("com-1", ALVO, apoio.avaliacao(4, fatores=fatores))
        self.assertEqual(armazem.ler_vaga("com-1")["avaliacao"]["fatores"]["salario"], "Acima do piso")

    def test_vaga_nao_e_avaliada_duas_vezes(self):
        """docs/estrutura-tecnica.md, 5: de `avaliada` só se vai para candidatar, descartada ou expirada."""
        self.avaliada("a-1")
        with self.assertRaises(Exception):
            fila.registrar_avaliacao("a-1", ALVO, apoio.avaliacao(2))
        self.assertEqual(armazem.ler_vaga("a-1")["avaliacao"]["nota"], 4)

    def test_vaga_filtrada_nao_e_avaliada(self):
        """docs/estrutura-tecnica.md, 5: `filtrada` é fim de linha ("(fim)")."""
        armazem.gravar_vaga(apoio.vaga("f-1", estado="filtrada", lida_em=data(1), motivo="Exclusão do alvo"))
        with self.assertRaises(Exception):
            fila.registrar_avaliacao("f-1", ALVO, apoio.avaliacao(4))
        self.assertEqual(armazem.ler_vaga("f-1")["estado"], "filtrada")


class TestAvaliarLote(BaseFila):
    def arquivo(self, id_, avaliacao):
        pasta = Path(armazem.pasta_brutos())
        pasta.mkdir(parents=True, exist_ok=True)
        caminho = pasta / f"avaliacao-{id_}.json"
        caminho.write_text(json.dumps(avaliacao, ensure_ascii=False), encoding="utf-8")
        return str(caminho)

    def test_registra_uma_avaliacao_por_vaga(self):
        """docs/estrutura-tecnica.md, 7.7: `avaliar-lote` registra "uma avaliação por arquivo"."""
        self.lida("a-1")
        self.lida("a-2")
        resposta = [{"id": "a-1", "alvo": ALVO, "arquivo": self.arquivo("a-1", apoio.avaliacao(5))},
                    {"id": "a-2", "alvo": ALVO, "arquivo": self.arquivo("a-2", apoio.avaliacao(2))}]
        r = fila.avaliar_lote(resposta)
        self.assertEqual(r["erros"], [])
        self.assertEqual(sorted(x["id"] for x in r["registradas"]), ["a-1", "a-2"])
        self.assertEqual(armazem.ler_vaga("a-1")["avaliacao"]["nota"], 5)
        self.assertEqual(armazem.ler_vaga("a-2")["avaliacao"]["nota"], 2)
        self.assertEqual(self.ids_fila(), ["a-1", "a-2"])

    def test_uma_falha_nao_cancela_as_outras(self):
        """Interface: "Uma falha não cancela as outras"; docs/interface.md, 3.12: "falha parcial não cancela o resto"."""
        self.lida("a-1")
        self.lida("a-2")
        self.lida("a-3")
        resposta = [{"id": "a-1", "alvo": ALVO, "arquivo": self.arquivo("a-1", apoio.avaliacao(9))},
                    {"id": "a-2", "alvo": ALVO, "arquivo": self.arquivo("a-2", apoio.avaliacao(3))},
                    {"id": "a-3", "alvo": ALVO, "arquivo": str(Path(armazem.pasta_brutos()) / "nao-existe.json")}]
        r = fila.avaliar_lote(resposta)
        self.assertEqual([x["id"] for x in r["registradas"]], ["a-2"])
        self.assertEqual(sorted(x["id"] for x in r["erros"]), ["a-1", "a-3"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "avaliada")
        self.assertEqual(armazem.ler_vaga("a-3")["estado"], "nova")

    def test_entrada_com_erro_do_avaliador_vira_erro_sem_gravar(self):
        """Interface: a resposta traz, por vaga, `arquivo` (avaliação gravada) ou `erro`. Com `erro`, nada é gravado."""
        self.lida("a-1")
        self.lida("a-2")
        r = fila.avaliar_lote([{"id": "a-1", "erro": "descrição ilegível"},
                               {"id": "a-2", "alvo": ALVO, "arquivo": self.arquivo("a-2", apoio.avaliacao(4))}])
        self.assertEqual([x["id"] for x in r["erros"]], ["a-1"])
        self.assertEqual([x["id"] for x in r["registradas"]], ["a-2"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")
        self.assertIsNone(armazem.ler_vaga("a-1")["avaliacao"])

    def test_resposta_vazia_nao_registra_nada(self):
        """Uma resposta sem vagas não registra nem falha nada."""
        r = fila.avaliar_lote([])
        self.assertEqual(r["registradas"], [])
        self.assertEqual(r["erros"], [])

    def test_o_resultado_traz_a_nota_e_o_alvo(self):
        """docs/estrutura-tecnica.md, 7.7: o lote registrado informa o que foi gravado (id, nota e alvo)."""
        self.lida("a-1")
        r = fila.avaliar_lote([{"id": "a-1", "alvo": ALVO, "arquivo": self.arquivo("a-1", apoio.avaliacao(4))}])
        self.assertEqual(r["registradas"][0]["id"], "a-1")
        self.assertEqual(r["registradas"][0]["nota"], 4)
        self.assertEqual(r["registradas"][0]["alvo"], ALVO)


class TestDecidir(BaseFila):
    def test_candidatar_tira_a_vaga_da_fila(self):
        """docs/plano-de-produto.md, 3.1 e 3 (job Decidir): "A vaga saiu da fila"; estado `candidatar` (estrutura, 5)."""
        self.avaliada("a-1")
        self.avaliada("a-2")
        fila.decidir("a-1", "candidatar")
        v = armazem.ler_vaga("a-1")
        self.assertEqual(v["estado"], "candidatar")
        self.assertEqual(v["decidida_em"], "2026-12-20")
        self.assertIsNone(v["motivo_descarte"])
        self.assertEqual(self.ids_fila(), ["a-2"])

    def test_descartar_registra_o_motivo(self):
        """docs/plano-de-produto.md, 3.2: quatro motivos fixos; job Decidir: "o motivo do descarte ficou registrado"."""
        for i, motivo in enumerate(MOTIVOS, start=1):
            self.avaliada(f"a-{i}")
            fila.decidir(f"a-{i}", "descartar", motivo=motivo)
            v = armazem.ler_vaga(f"a-{i}")
            self.assertEqual(v["estado"], "descartada")
            self.assertEqual(v["motivo_descarte"], motivo)
            self.assertEqual(v["decidida_em"], "2026-12-20")
        self.assertEqual(fila.fila(), [])

    def test_descartar_guarda_a_nota_livre(self):
        """docs/plano-de-produto.md, 3.2: "mais campo livre"; estrutura, 4.4: `motivo_descarte_nota` "Campo livre opcional"."""
        self.avaliada("a-1")
        self.avaliada("a-2")
        fila.decidir("a-1", "descartar", motivo="local_ou_modalidade", nota="Presencial cinco dias por semana.")
        fila.decidir("a-2", "descartar", motivo="nivel_ou_escopo")
        self.assertEqual(armazem.ler_vaga("a-1")["motivo_descarte_nota"], "Presencial cinco dias por semana.")
        self.assertIsNone(armazem.ler_vaga("a-2")["motivo_descarte_nota"])

    def test_descartar_exige_um_dos_quatro_motivos(self):
        """docs/estrutura-tecnica.md, 9: "O descarte exige um dos quatro motivos fixos"."""
        self.avaliada("a-1")
        for motivo in (None, "", "outro", "Fora do que busco", "expirada"):
            with self.assertRaises(fila.ErroFila, msg=repr(motivo)):
                fila.decidir("a-1", "descartar", motivo=motivo)
        v = armazem.ler_vaga("a-1")
        self.assertEqual(v["estado"], "avaliada")
        self.assertIsNone(v["decidida_em"])
        self.assertEqual(self.ids_fila(), ["a-1"])

    def test_so_ha_duas_saidas(self):
        """docs/plano-de-produto.md, 3.1: "Duas saídas: candidatar ou descartar"."""
        self.avaliada("a-1")
        for decisao in ("talvez", "adiar", "expirar", "", None):
            with self.assertRaises(fila.ErroFila, msg=repr(decisao)):
                fila.decidir("a-1", decisao)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")

    def test_a_pessoa_pode_trocar_o_alvo_na_decisao(self):
        """docs/plano-de-produto.md, 2.2: "A pessoa pode trocar o alvo na hora de decidir"."""
        armazem.gravar_alvo(apoio.alvo("Outro alvo"))
        self.avaliada("a-1")
        fila.decidir("a-1", "candidatar", alvo="Outro alvo")
        self.assertEqual(armazem.ler_vaga("a-1")["alvo"], "Outro alvo")
        self.avaliada("a-2")
        fila.decidir("a-2", "candidatar")
        self.assertEqual(armazem.ler_vaga("a-2")["alvo"], ALVO)

    def test_decisao_grava_evento(self):
        """docs/estrutura-tecnica.md, 4.8 e 5: o evento `decisao` registra de avaliada para o novo estado."""
        self.avaliada("a-1")
        self.avaliada("a-2")
        fila.decidir("a-1", "candidatar")
        fila.decidir("a-2", "descartar", motivo="fora_do_que_busco")
        e1, e2 = self.eventos("a-1", "decisao"), self.eventos("a-2", "decisao")
        self.assertEqual([(e["de"], e["para"]) for e in e1], [("avaliada", "candidatar")])
        self.assertEqual([(e["de"], e["para"]) for e in e2], [("avaliada", "descartada")])

    def test_vaga_decidida_nao_volta_a_ser_decidida(self):
        """docs/estrutura-tecnica.md, 5: de `candidatar` e de `descartada` não se volta à fila ("sem estado intermediário")."""
        self.avaliada("a-1")
        self.avaliada("a-2")
        fila.decidir("a-1", "candidatar")
        fila.decidir("a-2", "descartar", motivo="fora_do_que_busco")
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-1", "descartar", motivo="fora_do_que_busco")
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-2", "candidatar")
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "candidatar")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "descartada")

    def test_so_decide_vaga_que_esta_na_fila(self):
        """docs/estrutura-tecnica.md, 5: só `avaliada` vai para candidatar ou descartada."""
        self.lida("n-1")
        armazem.gravar_vaga(apoio.vaga("x-1", estado="expirada", avaliada_em=data(9), alvo=ALVO,
                                       avaliacao=apoio.avaliacao(3), motivo="Passou do prazo"))
        for id_ in ("n-1", "x-1", "nao-existe-1"):
            with self.assertRaises(fila.ErroFila, msg=id_):
                fila.decidir(id_, "candidatar")
        self.assertEqual(armazem.ler_vaga("n-1")["estado"], "nova")
        self.assertEqual(armazem.ler_vaga("x-1")["estado"], "expirada")


class TestDecidirLote(BaseFila):
    def test_aplica_varias_decisoes(self):
        """Interface: `decidir_lote` "Aplica várias decisões"."""
        for i in range(1, 5):
            self.avaliada(f"a-{i}", nota=5)
        r = fila.decidir_lote([{"id": "a-1", "decisao": "candidatar"},
                               {"id": "a-2", "decisao": "descartar", "motivo": "salario_abaixo_do_piso"},
                               {"id": "a-3", "decisao": "candidatar"}])
        self.assertEqual(r["erros"], [])
        self.assertEqual(sorted(x["id"] for x in r["decididas"]), ["a-1", "a-2", "a-3"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "candidatar")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "descartada")
        self.assertEqual(armazem.ler_vaga("a-2")["motivo_descarte"], "salario_abaixo_do_piso")
        self.assertEqual(armazem.ler_vaga("a-3")["estado"], "candidatar")
        self.assertEqual(self.ids_fila(), ["a-4"])

    def test_uma_falha_nao_cancela_as_outras(self):
        """docs/estrutura-tecnica.md, 9: "Se uma decisão do lote falha, as outras seguem"."""
        for i in range(1, 4):
            self.avaliada(f"a-{i}", nota=5)
        r = fila.decidir_lote([{"id": "a-1", "decisao": "descartar"},  # sem motivo: recusada
                               {"id": "a-2", "decisao": "candidatar"},
                               {"id": "nao-existe-1", "decisao": "candidatar"}])
        self.assertEqual([x["id"] for x in r["decididas"]], ["a-2"])
        self.assertEqual(sorted(x["id"] for x in r["erros"]), ["a-1", "nao-existe-1"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "candidatar")

    def test_lote_sem_decisoes_nao_muda_nada(self):
        """Nenhuma decisão, nenhuma mudança: a vaga "não decidida fica na fila" (estrutura, 7: skill de triagem)."""
        self.avaliada("a-1")
        r = fila.decidir_lote([])
        self.assertEqual((r["decididas"], r["erros"]), ([], []))
        self.assertEqual(self.ids_fila(), ["a-1"])


class TestExpiracao(BaseFila):
    def test_prazo_padrao_e_5_dias(self):
        """docs/plano-de-produto.md, 0.9: "Sugestão: 5 dias"; docs/estrutura-tecnica.md, 9: "O padrão é 5 dias"."""
        self.assertEqual(armazem.ler_config()["expiracao_dias"], 5)

    def test_expira_so_quando_passa_do_prazo_e_nao_quando_iguala(self):
        """docs/estrutura-tecnica.md, 9: "a vaga expira quando os dias na fila passam do prazo, não quando o igualam"."""
        self.avaliada("d4", dias=4)
        self.avaliada("d5", dias=5)
        self.avaliada("d6", dias=6)
        self.avaliada("d7", dias=7)
        fila.expirar()
        self.assertEqual(armazem.ler_vaga("d4")["estado"], "avaliada")
        self.assertEqual(armazem.ler_vaga("d5")["estado"], "avaliada")
        self.assertEqual(armazem.ler_vaga("d6")["estado"], "expirada")
        self.assertEqual(armazem.ler_vaga("d7")["estado"], "expirada")
        self.assertEqual(sorted(self.ids_fila()), ["d4", "d5"])

    def test_prazo_e_o_da_configuracao(self):
        """docs/estrutura-tecnica.md, 3: `expiracao_dias` é o prazo da fila (limites com 3 e com 10 dias)."""
        for prazo in (3, 10):
            with self.subTest(prazo=prazo):
                self.prazo(prazo)
                for dias in (prazo - 1, prazo, prazo + 1):
                    self.avaliada(f"p{prazo}-{dias}", dias=dias)
                fila.expirar()
                self.assertEqual(armazem.ler_vaga(f"p{prazo}-{prazo - 1}")["estado"], "avaliada")
                self.assertEqual(armazem.ler_vaga(f"p{prazo}-{prazo}")["estado"], "avaliada")
                self.assertEqual(armazem.ler_vaga(f"p{prazo}-{prazo + 1}")["estado"], "expirada")

    def test_prazo_conta_da_avaliacao_e_nao_da_captura(self):
        """docs/estrutura-tecnica.md, 3: "Conta da avaliação (`avaliada_em`)"; o prazo é "da fila, e não da vaga na fonte"."""
        self.avaliada("a-1", dias=1, capturada_em=data(60), lida_em=data(50), publicada=data(90))
        self.assertEqual(fila.expirar(), [])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")

    def test_expirar_devolve_as_vagas_para_avisar(self):
        """Interface: `expirar` "Devolve as que expiraram, para avisar a pessoa"; a pessoa é avisada quando expira."""
        self.avaliada("a-1", dias=6, titulo="Cargo 1", empresa="Empresa 1")
        self.avaliada("a-2", dias=9, titulo="Cargo 2", empresa="Empresa 2")
        self.avaliada("a-3", dias=2)
        r = fila.expirar()
        self.assertEqual(sorted(x["id"] for x in r), ["a-1", "a-2"])
        por_id = {x["id"]: x for x in r}
        self.assertEqual(por_id["a-1"]["titulo"], "Cargo 1")
        self.assertEqual(por_id["a-1"]["empresa"], "Empresa 1")
        self.assertEqual(por_id["a-2"]["empresa"], "Empresa 2")

    def test_sem_aviso_antes_de_expirar(self):
        """docs/plano-de-produto.md, 3.4: "Não há aviso antes". Vagas ainda no prazo não aparecem em `expirar`."""
        self.avaliada("a-1", dias=5)
        self.avaliada("a-2", dias=4)
        self.avaliada("a-3", dias=0)
        self.assertEqual(fila.expirar(), [])

    def test_expirar_de_novo_nao_devolve_a_mesma_vaga(self):
        """A vaga expirada sai da fila: avisa-se uma vez só."""
        self.avaliada("a-1", dias=8)
        self.assertEqual([x["id"] for x in fila.expirar()], ["a-1"])
        self.assertEqual(fila.expirar(), [])

    def test_vaga_expirada_guarda_o_motivo_e_a_avaliacao(self):
        """docs/estrutura-tecnica.md, 4.4 e 5: `motivo` guarda o do prazo; "A vaga continua guardada, com a descrição"."""
        self.avaliada("a-1", dias=8, descricao_arquivo="dados/vagas/a-1.md")
        fila.expirar()
        v = armazem.ler_vaga("a-1")
        self.assertEqual(v["estado"], "expirada")
        self.assertTrue(v["motivo"])
        self.assertIsNone(v["motivo_descarte"])
        self.assertEqual(v["descricao_arquivo"], "dados/vagas/a-1.md")
        self.assertEqual(v["avaliacao"]["nota"], 4)
        self.assertEqual(v["avaliada_em"], data(8))
        self.assertEqual(v["titulo"], "Head de Engenharia")

    def test_expiracao_grava_um_evento_por_vaga(self):
        """docs/estrutura-tecnica.md, 9: a expiração "grava um evento `expiracao` por vaga"."""
        self.avaliada("a-1", dias=8)
        self.avaliada("a-2", dias=7)
        self.avaliada("a-3", dias=1)
        fila.expirar()
        for id_ in ("a-1", "a-2"):
            ev = self.eventos(id_, "expiracao")
            self.assertEqual([(e["de"], e["para"]) for e in ev], [("avaliada", "expirada")], id_)
        self.assertEqual(self.eventos("a-3", "expiracao"), [])

    def test_so_expira_vaga_que_esta_na_fila(self):
        """Interface: `expirar` atua nas "vagas da fila". Vaga já decidida, mesmo antiga, não muda."""
        self.avaliada("a-1", dias=20)
        fila.decidir("a-1", "candidatar")
        armazem.gravar_vaga(apoio.vaga("n-1", estado="nova", capturada_em=data(40), lida_em=data(40)))
        self.assertEqual(fila.expirar(), [])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "candidatar")
        self.assertEqual(armazem.ler_vaga("n-1")["estado"], "nova")

    def test_expirar_com_data_de_referencia(self):
        """Interface: `expirar(hoje)`. Avaliada em 2026-12-20, prazo 5: em 2026-12-25 (5 dias) fica; em 2026-12-26 (6) expira."""
        self.avaliada("a-1", dias=0)
        self.assertEqual(fila.expirar(datetime.date(2026, 12, 25)), [])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")
        self.assertEqual([x["id"] for x in fila.expirar(datetime.date(2026, 12, 26))], ["a-1"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "expirada")

    def test_vaga_expirada_nao_volta_para_a_fila(self):
        """docs/estrutura-tecnica.md, 5: `expirada` é fim. Não pode mais ser decidida."""
        self.avaliada("a-1", dias=8)
        fila.expirar()
        with self.assertRaises(fila.ErroFila):
            fila.decidir("a-1", "candidatar")
        self.assertEqual(fila.fila(), [])


class TestConfirmacaoDoLote(BaseFila):
    def decidir_e_confirmar(self, decisoes):
        return fila.montar_tela_confirmacao_lote(fila.decidir_lote(decisoes))

    def rotulos(self, tela):
        return [linha["rotulo"].lower() for linha in tela["linhas"]]

    def test_so_candidaturas_a_linha_de_descartadas_some(self):
        """docs/interface.md, 3.11: "A linha de um tipo sem decisões some"."""
        for i in range(1, 4):
            self.avaliada(f"a-{i}", titulo=f"Cargo {i}", empresa=f"Empresa {i}")
        tela = self.decidir_e_confirmar([{"id": "a-1", "decisao": "candidatar"}])
        self.assertFalse([r for r in self.rotulos(tela) if "descart" in r])
        self.assertTrue([r for r in self.rotulos(tela) if "candidatar" in r])
        texto = json.dumps(tela, ensure_ascii=False)
        self.assertIn("Cargo 1", texto)
        self.assertIn("Empresa 1", texto)

    def test_so_descartes_a_linha_de_candidatar_some(self):
        """docs/interface.md, 3.11: "A linha de um tipo sem decisões some" e descartadas "com o motivo"."""
        for i in range(1, 4):
            self.avaliada(f"a-{i}", titulo=f"Cargo {i}", empresa=f"Empresa {i}")
        tela = self.decidir_e_confirmar([{"id": "a-1", "decisao": "descartar", "motivo": "local_ou_modalidade"}])
        self.assertFalse([r for r in self.rotulos(tela) if "candidatar" in r])
        linha = [l for l in tela["linhas"] if "descart" in l["rotulo"].lower()]
        self.assertEqual(len(linha), 1)
        self.assertIn("Empresa 1", linha[0]["valor"])
        self.assertIn("local ou modalidade", linha[0]["valor"].lower())

    def test_mostra_o_motivo_de_cada_descarte(self):
        """docs/interface.md, 3.11: "descartadas com o motivo" (motivos: docs/interface.md, 3.2)."""
        legendas = {"fora_do_que_busco": "fora do que busco", "salario_abaixo_do_piso": "salário abaixo do piso",
                    "local_ou_modalidade": "local ou modalidade", "nivel_ou_escopo": "nível ou escopo"}
        decisoes = []
        for i, motivo in enumerate(MOTIVOS, start=1):
            self.avaliada(f"a-{i}", nota=5, empresa=f"Empresa {i}")
            decisoes.append({"id": f"a-{i}", "decisao": "descartar", "motivo": motivo})
        tela = self.decidir_e_confirmar(decisoes)
        valores = " ".join(l["valor"] for l in tela["linhas"]).lower()
        for legenda in legendas.values():
            self.assertIn(legenda, valores)

    def test_informa_quantas_vagas_ficam_na_fila(self):
        """docs/interface.md, 3.11: "quantas ficam na fila". 6 na fila, 2 decididas: ficam 4."""
        for i in range(1, 7):
            self.avaliada(f"a-{i}", nota=5)
        tela = self.decidir_e_confirmar([{"id": "a-1", "decisao": "candidatar"},
                                         {"id": "a-2", "decisao": "descartar", "motivo": "nivel_ou_escopo"}])
        linha = [l for l in tela["linhas"] if "fila" in l["rotulo"].lower()]
        self.assertEqual(len(linha), 1)
        self.assertIn("4", linha[0]["valor"])

    def test_titulo_traz_as_contagens(self):
        """docs/interface.md, 3.11: "título (sempre com vaga e empresa, ou com as contagens no caso do lote)"."""
        for i in range(1, 6):
            self.avaliada(f"a-{i}", nota=5)
        tela = self.decidir_e_confirmar([{"id": "a-1", "decisao": "candidatar"}, {"id": "a-2", "decisao": "candidatar"},
                                         {"id": "a-3", "decisao": "descartar", "motivo": "fora_do_que_busco"}])
        self.assertIn("2", tela["titulo"])
        self.assertIn("1", tela["titulo"])

    def test_tem_uma_linha_proximo_com_uma_so_acao(self):
        """docs/interface.md, 3.11: "uma linha "Próximo:" com uma só ação, calculada por script"."""
        self.avaliada("a-1", empresa="Empresa 1")
        tela = self.decidir_e_confirmar([{"id": "a-1", "decisao": "candidatar"}])
        self.assertIsInstance(tela["proximo"], str)
        self.assertTrue(tela["proximo"].strip())
        self.assertNotIn("\n", tela["proximo"].strip())


class TestLinhaDeComando(BaseFila):
    def rodar(self, *args, entrada=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, str(RAIZ / "produto" / "scripts" / "fila.py"), *args], input=entrada,
                              capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(RAIZ))

    def test_lote_ids_em_json(self):
        """Uso: `fila.py lote-ids [--numero K]`; "Saída em JSON"."""
        for i, nota in enumerate((5, 4, 3, 2, 1), start=1):
            self.avaliada(f"a-{i}", nota=nota)
        r = self.rodar("lote-ids")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["ids"], ["a-1", "a-2", "a-3", "a-4"])
        r2 = self.rodar("lote-ids", "--numero", "2")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(json.loads(r2.stdout)["ids"], ["a-5"])

    def test_lote_em_json_e_em_texto(self):
        """Uso: `fila.py lote [--numero K] [--formato widget|texto|json]`; JSON para o `json`, texto pronto para o `texto`."""
        self.avaliada("a-1", titulo="Cargo Único", empresa="Empresa Única")
        r = self.rodar("lote", "--formato", "json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["vagas"][0]["titulo"], "Cargo Único")
        t = self.rodar("lote", "--formato", "texto")
        self.assertEqual(t.returncode, 0, t.stderr)
        self.assertIn("Cargo Único", t.stdout)
        self.assertIn("Empresa Única", t.stdout)
        with self.assertRaises(ValueError):
            json.loads(t.stdout)

    def test_lote_em_widget_traz_a_vaga(self):
        """Uso: `--formato widget` é a tela pronta (não JSON), com os dados da vaga."""
        self.avaliada("a-1", titulo="Cargo Único", empresa="Empresa Única")
        r = self.rodar("lote", "--formato", "widget")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Cargo Único", r.stdout)
        self.assertIn("Empresa Única", r.stdout)

    def test_decidir_pela_entrada_padrao(self):
        """Uso: `fila.py decidir --decisoes arq.json|-`. A decisão é gravada e a confirmação sai pronta."""
        self.avaliada("a-1", nota=5)
        self.avaliada("a-2", nota=4)
        entrada = json.dumps([{"id": "a-1", "decisao": "candidatar"},
                              {"id": "a-2", "decisao": "descartar", "motivo": "fora_do_que_busco"}])
        r = self.rodar("decidir", "--decisoes", "-", "--formato", "json", entrada=entrada)
        self.assertEqual(r.returncode, 0, r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual(sorted(x["id"] for x in saida["decididas"]), ["a-1", "a-2"])
        self.assertEqual(saida["erros"], [])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "candidatar")
        self.assertEqual(armazem.ler_vaga("a-2")["estado"], "descartada")

    def test_decidir_por_arquivo(self):
        """Uso: `--decisoes arq.json`: a mesma lista, lida de um arquivo."""
        self.avaliada("a-1")
        arquivo = Path(self.pasta) / "decisoes.json"
        arquivo.write_text(json.dumps([{"id": "a-1", "decisao": "candidatar"}]), encoding="utf-8")
        r = self.rodar("decidir", "--decisoes", str(arquivo), "--formato", "json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "candidatar")

    def test_expirar_em_json(self):
        """Uso: `fila.py expirar`; a saída é JSON com as vagas que expiraram, para avisar a pessoa."""
        self.avaliada("a-1", dias=9)
        self.avaliada("a-2", dias=1)
        r = self.rodar("expirar")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([x["id"] for x in json.loads(r.stdout)], ["a-1"])
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "expirada")

    def test_avaliar_registra_a_avaliacao(self):
        """Uso: `fila.py avaliar --id ID --alvo NOME --avaliacao arq.json|-`."""
        self.lida("a-1")
        r = self.rodar("avaliar", "--id", "a-1", "--alvo", ALVO, "--avaliacao", "-",
                       entrada=json.dumps(apoio.avaliacao(3)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "avaliada")
        self.assertEqual(armazem.ler_vaga("a-1")["avaliacao"]["nota"], 3)

    def test_erro_sai_em_json_em_stderr_com_codigo_1(self):
        """Interface: "Erros saem em JSON, em stderr, com código 1" (avaliar vaga que não existe)."""
        r = self.rodar("avaliar", "--id", "zz-9", "--alvo", ALVO, "--avaliacao", "-",
                       entrada=json.dumps(apoio.avaliacao(3)))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.strip(), "")
        self.assertIsInstance(json.loads(r.stderr), dict)

    def test_avaliar_com_json_invalido_e_erro(self):
        """Idem: entrada que não é JSON é erro de entrada, com código 1 e nada gravado."""
        self.lida("a-1")
        r = self.rodar("avaliar", "--id", "a-1", "--alvo", ALVO, "--avaliacao", "-", entrada="isto não é json")
        self.assertEqual(r.returncode, 1)
        self.assertIsInstance(json.loads(r.stderr), dict)
        self.assertEqual(armazem.ler_vaga("a-1")["estado"], "nova")


if __name__ == "__main__":
    unittest.main()
