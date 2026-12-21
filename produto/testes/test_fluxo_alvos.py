"""O onboarding, passo a passo, pelos comandos que a skill de alvos manda rodar."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import apoio  # noqa: E402
import armazem  # noqa: E402
import cadastro  # noqa: E402
import gravar  # noqa: E402
import resumo  # noqa: E402
from test_gravar import BASE, FATOS  # noqa: E402

NOME = "Liderança de engenharia"


class TestOnboardingDePontaAPonta(apoio.BaseDados):
    def setUp(self):
        super().setUp()
        self.hoje("2026-12-21")

    def gravar(self, *args):
        saida = io.StringIO()
        with redirect_stdout(saida):
            codigo = gravar.main(list(args))
        self.assertEqual(codigo, 0, saida.getvalue())
        return json.loads(saida.getvalue())

    def arquivo(self, nome, dados):
        caminho = Path(self.pasta) / nome
        caminho.write_text(json.dumps(dados), encoding="utf-8")
        return str(caminho)

    def test_as_seis_etapas_deixam_o_produto_pronto_para_buscar(self):
        self.assertEqual(resumo.proxima_acao()["id"], "onboarding")
        # etapa 1: idioma e fatos (rascunho, depois confirmação)
        self.gravar("onboarding", "--etapa", "1")
        self.gravar("configurar", "--campo", "idioma", "--valor", '"pt-BR"')
        self.gravar("fatos", "--dados", self.arquivo("f.json", FATOS))
        self.assertIsNone(armazem.ler_fatos()["confirmado_em"])
        self.gravar("fatos", "--dados", self.arquivo("f.json", FATOS), "--confirmar")
        self.gravar("onboarding", "--etapa", "2")
        # etapa 2: alvo, sem cv_base
        alvo = apoio.alvo(NOME)
        alvo.pop("cv_base")
        self.assertTrue(self.gravar("alvo", "--dados", self.arquivo("a.json", alvo))["criado"])
        self.gravar("onboarding", "--etapa", "3")
        # etapa 3: referência digitada, regime, escopos, piso e alvo gerais
        self.gravar("referencia-manual", "--alvo", NOME, "--cargo", "Head de Engenharia", "--local", "Brasil",
                    "--minimo", "30000", "--maximo", "45000", "--regime", "clt")
        for campo, valor in (("pretensao.regime", '"clt"'), ("pretensao.escopo_piso", '"geral"'), ("pretensao.escopo_alvo", '"geral"'),
                             ("pretensao.piso_mensal", "25000"), ("pretensao.alvo_mensal", "35000")):
            self.gravar("configurar", "--campo", campo, "--valor", valor)
        self.gravar("onboarding", "--etapa", "4")
        # etapa 4: CV base
        r = self.gravar("cv-base", "--dados", self.arquivo("b.json", {**BASE, "alvo": NOME}))
        self.assertTrue(r["pdf"].endswith("base.pdf"))
        self.assertTrue(armazem.ler_alvo(NOME)["cv_base"])
        self.gravar("onboarding", "--etapa", "5")
        # etapa 5: prazos
        self.gravar("configurar", "--campo", "expiracao_dias", "--valor", "5")
        self.gravar("configurar", "--campo", "periodo_publicacao_dias", "--valor", "30")
        self.gravar("onboarding", "--etapa", "6")
        # etapa 6: a tela de confirmação mostra tudo, e concluir libera a busca
        tela = cadastro.montar_tela_alvos()
        bloco = tela["alvos"][0]
        self.assertEqual(bloco["cv_base"]["papel"], "ok")
        self.assertTrue(any(l["rotulo"] == "Alvo salarial" for l in bloco["linhas"]))
        self.assertEqual(resumo.proxima_acao()["id"], "onboarding")
        self.gravar("onboarding", "--concluir")
        self.assertEqual(resumo.proxima_acao()["id"], "buscar")

    def test_parar_no_meio_e_retomar_mostra_a_etapa_certa(self):
        self.gravar("onboarding", "--etapa", "3")
        proxima = resumo.proxima_acao()
        self.assertEqual((proxima["id"], proxima["titulo"]), ("onboarding", "Continuar o onboarding, etapa 3 de 6"))

    def test_mudar_os_fatos_pede_nova_confirmacao_e_o_cv_base_pode_ser_conferido(self):
        self.gravar("fatos", "--dados", self.arquivo("f.json", FATOS), "--confirmar")
        alvo = apoio.alvo(NOME)
        alvo.pop("cv_base")
        self.gravar("alvo", "--dados", self.arquivo("a.json", alvo))
        self.gravar("cv-base", "--dados", self.arquivo("b.json", {**BASE, "alvo": NOME}))
        mudados = {**FATOS, "experiencias": [FATOS["experiencias"][1]]}
        self.gravar("fatos", "--dados", self.arquivo("f2.json", mudados))
        self.assertIsNone(armazem.ler_fatos()["confirmado_em"])
        import cv
        base = armazem.ler_json(armazem.caminho(armazem.ler_alvo(NOME)["cv_base"]))
        with self.assertRaises(cv.ErroCV):
            cv.montar(armazem.ler_fatos(), base)


if __name__ == "__main__":
    unittest.main()
