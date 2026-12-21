"""Leitura: transforma o texto bruto de uma página nos campos do contrato, com o extrator da fonte.

O agente grava o texto bruto que leu do navegador e chama este script. Quem separa os campos é o extrator em
`produto/fontes/<fonte>/extrator.py`, em Python e fora do navegador. A resposta sai pronta no formato do contrato.

Uso:
  python produto/scripts/leitura.py vaga --fonte F --id-fonte X --bruto ARQ --saida ARQ.md [--ultima-tentativa]
  python produto/scripts/leitura.py lista --fonte F --bruto ARQ [--termo T ...]
  python produto/scripts/leitura.py perfil --bruto ARQ
  python produto/scripts/leitura.py busca-url --fonte F --consulta JSON --termo T [--pagina N]
  python produto/scripts/leitura.py modo --fonte F --operacao lista|vaga|perfil
  python produto/scripts/leitura.py assistida --operacao buscar|ler_vaga|estado_sessao|consultar_referencia_salarial --bruto ARQ.json [--saida ARQ.md]
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import contrato  # noqa: E402
import fontes  # noqa: E402
from armazem import ErroDados  # noqa: E402


class ErroLeitura(ErroDados):
    pass


def extrator(fonte):
    fontes.fonte(fonte)
    arquivo = fontes.PASTA / fonte / "extrator.py"
    if not arquivo.is_file():
        raise ErroLeitura(f"A fonte {fonte} ainda não tem extrator em produto/fontes/{fonte}/extrator.py")
    spec = importlib.util.spec_from_file_location(f"extrator_{fonte.replace('-', '_')}", arquivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _funcao(fonte, nome):
    """A função do extrator, ou um erro claro quando a fonte só tem leitura assistida para aquela operação."""
    f = getattr(extrator(fonte), nome, None)
    if f is None:
        raise ErroLeitura(f"A fonte {fonte} não tem extrator de {nome}: nessa operação a leitura é assistida, e o agente preenche o JSON do contrato")
    return f


def _ler(bruto):
    arquivo = Path(bruto)
    if not arquivo.is_file():
        raise ErroLeitura(f"O arquivo de texto bruto não foi encontrado: {bruto}")
    return arquivo.read_text(encoding="utf-8")


def ler_vaga(fonte, id_fonte, texto, saida, ultima_tentativa=False):
    """Extrai a vaga, grava a descrição em `saida` e devolve a resposta de `ler_vaga`. `carregando` pede nova leitura."""
    r = _funcao(fonte, "vaga")(texto)
    estado = r["estado"]
    if estado == "carregando":
        if not ultima_tentativa:
            return {"estado": "carregando", "tentar_de_novo": True}
        estado = "fora_do_ar"
    resposta = {"fonte": fonte, "id_fonte": id_fonte, "estado": estado}
    if estado == "bloqueio":
        resposta["bloqueio"] = r["bloqueio"]
    elif estado in ("ok", "incompleta"):
        resposta["metadados"] = r["metadados"]
        arquivo = Path(saida)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(r["descricao"] + "\n", encoding="utf-8", newline="\n")
    return contrato.validar_saida("ler_vaga", resposta)


def ler_lista(fonte, texto, termos=None):
    """Resposta de `buscar` a partir das linhas da lista. `termos` filtra por título nas fontes sem busca por termo."""
    r = _funcao(fonte, "lista")(texto, termos)
    resposta = {"fonte": fonte, "resultado": "bloqueio" if r.get("bloqueio") else "completo", "candidatas": r["candidatas"],
                "vistas": r["vistas"], "erros": r["erros"]}
    if r.get("bloqueio"):
        resposta["bloqueio"] = r["bloqueio"]
    return contrato.validar_saida("buscar", resposta)


def modo(fonte, operacao):
    """Como o agente lê: `script` (lista com lista.js), `texto` (página lida em texto bruto) ou `assistida` (sem extrator)."""
    fontes.fonte(fonte)
    pasta = fontes.PASTA / fonte
    tem_extrator = (pasta / "extrator.py").is_file() and callable(getattr(extrator(fonte), operacao, None))
    if operacao == "lista":
        return "script" if tem_extrator and (pasta / "lista.js").is_file() else "assistida"
    if operacao in ("vaga", "perfil"):
        return "texto" if tem_extrator else "assistida"
    raise ErroLeitura(f"Operação desconhecida: {operacao}. Use lista, vaga ou perfil")


OPERACOES_ASSISTIDAS = ("buscar", "ler_vaga", "estado_sessao", "consultar_referencia_salarial")


def ler_assistida(operacao, dados, saida=None):
    """Leitura assistida: o agente preencheu a resposta do contrato à mão, num JSON.

    Em `ler_vaga`, o JSON traz a descrição integral no campo `descricao`: ela vai para `saida`, e o resto
    segue para validação. Sem descrição, uma vaga `ok` ou `incompleta` é recusada.
    """
    if operacao not in OPERACOES_ASSISTIDAS:
        raise ErroLeitura(f"A operação {operacao} não tem leitura assistida")
    if not isinstance(dados, dict):
        raise ErroLeitura("O arquivo da leitura assistida precisa ser um objeto JSON com a resposta do contrato")
    resposta = dict(dados)
    descricao = resposta.pop("descricao", None)
    if operacao == "ler_vaga" and resposta.get("estado") in ("ok", "incompleta"):
        if not (isinstance(descricao, str) and descricao.strip()):
            raise ErroLeitura("A vaga lida veio sem a descrição integral no campo descricao")
        if not saida:
            raise ErroLeitura("Falta o arquivo de saída da descrição (--saida)")
        arquivo = Path(saida)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(descricao.strip() + "\n", encoding="utf-8", newline="\n")
    return contrato.validar_saida(operacao, resposta)


def ler_perfil(texto):
    return contrato.validar_saida("ler_perfil_linkedin", _funcao("linkedin", "perfil")(texto))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    v = sub.add_parser("vaga")
    v.add_argument("--fonte", required=True)
    v.add_argument("--id-fonte", required=True)
    v.add_argument("--bruto", required=True)
    v.add_argument("--saida", required=True)
    v.add_argument("--ultima-tentativa", action="store_true")
    li = sub.add_parser("lista")
    li.add_argument("--fonte", required=True)
    li.add_argument("--bruto", required=True)
    li.add_argument("--termo", action="append", default=[])
    p = sub.add_parser("perfil")
    p.add_argument("--bruto", required=True)
    m = sub.add_parser("modo")
    m.add_argument("--fonte", required=True)
    m.add_argument("--operacao", required=True, choices=["lista", "vaga", "perfil"])
    a = sub.add_parser("assistida")
    a.add_argument("--operacao", required=True, choices=OPERACOES_ASSISTIDAS)
    a.add_argument("--bruto", required=True)
    a.add_argument("--saida")
    u = sub.add_parser("busca-url")
    u.add_argument("--fonte", required=True)
    u.add_argument("--consulta", required=True)
    u.add_argument("--termo", required=True)
    u.add_argument("--pagina", type=int, default=1)
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "vaga":
            r = ler_vaga(args.fonte, args.id_fonte, _ler(args.bruto), args.saida, args.ultima_tentativa)
        elif args.comando == "lista":
            r = ler_lista(args.fonte, _ler(args.bruto), args.termo)
        elif args.comando == "perfil":
            r = ler_perfil(_ler(args.bruto))
        elif args.comando == "modo":
            r = {"fonte": args.fonte, "operacao": args.operacao, "modo": modo(args.fonte, args.operacao)}
        elif args.comando == "assistida":
            r = ler_assistida(args.operacao, json.loads(_ler(args.bruto)), args.saida)
        else:
            r = {"url": _funcao(args.fonte, "url_busca")(json.loads(args.consulta), args.termo, args.pagina)}
        print(json.dumps(r, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
