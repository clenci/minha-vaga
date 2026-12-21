"""Contrato de fontes: valida a entrada e a resposta das cinco operações e monta as consultas de busca.

Nenhuma skill fala com o navegador diretamente. O agente leitor recebe a entrada de uma operação, devolve a
resposta em JSON, e este módulo confere se ela segue o contrato antes de qualquer dado ser gravado.

Uso:
  python produto/scripts/contrato.py validar --operacao OP --direcao entrada|saida --arquivo ARQ
  python produto/scripts/contrato.py consultas --fonte FONTE [--alvo NOME] [--limite N]
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import validador  # noqa: E402
from armazem import ErroDados  # noqa: E402

OPERACOES = ("estado_sessao", "buscar", "ler_vaga", "ler_perfil_linkedin", "consultar_referencia_salarial")
LIMITE_PADRAO = 40
ESTADOS_DA_FONTE = ("ok", "login_necessario", "verificacao", "quebrada")


class ErroContrato(ErroDados):
    pass


def _validar(operacao, direcao, dados):
    if operacao not in OPERACOES:
        raise ErroContrato(f"Operação desconhecida: {operacao}. Use uma destas: {', '.join(OPERACOES)}")
    esquema = armazem.carregar_schema(f"contrato/{operacao}.{direcao}")
    erros = validador.validar(dados, esquema)
    if erros:
        raise ErroContrato(f"A {'resposta' if direcao == 'saida' else 'entrada'} da operação {operacao} não segue o contrato: " + "; ".join(erros))


def validar_entrada(operacao, dados):
    _validar(operacao, "entrada", dados)
    if operacao == "ler_vaga" and not (dados.get("id_fonte") or dados.get("url")):
        raise ErroContrato("A entrada da operação ler_vaga precisa de id_fonte ou url")
    return dados


def validar_saida(operacao, dados):
    """Confere o formato e as regras que o schema não alcança. Devolve os dados, sem alterá-los."""
    _validar(operacao, "saida", dados)
    if operacao == "buscar":
        if (dados["resultado"] == "bloqueio") != ("bloqueio" in dados):
            raise ErroContrato("A resposta da operação buscar deve trazer 'bloqueio' se, e só se, o resultado for bloqueio")
        ids = [c["id_fonte"] for c in dados["candidatas"]]
        if len(ids) != len(set(ids)):
            raise ErroContrato("A resposta da operação buscar repete candidatas com o mesmo id_fonte")
        if dados["vistas"] < len(dados["candidatas"]):
            raise ErroContrato("A resposta da operação buscar informa menos vagas vistas do que candidatas")
    elif operacao == "ler_vaga":
        if (dados["estado"] == "bloqueio") != ("bloqueio" in dados):
            raise ErroContrato("A resposta da operação ler_vaga deve trazer 'bloqueio' se, e só se, o estado for bloqueio")
        if dados["estado"] in ("ok", "incompleta") and "metadados" not in dados:
            raise ErroContrato("A resposta da operação ler_vaga precisa trazer os metadados quando a vaga foi lida")
    elif operacao == "ler_perfil_linkedin":
        if dados["estado"] in ("ok", "incompleto") and "perfil" not in dados:
            raise ErroContrato("A resposta da operação ler_perfil_linkedin precisa trazer o perfil quando a leitura funcionou")
    elif operacao == "consultar_referencia_salarial":
        if dados["estado"] == "ok" and not dados["referencias"]:
            raise ErroContrato("A resposta da operação consultar_referencia_salarial está ok, mas sem nenhuma referência")
        for r in dados["referencias"]:
            if r["minimo"] > r["maximo"]:
                raise ErroContrato(f"A referência de {r['cargo']} tem mínimo maior que o máximo")
    return dados


def estado_da_fonte(operacao, saida):
    """O estado que a resposta revela sobre a fonte, ou None quando ela não diz nada sobre a sessão."""
    if operacao == "estado_sessao":
        return saida["estado"]
    if operacao in ("buscar", "ler_vaga"):
        return saida.get("bloqueio") or "ok"
    if operacao == "ler_perfil_linkedin":
        return saida["estado"] if saida["estado"] in ESTADOS_DA_FONTE else "ok"
    return saida["estado"] if saida["estado"] in ESTADOS_DA_FONTE else None


def montar_consultas(alvo, config, fonte, limite=LIMITE_PADRAO):
    """Uma consulta de `buscar` por formato do alvo. Os termos são os cargos: os termos de apoio nunca entram."""
    consultas = []
    for f in alvo["formatos"]:
        consultas.append({"fonte": fonte, "consulta": {"termos": list(alvo["cargos"]), "local": f["local"], "modalidade": f["modalidade"],
                                                       "periodo_dias": config["periodo_publicacao_dias"]}, "limite": limite})
    for c in consultas:
        validar_entrada("buscar", c)
    return consultas


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    v = sub.add_parser("validar")
    v.add_argument("--operacao", required=True)
    v.add_argument("--direcao", choices=["entrada", "saida"], required=True)
    v.add_argument("--arquivo", required=True)
    c = sub.add_parser("consultas")
    c.add_argument("--fonte", required=True)
    c.add_argument("--alvo")
    c.add_argument("--limite", type=int, default=LIMITE_PADRAO)
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "validar":
            dados = json.loads(Path(args.arquivo).read_text(encoding="utf-8"))
            (validar_entrada if args.direcao == "entrada" else validar_saida)(args.operacao, dados)
            print(json.dumps({"valida": True, "operacao": args.operacao, "direcao": args.direcao}, ensure_ascii=False))
        else:
            config = armazem.ler_config()
            alvos = [armazem.ler_alvo(args.alvo)] if args.alvo else armazem.listar_alvos(apenas_ativos=True)
            if args.alvo and alvos[0] is None:
                raise ErroContrato(f"O alvo {args.alvo} não foi encontrado")
            saida = [{"alvo": a["nome"], "consultas": montar_consultas(a, config, args.fonte, args.limite)} for a in alvos]
            print(json.dumps(saida, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
