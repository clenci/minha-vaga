"""Diagnóstico das fontes (6.6): plano de teste para o agente e registro do resultado.

O diagnóstico roda por fonte ativa, com três verificações:
  1. `estado_sessao`;
  2. uma busca mínima, para ver se o playbook ainda extrai resultados (o resultado é descartado: nada é capturado);
  3. um teste de acesso do agente ao navegador e à execução de JavaScript na página, feito uma vez só.
Fontes inativas não são testadas. O resultado de cada fonte vai para `dados/fontes-estado.json`.

Uso:
  python produto/scripts/diagnostico.py plano
  python produto/scripts/diagnostico.py registrar --resultado ARQ [--formato widget|texto|json]
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import contrato  # noqa: E402
import fontes  # noqa: E402
import telas  # noqa: E402
from armazem import ErroDados  # noqa: E402

TERMO_PADRAO = "gerente"
LIMITE_DA_SONDAGEM = 5
ACESSO = {"navegador": "listar as abas e abrir e fechar uma aba própria",
          "javascript": "executar uma expressão simples de JavaScript numa página da primeira fonte testada (por exemplo, o tamanho do texto da página)"}


class ErroDiagnostico(ErroDados):
    pass


def _consulta_minima(config):
    alvos = armazem.listar_alvos(apenas_ativos=True)
    termo = alvos[0]["cargos"][0] if alvos else TERMO_PADRAO
    return {"termos": [termo], "local": "Brasil", "modalidade": "remoto", "periodo_dias": config["periodo_publicacao_dias"]}


def plano():
    """O que o agente executa: as duas operações de cada fonte ativa e o teste de acesso, uma vez."""
    config = armazem.ler_config()
    ativas = fontes.ativas()
    if not ativas:
        raise ErroDiagnostico("Não há fontes ativas para testar. Ative alguma fonte antes")
    consulta = _consulta_minima(config)
    itens = []
    for id_ in ativas:
        f = fontes.fonte(id_)
        etapas = [{"operacao": "estado_sessao", "entrada": contrato.validar_entrada("estado_sessao", {"fonte": id_})}]
        if "buscar" in f["operacoes"]:
            etapas.append({"operacao": "buscar", "entrada": contrato.validar_entrada("buscar", {"fonte": id_, "consulta": consulta, "limite": LIMITE_DA_SONDAGEM})})
        itens.append({"fonte": id_, "nome": f["nome"], "etapas": etapas})
    return {"fontes": itens, "acesso_do_agente": dict(ACESSO),
            "regras": ["a busca da sondagem não captura nada: o resultado só diz se a fonte funciona",
                       "uma fonte bloqueada para o teste só dela e segue com as outras",
                       "nunca fazer login nem resolver verificação"]}


def _estado_da_fonte(item):
    """O estado e o detalhe de uma fonte, a partir das respostas das operações."""
    sessao = contrato.validar_saida("estado_sessao", item["estado_sessao"])
    if sessao["estado"] != "ok":
        return sessao["estado"], sessao.get("detalhe")
    if item.get("busca") is None:
        return "ok", None
    busca = contrato.validar_saida("buscar", item["busca"])
    if busca["resultado"] == "bloqueio":
        return busca["bloqueio"], "; ".join(busca["erros"]) or None
    if busca["vistas"] == 0:
        return "quebrada", "a busca mínima não trouxe nenhum resultado: o playbook pode ter deixado de funcionar"
    return "ok", None


def registrar(resultado):
    """Grava o estado de cada fonte ativa testada. Sem acesso do agente ao navegador, não grava nada."""
    acesso = resultado.get("acesso_do_agente") or {}
    if not (acesso.get("navegador") and acesso.get("javascript")):
        faltou = [k for k in ("navegador", "javascript") if not acesso.get(k)]
        return {"registradas": [], "acesso_do_agente": {"navegador": bool(acesso.get("navegador")), "javascript": bool(acesso.get("javascript"))},
                "problema": f"o agente não alcançou o recurso: {', '.join(faltou)}. Nenhum estado de fonte foi registrado"}
    ativas = set(fontes.ativas())
    registradas = []
    for item in resultado.get("fontes", []):
        id_ = item["fonte"]
        fontes.fonte(id_)
        if id_ not in ativas:
            raise ErroDiagnostico(f"A fonte {id_} não está ativa, e fonte inativa não é testada")
        estado, detalhe = _estado_da_fonte(item)
        fontes.registrar_estado(id_, estado, detalhe)
        registradas.append({"fonte": id_, "estado": estado, "detalhe": detalhe})
    armazem.anexar_evento("busca", "sistema", f"diagnostico-{armazem.agora()}", None, None,
                          "diagnóstico das fontes: " + ", ".join(f"{r['fonte']} {r['estado']}" for r in registradas))
    return {"registradas": registradas, "acesso_do_agente": {"navegador": True, "javascript": True}, "problema": None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("plano")
    r = sub.add_parser("registrar")
    r.add_argument("--resultado", required=True)
    r.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "plano":
            print(json.dumps(plano(), ensure_ascii=False))
        else:
            saida = registrar(json.loads(Path(args.resultado).read_text(encoding="utf-8")))
            if args.formato == "json" or saida["problema"]:
                print(json.dumps(saida, ensure_ascii=False))
            else:
                telas.imprimir("fontes", fontes.montar_tela_fontes(), args.formato)
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
