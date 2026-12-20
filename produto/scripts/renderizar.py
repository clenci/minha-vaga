"""Renderiza uma tela do produto a partir de dados em JSON.

Uso: python produto/scripts/renderizar.py <tela> --formato widget|texto [--dados arquivo.json|-]
                                           [--idioma pt-BR]

Exceção à convenção de saída em JSON dos scripts: a saída deste é a própria tela, que o
Claude entrega sem alterar. Em caso de erro, escreve um JSON em stderr e sai com código 1.
Sem --idioma, usa o de dados/config.json e, na falta dele, pt-BR.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import formatar  # noqa: E402
import validador  # noqa: E402
from motor import ErroTemplate, Motor  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
FORMATOS = {"widget": (".widget.html", ".html", True), "texto": (".texto.md", ".md", False)}


class ErroTela(Exception):
    pass


def idioma_configurado(raiz=RAIZ):
    config = raiz / "dados" / "config.json"
    if config.is_file():
        return json.loads(config.read_text(encoding="utf-8")).get("idioma", "pt-BR")
    return "pt-BR"


def telas_disponiveis(raiz=RAIZ, idioma="pt-BR"):
    pasta = raiz / "produto" / "templates" / idioma
    return sorted(p.name[: -len(".widget.html")] for p in pasta.glob("*.widget.html"))


def renderizar(tela, dados, formato, idioma, raiz=RAIZ):
    if formato not in FORMATOS:
        raise ErroTela(f"formato desconhecido: {formato}")
    sufixo, ext_parcial, escapar = FORMATOS[formato]
    pasta = raiz / "produto" / "templates" / idioma
    arquivo = pasta / (tela + sufixo)
    if not arquivo.is_file():
        raise ErroTela(f"tela sem template em {idioma}: {tela}")
    schema_arquivo = raiz / "produto" / "schemas" / "telas" / (tela + ".json")
    if not schema_arquivo.is_file():
        raise ErroTela(f"tela sem schema: {tela}")
    erros = validador.validar(dados, json.loads(schema_arquivo.read_text(encoding="utf-8")))
    if erros:
        raise ErroTela("dados inválidos: " + "; ".join(erros))
    try:
        motor = Motor(pasta / "componentes", ext_parcial, escapar, formatar.filtros(idioma))
        return motor.renderizar_arquivo(arquivo, dados)
    except (ErroTemplate, ValueError) as e:
        raise ErroTela(str(e))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tela")
    ap.add_argument("--formato", choices=sorted(FORMATOS), required=True)
    ap.add_argument("--dados", default="-")
    ap.add_argument("--idioma")
    args = ap.parse_args(argv)
    try:
        fonte = sys.stdin.read() if args.dados == "-" else Path(args.dados).read_text(encoding="utf-8")
        saida = renderizar(args.tela, json.loads(fonte), args.formato, args.idioma or idioma_configurado())
    except (ErroTela, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"erro": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
