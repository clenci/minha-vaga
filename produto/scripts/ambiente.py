"""Verificação do ambiente: confere o que o minha-vaga precisa no computador e diz o que falta.

Não instala nada e não muda nada. Quando falta algo que o Claude Code pode instalar, o resultado traz o
comando exato, que a skill mostra à pessoa e só roda depois da confirmação dela.

O que não dá para conferir daqui (a extensão Claude in Chrome, o plano e o login do Claude) aparece como
"confirmar": a skill pergunta à pessoa e o teste das fontes confirma o acesso de fato.

Uso:
  python produto/scripts/ambiente.py verificar [--formato widget|texto|json]
Saída em JSON, ou a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import cv  # noqa: E402
import telas  # noqa: E402

RAIZ = armazem.RAIZ
PYTHON_MINIMO = (3, 10)

# Comandos que a skill pode rodar, depois da confirmação, para instalar o que falta. Só gerenciadores oficiais
# do sistema e pacotes conhecidos.
INSTALAR = {
    "windows": {
        "python": "winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements",
        "chrome": "winget install --id Google.Chrome -e --source winget --accept-package-agreements --accept-source-agreements",
        "git": "winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements",
    },
    "mac": {
        "python": "brew install python",
        "chrome": "brew install --cask google-chrome",
        "git": "brew install git",
    },
}


def plataforma():
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def dentro_do_wsl():
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
    except OSError:
        return False


def achar_chrome():
    """O caminho do Google Chrome (não do Edge), ou None."""
    candidatos = []
    if sys.platform == "win32":
        for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            raiz = os.environ.get(var)
            if raiz:
                candidatos.append(Path(raiz) / "Google/Chrome/Application/chrome.exe")
    elif sys.platform == "darwin":
        candidatos.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    else:
        candidatos += [Path(p) for p in (shutil.which("google-chrome"), shutil.which("google-chrome-stable")) if p]
    return next((str(c) for c in candidatos if c.is_file()), None)


def _item(id_, nome, para, estado, detalhe, comando=None, obrigatorio=False):
    papel = {"ok": "ok", "faltando": "erro" if obrigatorio else "atencao", "confirmar": "neutro", "depois": "neutro", "indisponivel": "erro"}[estado]
    situacao = {"ok": "Pronto", "faltando": "Falta instalar", "confirmar": "Confirmar", "depois": "Depois do Chrome", "indisponivel": "Não suportado"}[estado]
    item = {"id": id_, "nome": nome, "para": para, "estado": estado, "situacao": situacao, "papel": papel,
            "detalhe": detalhe, "obrigatorio": obrigatorio}
    if comando:
        item["comando"] = comando
    return item


def _pasta_de_dados_grava():
    """Se dá para gravar em dados/, sem criar a pasta quando ela ainda não existe."""
    pasta = armazem.dados_dir()
    if not pasta.exists():
        return os.access(pasta.parent, os.W_OK)
    try:
        teste = pasta / ".teste-escrita"
        teste.write_text("x", encoding="utf-8")
        teste.unlink()
        return True
    except OSError:
        return False


def verificar(raiz=RAIZ):
    sistema = plataforma()
    comandos = INSTALAR.get(sistema, {})
    itens = []

    if sistema == "linux" and dentro_do_wsl():
        itens.append(_item("sistema", "Sistema", "O Claude in Chrome não funciona dentro do WSL", "indisponivel",
                           "Use o aplicativo do Claude direto no Windows, sem o WSL", obrigatorio=True))
    elif sistema == "linux":
        itens.append(_item("sistema", "Sistema", "O Claude in Chrome tem suporte no Windows e no macOS", "indisponivel",
                           "Este sistema não é suportado pelo produto", obrigatorio=True))
    else:
        itens.append(_item("sistema", "Sistema", "Onde o produto roda", "ok", "Windows" if sistema == "windows" else "macOS"))

    versao = sys.version_info
    texto_versao = f"Python {versao.major}.{versao.minor}.{versao.micro}"
    if (versao.major, versao.minor) >= PYTHON_MINIMO:
        itens.append(_item("python", "Python", "Roda os cálculos e grava os seus dados", "ok", texto_versao))
    else:
        itens.append(_item("python", "Python", "Roda os cálculos e grava os seus dados", "faltando",
                           f"{texto_versao} é antigo: precisa do 3.10 ou mais novo", comandos.get("python"), True))

    chrome = achar_chrome()
    itens.append(_item("chrome", "Google Chrome", "É por ele que o produto lê os sites de vagas",
                       "ok" if chrome else "faltando", "Instalado" if chrome else "Não encontrado", None if chrome else comandos.get("chrome"), True))

    if chrome:
        itens.append(_item("claude-in-chrome", "Claude in Chrome", "A extensão que deixa o Claude ler os sites de vagas no seu Chrome",
                           "confirmar", "Só você sabe se está instalada e conectada: o teste das fontes confirma o acesso", obrigatorio=True))
    else:  # a extensão é do Chrome: sem ele não há onde instalá-la
        itens.append(_item("claude-in-chrome", "Claude in Chrome", "A extensão que deixa o Claude ler os sites de vagas no seu Chrome",
                           "depois", "A extensão só existe para o Chrome: instale o Chrome primeiro", obrigatorio=True))

    try:
        caminho = cv.achar_navegador().lower()
        nome = "Edge" if "edge" in caminho else "Chrome" if "chrome" in caminho else "Navegador"
        itens.append(_item("pdf", "Gerador de PDF", "Transforma o CV em PDF", "ok", f"{nome} encontrado"))
    except cv.ErroCV:
        itens.append(_item("pdf", "Gerador de PDF", "Transforma o CV em PDF", "faltando", "Precisa do Chrome ou do Edge", comandos.get("chrome")))

    git = shutil.which("git")
    repositorio = (raiz / ".git").exists()
    if git and repositorio:
        itens.append(_item("atualizacoes", "Atualizações", "Traz as versões novas do produto", "ok", "Pronto para receber versões novas"))
    elif git:
        itens.append(_item("atualizacoes", "Atualizações", "Traz as versões novas do produto", "faltando",
                           "Esta cópia do produto não se atualiza sozinha: baixe de novo quando quiser a versão nova"))
    else:
        itens.append(_item("atualizacoes", "Atualizações", "Traz as versões novas do produto", "faltando",
                           "Falta o programa que baixa as atualizações", comandos.get("git")))

    grava = _pasta_de_dados_grava()
    itens.append(_item("dados", "Pasta dos seus dados", "Onde ficam seus fatos, vagas e candidaturas",
                       "ok" if grava else "faltando",
                       "A pasta dados/ pode ser gravada" if grava else "Não foi possível gravar na pasta dados/", obrigatorio=True))

    faltam = [i for i in itens if i["estado"] in ("faltando", "indisponivel")]
    obrigatorios = [i for i in faltam if i["obrigatorio"]]
    a_confirmar = [i for i in itens if i["estado"] == "confirmar"]
    return {
        "plataforma": sistema,
        "pronto": not obrigatorios,
        "faltam": [i["id"] for i in faltam],
        "a_confirmar": [i["id"] for i in a_confirmar],
        "itens": itens,
    }


def tela(resultado):
    """Os dados da tela `ambiente` a partir do resultado da verificação."""
    itens = resultado["itens"]
    faltam = [i for i in itens if i["estado"] in ("faltando", "indisponivel")]
    obrigatorios = [i for i in faltam if i["obrigatorio"]]
    if obrigatorios:
        resumo = {"rotulo": f"Falta {len(obrigatorios)} item obrigatório" if len(obrigatorios) == 1 else f"Faltam {len(obrigatorios)} itens obrigatórios", "papel": "erro"}
    elif faltam:
        resumo = {"rotulo": "Pronto para usar, com um ajuste opcional" if len(faltam) == 1 else "Pronto para usar, com ajustes opcionais", "papel": "atencao"}
    elif any(i["estado"] == "confirmar" for i in itens):
        resumo = {"rotulo": "Falta confirmar o Claude in Chrome", "papel": "neutro"}
    else:
        resumo = {"rotulo": "Tudo pronto", "papel": "ok"}
    dados = {"titulo": "Preparação do ambiente", "resumo": resumo,
             "itens": [{k: i[k] for k in ("nome", "para", "situacao", "papel", "detalhe")} for i in itens]}
    pendencias = [i for i in itens if i["estado"] in ("faltando", "indisponivel", "confirmar")]
    if pendencias:
        linhas = []
        for i in pendencias:
            if i["estado"] == "confirmar":
                linhas.append(f"{i['nome']}: confirme que está instalada e conectada. O teste das fontes mostra se o acesso funciona.")
            elif i.get("comando"):
                linhas.append(f"{i['nome']}: o Claude pode instalar para você, se você autorizar.")
            else:
                linhas.append(f"{i['nome']}: {i['detalhe']}.")
        dados["precisam_de_voce"] = {"titulo": "O que falta", "papel": "erro" if obrigatorios else "atencao", "linhas": linhas}
    return dados


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    v = sub.add_parser("verificar")
    v.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        resultado = verificar()
        if args.formato == "json":
            print(json.dumps(resultado, ensure_ascii=False))
        else:
            print(telas.emitir("ambiente", tela(resultado), args.formato))
    except (armazem.ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
