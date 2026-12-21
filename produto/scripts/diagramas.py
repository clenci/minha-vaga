"""Gera os diagramas do DEVELOPERS.md como imagens PNG, em docs/diagramas/.

Os desenhos são SVG escritos aqui mesmo (sem biblioteca) e convertidos em imagem pelo Chrome ou pelo Edge sem
interface, o mesmo caminho de exemplos.py. Quando o desenho muda, rode de novo.

Uso:
  python produto/scripts/diagramas.py [--saida docs/diagramas] [--so svg]
"""
import argparse
import html
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
ESCALA = 2

FONTE = 'font-family="Segoe UI, system-ui, -apple-system, sans-serif"'
TINTA, APAGADO, LINHA, FUNDO = "#1f1f1e", "#5f5e5a", "#8a8984", "#ffffff"
CORES = {  # (preenchimento, borda)
    "neutro": ("#f3f2ee", "#b9b7ae"),
    "azul": ("#e6f0fb", "#7aa6d8"),
    "verde": ("#e6f2df", "#86b374"),
    "ambar": ("#fbf0d6", "#d3a94a"),
    "roxo": ("#efe9f8", "#a58fcf"),
}


def _t(x, y, texto, tamanho=15, peso=400, cor=TINTA, ancora="middle"):
    return f'<text x="{x}" y="{y}" font-size="{tamanho}" font-weight="{peso}" fill="{cor}" text-anchor="{ancora}" {FONTE}>{html.escape(texto)}</text>'


def caixa(x, y, w, h, titulo, linhas=(), cor="neutro", tracejada=False, etiqueta=None):
    fundo, borda = CORES[cor]
    traco = ' stroke-dasharray="7 5"' if tracejada else ""
    partes = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fundo}" stroke="{borda}" stroke-width="1.5"{traco}/>']
    cx = x + w / 2
    topo = y + 28
    if etiqueta:
        partes.append(_t(cx, y + 22, etiqueta, 12, 500, APAGADO))
        topo = y + 46
    partes.append(_t(cx, topo, titulo, 16, 600))
    for i, linha in enumerate(linhas):
        partes.append(_t(cx, topo + 22 + i * 18, linha, 13, 400, APAGADO))
    return "".join(partes)


def seta(pontos, rotulo=None, posicao_rotulo=None):
    """Linha ortogonal com ponta de seta no fim. `pontos` é uma lista de (x, y)."""
    d = "M" + " L".join(f"{x} {y}" for x, y in pontos)
    saida = f'<path d="{d}" fill="none" stroke="{LINHA}" stroke-width="1.8" marker-end="url(#ponta)"/>'
    if rotulo:
        x, y = posicao_rotulo or pontos[len(pontos) // 2]
        saida += _t(x, y, rotulo, 12, 400, APAGADO)
    return saida


def svg(largura, altura, miolo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}">'
            f'<defs><marker id="ponta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M0 0 L10 5 L0 10 z" fill="{LINHA}"/></marker></defs>'
            f'<rect width="{largura}" height="{altura}" fill="{FUNDO}"/>{miolo}</svg>')


def ciclo_de_vida():
    """Dez fases em duas fileiras, lidas em serpentina: documentos primeiro, depois código, depois teste."""
    w, h, y1, y2 = 196, 104, 30, 196
    xs = [30 + i * (w + 40) for i in range(5)]
    fases = [
        ("Plano de produto", ["Quem usa, jornada e", "jobs de cada fase"], "azul", "Planejamento"),
        ("Plano técnico", ["Desenho e divisão", "em etapas"], "azul", "Planejamento"),
        ("Estrutura técnica", ["Pastas e contratos", "de dados"], "azul", "Etapa A"),
        ("Interface", ["Cada tela, aprovada", "uma a uma"], "azul", "Etapa B"),
        ("Templates", ["Widget, texto e CV", "para cada tela"], "verde", "Etapa C"),
        ("Regras fixas", ["O que é regra", "vira script testado"], "verde", "Etapa D"),
        ("Acesso às fontes", ["Ler os sites por", "um contrato trocável"], "verde", "Etapa E"),
        ("Skills e agentes", ["A jornada completa,", "de ponta a ponta"], "verde", "Etapa F"),
        ("Empacotamento", ["README, ambiente e", "atualização"], "verde", "Etapa G"),
        ("Teste de ponta a ponta", ["Contra os sites e o", "cliente reais"], "ambar", "Etapa H"),
    ]
    miolo = []
    for i, (titulo, linhas, cor, etiqueta) in enumerate(fases):
        fila, col = divmod(i, 5)
        x = xs[col] if fila == 0 else xs[4 - col]
        y = y1 if fila == 0 else y2
        miolo.append(caixa(x, y, w, h, titulo, linhas, cor, tracejada=(i == 9), etiqueta=etiqueta))
    for col in range(4):  # fileira de cima, para a direita
        miolo.append(seta([(xs[col] + w + 2, y1 + h / 2), (xs[col + 1] - 3, y1 + h / 2)]))
    miolo.append(seta([(xs[4] + w / 2, y1 + h + 2), (xs[4] + w / 2, y2 - 3)]))
    for col in range(4):  # fileira de baixo, para a esquerda
        miolo.append(seta([(xs[4 - col] - 2, y2 + h / 2), (xs[3 - col] + w + 3, y2 + h / 2)]))
    legenda_y = y2 + h + 36
    x = 30
    for cor, texto in (("azul", "Documentos"), ("verde", "Código e testes"), ("ambar", "Próxima etapa")):
        fundo, borda = CORES[cor]
        miolo.append(f'<rect x="{x}" y="{legenda_y - 13}" width="18" height="18" rx="4" fill="{fundo}" stroke="{borda}" stroke-width="1.5"/>')
        miolo.append(_t(x + 26, legenda_y + 1, texto, 13, 400, APAGADO, "start"))
        x += 190
    return svg(1210, legenda_y + 22, "".join(miolo))


