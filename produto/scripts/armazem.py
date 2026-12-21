"""Armazém de dados: o único caminho de leitura e escrita da pasta dados/.

Tudo o que é gravado passa por aqui: escrita atômica, `versao_formato`, validação por schema
antes de gravar e o log de eventos. A pasta pode ser trocada por MINHA_VAGA_DADOS (testes).

Uso:
  python produto/scripts/armazem.py iniciar
  python produto/scripts/armazem.py eventos [--id ID]
  python produto/scripts/armazem.py limpar-brutos
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import validador  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
VERSAO_FORMATO = 1


class ErroDados(Exception):
    """Dado recusado. A mensagem diz o arquivo e o campo, e que nada foi gravado."""


def dados_dir():
    return Path(os.environ.get("MINHA_VAGA_DADOS") or RAIZ / "dados")


def hoje():
    return date.fromisoformat(os.environ["MINHA_VAGA_HOJE"]) if os.environ.get("MINHA_VAGA_HOJE") else date.today()


def agora():
    forcado = os.environ.get("MINHA_VAGA_AGORA")
    if forcado:
        return forcado
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(texto):
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


def caminho(*partes):
    return dados_dir().joinpath(*partes)


def resolver(caminho_do_arquivo):
    """O arquivo no disco. `dados/...` vale a partir da pasta de dados em uso, que os testes trocam."""
    partes = Path(caminho_do_arquivo).parts
    return caminho(*partes[1:]) if partes and partes[0] == "dados" else Path(caminho_do_arquivo)


def _relativo(arquivo):
    try:
        return "dados/" + Path(arquivo).relative_to(dados_dir()).as_posix()
    except ValueError:
        return str(arquivo)


def carregar_schema(nome):
    return json.loads((RAIZ / "produto" / "schemas" / f"{nome}.json").read_text(encoding="utf-8"))


def validar_dados(nome_schema, dados, arquivo):
    erros = validador.validar(dados, carregar_schema(nome_schema))
    if erros:
        raise ErroDados(f"O arquivo {_relativo(arquivo)} não passou na validação, e nada foi gravado: " + "; ".join(erros))


def ler_json(arquivo, padrao=None):
    arquivo = Path(arquivo)
    if not arquivo.is_file():
        return padrao
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErroDados(f"O arquivo {_relativo(arquivo)} não é um JSON válido (linha {e.lineno}). Corrija o arquivo ou refaça o registro")


def gravar_json(arquivo, nome_schema, dados):
    """Valida e grava de forma atômica. Devolve os dados gravados."""
    arquivo = Path(arquivo)
    dados = dict(dados)
    dados.setdefault("versao_formato", VERSAO_FORMATO)
    validar_dados(nome_schema, dados, arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=arquivo.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, arquivo)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return dados


# ---- entidades

def config_padrao():
    return {
        "versao_formato": VERSAO_FORMATO, "idioma": "pt-BR", "expiracao_dias": 5, "periodo_publicacao_dias": 30,
        "fator_conversao": 1.35,
        "pretensao": {"regime": "clt", "escopo_piso": "geral", "escopo_alvo": "por_alvo", "piso_mensal": None, "alvo_mensal": None},
        "driver": "claude-in-chrome", "fontes_ativas": ["linkedin", "gupy", "catho", "indeed"], "telas": "auto",
        "onboarding": {"etapa": 1, "concluido_em": None},
    }


def existe_dados():
    return caminho("config.json").is_file()


def iniciar():
    """Cria dados/ e a configuração padrão, se ainda não existirem. Devolve se criou."""
    if existe_dados():
        return False
    gravar_json(caminho("config.json"), "config", config_padrao())
    return True


def pasta_brutos():
    """Onde o agente leitor grava o texto bruto das páginas, até o script extrair os campos."""
    return caminho("brutos")


def limpar_brutos():
    """Apaga os textos brutos de uma execução e devolve quantos arquivos apagou. Não toca em mais nada de dados/."""
    pasta = pasta_brutos()
    if not pasta.is_dir():
        return 0
    apagados = 0
    for arquivo in pasta.rglob("*"):
        if arquivo.is_file():
            arquivo.unlink()
            apagados += 1
    return apagados


def ler_config():
    return ler_json(caminho("config.json")) or config_padrao()


def gravar_config(config):
    return gravar_json(caminho("config.json"), "config", config)


def ler_alvo(nome):
    return ler_json(caminho("alvos", slug(nome) + ".json"))


def gravar_alvo(alvo):
    return gravar_json(caminho("alvos", slug(alvo["nome"]) + ".json"), "alvo", alvo)


def listar_alvos(apenas_ativos=False):
    pasta = caminho("alvos")
    alvos = [ler_json(p) for p in sorted(pasta.glob("*.json"))] if pasta.is_dir() else []
    return [a for a in alvos if a["ativo"]] if apenas_ativos else alvos


def ler_vaga(id_):
    return ler_json(caminho("vagas", id_ + ".json"))


def gravar_vaga(vaga):
    return gravar_json(caminho("vagas", vaga["id"] + ".json"), "vaga", vaga)


def listar_vagas():
    pasta = caminho("vagas")
    return [ler_json(p) for p in sorted(pasta.glob("*.json"))] if pasta.is_dir() else []


def ler_candidatura(id_):
    return ler_json(caminho("candidaturas", id_, "registro.json"))


def gravar_candidatura(registro):
    return gravar_json(caminho("candidaturas", registro["id"], "registro.json"), "candidatura", registro)


def listar_candidaturas():
    pasta = caminho("candidaturas")
    if not pasta.is_dir():
        return []
    return [ler_json(p / "registro.json") for p in sorted(pasta.iterdir()) if (p / "registro.json").is_file()]


def ler_preferencias():
    return ler_json(caminho("preferencias.json")) or {"versao_formato": VERSAO_FORMATO, "regras": []}


def gravar_preferencias(preferencias):
    return gravar_json(caminho("preferencias.json"), "preferencias", preferencias)


def ler_fatos():
    return ler_json(caminho("fatos.json"))


def ler_fontes_estado():
    return ler_json(caminho("fontes-estado.json")) or {"versao_formato": VERSAO_FORMATO, "fontes": []}


# ---- eventos

def anexar_evento(tipo, entidade, id_, de=None, para=None, detalhe=None, antes=None, criou=None):
    evento = {"ts": agora(), "tipo": tipo, "entidade": entidade, "id": id_, "de": de, "para": para}
    if detalhe is not None:
        evento["detalhe"] = detalhe
    if antes is not None:
        evento["antes"] = antes
    if criou:
        evento["criou"] = list(criou)
    validar_dados("evento", evento, caminho("eventos.jsonl"))
    arquivo = caminho("eventos.jsonl")
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(arquivo, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, (json.dumps(evento, ensure_ascii=False) + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    return evento


def ler_eventos(id_=None):
    arquivo = caminho("eventos.jsonl")
    if not arquivo.is_file():
        return []
    eventos = []
    for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
        if not linha.strip():
            continue
        try:
            eventos.append(json.loads(linha))
        except json.JSONDecodeError:
            raise ErroDados(f"O arquivo dados/eventos.jsonl tem uma linha inválida (linha {n})")
    return [e for e in eventos if id_ is None or e["id"] == id_]


def preparar_saida():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("iniciar")
    sub.add_parser("limpar-brutos")
    e = sub.add_parser("eventos")
    e.add_argument("--id")
    args = ap.parse_args(argv)
    preparar_saida()
    try:
        if args.comando == "iniciar":
            print(json.dumps({"criado": iniciar(), "dados": str(dados_dir())}, ensure_ascii=False))
        elif args.comando == "limpar-brutos":
            print(json.dumps({"apagados": limpar_brutos()}, ensure_ascii=False))
        else:
            print(json.dumps(ler_eventos(args.id), ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
