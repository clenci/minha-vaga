"""Descoberta: memória do que já foi visto (1.4), filtro pelos alvos (1.5) e entrada manual (1.6).

O filtro roda em dois momentos. Na captura, só com título, empresa e fonte. Depois da leitura,
com modalidade, local e dias presenciais. Só barra o que viola uma regra de forma clara: dado
ausente (modalidade ou local não informados) nunca barra. Com vários alvos, a vaga só é barrada
quando todos a barram; as regras globais valem para todos.

Uso:
  python produto/scripts/descoberta.py ingerir --fonte F [--alvo NOME ...] --candidatas arq.json|- [--vistas N]
  python produto/scripts/descoberta.py filtrar --id ID
  python produto/scripts/descoberta.py manual --titulo T --empresa E [--url U] [--local L] [--descricao ARQ]
Saída em JSON. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import estados  # noqa: E402
import preferencias  # noqa: E402
import texto  # noqa: E402
from armazem import ErroDados  # noqa: E402


class ErroDescoberta(ErroDados):
    pass


def _contem_termo(titulo_normalizado, termo):
    termo = texto.normalizar(termo)
    return bool(termo) and re.search(rf"(?<![a-z0-9]){re.escape(termo)}(?![a-z0-9])", titulo_normalizado) is not None


def _mesma_empresa(empresa, excluida):
    a, b = texto.normalizar_empresa(empresa), texto.normalizar_empresa(excluida)
    return bool(b) and (a == b or a.startswith(b + " "))


# ---- memória (1.4)

def memoria():
    """Ids e chaves de duplicidade de todas as vagas já vistas, em qualquer estado."""
    vagas = armazem.listar_vagas()
    return {"ids": {v["id"] for v in vagas}, "chaves": {v["chave_duplicidade"]: v["id"] for v in vagas}}


# ---- filtro (1.5)

def motivo_global_na_captura(candidata, fonte):
    if fonte in preferencias.regras_de("excluir_fonte"):
        return f"Fonte excluída: {fonte}"
    for e in preferencias.regras_de("excluir_empresa"):
        if _mesma_empresa(candidata["empresa"], e):
            return f"Empresa excluída: {candidata['empresa']}"
    titulo = texto.normalizar(candidata["titulo"])
    for t in preferencias.regras_de("excluir_termo_titulo"):
        if _contem_termo(titulo, t):
            return f"Termo de título excluído: {t}"
    return None


def motivo_do_alvo_na_captura(candidata, alvo):
    exclusoes = alvo.get("exclusoes") or {}
    for e in exclusoes.get("empresas", []):
        if _mesma_empresa(candidata["empresa"], e):
            return f"Empresa excluída no alvo {alvo['nome']}: {candidata['empresa']}"
    titulo = texto.normalizar(candidata["titulo"])
    for t in exclusoes.get("termos_titulo", []):
        if _contem_termo(titulo, t):
            return f"Termo de título excluído no alvo {alvo['nome']}: {t}"
    return None


def _mesmo_local(local_do_par, local_da_vaga):
    cidade = texto.normalizar(local_do_par.split(",")[0])
    alvo = texto.normalizar(local_da_vaga)
    return bool(cidade) and (cidade in alvo or alvo in texto.normalizar(local_do_par))


def formato_aceito(vaga, alvo):
    """Devolve (aceita, motivo). Dado ausente na vaga nunca barra."""
    modalidade = vaga.get("modalidade") or "nao_informada"
    if modalidade == "nao_informada":
        return True, None
    local = vaga.get("local")
    dias = vaga.get("dias_presenciais")
    for par in alvo["formatos"]:
        if modalidade == "remoto":
            if par["modalidade"] == "remoto":
                return True, None
        else:
            if par["modalidade"] == "remoto":
                continue
            if local and not _mesmo_local(par["local"], local):
                continue
            if modalidade == "presencial" and par["modalidade"] == "hibrido":
                continue
            if modalidade == "hibrido" and par["modalidade"] == "hibrido" and dias is not None \
                    and par["dias_presenciais_max"] is not None and dias > par["dias_presenciais_max"]:
                continue
            return True, None
    onde = f" em {local}" if local and modalidade != "remoto" else ""
    return False, f"Modalidade {modalidade}{onde} fora dos formatos do alvo {alvo['nome']}"


def motivo_do_alvo_na_leitura(vaga, alvo):
    return formato_aceito(vaga, alvo)[1]


def motivo_global_na_leitura(vaga):
    if (vaga.get("modalidade") or "") in preferencias.regras_de("excluir_modalidade"):
        return f"Modalidade excluída: {vaga['modalidade']}"
    return None


def _barrada_por_todos(motivos):
    """Com vários alvos, só barra quando todos barram. Devolve o primeiro motivo."""
    return motivos[0] if motivos and all(motivos) else None


# ---- captura

def _nova_vaga(fonte, candidata, chave):
    return {"versao_formato": 1, "id": f"{fonte}-{candidata['id_fonte']}", "fonte": fonte, "id_fonte": str(candidata["id_fonte"]),
            "url": candidata.get("url"), "chave_duplicidade": chave, "empresa": candidata["empresa"], "titulo": candidata["titulo"],
            "local": candidata.get("local"), "modalidade": "nao_informada", "dias_presenciais": None, "salario": None,
            "publicada": None, "candidaturas_na_fonte": None, "estado": "nova", "motivo": None, "motivo_descarte": None,
            "motivo_descarte_nota": None, "alvo": None, "capturada_em": armazem.hoje().isoformat(), "lida_em": None,
            "avaliada_em": None, "decidida_em": None, "avaliacao": None, "descricao_arquivo": None}


def ingerir(fonte, candidatas, alvos=None, vistas=None):
    """Registra o resultado de uma busca: o que é novo, o que já foi visto e o que o filtro barra."""
    if not isinstance(candidatas, list) or not all(isinstance(c, dict) for c in candidatas):
        raise ErroDescoberta("As candidatas precisam ser uma lista de vagas, cada uma com empresa, título e id da fonte. Nada foi gravado")
    for posicao, c in enumerate(candidatas, 1):
        faltam = [campo for campo in ("id_fonte", "empresa", "titulo") if c.get(campo) in (None, "")]
        if faltam:
            raise ErroDescoberta(f"A candidata {posicao} não tem {', '.join(faltam)}. Corrija a lista e refaça a busca. Nada foi gravado")
    alvos = alvos or []
    mem = memoria()
    resultado = {"fonte": fonte, "novas": [], "filtradas": [], "ja_vistas": [], "duplicadas": []}
    for c in candidatas:
        id_ = f"{fonte}-{c['id_fonte']}"
        chave = texto.chave_duplicidade(c["empresa"], c["titulo"])
        if id_ in mem["ids"]:
            resultado["ja_vistas"].append(id_)
            continue
        if chave in mem["chaves"]:
            resultado["duplicadas"].append({"id": id_, "igual_a": mem["chaves"][chave]})
            continue
        vaga = _nova_vaga(fonte, c, chave)
        armazem.gravar_vaga(vaga)
        armazem.anexar_evento("captura", "vaga", id_, None, "nova")
        mem["ids"].add(id_)
        mem["chaves"][chave] = id_
        motivo = motivo_global_na_captura(c, fonte) or _barrada_por_todos([motivo_do_alvo_na_captura(c, a) for a in alvos])
        if motivo:
            estados.mudar_vaga(id_, "filtrada", {"motivo": motivo}, motivo)
            resultado["filtradas"].append({"id": id_, "motivo": motivo})
        else:
            resultado["novas"].append(id_)
    detalhe = (f"{fonte}: {len(candidatas)} candidatas, {len(resultado['novas'])} novas, {len(resultado['filtradas'])} filtradas, "
               f"{len(resultado['ja_vistas'])} já vistas, {len(resultado['duplicadas'])} duplicadas"
               + (f", {vistas} vistas na fonte" if vistas is not None else ""))
    armazem.anexar_evento("busca", "sistema", f"busca-{fonte}-{armazem.agora()}", None, None, detalhe)
    resultado["vistas"] = vistas
    return resultado


def filtrar_leitura(id_):
    """Aplica o filtro de depois da leitura. A vaga lida e barrada vira `filtrada`."""
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroDescoberta(f"A vaga {id_} não foi encontrada")
    if vaga["estado"] != "nova":
        return {"id": id_, "resultado": "ignorada", "motivo": f"a vaga está em '{vaga['estado']}', e o filtro só vale para vagas novas"}
    alvos = armazem.listar_alvos(apenas_ativos=True)
    motivo = motivo_global_na_leitura(vaga) or _barrada_por_todos([motivo_do_alvo_na_leitura(vaga, a) for a in alvos])
    if motivo:
        estados.mudar_vaga(id_, "filtrada", {"motivo": motivo}, motivo)
        return {"id": id_, "resultado": "filtrada", "motivo": motivo}
    return {"id": id_, "resultado": "segue", "motivo": None}


# ---- entrada manual (1.6)

def registrar_manual(titulo, empresa, url=None, local=None, descricao=None):
    """Registra uma vaga que a pessoa encontrou por conta própria. Os filtros não se aplicam."""
    chave = texto.chave_duplicidade(empresa, titulo)
    mem = memoria()
    if chave in mem["chaves"]:
        existente = armazem.ler_vaga(mem["chaves"][chave])
        return {"resultado": "duplicada", "id": existente["id"], "estado": existente["estado"]}
    base = (url or "") + "|" + chave + "|" + (descricao or "")
    id_fonte = hashlib.sha1(base.encode("utf-8")).hexdigest()[:10]
    candidata = {"id_fonte": id_fonte, "titulo": titulo, "empresa": empresa, "local": local, "url": url}
    vaga = _nova_vaga("manual", candidata, chave)
    if descricao:
        arquivo = armazem.caminho("vagas", vaga["id"] + ".md")
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(descricao, encoding="utf-8", newline="\n")
        vaga["descricao_arquivo"] = f"vagas/{vaga['id']}.md"
        vaga["lida_em"] = armazem.hoje().isoformat()
    armazem.gravar_vaga(vaga)
    armazem.anexar_evento("captura", "vaga", vaga["id"], None, "nova", "entrada manual")
    return {"resultado": "registrada", "id": vaga["id"], "estado": "nova"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    i = sub.add_parser("ingerir")
    i.add_argument("--fonte", required=True)
    i.add_argument("--alvo", action="append", default=[])
    i.add_argument("--candidatas", required=True)
    i.add_argument("--vistas", type=int)
    f = sub.add_parser("filtrar")
    f.add_argument("--id", required=True)
    m = sub.add_parser("manual")
    m.add_argument("--titulo", required=True)
    m.add_argument("--empresa", required=True)
    m.add_argument("--url")
    m.add_argument("--local")
    m.add_argument("--descricao")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "ingerir":
            bruto = sys.stdin.read() if args.candidatas == "-" else Path(args.candidatas).read_text(encoding="utf-8")
            alvos = []
            for nome in args.alvo:
                alvo = armazem.ler_alvo(nome)
                if alvo is None:
                    raise ErroDescoberta(f"O alvo {nome} não foi encontrado")
                alvos.append(alvo)
            saida = ingerir(args.fonte, json.loads(bruto), alvos, args.vistas)
        elif args.comando == "filtrar":
            saida = filtrar_leitura(args.id)
        else:
            descricao = Path(args.descricao).read_text(encoding="utf-8") if args.descricao else None
            saida = registrar_manual(args.titulo, args.empresa, args.url, args.local, descricao)
        print(json.dumps(saida, ensure_ascii=False))
    except (ErroDados, OSError, json.JSONDecodeError, KeyError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