def arquitetura():
    """A pessoa, a skill orquestradora, as quatro skills, os dois agentes, os scripts e os dados."""
    xs = [40, 330, 620, 910]
    w = 250
    miolo = []
    miolo.append(caixa(500, 24, 200, 54, "Pessoa", cor="neutro"))
    miolo.append(caixa(380, 124, 440, 74, "/minha-vaga", ["Skill orquestradora: entende o que a pessoa", "quer e aciona o fluxo certo"], "azul"))
    miolo.append(seta([(600, 80), (600, 121)]))

    skills = [
        ("minha-vaga-alvos", ["Alvos, fatos, CV base", "e referência salarial"]),
        ("minha-vaga-candidaturas", ["Preparar CV e pretensão,", "registrar e acompanhar"]),
        ("minha-vaga-triagem", ["Buscar, avaliar e", "decidir as vagas"]),
        ("minha-vaga-fontes", ["Sites de vagas: teste,", "busca e leitura"]),
    ]
    y_skill = 268
    for x, (titulo, linhas) in zip(xs, skills):
        miolo.append(caixa(x, y_skill, w, 84, titulo, linhas, "azul"))
    # a orquestradora distribui para as quatro skills
    miolo.append(f'<path d="M600 198 L600 232 M{xs[0] + w / 2} 232 L{xs[3] + w / 2} 232" fill="none" stroke="{LINHA}" stroke-width="1.8"/>')
    for x in xs:
        miolo.append(seta([(x + w / 2, 232), (x + w / 2, y_skill - 3)]))
    miolo.append(seta([(xs[2] + w + 2, y_skill + 42), (xs[3] - 3, y_skill + 42)]))
    miolo.append(_t((xs[2] + w + xs[3]) / 2, y_skill + 30, "busca", 12, 400, APAGADO))

    y_agente = 410
    miolo.append(caixa(xs[2] + 62, y_agente, 188, 92, "Agente avaliador", ["Só lê descrições salvas", "e escreve texto"], "roxo"))
    miolo.append(caixa(xs[3] + 62, y_agente, 188, 92, "Agente leitor", ["Único com navegador,", "sem Bash"], "roxo"))
    miolo.append(seta([(xs[2] + w - 40, y_skill + 86), (xs[2] + w - 40, y_agente - 3)]))
    miolo.append(seta([(xs[3] + w - 40, y_skill + 86), (xs[3] + w - 40, y_agente - 3)]))

    y_scripts = 566
    miolo.append(caixa(40, y_scripts, 1120, 80, "Scripts em Python", ["Estados, filtros, prazos, pretensão, cálculo e validação. Sem rede e sem cliques.", "Toda escrita de dados passa por um único caminho, que valida antes de gravar."], "verde"))
    for x in xs:
        miolo.append(seta([(x + 28, y_skill + 86), (x + 28, y_scripts - 3)]))

    y_base = 720
    miolo.append(caixa(40, y_base, 540, 76, "dados/", ["Os dados da pessoa, em JSON e Markdown.", "Ficam só no computador dela."], "ambar"))
    miolo.append(caixa(620, y_base, 540, 76, "Templates e schemas", ["Mesmos dados viram widget e texto.", "Contratos de dados e de telas."], "neutro"))
    miolo.append(seta([(310, y_scripts + 82), (310, y_base - 3)]))
    miolo.append(seta([(890, y_scripts + 82), (890, y_base - 3)]))
    miolo.append(_t(xs[3] + 62 + 94, y_agente + 112, "grava arquivos brutos em dados/brutos", 12, 400, APAGADO))
    return svg(1200, y_base + 100, "".join(miolo))


DIAGRAMAS = {
    "ciclo-de-vida": ciclo_de_vida,
    "arquitetura": arquitetura,
}


def _dimensoes(texto):
    import re
    achado = re.search(r'width="(\d+)" height="(\d+)"', texto)
    return int(achado.group(1)), int(achado.group(2))


def gerar(saida, so_svg=False):
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    feitos = []
    for nome, desenhar in DIAGRAMAS.items():
        texto = desenhar()
        if so_svg:
            arquivo = saida / f"{nome}.svg"
            arquivo.write_text(texto, encoding="utf-8", newline="\n")
            feitos.append(str(arquivo))
            continue
        largura, altura = _dimensoes(texto)
        destino = saida / f"{nome}.png"
        if destino.exists():
            destino.unlink()
        with tempfile.TemporaryDirectory() as tmp:
            pagina = Path(tmp) / f"{nome}.html"
            pagina.write_text(f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{{margin:0;padding:0;background:#fff}}svg{{display:block}}</style></head><body>{texto}</body></html>',
                              encoding="utf-8", newline="\n")
            subprocess.run([cv.achar_navegador(), "--headless", "--disable-gpu", "--hide-scrollbars", f"--force-device-scale-factor={ESCALA}",
                            f"--window-size={largura},{altura + 70}", f"--user-data-dir={Path(tmp) / 'perfil'}",
                            f"--screenshot={destino}", pagina.resolve().as_uri()],
                           check=False, timeout=90, capture_output=True)
        if not destino.is_file():
            raise RuntimeError(f"o diagrama {nome} não foi gerado")
        feitos.append(str(destino))
    return feitos


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(RAIZ / "docs" / "diagramas"))
    ap.add_argument("--so", choices=["svg"], help="grava só os SVG, sem precisar do navegador")
    args = ap.parse_args(argv)
    try:
        for arquivo in gerar(args.saida, so_svg=args.so == "svg"):
            print(arquivo)
    except (cv.ErroCV, RuntimeError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
