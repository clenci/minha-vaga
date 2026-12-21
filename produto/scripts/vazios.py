"""Telas de estado vazio e de erro (3.12): um molde só, com texto e ação de cada situação.

Cada função devolve os dados da tela `estado`. Erro nunca é técnico: diz o arquivo e o campo,
afirma que nada foi gravado e oferece a correção.

Uso:
  python produto/scripts/vazios.py primeira-vez|fila-vazia [--formato widget|texto|json]
  python produto/scripts/vazios.py busca-sem-novas --vistas N --filtradas N [--formato F]
  python produto/scripts/vazios.py fonte-bloqueada --fonte F --estado login_necessario|verificacao|quebrada [--outras N] [--novas N] [--formato F]
  python produto/scripts/vazios.py erro --mensagem TEXTO [--derivado] [--formato F]
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import telas  # noqa: E402

AVISO_DA_FONTE = {
    "login_necessario": ("login necessário", "atencao", "Abra o {fonte} no Chrome e entre na sua conta."),
    "verificacao": ("verificação pedida", "atencao", "Abra o {fonte} no Chrome e resolva a verificação."),
    "quebrada": ("quebrada", "erro", "O acesso ao {fonte} parou de funcionar. Rode `atualizar`; se persistir, avise o autor do produto."),
}


def primeira_vez():
    return {"rotulo": "Primeira vez", "titulo": "Vamos definir o que você procura",
            "texto": "Ainda não há alvos nem dados. O onboarding leva seis etapas, e você pode parar e continuar de onde parou.",
            "acao": "Diga \"definir meus alvos\" para começar."}


def busca_sem_novas(vistas, filtradas):
    return {"rotulo": "Busca sem vagas novas", "titulo": "Nenhuma vaga nova desta vez",
            "texto": f"Foram vistas {vistas} vagas e {filtradas} ficaram de fora pelos seus alvos. Nada novo para decidir.",
            "acao": "Espere a próxima busca ou ative mais fontes: diga \"ajustar fontes\"."}


def fila_vazia():
    return {"rotulo": "Fila vazia", "titulo": "Não há vagas para decidir",
            "texto": "Nenhuma vaga avaliada aguarda decisão.", "acao": "Diga \"buscar vagas\" para procurar novas."}


def fonte_bloqueada(fonte_nome, estado, outras_fontes, vagas_novas):
    rotulo, papel, aviso = AVISO_DA_FONTE[estado]
    f = telas.filtros()
    if outras_fontes == 0:
        resto = "Nenhuma outra fonte estava ativa."
    else:
        quais = "A outra fonte rodou" if outras_fontes == 1 else f"As outras {outras_fontes} fontes rodaram"
        novas = "nenhuma vaga nova" if vagas_novas == 0 else f["plural"](vagas_novas, "vaga nova", "vagas novas")
        resto = f"{quais} normalmente, com {novas}."
    return {"rotulo": "Fonte bloqueada na busca", "selo": {"rotulo": f"{fonte_nome}: {rotulo}", "papel": papel},
            "titulo": f"A busca seguiu sem o {fonte_nome}", "texto": f"{aviso.format(fonte=fonte_nome)} {resto}",
            "acao": f"Depois, diga \"buscar no {fonte_nome} de novo\"."}


def sem_candidaturas(vaga_a_candidatar=None):
    tela = {"rotulo": "Sem candidaturas", "titulo": "Nenhuma candidatura registrada",
            "texto": "Quando você marcar uma vaga como enviada, ela aparece aqui."}
    if vaga_a_candidatar:
        tela["acao"] = (f"Há uma vaga marcada para candidatar: {vaga_a_candidatar['titulo']} · {vaga_a_candidatar['empresa']}. "
                        f"Diga \"preparar {vaga_a_candidatar['empresa']}\".")
    return tela


def erro_nos_dados(arquivo, campo, derivado=False):
    acao = ("Posso refazer esse arquivo a partir da origem. Diga \"refazer\"." if derivado
            else f"Corrija o campo {campo} e diga \"conferir os dados\".")
    return {"rotulo": "Erro nos dados", "selo": {"rotulo": "Nada foi gravado", "papel": "erro"},
            "titulo": f"O arquivo {arquivo} tem um campo inválido",
            "texto": f"O campo {campo} não passou na validação. Nada foi gravado, e os dados anteriores continuam como estavam.",
            "acao": acao}


def de_excecao(mensagem, derivado=False):
    """Monta a tela de erro a partir da mensagem de ErroDados (arquivo e primeiro campo)."""
    arquivo = re.search(r"O arquivo (\S+)", mensagem)
    campo = re.search(r"\$\.?([\w.\[\]]+)", mensagem)
    return erro_nos_dados(arquivo.group(1) if arquivo else "de dados", campo.group(1) if campo else "informado", derivado)


def main(argv=None):
    import argparse
    import json
    ap = argparse.ArgumentParser(description="Telas de estado vazio e de erro")
    sub = ap.add_subparsers(dest="tela", required=True)
    sub.add_parser("primeira-vez")
    sub.add_parser("fila-vazia")
    b = sub.add_parser("busca-sem-novas")
    b.add_argument("--vistas", type=int, required=True)
    b.add_argument("--filtradas", type=int, required=True)
    f = sub.add_parser("fonte-bloqueada")
    f.add_argument("--fonte", required=True)
    f.add_argument("--estado", choices=sorted(AVISO_DA_FONTE), required=True)
    f.add_argument("--outras", type=int, default=0)
    f.add_argument("--novas", type=int, default=0)
    e = sub.add_parser("erro")
    e.add_argument("--mensagem", required=True)
    e.add_argument("--derivado", action="store_true")
    for p in sub.choices.values():
        p.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    import armazem
    armazem.preparar_saida()
    try:
        if args.tela == "primeira-vez":
            dados = primeira_vez()
        elif args.tela == "fila-vazia":
            dados = fila_vazia()
        elif args.tela == "busca-sem-novas":
            dados = busca_sem_novas(args.vistas, args.filtradas)
        elif args.tela == "fonte-bloqueada":
            dados = fonte_bloqueada(telas.nome_fonte(args.fonte), args.estado, args.outras, args.novas)
        else:
            dados = de_excecao(args.mensagem, args.derivado)
        telas.imprimir("estado", dados, args.formato)
    except (armazem.ErroDados, OSError, KeyError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
