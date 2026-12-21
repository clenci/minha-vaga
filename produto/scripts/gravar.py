"""Gravação do que só a pessoa fornece: alvos, fatos, CV base, referência salarial e configuração.

As skills nunca escrevem em dados/ por conta própria: montam um JSON de trabalho e chamam este script, que
valida pelo schema, grava pelo armazém e registra o evento. Dado recusado não grava nada.

Uso:
  python produto/scripts/gravar.py alvo --dados ARQ|-
  python produto/scripts/gravar.py fatos --dados ARQ|- [--confirmar]
  python produto/scripts/gravar.py cv-base --dados ARQ|-
  python produto/scripts/gravar.py referencia --alvo NOME --dados ARQ|-
  python produto/scripts/gravar.py referencia-manual --alvo NOME --cargo C --local L --minimo N --maximo N --regime clt|pj
  python produto/scripts/gravar.py configurar --campo CAMINHO --valor JSON
  python produto/scripts/gravar.py ativar-alvo --alvo NOME --ativo sim|nao
  python produto/scripts/gravar.py onboarding --etapa N | --concluir
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import formatar  # noqa: E402
from armazem import ErroDados  # noqa: E402

CAMPOS_DA_CONFIG = {
    "idioma", "expiracao_dias", "periodo_publicacao_dias", "fator_conversao", "telas",
    "pretensao.regime", "pretensao.escopo_piso", "pretensao.escopo_alvo", "pretensao.piso_mensal", "pretensao.alvo_mensal",
    "onboarding.etapa", "onboarding.concluido_em",
}


class ErroGravacao(ErroDados):
    pass


def _evento(detalhe, id_="cadastro"):
    armazem.anexar_evento("config", "sistema", id_, None, None, detalhe)


def gravar_alvo(alvo):
    """Cria ou substitui um alvo. O CV base só entra por `gravar_cv_base`: um alvo novo nasce sem CV."""
    atual = armazem.ler_alvo(alvo.get("nome", "")) if alvo.get("nome") else None
    alvo = dict(alvo)
    alvo.setdefault("ativo", True)
    alvo["cv_base"] = (atual or {}).get("cv_base") or alvo.get("cv_base") or ""
    if atual and "referencia_salarial" not in alvo and "referencia_salarial" in atual:
        alvo["referencia_salarial"] = atual["referencia_salarial"]
    gravado = armazem.gravar_alvo(alvo)
    _evento(f"alvo {'alterado' if atual else 'criado'}: {gravado['nome']}", armazem.slug(gravado["nome"]))
    return {"alvo": gravado["nome"], "criado": atual is None}


def ativar_alvo(nome, ativo):
    alvo = armazem.ler_alvo(nome)
    if alvo is None:
        raise ErroGravacao(f"Não existe o alvo {nome}. Nada foi gravado")
    alvo["ativo"] = bool(ativo)
    armazem.gravar_alvo(alvo)
    _evento(f"alvo {'ativado' if ativo else 'desativado'}: {nome}", armazem.slug(nome))
    return {"alvo": nome, "ativo": bool(ativo)}


def gravar_fatos(fatos, confirmar=False):
    """Grava os fatos. A confirmação é um ato da pessoa: só `--confirmar` grava `confirmado_em`."""
    fatos = dict(fatos)
    fatos["confirmado_em"] = armazem.hoje().isoformat() if confirmar else None
    gravado = armazem.gravar_json(armazem.caminho("fatos.json"), "fatos", fatos)
    _evento("fatos confirmados" if confirmar else "fatos gravados como rascunho", "fatos")
    return {"fatos": len(gravado["experiencias"]), "confirmado_em": gravado["confirmado_em"]}


def gravar_cv_base(base):
    """O CV base só nasce de fatos já confirmados, e só usa experiências que existem neles (S.3)."""
    fatos = armazem.ler_json(armazem.caminho("fatos.json"))
    if not fatos or not fatos.get("confirmado_em"):
        raise ErroGravacao("Os fatos da carreira ainda não foram confirmados, e o CV base só nasce deles. Nada foi gravado")
    conhecidas = {e["id"] for e in fatos["experiencias"]}
    desconhecidas = [e["experiencia_id"] for e in base.get("experiencias", []) if e["experiencia_id"] not in conhecidas]
    if desconhecidas:
        raise ErroGravacao(f"O CV base cita experiências que não estão nos fatos: {', '.join(desconhecidas)}. Nada foi gravado")
    alvo = armazem.ler_alvo(base.get("alvo", ""))
    if alvo is None:
        raise ErroGravacao(f"Não existe o alvo {base.get('alvo')}. Defina o alvo antes do CV base. Nada foi gravado")
    base = dict(base)
    base["gerado_em"] = armazem.hoje().isoformat()
    relativo = f"cv/{armazem.slug(alvo['nome'])}/base.json"
    armazem.gravar_json(armazem.caminho(relativo), "cv_base", base)
    alvo["cv_base"] = relativo
    armazem.gravar_alvo(alvo)
    _evento(f"CV base gravado para o alvo {alvo['nome']}", armazem.slug(alvo["nome"]))
    return {"cv_base": "dados/" + relativo, "pdf": f"dados/cv/{armazem.slug(alvo['nome'])}/base.pdf"}


def gravar_referencia(nome, referencias):
    alvo = armazem.ler_alvo(nome)
    if alvo is None:
        raise ErroGravacao(f"Não existe o alvo {nome}. Nada foi gravado")
    alvo["referencia_salarial"] = referencias
    armazem.gravar_alvo(alvo)
    _evento(f"referência salarial do alvo {nome}: {len(referencias)} cargo(s)", armazem.slug(nome))
    return {"alvo": nome, "referencias": len(referencias)}


def gravar_referencia_manual(nome, cargo, local, minimo, maximo, regime):
    """Um valor de referência digitado pela pessoa: fonte 'informado pela pessoa', amostra 0 e a data de hoje.

    Substitui o do mesmo cargo, local e regime e mantém os demais.
    """
    alvo = armazem.ler_alvo(nome)
    if alvo is None:
        raise ErroGravacao(f"Não existe o alvo {nome}. Nada foi gravado")
    if minimo > maximo:
        raise ErroGravacao("O mínimo não pode ser maior que o máximo. Nada foi gravado")
    nova = {"cargo": cargo, "local": local, "minimo": minimo, "maximo": maximo, "regime": regime,
            "fonte": "informado pela pessoa", "consultada_em": armazem.hoje().isoformat(), "amostra": 0}
    mantidas = [x for x in alvo.get("referencia_salarial") or [] if (x["cargo"], x["local"], x["regime"]) != (cargo, local, regime)]
    return gravar_referencia(nome, mantidas + [nova])


def configurar(campo, valor):
    """Muda um campo da configuração, validando tudo antes de gravar. As fontes ativas têm o seu próprio comando."""
    if campo not in CAMPOS_DA_CONFIG:
        raise ErroGravacao(f"O campo {campo} não pode ser mudado por aqui. Campos aceitos: {', '.join(sorted(CAMPOS_DA_CONFIG))}")
    if campo == "idioma" and valor not in formatar.IDIOMAS:
        raise ErroGravacao(f"O idioma {valor} não é aceito. Use um destes: {', '.join(sorted(formatar.IDIOMAS))}")
    config = armazem.ler_config()
    destino = config
    *caminho, ultimo = campo.split(".")
    for parte in caminho:
        destino = destino[parte]
    antes = destino.get(ultimo)
    destino[ultimo] = valor
    armazem.gravar_config(config)
    _evento(f"configuração {campo}: {antes} para {valor}", campo)
    return {"campo": campo, "antes": antes, "valor": valor}


def avancar_onboarding(etapa=None, concluir=False):
    """Marca a etapa do onboarding em que a pessoa está, ou conclui as seis. A data da conclusão é a de hoje."""
    if concluir == (etapa is not None):
        raise ErroGravacao("Informe a etapa (1 a 6) ou conclua o onboarding, e não os dois")
    config = armazem.ler_config()
    antes = dict(config["onboarding"])
    config["onboarding"] = {"etapa": 6, "concluido_em": armazem.hoje().isoformat()} if concluir else {"etapa": etapa, "concluido_em": None}
    armazem.gravar_config(config)
    _evento("onboarding concluído" if concluir else f"onboarding na etapa {etapa}", "onboarding")
    return {"antes": antes, "onboarding": config["onboarding"]}


def _dados(arg):
    texto = sys.stdin.read() if arg == "-" else Path(arg).read_text(encoding="utf-8")
    return json.loads(texto)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    for nome in ("alvo", "fatos", "cv-base"):
        p = sub.add_parser(nome)
        p.add_argument("--dados", required=True)
        if nome == "fatos":
            p.add_argument("--confirmar", action="store_true")
    r = sub.add_parser("referencia")
    r.add_argument("--alvo", required=True)
    r.add_argument("--dados", required=True)
    m = sub.add_parser("referencia-manual")
    m.add_argument("--alvo", required=True)
    m.add_argument("--cargo", required=True)
    m.add_argument("--local", required=True)
    m.add_argument("--minimo", type=float, required=True)
    m.add_argument("--maximo", type=float, required=True)
    m.add_argument("--regime", choices=["clt", "pj"], required=True)
    c = sub.add_parser("configurar")
    c.add_argument("--campo", required=True)
    c.add_argument("--valor", required=True)
    o = sub.add_parser("onboarding")
    o.add_argument("--etapa", type=int)
    o.add_argument("--concluir", action="store_true")
    a = sub.add_parser("ativar-alvo")
    a.add_argument("--alvo", required=True)
    a.add_argument("--ativo", required=True, choices=["sim", "nao"])
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "alvo":
            resultado = gravar_alvo(_dados(args.dados))
        elif args.comando == "fatos":
            resultado = gravar_fatos(_dados(args.dados), args.confirmar)
        elif args.comando == "cv-base":
            resultado = gravar_cv_base(_dados(args.dados))
        elif args.comando == "referencia":
            resultado = gravar_referencia(args.alvo, _dados(args.dados))
        elif args.comando == "referencia-manual":
            resultado = gravar_referencia_manual(args.alvo, args.cargo, args.local, args.minimo, args.maximo, args.regime)
        elif args.comando == "configurar":
            resultado = configurar(args.campo, json.loads(args.valor))
        elif args.comando == "onboarding":
            resultado = avancar_onboarding(args.etapa, args.concluir)
        else:
            resultado = ativar_alvo(args.alvo, args.ativo == "sim")
        print(json.dumps(resultado, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
