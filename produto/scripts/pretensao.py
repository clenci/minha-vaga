"""Pretensão salarial: alvo salarial e piso, conversão entre CLT e PJ e as telas de referência.

A pretensão sugerida é o alvo salarial (do alvo ou o geral). O outro regime sai de um único
fator de conversão, e o valor convertido é arredondado ao R$ 50 mais próximo. A referência de
mercado só é exibida: não entra em nenhum cálculo.

Uso:
  python produto/scripts/pretensao.py tela --vaga ID [--formato widget|texto|json]
  python produto/scripts/pretensao.py opcoes --vaga ID
  python produto/scripts/pretensao.py avaliar --vaga ID --regime clt|pj --valor N
  python produto/scripts/pretensao.py referencia --alvo NOME [--formato widget|texto|json]
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import telas  # noqa: E402
import texto  # noqa: E402
from armazem import ErroDados  # noqa: E402

PASSO_ARREDONDAMENTO = 50
PASSO_ESCALA = 5000
FOLGA_REGUA = 0.10


class ErroPretensao(ErroDados):
    pass


def arredondar(valor, passo=PASSO_ARREDONDAMENTO):
    return int(round(valor / passo) * passo)


def converter(valor, de, para, fator):
    """CLT x fator = PJ, e PJ / fator = CLT. O resultado vai ao R$ 50 mais próximo."""
    if de == para:
        return valor
    return arredondar(valor * fator if (de, para) == ("clt", "pj") else valor / fator)


def valores_do_alvo(config, alvo):
    """Piso e alvo salarial no regime da pretensão. Cada um vem do alvo ou do geral, conforme o escopo."""
    p = config["pretensao"]
    por_alvo = alvo.get("pretensao") or {}
    piso = por_alvo.get("piso_mensal") if p["escopo_piso"] == "por_alvo" else p["piso_mensal"]
    alvo_salarial = por_alvo.get("alvo_mensal") if p["escopo_alvo"] == "por_alvo" else p["alvo_mensal"]
    return {"regime": p["regime"], "piso": piso, "alvo_salarial": alvo_salarial,
            "escopo_piso": p["escopo_piso"], "escopo_alvo": p["escopo_alvo"]}


def equivalentes(valor, regime_base, fator):
    return {"clt": converter(valor, regime_base, "clt", fator), "pj": converter(valor, regime_base, "pj", fator)}


def _exigir_alvo_salarial(base):
    if base["alvo_salarial"] is None:
        onde = "do alvo" if base["escopo_alvo"] == "por_alvo" else "geral"
        raise ErroPretensao(f"O alvo salarial {onde} ainda não foi definido. Defina o valor antes de sugerir a pretensão")


def sugerir(config, alvo):
    """A pretensão sugerida em cada regime aceito pelo alvo, com o piso."""
    base = valores_do_alvo(config, alvo)
    _exigir_alvo_salarial(base)
    fator = config["fator_conversao"]
    alvo_eq = equivalentes(base["alvo_salarial"], base["regime"], fator)
    piso_eq = equivalentes(base["piso"], base["regime"], fator) if base["piso"] is not None else None
    return {"regime_base": base["regime"], "fator": fator,
            "valores": {r: alvo_eq[r] for r in alvo["regimes"]},
            "piso": ({r: piso_eq[r] for r in alvo["regimes"]} if piso_eq else None)}


def avaliar_valor(config, alvo, regime, valor):
    """Compara um valor digitado com o piso, no regime do próprio valor."""
    base = valores_do_alvo(config, alvo)
    if base["piso"] is None:
        return {"abaixo_do_piso": False, "piso": None, "regime": regime}
    piso = converter(base["piso"], base["regime"], regime, config["fator_conversao"])
    return {"abaixo_do_piso": valor < piso, "piso": piso, "regime": regime}


def opcoes_decisao(config, alvo):
    """As opções da pergunta de pretensão, montadas pelos regimes aceitos no alvo."""
    f = telas.filtros()
    s = sugerir(config, alvo)
    opcoes = []
    for regime in ("clt", "pj"):
        if regime in s["valores"]:
            opcoes.append({"id": regime, "rotulo": f"{f['dinheiro'](s['valores'][regime])} em {regime.upper()}",
                           "regime": regime, "valor": s["valores"][regime]})
    opcoes.append({"id": "outro", "rotulo": "Outro valor", "regime": None, "valor": None})
    opcoes.append({"id": "nao_informar", "rotulo": "Não informar", "regime": None, "valor": None})
    return opcoes


def escala(valores, folga=0.0, passo=PASSO_ESCALA):
    baixo, alto = min(valores), max(valores)
    amplitude = (alto - baixo) or alto * 0.1 or 1
    baixo, alto = baixo - amplitude * folga, alto + amplitude * folga
    minimo = math.floor(baixo / passo) * passo
    maximo = math.ceil(alto / passo) * passo
    if maximo <= minimo:
        maximo = minimo + passo
    return minimo, maximo


def percentual(valor, minimo, maximo):
    return max(0, min(100, round((valor - minimo) / (maximo - minimo) * 100)))


def _fator_rotulo(fator):
    return f"{fator:g}".replace(".", ",")


def _referencia_da_vaga(alvo, vaga):
    titulo = texto.normalizar(vaga["titulo"])
    local = texto.normalizar(vaga.get("local") or "")
    candidatas = [r for r in alvo.get("referencia_salarial", []) if texto.normalizar(r["cargo"]) in titulo]
    if not candidatas:
        return None
    exatas = [r for r in candidatas if texto.normalizar(r["cargo"]) == titulo]
    candidatas = exatas or candidatas
    mesmas = [r for r in candidatas if local and texto.normalizar(r["local"]) in local]
    return (mesmas or candidatas)[0]


def montar_tela_pretensao(vaga, alvo, config):
    f = telas.filtros()
    base = valores_do_alvo(config, alvo)
    s = sugerir(config, alvo)
    fator = config["fator_conversao"]
    regime = base["regime"]
    outro = "pj" if regime == "clt" else "clt"
    valores = []
    if regime in s["valores"]:
        valores.append({"rotulo": regime.upper(), "valor": s["valores"][regime]})
    if outro in s["valores"]:
        valores.append({"rotulo": f"{outro.upper()} equivalente (fator {_fator_rotulo(fator)})", "valor": s["valores"][outro]})
    if base["piso"] is not None:
        quem = "do alvo" if base["escopo_piso"] == "por_alvo" else "geral"
        valores.append({"rotulo": f"Piso {quem} ({regime.upper()})", "valor": base["piso"]})
    quem_alvo = f"para o alvo {alvo['nome']}" if base["escopo_alvo"] == "por_alvo" else "para todos os alvos"
    tela = {"titulo": f"Pretensão para {vaga['titulo']} · {vaga['empresa']}",
            "subtitulo": f"Sugestão: o valor que você definiu {quem_alvo}. Não entra no CV.", "valores": valores}

    sugerida = base["alvo_salarial"]
    referencia = _referencia_da_vaga(alvo, vaga)
    pontos = [sugerida] + ([base["piso"]] if base["piso"] is not None else [])
    ref_minimo = ref_maximo = None
    if referencia:
        ref_minimo = converter(referencia["minimo"], referencia["regime"], regime, fator)
        ref_maximo = converter(referencia["maximo"], referencia["regime"], regime, fator)
        pontos += [ref_minimo, ref_maximo]
    minimo, maximo = escala(pontos, FOLGA_REGUA)
    regua = {"minimo_rotulo": f["mil"](minimo), "maximo_rotulo": f["mil"](maximo), "marcadores": []}
    if referencia:
        inicio = percentual(ref_minimo, minimo, maximo)
        regua["faixa"] = {"inicio": inicio, "largura": max(1, percentual(ref_maximo, minimo, maximo) - inicio)}
    if base["piso"] is not None:
        regua["marcadores"].append({"posicao": percentual(base["piso"], minimo, maximo), "rotulo": f"piso {f['mil'](base['piso'])}"})
    regua["marcadores"].append({"posicao": percentual(sugerida, minimo, maximo), "rotulo": f"sugerida {f['mil'](sugerida)}", "destaque": True})
    tela["regua"] = regua
    if referencia:
        cidade = referencia["local"].split(",")[0]
        frase = (f"Mercado para {referencia['cargo']} em {cidade}: {f['mil'](ref_minimo)} a {f['mil'](ref_maximo)} ({regime.upper()}). "
                 f"{referencia['fonte']}, {f['plural'](referencia['amostra'], 'relato', 'relatos')}, "
                 f"consultada em {f['data'](referencia['consultada_em'])}. Escala em {regime.upper()}.")
        if referencia["regime"] != regime:
            frase += f" Valores da fonte em {referencia['regime'].upper()}, convertidos pelo fator {_fator_rotulo(fator)}."
        tela["referencia"] = frase
    return tela


def montar_tela_referencia(alvo, config):
    f = telas.filtros()
    fator = config["fator_conversao"]
    regime = config["pretensao"]["regime"]
    linhas = alvo.get("referencia_salarial") or []
    if not linhas:
        raise ErroPretensao(f"O alvo {alvo['nome']} ainda não tem referência salarial")
    convertidas = 0
    valores = []
    for r in linhas:
        if r["regime"] != regime:
            convertidas += 1
        valores.append((converter(r["minimo"], r["regime"], regime, fator), converter(r["maximo"], r["regime"], regime, fator)))
    minimo, maximo = escala([v for par in valores for v in par])
    cargos = []
    for r, (vmin, vmax) in zip(linhas, valores):
        inicio = percentual(vmin, minimo, maximo)
        cargos.append({"cargo": r["cargo"], "local": r["local"], "minimo_rotulo": f["mil"](vmin), "maximo_rotulo": f["mil"](vmax),
                       "inicio": inicio, "largura": max(1, percentual(vmax, minimo, maximo) - inicio),
                       "fonte": r["fonte"], "amostra": r["amostra"], "consultada_em": r["consultada_em"]})
    observacao = f"Valores mensais em {regime.upper()}. Referência de terceiros, só para consulta."
    if convertidas:
        observacao += f" {f['plural'](convertidas, 'valor', 'valores')} da fonte foram convertidos pelo fator {_fator_rotulo(fator)}."
    return {"titulo": "Referência salarial", "subtitulo": f"Alvo: {alvo['nome']} · {regime.upper()} mensal", "cargos": cargos,
            "escala": {"minimo_rotulo": f["mil"](minimo), "maximo_rotulo": f["mil"](maximo)}, "observacao": observacao}


def _carregar_vaga_e_alvo(id_):
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroPretensao(f"A vaga {id_} não foi encontrada")
    if not vaga.get("alvo"):
        raise ErroPretensao(f"A vaga {id_} ainda não tem alvo definido")
    alvo = armazem.ler_alvo(vaga["alvo"])
    if alvo is None:
        raise ErroPretensao(f"O alvo {vaga['alvo']} não foi encontrado")
    return vaga, alvo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    for nome in ("tela", "opcoes", "avaliar"):
        p = sub.add_parser(nome)
        p.add_argument("--vaga", required=True)
        if nome == "tela":
            p.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
        if nome == "avaliar":
            p.add_argument("--regime", choices=["clt", "pj"], required=True)
            p.add_argument("--valor", type=float, required=True)
    r = sub.add_parser("referencia")
    r.add_argument("--alvo", required=True)
    r.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        config = armazem.ler_config()
        if args.comando == "referencia":
            alvo = armazem.ler_alvo(args.alvo)
            if alvo is None:
                raise ErroPretensao(f"O alvo {args.alvo} não foi encontrado")
            telas.imprimir("referencia_salarial", montar_tela_referencia(alvo, config), args.formato)
        else:
            vaga, alvo = _carregar_vaga_e_alvo(args.vaga)
            if args.comando == "tela":
                telas.imprimir("pretensao", montar_tela_pretensao(vaga, alvo, config), args.formato)
            elif args.comando == "opcoes":
                print(json.dumps(opcoes_decisao(config, alvo), ensure_ascii=False))
            else:
                print(json.dumps(avaliar_valor(config, alvo, args.regime, args.valor), ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
