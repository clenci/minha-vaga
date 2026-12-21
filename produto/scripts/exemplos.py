"""Gera as imagens de exemplo do README: cada tela real do produto, com dados fictícios, dentro de uma conversa simulada.

As telas são as mesmas que o produto mostra (os templates de produto/templates), preenchidas com dados fictícios:
os de produto/exemplos/telas, quando a tela tem um exemplo próprio (cargos e salários de nível sênior), e senão as
amostras de produto/testes/telas. Nenhum dado de pessoa real entra nas imagens. As imagens ficam em
docs/imagens/ e são refeitas sempre que um template muda.

Uso:
  python produto/scripts/exemplos.py [--saida docs/imagens] [--so html]
Precisa do Chrome ou do Edge para fazer as imagens. Com `--so html`, grava só as páginas, em <saida>/html.
"""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv  # noqa: E402
import galeria  # noqa: E402
import renderizar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
LARGURA = 860
ESCALA = 2

# nome da imagem, tela, o que a pessoa escreve, o que o Claude diz antes da tela
CENAS = [
    ("01-ambiente", "ambiente", "/minha-vaga", "Antes de começar, conferi o que o seu computador precisa. Falta o Python, que faz o produto funcionar. Posso instalá-lo para você, se você autorizar."),
    ("02-comecar", "onboarding", "definir meus alvos", "Vamos começar pelo seu perfil. Para montar o seu currículo, preciso dos fatos da sua carreira."),
    ("03-alvos", "alvos", "quero ver meus alvos", "Estes são os seus alvos. Para mudar qualquer coisa, é só dizer."),
    ("04-fontes", "fontes", "testar as fontes", "Testei o acesso a cada fonte ativa. Duas precisam de você no Chrome."),
    ("05-onde-parei", "retomada", "/minha-vaga", "Faz dois dias que você não busca vagas. Este é o resumo."),
    ("06-decidir", "lote", "tenho vagas para decidir?", "Separei as vagas avaliadas em lotes de quatro. Veja o primeiro e me diga o que fazer com cada uma."),
    ("07-preparar", "ficha_cv", "preparar a da Empresa A", "Ajustei o seu CV para esta vaga, usando só o que está nos seus fatos. Confira o que mudou antes de eu gerar o PDF."),
    ("08-pretensao", "pretensao", "ok, pode seguir", "Para a pretensão salarial, uso o valor que você definiu para este alvo. Ele não entra no CV."),
    ("09-candidaturas", "candidaturas", "como estão minhas candidaturas?", "Estas são as suas candidaturas. Duas estão sem retorno há tempo."),
]

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>@TITULO@</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:28px;font:15px/1.55 system-ui,"Segoe UI",sans-serif;background:#ecebe6;width:@LARGURA@px}
.janela{background:#faf9f5;border:1px solid rgba(0,0,0,.12);border-radius:14px;overflow:hidden}
.barra{display:flex;align-items:center;gap:8px;padding:10px 16px;background:#f3f2ee;border-bottom:1px solid rgba(0,0,0,.08);font-size:13px;color:#6b6a66}
.barra i{width:11px;height:11px;border-radius:50%;background:#d6d4cc;display:inline-block}
.barra b{font-weight:500;margin-left:8px}
.conversa{padding:22px 26px 26px;display:flex;flex-direction:column;gap:16px}
.eu{align-self:flex-end;max-width:70%;background:#efede4;border-radius:14px;padding:9px 15px;color:#1f1f1e}
.claude{color:#1f1f1e}
.claude p{margin:0 0 10px}
.tema{@TEMA@;font-size:14px;line-height:1.5}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.entrada{margin:0 26px 22px;border:1px solid rgba(0,0,0,.14);border-radius:14px;background:#fff;padding:12px 16px;color:#8a8984;font-size:14px}
</style></head><body>
<div class="janela">
<div class="barra"><i></i><i></i><i></i><b>minha-vaga</b></div>
<div class="conversa">
<div class="eu">@EU@</div>
<div class="claude"><p>@CLAUDE@</p></div>
<div class="tema">@WIDGET@</div>
</div>
<div class="entrada">Responda ao Claude...</div>
</div>
<script>document.body.setAttribute("data-h", String(Math.ceil(document.body.getBoundingClientRect().height)));</script>
</body></html>
"""


VAGAS_DO_LOTE_NA_IMAGEM = 2


def entrada(tela, raiz=RAIZ):
    proprio = raiz / "produto" / "exemplos" / "telas" / f"{tela}.json"
    arquivo = proprio if proprio.is_file() else raiz / "produto" / "testes" / "telas" / tela / "entrada.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    if tela == "lote":  # a imagem mostra o quadro inteiro e só as primeiras vagas, para não ficar enorme
        dados["vagas"] = dados["vagas"][:VAGAS_DO_LOTE_NA_IMAGEM]
    return dados


def pagina(nome, tela, fala, resposta, raiz=RAIZ, idioma="pt-BR"):
    widget = renderizar.renderizar(tela, entrada(tela, raiz), "widget", idioma, raiz)
    trocas = {"@TITULO@": f"minha-vaga: {nome}", "@LARGURA@": str(LARGURA), "@TEMA@": galeria.TEMA_CLARO,
              "@EU@": html.escape(fala), "@CLAUDE@": html.escape(resposta)}
    saida = PAGINA
    for chave, valor in trocas.items():
        saida = saida.replace(chave, valor)
    return saida.replace("@WIDGET@", widget)


def _navegador(arquivo_html, destino_png, altura, escala=ESCALA):
    navegador = cv.achar_navegador()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([navegador, "--headless", "--disable-gpu", "--hide-scrollbars", f"--force-device-scale-factor={escala}",
                        f"--window-size={LARGURA},{altura}", f"--user-data-dir={Path(tmp) / 'perfil'}",
                        f"--screenshot={destino_png}", Path(arquivo_html).resolve().as_uri()],
                       check=False, timeout=90, capture_output=True)


def _altura(arquivo_html):
    navegador = cv.achar_navegador()
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([navegador, "--headless", "--disable-gpu", f"--user-data-dir={Path(tmp) / 'perfil'}",
                            "--virtual-time-budget=3000", "--dump-dom", Path(arquivo_html).resolve().as_uri()],
                           check=False, timeout=90, capture_output=True, text=True, encoding="utf-8")
    achado = re.search(r'data-h="(\d+)"', r.stdout)
    return int(achado.group(1)) if achado else 1200


def gerar(saida, so_html=False, raiz=RAIZ):
    saida = Path(saida)
    pasta_html = saida / "html"
    pasta_html.mkdir(parents=True, exist_ok=True)
    feitas = []
    for nome, tela, fala, resposta in CENAS:
        arquivo = pasta_html / f"{nome}.html"
        arquivo.write_text(pagina(nome, tela, fala, resposta, raiz), encoding="utf-8", newline="\n")
        if so_html:
            feitas.append(str(arquivo))
            continue
        destino = saida / f"{nome}.png"
        if destino.exists():
            destino.unlink()
        _navegador(arquivo, destino, _altura(arquivo))
        if not destino.is_file():
            raise RuntimeError(f"a imagem {nome} não foi gerada")
        feitas.append(str(destino))
    if not so_html:
        for arquivo in pasta_html.glob("*.html"):
            arquivo.unlink()
        pasta_html.rmdir()
    return feitas


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(RAIZ / "docs" / "imagens"))
    ap.add_argument("--so", choices=["html"], help="grava só as páginas, sem as imagens")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps({"gerados": gerar(args.saida, args.so == "html")}, ensure_ascii=False))
    except (RuntimeError, cv.ErroCV) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
