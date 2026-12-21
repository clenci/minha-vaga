"""Fontes de vagas: catálogo, fontes ativas, estado do último teste e a tela de fontes (3.5).

O catálogo (`produto/fontes/catalogo.json`) é o dono do nome, do grupo, do login exigido e das operações
de cada fonte. O playbook de cada uma, em `produto/fontes/<id>/`, diz como ler o site.

Uso:
  python produto/scripts/fontes.py catalogo
  python produto/scripts/fontes.py ativar --fontes linkedin,gupy
  python produto/scripts/fontes.py estado --fonte F --estado ok|login_necessario|verificacao|quebrada [--detalhe T]
  python produto/scripts/fontes.py tela [--formato widget|texto|json]
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import telas  # noqa: E402
from armazem import ErroDados  # noqa: E402

PASTA = armazem.RAIZ / "produto" / "fontes"
ESTADOS = ("ok", "login_necessario", "verificacao", "quebrada")
GRUPOS = (("primaria", "Primária"), ("sugerida", "Sugeridas"), ("disponivel", "Disponíveis"))
TESTE = {"ok": ("Ok", "ok"), "login_necessario": ("Login necessário", "atencao"),
         "verificacao": ("Verificação pedida", "atencao"), "quebrada": ("Quebrada", "erro")}
AVISO = {"login_necessario": "abra o {nome} no Chrome e entre na sua conta.",
         "verificacao": "abra o {nome} no Chrome e resolva a verificação.",
         "quebrada": "o acesso parou de funcionar. Rode `atualizar`; se persistir, avise o autor do produto."}
RODAPE = "Depois, diga \"testar as fontes\" de novo. O produto não faz login nem resolve verificações. As outras fontes seguem funcionando."


class ErroFontes(ErroDados):
    pass


def catalogo():
    return json.loads((PASTA / "catalogo.json").read_text(encoding="utf-8"))["fontes"]


def fonte(id_):
    for f in catalogo():
        if f["id"] == id_:
            return f
    raise ErroFontes(f"A fonte {id_} não está no catálogo. Use uma destas: {', '.join(f['id'] for f in catalogo())}")


def nome(id_):
    for f in catalogo():
        if f["id"] == id_:
            return f["nome"]
    return None


def ativas():
    return [i for i in armazem.ler_config()["fontes_ativas"] if nome(i)]


def definir_ativas(ids):
    """A lista inteira é substituída, como na tela de escolha. O LinkedIn pode ficar de fora; a lista pode ficar vazia."""
    vistos = []
    for i in ids:
        fonte(i)
        if i not in vistos:
            vistos.append(i)
    config = armazem.ler_config()
    antes = config["fontes_ativas"]
    config["fontes_ativas"] = vistos
    armazem.gravar_config(config)
    armazem.anexar_evento("config", "sistema", "fontes_ativas", None, None, f"fontes ativas: {', '.join(antes) or 'nenhuma'} para {', '.join(vistos) or 'nenhuma'}")
    return vistos


def registrar_estado(id_, estado, detalhe=None):
    """Guarda o resultado do último teste ou da última operação da fonte."""
    fonte(id_)
    if estado not in ESTADOS:
        raise ErroFontes(f"Estado inválido: {estado}. Use um destes: {', '.join(ESTADOS)}")
    dados = armazem.ler_fontes_estado()
    registro = {"fonte": id_, "estado": estado, "testada_em": armazem.agora(), "detalhe": detalhe}
    dados["fontes"] = [r for r in dados["fontes"] if r["fonte"] != id_] + [registro]
    armazem.gravar_json(armazem.caminho("fontes-estado.json"), "fontes_estado", dados)
    return registro


def estado_de(id_):
    for r in armazem.ler_fontes_estado()["fontes"]:
        if r["fonte"] == id_:
            return r
    return None


def montar_tela_fontes():
    f = telas.filtros()
    ativos = set(ativas())
    estados = {r["fonte"]: r for r in armazem.ler_fontes_estado()["fontes"]}
    grupos = []
    for chave, rotulo in GRUPOS:
        itens = []
        for item in (x for x in catalogo() if x["grupo"] == chave):
            e = estados.get(item["id"])
            teste, papel = TESTE[e["estado"]] if e else ("Não testada", "neutro")
            itens.append({"nome": item["nome"], "situacao": "Ativa" if item["id"] in ativos else "Inativa",
                          "situacao_papel": "ok" if item["id"] in ativos else "neutro",
                          "exige_login": "Sim" if item["exige_login"] else "Não", "teste": teste, "teste_papel": papel})
        grupos.append({"grupo": rotulo, "fontes": itens})
    tela = {"titulo": "Fontes de vagas", "ativas": len(ativos), "total": len(catalogo()), "grupos": grupos}
    if estados:
        tela["testadas_em"] = max(r["testada_em"] for r in estados.values())[:19]
    travadas = [(i, estados[i]["estado"]) for i in armazem.ler_config()["fontes_ativas"] if i in estados and estados[i]["estado"] != "ok" and nome(i)]
    if travadas:
        linhas = [f"{nome(i)}: " + AVISO[e].format(nome=nome(i)) for i, e in travadas]
        aviso = {"titulo": f["plural"](len(travadas), "fonte precisa", "fontes precisam") + " de você", "papel": "atencao", "linhas": linhas}
        if any(e != "quebrada" for _, e in travadas):
            aviso["rodape"] = RODAPE
        tela["precisam_de_voce"] = aviso
    return tela


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("catalogo")
    a = sub.add_parser("ativar")
    a.add_argument("--fontes", default="")
    e = sub.add_parser("estado")
    e.add_argument("--fonte", required=True)
    e.add_argument("--estado", required=True)
    e.add_argument("--detalhe")
    t = sub.add_parser("tela")
    t.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "catalogo":
            ativos = set(ativas())
            print(json.dumps([{**x, "ativa": x["id"] in ativos} for x in catalogo()], ensure_ascii=False))
        elif args.comando == "ativar":
            print(json.dumps({"fontes_ativas": definir_ativas([x for x in args.fontes.split(",") if x.strip()])}, ensure_ascii=False))
        elif args.comando == "estado":
            print(json.dumps(registrar_estado(args.fonte, args.estado, args.detalhe), ensure_ascii=False))
        else:
            telas.imprimir("fontes", montar_tela_fontes(), args.formato)
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
