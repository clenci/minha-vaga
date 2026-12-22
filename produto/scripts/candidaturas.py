"""Candidaturas: preparo, envio, resposta, encerramento e o painel.

O produto nunca se candidata: `enviar` só registra o que a pessoa já fez por conta própria (S.1).
O CV enviado é guardado como foi enviado e nunca mais muda (5.3).

Uso:
  python produto/scripts/candidaturas.py ajuste --id ID --dados ARQ|-
  python produto/scripts/candidaturas.py preparar --id ID --pdf ARQ --paginas N (--regime clt|pj --valor N | --nao-informar) [--ajuste ARQ]
  python produto/scripts/candidaturas.py pronto --id ID [--formato widget|texto|json]
  python produto/scripts/candidaturas.py ficha --id ID [--formato widget|texto|json]
  python produto/scripts/candidaturas.py enviar --id ID [--data AAAA-MM-DD] [--formato widget|texto|json]
  python produto/scripts/candidaturas.py resposta --id ID --tipo negativa|avanco [--data D] [--nota T] [--formato F]
  python produto/scripts/candidaturas.py encerrar --id ID [--data D] [--formato F]
  python produto/scripts/candidaturas.py painel [--formato widget|texto|json]
  python produto/scripts/candidaturas.py pendentes
  python produto/scripts/candidaturas.py a-preparar
  python produto/scripts/candidaturas.py abertas
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import os
import shutil
import stat
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import estados  # noqa: E402
import silencio  # noqa: E402
import telas  # noqa: E402
from armazem import ErroDados  # noqa: E402

MAX_ENCERRADAS = 10
CAMPOS_DO_AJUSTE = {"resumo": "Resumo", "titulo": "Título", "palavras_chave": "Palavras-chave", "enfase": "Ênfase"}


class ErroCandidatura(ErroDados):
    pass


def _data(texto, padrao=None):
    if not texto:
        return padrao or armazem.hoje()
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ErroCandidatura(f"Data inválida: {texto}. Use o formato AAAA-MM-DD")


def _vaga(id_):
    vaga = armazem.ler_vaga(id_)
    if vaga is None:
        raise ErroCandidatura(f"A vaga {id_} não foi encontrada")
    return vaga


def _pasta_preparo(id_):
    return armazem.caminho("preparo", id_)


# ---- preparo (4.x)

def guardar_ajuste(id_, dados):
    """Guarda o rascunho do ajuste leve do CV, antes da aprovação, para a ficha poder mostrá-lo. Só `preparar` fecha o preparo."""
    vaga = _vaga(id_)
    if vaga["estado"] not in ("candidatar", "preparada"):
        raise ErroCandidatura(f"A vaga {id_} está em '{vaga['estado']}', e o CV só se prepara para vaga marcada para candidatar")
    armazem.gravar_json(_pasta_preparo(id_) / "ajuste.json", "ajuste", dados)
    armazem.anexar_evento("preparo", "vaga", id_, None, None, "ajuste do CV guardado")
    return {"id": id_, "ajuste": f"dados/preparo/{id_}/ajuste.json", "alteracoes": len(dados.get("alteracoes", []))}


def preparar(id_, pdf, paginas, regime=None, valor=None, nao_informar=False, ajuste=None):
    """Fecha o preparo: CV aprovado e pretensão decidida. A vaga vai para `preparada`."""
    vaga = _vaga(id_)
    estados.exigir_transicao("vaga", vaga["estado"], "preparada")
    if nao_informar and (regime or valor is not None):
        raise ErroCandidatura("Escolha entre informar a pretensão e não informar, e não os dois")
    if not nao_informar and (regime is None or valor is None):
        raise ErroCandidatura("A pretensão precisa ser decidida: informe regime e valor, ou escolha não informar")
    pdf = Path(pdf)
    if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
        raise ErroCandidatura(f"O PDF do CV não foi encontrado: {pdf}")
    dados_ajuste = None
    if ajuste:
        dados_ajuste = armazem.ler_json(ajuste)
        if dados_ajuste is None:
            raise ErroCandidatura(f"O arquivo de ajuste não foi encontrado: {ajuste}. Nada foi gravado")
    pasta = _pasta_preparo(id_)
    destino = pasta / pdf.name
    ajuste_guardado = pasta / "ajuste.json"
    existiam = (pasta.exists(), destino.exists(), ajuste_guardado.exists(), pasta.parent.exists())
    originais = {c: c.read_bytes() for c in (destino, ajuste_guardado) if c.is_file()}
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        if pdf.resolve() != destino.resolve():
            shutil.copyfile(pdf, destino)
        if dados_ajuste is not None:
            armazem.gravar_json(ajuste_guardado, "ajuste", dados_ajuste)
        campos = {"cv_aprovado": f"preparo/{id_}/{pdf.name}", "paginas_cv": int(paginas),
                  "pretensao_informada": None if nao_informar else {"regime": regime, "valor": valor}}
        return estados.mudar_vaga(id_, "preparada", campos)
    except Exception:
        # Preparo recusado não deixa rastro: apaga o que esta chamada criou e devolve o que ela sobrescreveu.
        for caminho, conteudo in originais.items():
            caminho.write_bytes(conteudo)
        if not existiam[1] and destino.exists():
            destino.unlink()
        if not existiam[2] and ajuste_guardado.exists():
            ajuste_guardado.unlink()
        for criada, pasta_a_apagar in ((existiam[0], pasta), (existiam[3], pasta.parent)):
            if not criada:
                try:
                    pasta_a_apagar.rmdir()
                except OSError:
                    pass
        raise


def montar_tela_pronto(vaga):
    if vaga["estado"] != "preparada":
        raise ErroCandidatura(f"A vaga {vaga['id']} não está pronta: está em '{vaga['estado']}'")
    f = telas.filtros()
    nome_pdf = Path(vaga["cv_aprovado"]).name
    linhas = [{"rotulo": "CV", "valor": f"PDF aprovado, {f['plural'](vaga['paginas_cv'], 'página', 'páginas')}: {nome_pdf}"}]
    p = vaga.get("pretensao_informada")
    linhas.append({"rotulo": "Pretensão", "valor": f"{f['dinheiro'](p['valor'])} {p['regime'].upper()}" if p else "Não informar"})
    if vaga.get("url"):
        linhas.append({"rotulo": "Vaga original", "valor": vaga["url"].split("://", 1)[-1].removeprefix("www.")})
    return {"titulo": f"{vaga['titulo']} · {vaga['empresa']}", "situacao": {"rotulo": "Pronta", "papel": "ok"}, "linhas": linhas,
            "aviso": f"Você se candidata por conta própria. O produto não envia nada. Depois, diga \"enviei a da {vaga['empresa']}\" para registrar."}


def montar_tela_ficha(vaga, cv_base, ajuste):
    f = telas.filtros()
    mudancas = []
    for a in ajuste.get("alteracoes", []):
        item = {"rotulo": CAMPOS_DO_AJUSTE[a["campo"]], "para": a["para"]}
        if a.get("de"):
            item["de"] = a["de"]
        mudancas.append(item)
    if not mudancas:
        mudancas.append({"rotulo": "Ajustes", "para": "Nenhum. O CV sai igual ao CV base."})
    return {"titulo": f"CV para {vaga['titulo']} · {vaga['empresa']}",
            "subtitulo": f"Alvo: {vaga['alvo']} · idioma {cv_base['idioma']}",
            "cv_base": {"rotulo": f"CV base aprovado em {f['data'](cv_base['gerado_em'])}", "papel": "ok"},
            "mudancas": mudancas,
            "fatos_novos": {"rotulo": "Nenhum", "papel": "neutro", "texto": "O ajuste só reordena e enfatiza o que já existe."}}


def tela_ficha_da_vaga(id_):
    vaga = _vaga(id_)
    cv_base = armazem.ler_json(armazem.caminho("cv", armazem.slug(vaga["alvo"] or ""), "base.json"))
    ajuste = armazem.ler_json(_pasta_preparo(id_) / "ajuste.json")
    if cv_base is None:
        raise ErroCandidatura(f"O CV base do alvo {vaga['alvo']} ainda não foi aprovado")
    if ajuste is None:
        raise ErroCandidatura(f"A vaga {id_} ainda não tem ajuste de CV")
    return montar_tela_ficha(vaga, cv_base, ajuste)


# ---- envio (5.x)

def enviar(id_, data=None):
    """Registra o envio feito pela pessoa e guarda o CV exatamente como foi enviado."""
    vaga = _vaga(id_)
    estados.exigir_transicao("vaga", vaga["estado"], "enviada")
    enviada = _data(data)
    if enviada > armazem.hoje():
        raise ErroCandidatura("A data de envio não pode ser futura")
    origem = armazem.caminho(vaga["cv_aprovado"])
    if not origem.is_file():
        raise ErroCandidatura(f"O CV aprovado não foi encontrado: {vaga['cv_aprovado']}")
    pasta = armazem.caminho("candidaturas", id_)
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        congelado = pasta / "cv-enviado.pdf"
        shutil.copyfile(origem, congelado)
        os.chmod(congelado, stat.S_IREAD)
        ajuste = _pasta_preparo(id_) / "ajuste.json"
        if ajuste.is_file():
            shutil.copyfile(ajuste, pasta / "ajuste.json")
        registro = {"versao_formato": 1, "id": id_, "alvo": vaga["alvo"], "enviada_em": enviada.isoformat(),
                    "cv_enviado": f"candidaturas/{id_}/cv-enviado.pdf", "pretensao_informada": vaga.get("pretensao_informada"),
                    "estado": "aberta", "respostas": [], "encerrada_em": None, "motivo_encerramento": None}
        armazem.gravar_candidatura(registro)
        estados.mudar_vaga(id_, "enviada", criou=["candidatura"])
    except BaseException:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    return armazem.ler_candidatura(id_)


# ---- acompanhamento (6.x)

def registrar_resposta(id_, tipo, data=None, nota=None):
    registro = armazem.ler_candidatura(id_)
    if registro is None:
        raise ErroCandidatura(f"A candidatura {id_} não foi encontrada")
    if tipo not in ("negativa", "avanco"):
        raise ErroCandidatura(f"Tipo de resposta inválido: {tipo}. Use negativa ou avanco")
    quando = _data(data)
    if quando > armazem.hoje():
        raise ErroCandidatura("A data da resposta não pode ser futura. Informe uma data até hoje, ou omita a data para valer hoje")
    if quando < _data(registro["enviada_em"]):
        raise ErroCandidatura(f"A data da resposta não pode ser anterior ao envio ({registro['enviada_em']}). Informe a data do envio ou uma posterior")
    if tipo == "negativa" and quando < silencio.ultima_novidade(registro):
        raise ErroCandidatura(f"A data da recusa não pode ser anterior à última novidade ({silencio.ultima_novidade(registro).isoformat()}). "
                              "Informe essa data ou uma posterior")
    resposta = {"data": quando.isoformat(), "tipo": tipo, "nota": (nota or "").strip() or None}
    campos = {"respostas": registro["respostas"] + [resposta]}
    if tipo == "negativa":
        campos.update({"encerrada_em": quando.isoformat(), "motivo_encerramento": "Recusada"})
        return estados.mudar_candidatura(id_, "recusada", campos)
    return estados.mudar_candidatura(id_, "avancou", campos, repetir=True)


def encerrar_sem_retorno(id_, data=None):
    registro = armazem.ler_candidatura(id_)
    if registro is None:
        raise ErroCandidatura(f"A candidatura {id_} não foi encontrada")
    quando = _data(data)
    if quando > armazem.hoje():
        raise ErroCandidatura("A data do encerramento não pode ser futura. Informe uma data até hoje, ou omita a data para valer hoje")
    if quando < _data(registro["enviada_em"]):
        raise ErroCandidatura(f"A data do encerramento não pode ser anterior ao envio ({registro['enviada_em']}). Informe a data do envio ou uma posterior")
    if quando < silencio.ultima_novidade(registro):
        raise ErroCandidatura(f"A data do encerramento não pode ser anterior à última novidade ({silencio.ultima_novidade(registro).isoformat()}). "
                              "Informe essa data ou uma posterior")
    campos = {"encerrada_em": quando.isoformat(), "motivo_encerramento": "Sem retorno"}
    return estados.mudar_candidatura(id_, "sem_retorno", campos)


def pendentes_de_encerramento(hoje=None):
    """Candidaturas que chegaram aos 45 dias: a pessoa decide se encerra ou mantém aberta."""
    hoje = hoje or armazem.hoje()
    return [{"id": r["id"], "dias": silencio.dias_sem_novidade(r, hoje)} for r in armazem.listar_candidaturas()
            if silencio.sugerir_encerrar(r, hoje)]


def abertas(hoje=None):
    """As candidaturas abertas (e em processo) com o id, para a skill achar a que a pessoa citou pela empresa."""
    hoje = hoje or armazem.hoje()
    registros = [r for r in armazem.listar_candidaturas() if silencio.aberta(r)]
    vagas = _vagas_por_id(registros) if registros else {}
    itens = []
    for r in sorted(registros, key=lambda r: (r["enviada_em"], r["id"])):
        v = vagas[r["id"]]
        itens.append({"id": r["id"], "titulo": v["titulo"], "empresa": v["empresa"], "alvo": r["alvo"], "estado": r["estado"],
                      "enviada_em": r["enviada_em"], "dias": silencio.dias_desde_envio(r, hoje), "situacao": silencio.situacao(r, hoje)["rotulo"]})
    return itens


def a_preparar():
    """As vagas marcadas para candidatar (CV por fazer) e as já preparadas (esperando o envio), da mais antiga à mais nova.

    `cv_base` diz se o alvo da vaga já tem CV base aprovado: sem ele, o preparo não começa.
    """
    itens = []
    for v in armazem.listar_vagas():
        if v["estado"] not in ("candidatar", "preparada"):
            continue
        alvo = armazem.ler_alvo(v["alvo"]) if v.get("alvo") else None
        itens.append({"id": v["id"], "titulo": v["titulo"], "empresa": v["empresa"], "alvo": v.get("alvo"), "estado": v["estado"],
                      "decidida_em": v.get("decidida_em"), "cv_base": bool(alvo and alvo.get("cv_base") and armazem.caminho(alvo["cv_base"]).is_file())})
    return sorted(itens, key=lambda i: (i["estado"] != "candidatar", i["decidida_em"] or "", i["id"]))


# ---- painel (6.1)

def _lista_em_texto(itens):
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def aviso_de_silencio(registros, vagas, hoje):
    """Bloco amarelo com as candidaturas que esfriaram e quanto falta para os 45 dias. None se não houver."""
    f = telas.filtros()
    abertas = [r for r in registros if silencio.aberta(r)]
    esfriaram = [r for r in abertas if silencio.esfriou(r, hoje) and not silencio.sugerir_encerrar(r, hoje)]
    sugerem = [r for r in abertas if silencio.sugerir_encerrar(r, hoje)]
    if not esfriaram and not sugerem:
        return None

    def nome(r):
        return f"{vagas[r['id']]['empresa']} ({silencio.dias_sem_novidade(r, hoje)} dias)"

    linhas = []
    if esfriaram:
        mais_antiga = max(esfriaram, key=lambda r: silencio.dias_sem_novidade(r, hoje))
        faltam = silencio.faltam_para_encerrar(mais_antiga, hoje)
        verbo = "passou" if len(esfriaram) == 1 else "passaram"
        linhas.append(f"{_lista_em_texto([nome(r) for r in esfriaram])} {verbo} dos {silencio.AVISO_DIAS} dias sem retorno. "
                      f"Aos {silencio.ENCERRAR_DIAS} dias, o produto sugere encerrar como sem retorno: "
                      f"a {vagas[mais_antiga['id']]['empresa']} chega lá em {f['plural'](faltam, 'dia', 'dias')}.")
    if sugerem:
        verbo = "passou" if len(sugerem) == 1 else "passaram"
        linhas.append(f"{_lista_em_texto([nome(r) for r in sugerem])} {verbo} dos {silencio.ENCERRAR_DIAS} dias sem novidade. "
                      "Diga se encerra como sem retorno ou mantém aberta.")
    n = len(esfriaram) + len(sugerem)
    titulo = f"{n} candidatura esfriou" if n == 1 else f"{n} candidaturas esfriaram"
    return {"titulo": titulo, "papel": "atencao", "linhas": linhas}


def linhas_do_painel(registros, vagas, hoje):
    linhas = []
    for r in registros:
        v = vagas[r["id"]]
        s = silencio.situacao(r, hoje)
        linhas.append({"vaga": v["titulo"], "empresa": v["empresa"], "enviada_em": r["enviada_em"], "alvo": r["alvo"],
                       "dias": silencio.dias_desde_envio(r, hoje), "situacao": s["rotulo"], "papel": s["papel"]})
    return linhas


def _vagas_por_id(registros):
    vagas = {}
    for r in registros:
        v = armazem.ler_vaga(r["id"])
        if v is None:
            raise ErroCandidatura(f"A vaga {r['id']} da candidatura não foi encontrada")
        vagas[r["id"]] = v
    return vagas


def montar_tela_candidaturas(hoje=None):
    """O painel. Devolve None quando não há nenhuma candidatura (a tela de estado vazio cuida disso)."""
    hoje = hoje or armazem.hoje()
    f = telas.filtros()
    registros = armazem.listar_candidaturas()
    if not registros:
        return None
    vagas = _vagas_por_id(registros)
    abertas = sorted([r for r in registros if silencio.aberta(r)], key=lambda r: (r["enviada_em"], r["id"]))
    encerradas = [r for r in registros if not silencio.aberta(r)]
    tela = {"titulo": "Candidaturas", "metricas": [
        {"rotulo": "Abertas", "valor": str(len(abertas))},
        {"rotulo": "Em processo", "valor": str(sum(1 for r in abertas if r["estado"] == "avancou"))},
        {"rotulo": "Pedem atenção", "valor": str(sum(1 for r in abertas if silencio.pede_atencao(r, hoje)))},
        {"rotulo": "Encerradas", "valor": str(len(encerradas))}]}
    if any(silencio.pede_atencao(r, hoje) for r in abertas):
        tela["metricas"][2]["destaque"] = True
    if abertas:
        tela["abertas"] = {"linhas": linhas_do_painel(abertas, vagas, hoje)}
    aviso = aviso_de_silencio(registros, vagas, hoje)
    if aviso:
        tela["aviso"] = aviso
    if encerradas:
        recentes = sorted(encerradas, key=lambda r: (r["encerrada_em"], r["id"]), reverse=True)[:MAX_ENCERRADAS]
        linhas = []
        for r in recentes:
            v = vagas[r["id"]]
            quando = f["data"](r["encerrada_em"])
            rotulo = f"Recusada em {quando}" if r["estado"] == "recusada" else f"Sem retorno · encerrada em {quando}"
            dias = (date.fromisoformat(r["encerrada_em"]) - date.fromisoformat(r["enviada_em"])).days
            linhas.append({"vaga": v["titulo"], "empresa": v["empresa"], "enviada_em": r["enviada_em"], "alvo": r["alvo"],
                           "dias": dias, "situacao": rotulo, "papel": "neutro"})
        bloco = {"linhas": linhas}
        if len(encerradas) > MAX_ENCERRADAS:
            bloco["rodape"] = f"Mostrando as {MAX_ENCERRADAS} mais recentes de {len(encerradas)} encerradas."
        tela["encerradas"] = bloco
    return tela


def _imprimir_ou_json(tela_nome, dados, formato):
    telas.imprimir(tela_nome, dados, formato)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    FORMATOS = ["widget", "texto", "json"]

    j = sub.add_parser("ajuste")
    j.add_argument("--id", required=True)
    j.add_argument("--dados", required=True)
    p = sub.add_parser("preparar")
    p.add_argument("--id", required=True)
    p.add_argument("--pdf", required=True)
    p.add_argument("--paginas", type=int, required=True)
    p.add_argument("--regime", choices=["clt", "pj"])
    p.add_argument("--valor", type=float)
    p.add_argument("--nao-informar", action="store_true")
    p.add_argument("--ajuste")
    for nome in ("pronto", "ficha"):
        q = sub.add_parser(nome)
        q.add_argument("--id", required=True)
        q.add_argument("--formato", choices=FORMATOS, default="json")
    e = sub.add_parser("enviar")
    e.add_argument("--id", required=True)
    e.add_argument("--data")
    e.add_argument("--formato", choices=FORMATOS, default="json")
    r = sub.add_parser("resposta")
    r.add_argument("--id", required=True)
    r.add_argument("--tipo", choices=["negativa", "avanco"], required=True)
    r.add_argument("--data")
    r.add_argument("--nota")
    r.add_argument("--formato", choices=FORMATOS, default="json")
    en = sub.add_parser("encerrar")
    en.add_argument("--id", required=True)
    en.add_argument("--data")
    en.add_argument("--formato", choices=FORMATOS, default="json")
    pa = sub.add_parser("painel")
    pa.add_argument("--formato", choices=FORMATOS, default="json")
    sub.add_parser("pendentes")
    sub.add_parser("a-preparar")
    sub.add_parser("abertas")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "ajuste":
            texto = sys.stdin.read() if args.dados == "-" else Path(args.dados).read_text(encoding="utf-8")
            print(json.dumps(guardar_ajuste(args.id, json.loads(texto)), ensure_ascii=False))
        elif args.comando == "preparar":
            v = preparar(args.id, args.pdf, args.paginas, args.regime, args.valor, args.nao_informar, args.ajuste)
            print(json.dumps({"id": v["id"], "estado": v["estado"], "cv_aprovado": v["cv_aprovado"]}, ensure_ascii=False))
        elif args.comando == "pronto":
            telas.imprimir("pronto", montar_tela_pronto(_vaga(args.id)), args.formato)
        elif args.comando == "ficha":
            telas.imprimir("ficha_cv", tela_ficha_da_vaga(args.id), args.formato)
        elif args.comando == "painel":
            tela = montar_tela_candidaturas()
            if tela is None:
                import vazios
                telas.imprimir("estado", vazios.sem_candidaturas(), args.formato)
            else:
                telas.imprimir("candidaturas", tela, args.formato)
        elif args.comando == "pendentes":
            print(json.dumps(pendentes_de_encerramento(), ensure_ascii=False))
        elif args.comando == "abertas":
            print(json.dumps(abertas(), ensure_ascii=False))
        elif args.comando == "a-preparar":
            print(json.dumps(a_preparar(), ensure_ascii=False))
        else:
            import confirmacoes
            if args.comando == "enviar":
                registro = enviar(args.id, args.data)
                tela = confirmacoes.montar_tela_envio(registro)
            elif args.comando == "resposta":
                registro = registrar_resposta(args.id, args.tipo, args.data, args.nota)
                tela = confirmacoes.montar_tela_resposta(registro)
            else:
                registro = encerrar_sem_retorno(args.id, args.data)
                tela = confirmacoes.montar_tela_encerramento(registro)
            telas.imprimir("confirmacao", tela, args.formato)
    except (ErroDados, OSError, json.JSONDecodeError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
