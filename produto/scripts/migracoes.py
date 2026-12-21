"""Migrações de formato dos dados: o que o `atualizar` roda depois de trazer a versão nova do produto.

Todo arquivo JSON de dados leva `versao_formato`. Quando o produto muda um formato, a versão sobe e uma função
de migração, registrada em `MIGRACOES`, converte o arquivo da versão N para a N+1. Antes de mudar qualquer
coisa, uma cópia dos arquivos que vão mudar fica em `dados/backup-<data e hora>/`. Nada é gravado se alguma
conversão falhar.

Hoje o formato é o 1 e não há migração registrada.

Uso:
  python produto/scripts/migracoes.py pendentes
  python produto/scripts/migracoes.py migrar
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
from armazem import ErroDados  # noqa: E402

# versão de origem -> função(dados, caminho_relativo) que devolve os dados na versão seguinte
MIGRACOES = {}
IGNORADAS = ("brutos", "backup-")


class ErroMigracao(ErroDados):
    pass


def _arquivos():
    base = armazem.dados_dir()
    if not base.is_dir():
        return
    for arquivo in sorted(base.rglob("*.json")):
        relativo = arquivo.relative_to(base)
        if relativo.parts[0] == "brutos" or relativo.parts[0].startswith("backup-"):
            continue
        yield arquivo, relativo.as_posix()


def _versao(arquivo):
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, None
    return dados, dados.get("versao_formato") if isinstance(dados, dict) else None


def _gravar(arquivo, dados):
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


def pendentes():
    """Arquivos de dados em versão anterior à do produto, e arquivos em versão mais nova que a dele."""
    antigos, novos = [], []
    for arquivo, relativo in _arquivos():
        _, versao = _versao(arquivo)
        if not isinstance(versao, int):
            continue
        if versao < armazem.VERSAO_FORMATO:
            antigos.append({"arquivo": relativo, "versao": versao})
        elif versao > armazem.VERSAO_FORMATO:
            novos.append({"arquivo": relativo, "versao": versao})
    return {"versao_do_produto": armazem.VERSAO_FORMATO, "antigos": antigos, "mais_novos": novos}


def migrar(registro=None, agora=None):
    """Converte todos os arquivos antigos até a versão do produto. Tudo ou nada."""
    registro = MIGRACOES if registro is None else registro
    situacao = pendentes()
    if situacao["mais_novos"]:
        raise ErroMigracao("Há dados em formato mais novo que o deste produto (" + ", ".join(i["arquivo"] for i in situacao["mais_novos"][:3])
                           + "). Atualize o produto antes de usar esses dados. Nada foi alterado")
    convertidos = {}
    for item in situacao["antigos"]:
        arquivo = armazem.dados_dir() / item["arquivo"]
        dados, versao = _versao(arquivo)
        while versao < armazem.VERSAO_FORMATO:
            if versao not in registro:
                raise ErroMigracao(f"Não há migração do formato {versao} para {versao + 1} (arquivo {item['arquivo']}). Nada foi alterado")
            dados = registro[versao](dados, item["arquivo"])
            if dados.get("versao_formato") != versao + 1:
                raise ErroMigracao(f"A migração do formato {versao} não atualizou a versão de {item['arquivo']}. Nada foi alterado")
            versao += 1
        convertidos[item["arquivo"]] = dados
    if not convertidos:
        return {"migrados": [], "backup": None}
    pasta = armazem.dados_dir() / ("backup-" + (agora or armazem.agora()).replace(":", "").replace("-", ""))
    for relativo in convertidos:
        destino = pasta / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(armazem.dados_dir() / relativo, destino)
    for relativo, dados in convertidos.items():
        _gravar(armazem.dados_dir() / relativo, dados)
    armazem.anexar_evento("config", "sistema", "migracao", None, None, f"{len(convertidos)} arquivo(s) migrado(s) para o formato {armazem.VERSAO_FORMATO}")
    return {"migrados": sorted(convertidos), "backup": pasta.relative_to(armazem.dados_dir().parent).as_posix()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("pendentes")
    sub.add_parser("migrar")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        print(json.dumps(pendentes() if args.comando == "pendentes" else migrar(), ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
