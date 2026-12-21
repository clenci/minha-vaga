"""Estados e transições da vaga e da candidatura, e a correção do último registro (S.4).

Nenhuma vaga ou candidatura muda de estado fora das tabelas abaixo, exceto pela correção,
que só desfaz a última mudança. Toda mudança grava o evento correspondente (S.2).

Uso:
  python produto/scripts/estados.py corrigir --id ID
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
from armazem import ErroDados  # noqa: E402

TRANSICOES = {
    "vaga": {
        "nova": {"filtrada", "avaliada"},
        "filtrada": set(),
        "avaliada": {"candidatar", "descartada", "expirada"},
        "candidatar": {"preparada"},
        "preparada": {"enviada"},
        "descartada": set(),
        "expirada": set(),
        "enviada": set(),
    },
    "candidatura": {
        "aberta": {"avancou", "recusada", "sem_retorno"},
        "avancou": {"recusada", "sem_retorno"},
        "recusada": set(),
        "sem_retorno": set(),
    },
}

TIPO_DO_EVENTO = {
    "vaga": {"filtrada": "filtro", "avaliada": "avaliacao", "candidatar": "decisao", "descartada": "decisao",
             "expirada": "expiracao", "preparada": "preparo", "enviada": "envio"},
    "candidatura": {"avancou": "resposta", "recusada": "resposta", "sem_retorno": "encerramento"},
}

ROTULO = {"vaga": "A vaga", "candidatura": "A candidatura"}


class ErroTransicao(ErroDados):
    pass


def exigir_transicao(entidade, de, para, repetir=False):
    if repetir and de == para and entidade == "candidatura" and de == "avancou":
        return
    permitidos = TRANSICOES[entidade].get(de)
    if permitidos is None:
        raise ErroTransicao(f"{ROTULO[entidade]} está em um estado desconhecido: {de}")
    if para not in permitidos:
        proximos = ", ".join(sorted(permitidos)) or "nenhum, o estado é final"
        raise ErroTransicao(f"{ROTULO[entidade]} está em '{de}' e não pode ir para '{para}'. Estados possíveis: {proximos}")


def _acesso(entidade):
    if entidade == "vaga":
        return armazem.ler_vaga, armazem.gravar_vaga
    return armazem.ler_candidatura, armazem.gravar_candidatura


def mudar(entidade, id_, para, campos=None, detalhe=None, criou=None, repetir=False):
    """Muda o estado, grava os campos junto e registra o evento. Devolve o registro atualizado."""
    ler, gravar = _acesso(entidade)
    registro = ler(id_)
    if registro is None:
        raise ErroTransicao(f"{ROTULO[entidade]} não foi encontrada: {id_}")
    de = registro["estado"]
    exigir_transicao(entidade, de, para, repetir)
    campos = dict(campos or {})
    campos["estado"] = para
    antes = {k: registro.get(k) for k in campos}
    registro.update(campos)
    gravado = gravar(registro)
    armazem.anexar_evento(TIPO_DO_EVENTO[entidade][para], entidade, id_, de, para, detalhe, antes, criou)
    return gravado


def mudar_vaga(id_, para, campos=None, detalhe=None, criou=None):
    return mudar("vaga", id_, para, campos, detalhe, criou)


def mudar_candidatura(id_, para, campos=None, detalhe=None, repetir=False):
    return mudar("candidatura", id_, para, campos, detalhe, repetir=repetir)


def _ativos(eventos):
    """Eventos ainda valendo: cada correção desfaz o mais recente que ainda valia."""
    pilha = []
    for e in eventos:
        if e["tipo"] == "correcao":
            if pilha:
                pilha.pop()
        else:
            pilha.append(e)
    return pilha


def corrigir(id_):
    """Desfaz a última mudança de uma vaga ou candidatura (S.4). O histórico não é apagado."""
    eventos = armazem.ler_eventos(id_)
    if not eventos:
        raise ErroTransicao(f"Não há registro de {id_} para corrigir")
    if eventos[-1]["tipo"] == "correcao":
        raise ErroTransicao("O último registro já foi corrigido. Só é possível desfazer uma mudança por vez")
    alvo = _ativos(eventos)[-1]
    if alvo.get("antes") is None and not alvo.get("criou"):
        raise ErroTransicao(f"O registro '{alvo['tipo']}' não pode ser desfeito")
    entidade = alvo["entidade"]
    ler, gravar = _acesso(entidade)
    registro = ler(id_)
    if registro is None:
        raise ErroTransicao(f"{ROTULO[entidade]} não foi encontrada: {id_}")
    if alvo.get("antes"):
        registro.update(alvo["antes"])
        gravar(registro)
    if "candidatura" in (alvo.get("criou") or []):
        origem = armazem.caminho("candidaturas", id_)
        if origem.is_dir():
            base = f"{id_}-{alvo['ts'].replace(':', '').replace('-', '')}"
            destino = armazem.caminho("candidaturas-corrigidas", base)
            contador = 1
            while destino.exists():
                contador += 1
                destino = armazem.caminho("candidaturas-corrigidas", f"{base}-{contador}")
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(origem), str(destino))
    armazem.anexar_evento("correcao", entidade, id_, alvo["para"], alvo["de"],
                          f"desfaz {alvo['tipo']} de {alvo['ts']}")
    return {"id": id_, "entidade": entidade, "desfeito": alvo["tipo"], "de": alvo["para"], "para": alvo["de"],
            "desfeito_em": alvo["ts"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("corrigir")
    c.add_argument("--id", required=True)
    c.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        resultado = corrigir(args.id)
        if args.formato == "json":
            print(json.dumps(resultado, ensure_ascii=False))
        else:
            import confirmacoes
            import telas
            telas.imprimir("confirmacao", confirmacoes.montar_tela_correcao(resultado), args.formato)
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
