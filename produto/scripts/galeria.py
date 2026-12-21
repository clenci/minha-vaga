"""Gera uma página com todas as telas, em tema claro e escuro lado a lado, para conferência visual.

Uso: python produto/scripts/galeria.py [--saida dados/galeria.html] [--idioma pt-BR]

Os dados vêm das amostras em produto/testes/telas/<tela>/entrada.json. As variáveis de cor do
cliente são simuladas só nesta página: o produto nunca escreve cor nos templates.
"""
import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import renderizar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]

# As variáveis de cor que o cliente do Claude fornece, simuladas. Vão só em páginas de conferência e de exemplo.
TEMA_CLARO = "--surface-2:#fff;--bg-neutral:#f3f2ee;--text-primary:#1f1f1e;--text-secondary:#6b6a66;--border:rgba(0,0,0,.08);--border-strong:rgba(0,0,0,.22);--bg-success:#e2f0dc;--text-success:#2b6317;--bg-warning:#faefcc;--text-warning:#7a5600;--bg-accent:#e1ecfa;--text-accent:#1d5aa6;--bg-danger:#fadfdc;--text-danger:#a3261e;--fill-accent:#2f7de1;--radius:8px;background:#faf9f5;color:var(--text-primary)"
TEMA_ESCURO = "--surface-2:#1f1f1e;--bg-neutral:#2e2e2c;--text-primary:#ecebe7;--text-secondary:#a09f9a;--border:rgba(255,255,255,.09);--border-strong:rgba(255,255,255,.24);--bg-success:#213619;--text-success:#a9d596;--bg-warning:#3b3012;--text-warning:#e8c96c;--bg-accent:#1a2e48;--text-accent:#8cb9f2;--bg-danger:#47201d;--text-danger:#f3a59d;--fill-accent:#5a9bf0;--radius:8px;background:#262624;color:var(--text-primary)"

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Galeria de telas do minha-vaga</title>
<style>
body{margin:0;padding:24px;font:14px/1.5 system-ui,sans-serif;background:#ecebe6;color:#222}
h1{font-size:20px;font-weight:500}h2{font-size:16px;font-weight:500;margin:28px 0 8px}
.par{display:grid;grid-template-columns:repeat(auto-fit,minmax(560px,1fr));gap:16px}
.tema{padding:16px 20px;border-radius:12px;font-family:system-ui,sans-serif;font-size:14px;line-height:1.5}
.claro{@CLARO@}
.escuro{@ESCURO@}
.rotulo{font-size:12px;opacity:.7;margin-bottom:6px}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
pre{background:#fff;padding:12px 16px;border-radius:8px;white-space:pre-wrap;font:13px/1.5 ui-monospace,monospace}
a{color:var(--text-accent)}
</style></head><body>
<h1>Galeria de telas do minha-vaga</h1>
%s
</body></html>
"""


def gerar(raiz, idioma):
    secoes = []
    for tela in renderizar.telas_disponiveis(raiz, idioma):
        entrada = json.loads((raiz / "produto" / "testes" / "telas" / tela / "entrada.json")
                             .read_text(encoding="utf-8"))
        widget = renderizar.renderizar(tela, entrada, "widget", idioma, raiz)
        texto = renderizar.renderizar(tela, entrada, "texto", idioma, raiz)
        secoes.append(
            f"<h2>{html.escape(tela)}</h2><div class=\"par\">"
            f"<div class=\"tema claro\"><div class=\"rotulo\">Tema claro</div>{widget}</div>"
            f"<div class=\"tema escuro\"><div class=\"rotulo\">Tema escuro</div>{widget}</div></div>"
            f"<details><summary>Versão em texto</summary><pre>{html.escape(texto)}</pre></details>"
        )
    return PAGINA.replace("@CLARO@", TEMA_CLARO).replace("@ESCURO@", TEMA_ESCURO).replace("%s", "\n".join(secoes))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(RAIZ / "dados" / "galeria.html"))
    ap.add_argument("--idioma", default="pt-BR")
    args = ap.parse_args(argv)
    destino = Path(args.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(gerar(RAIZ, args.idioma), encoding="utf-8", newline="\n")
    print(json.dumps({"saida": str(destino)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
