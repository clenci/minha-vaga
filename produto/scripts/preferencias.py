"""Preferências globais (P.1 a P.3): regras que a pessoa registra à parte das preferências de cada alvo.

Tipos aplicados por script: excluir_empresa, excluir_termo_titulo, excluir_modalidade e
excluir_fonte. `nota_livre` é lida pelo Claude na avaliação.

Uso:
  python produto/scripts/preferencias.py listar
  python produto/scripts/preferencias.py adicionar --tipo TIPO --valor TEXTO [--origem manual|ID]
  python produto/scripts/preferencias.py editar --id ID --valor TEXTO
  python produto/scripts/preferencias.py remover --id ID
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import texto  # noqa: E402
from armazem import ErroDados  # noqa: E402

TIPOS = ["excluir_empresa", "excluir_termo_titulo", "excluir_modalidade", "excluir_fonte", "nota_livre"]
MODALIDADES = ["remoto", "hibrido", "presencial"]


class ErroPreferencia(ErroDados):
    pass


def _chave(tipo, valor):
    if tipo == "excluir_empresa":
        return texto.normalizar_empresa(valor)
    return texto.normalizar(valor)


def _validar(tipo, valor):
    if tipo not in TIPOS:
        raise ErroPreferencia(f"Tipo de preferência desconhecido: {tipo}. Tipos aceitos: {', '.join(TIPOS)}. Nada foi gravado")
    if not valor or not valor.strip():
        raise ErroPreferencia("A preferência precisa de um valor. Nada foi gravado")
    if tipo == "excluir_modalidade" and valor not in MODALIDADES:
        raise ErroPreferencia(f"Modalidade desconhecida: {valor}. Use remoto, hibrido ou presencial. Nada foi gravado")


def listar():
    return armazem.ler_preferencias()["regras"]


def regras_de(tipo):
    return [r["valor"] for r in listar() if r["tipo"] == tipo]


def adicionar(tipo, valor, origem="manual"):
    valor = (valor or "").strip()
    _validar(tipo, valor)
    prefs = armazem.ler_preferencias()
    if tipo != "nota_livre" and any(r["tipo"] == tipo and _chave(tipo, r["valor"]) == _chave(tipo, valor) for r in prefs["regras"]):
        raise ErroPreferencia(f"Essa preferência já existe: {valor}. Nada foi gravado")
    numeros = [int(r["id"][1:]) for r in prefs["regras"] if r["id"][1:].isdigit()]
    regra = {"id": f"r{max(numeros, default=0) + 1}", "tipo": tipo, "valor": valor, "criada_em": armazem.hoje().isoformat(), "origem": origem}
    prefs["regras"].append(regra)
    armazem.gravar_preferencias(prefs)
    armazem.anexar_evento("config", "sistema", regra["id"], None, None, f"preferência adicionada: {tipo} {valor}")
    return regra


def _achar(prefs, id_):
    for r in prefs["regras"]:
        if r["id"] == id_:
            return r
    raise ErroPreferencia(f"A preferência {id_} não foi encontrada. Nada foi gravado")


def editar(id_, valor):
    prefs = armazem.ler_preferencias()
    regra = _achar(prefs, id_)
    valor = (valor or "").strip()
    _validar(regra["tipo"], valor)
    if regra["tipo"] != "nota_livre" and any(r["id"] != id_ and r["tipo"] == regra["tipo"] and _chave(r["tipo"], r["valor"]) == _chave(r["tipo"], valor)
                                              for r in prefs["regras"]):
        raise ErroPreferencia(f"Essa preferência já existe: {valor}. Nada foi gravado")
    anterior = regra["valor"]
    regra["valor"] = valor
    armazem.gravar_preferencias(prefs)
    armazem.anexar_evento("config", "sistema", id_, None, None, f"preferência editada: {anterior} para {valor}")
    return regra


def remover(id_):
    prefs = armazem.ler_preferencias()
    regra = _achar(prefs, id_)
    prefs["regras"] = [r for r in prefs["regras"] if r["id"] != id_]
    armazem.gravar_preferencias(prefs)
    armazem.anexar_evento("config", "sistema", id_, None, None, f"preferência removida: {regra['tipo']} {regra['valor']}")
    return regra


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("listar")
    a = sub.add_parser("adicionar")
    a.add_argument("--tipo", required=True)
    a.add_argument("--valor", required=True)
    a.add_argument("--origem", default="manual")
    e = sub.add_parser("editar")
    e.add_argument("--id", required=True)
    e.add_argument("--valor", required=True)
    r = sub.add_parser("remover")
    r.add_argument("--id", required=True)
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "listar":
            saida = listar()
        elif args.comando == "adicionar":
            saida = adicionar(args.tipo, args.valor, args.origem)
        elif args.comando == "editar":
            saida = editar(args.id, args.valor)
        else:
            saida = remover(args.id)
        print(json.dumps(saida, ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
