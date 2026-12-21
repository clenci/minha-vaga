"""Extrator do LinkedIn: transforma o texto bruto que o agente leu da página nos campos do contrato.

Roda em Python, fora do navegador. O agente só grava o texto da página (modo texto) ou as linhas compactas
da lista (modo script) em arquivo; este módulo separa os campos pelos marcadores descritos no playbook.
Interface comum a todas as fontes: `bloqueio`, `vaga`, `lista` e `url_busca` (e `perfil`, só no LinkedIn).
"""
import re
import unicodedata
from urllib.parse import quote

MARCADOR_DESCRICAO = "Sobre a vaga"
FIM_DA_DESCRICAO = ("Benefícios do seu anúncio de vaga", "Ative um alerta para vagas semelhantes", "Faça sua candidatura se destacar")
FIM_ALTERNATIVO = "Sobre a empresa"
ROTULOS_MAIS = ("… mais", "...mais", "… ver mais", "ver mais", "…mais")
MODALIDADES = {"remoto": "remoto", "híbrido": "hibrido", "hibrido": "hibrido", "presencial": "presencial"}
FORA_DO_AR = ("vaga não encontrada", "esta vaga não está disponível", "não está mais aceitando candidaturas", "página não encontrada",
              "job not found", "no longer accepting applications", "this job is no longer available")
LOGIN = ("entre para ver", "faça login", "fazer login", "junte-se ao linkedin", "cadastre-se para ver", "sign in to view", "join linkedin")
VERIFICACAO = ("verificação de segurança", "verificação rápida", "atividade incomum", "security verification", "quick security check",
               "unusual activity", "captcha", "prove que você não é um robô")
RUIDO_DO_CARTAO = ("promovida", "candidatura simplificada", "visualizada", "vaga verificada", "verificação", "easy apply", "promoted",
                   "seja um dos primeiros", "contratando agora")
FILTRO_POR_MODALIDADE = {"remoto": "2", "hibrido": "3", "presencial": "1"}
PAGINA = 25
URL_VAGA = "https://www.linkedin.com/jobs/view/{id}/"


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def _contem(texto, termos):
    t = texto.lower()
    return any(x in t for x in termos)


def bloqueio(texto):
    """`verificacao` ou `login_necessario` quando a página é uma tela de bloqueio, e None quando não é."""
    if _contem(texto, VERIFICACAO):
        return "verificacao"
    if _contem(texto, LOGIN):
        return "login_necessario"
    return None


def _sem_repetidas(linhas):
    saida = []
    for l in linhas:
        if not saida or saida[-1] != l:
            saida.append(l)
    return saida


# ---- vaga

def _local_e_data(linha):
    partes = [p.strip() for p in linha.split(" · ")]
    local = partes[0] if partes else None
    publicada = next((p for p in partes[1:] if re.match(r"^(repostada\s+)?há\s", p, re.I)), None)
    cand = None
    for p in partes[1:]:
        m = re.search(r"(\d[\d.]*)\s+(?:pessoas|candidaturas)", p)
        if m:
            cand = int(m.group(1).replace(".", ""))
    return local, publicada, cand


def _dias_presenciais(descricao):
    achados = set()
    d = descricao.lower()
    for padrao in (r"(\d)\s*(?:x|vezes)\s*(?:por|na|/)\s*semana", r"(\d)\s*dias?\s*(?:presenciais?|no escritório|na empresa|por semana|na semana)",
                   r"(?:presencial|escritório)[^.\n]{0,30}?(\d)\s*dias"):
        for m in re.finditer(padrao, d):
            if 1 <= int(m.group(1)) <= 5:
                achados.add(int(m.group(1)))
    return achados.pop() if len(achados) == 1 else None


def _descricao(brutas):
    """Do texto depois de `Sobre a vaga` até o primeiro marcador de fim. Devolve (texto, tinha_rotulo_mais)."""
    fim = len(brutas)
    for i, l in enumerate(brutas):
        if l.strip() in FIM_DA_DESCRICAO:
            fim = i
            break
    else:
        for i, l in enumerate(brutas):
            if l.strip() == FIM_ALTERNATIVO:
                fim = i
                break
    corpo = [l.rstrip() for l in brutas[:fim]]
    tinha_mais = False
    while corpo and (not corpo[-1].strip() or corpo[-1].strip().lower() in ROTULOS_MAIS):
        if corpo[-1].strip():
            tinha_mais = True
        corpo.pop()
    texto = re.sub(r"\n{3,}", "\n\n", "\n".join(corpo)).strip()
    return texto, tinha_mais


def _cortada(texto, tinha_mais):
    """O texto terminou no meio de uma frase: sinal de que o `… mais` escondia o resto."""
    ultima = texto.splitlines()[-1].strip() if texto else ""
    return tinha_mais and bool(ultima) and ultima[-1] not in ".!?:;)…" and len(ultima.split()) >= 8


def vaga(texto):
    """Devolve estado (ok, incompleta, fora_do_ar, carregando ou bloqueio) e, quando lida, metadados e descricao."""
    b = bloqueio(texto)
    if b:
        return {"estado": "bloqueio", "bloqueio": b}
    brutas = texto.splitlines()
    nao_vazias = [l.strip() for l in brutas if l.strip()]
    idx = next((i for i, l in enumerate(brutas) if l.strip() == MARCADOR_DESCRICAO), None)
    cabecalho = _sem_repetidas([l.strip() for l in (brutas[:idx] if idx is not None else brutas) if l.strip()])
    if len(nao_vazias) < 3 or _contem("\n".join(cabecalho), FORA_DO_AR):
        return {"estado": "fora_do_ar"}
    if idx is None:
        return {"estado": "carregando"}
    descricao, tinha_mais = _descricao(brutas[idx + 1:])
    if not descricao:
        return {"estado": "carregando"}
    local = publicada = cand = None
    linha_local = next((l for l in cabecalho[2:] if " · " in l), None)
    if linha_local:
        local, publicada, cand = _local_e_data(linha_local)
    modalidade = "nao_informada"
    for l in cabecalho[2:]:
        if l == linha_local or len(l) > 60:
            continue
        m = re.search(r"\b(remoto|h[ií]brido|presencial)\b", l, re.I)
        if m:
            modalidade = MODALIDADES[m.group(1).lower()]
            break
    salario = next((l for l in cabecalho[2:] if re.search(r"R\$\s?\d", l)), None)
    meta = {"titulo": cabecalho[1] if len(cabecalho) > 1 else None, "empresa": cabecalho[0], "local": local, "modalidade": modalidade,
            "dias_presenciais": _dias_presenciais(descricao) if modalidade == "hibrido" else None, "publicada": publicada,
            "salario": salario, "candidaturas_na_fonte": cand}
    return {"estado": "incompleta" if _cortada(descricao, tinha_mais) else "ok", "metadados": meta, "descricao": descricao}


# ---- lista

def _limpar_local(local):
    return re.sub(r"\s*\((remoto|h[ií]brido|presencial)\)\s*$", "", local, flags=re.I).strip()


def lista(texto, termos=None):
    """Cada linha: `<id>\\t<linhas do cartão separadas por ¶>`. A linha `#vazio\\t<texto>` diz que a página não trouxe cartões."""
    b = bloqueio(texto)
    if b:
        return {"bloqueio": b, "candidatas": [], "vistas": 0, "erros": []}
    candidatas, erros, vistos = [], [], set()
    vistas = 0
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        if linha.startswith("#vazio"):
            if re.search(r"nenhum(a)? (resultado|vaga)|no results|no matching jobs", linha, re.I):
                return {"candidatas": [], "vistas": 0, "erros": []}
            return {"bloqueio": "quebrada", "candidatas": [], "vistas": 0, "erros": ["a página não trouxe cartões nem o aviso de nenhum resultado"]}
        id_, _, resto = linha.partition("\t")
        id_ = re.sub(r"\D", "", id_)
        if not id_ or id_ in vistos:
            continue
        vistos.add(id_)
        vistas += 1
        segmentos = _sem_repetidas([s.strip() for s in resto.split("¶") if s.strip()])
        segmentos = [s for s in segmentos if not _contem(s, RUIDO_DO_CARTAO) and not re.match(r"^(há\s|\d+\s+(candidaturas|pessoas))", s, re.I)]
        if len(segmentos) < 2:
            erros.append(f"o cartão {id_} não trouxe título e empresa")
            continue
        c = {"id_fonte": id_, "titulo": segmentos[0], "empresa": segmentos[1], "local": _limpar_local(segmentos[2]) if len(segmentos) > 2 else None,
             "url": URL_VAGA.format(id=id_)}
        candidatas.append(c)
    return {"candidatas": candidatas, "vistas": vistas, "erros": erros}


def url_busca(consulta, termo, pagina=1):
    """Endereço da busca para um termo, sem nada que grave (sem alerta nem filtro salvo)."""
    parametros = [("keywords", termo), ("location", consulta["local"]), ("f_WT", FILTRO_POR_MODALIDADE[consulta["modalidade"]]),
                  ("f_TPR", f"r{consulta['periodo_dias'] * 86400}")]
    if pagina > 1:
        parametros.append(("start", str((pagina - 1) * PAGINA)))
    return "https://www.linkedin.com/jobs/search/?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in parametros)


# ---- perfil

MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
TITULOS = {"sobre", "em destaque", "atividade", "experiência", "formação acadêmica", "licenças e certificados", "voluntariado", "competências",
           "recomendações", "cursos", "projetos", "publicações", "patentes", "prêmios", "idiomas", "interesses", "organizações",
           "pontuações em testes", "insights do perfil", "análises"}
VINCULOS = ("tempo integral", "meio período", "autônomo", "freelance", "contrato", "estágio", "aprendiz", "temporário", "terceirizado", "trabalho voluntário")
DATA = re.compile(r"^(?:(?P<mi>[a-zç]{3,4})\.?\s+de\s+)?(?P<ai>\d{4})\s+[-–]\s+(?:(?P<atual>o momento|atual|presente)|(?:(?P<mf>[a-zç]{3,4})\.?\s+de\s+)?(?P<af>\d{4}))(?:\s+·.*)?$", re.I)
ANOS = re.compile(r"^(?P<i>\d{4})?\s*[-–]?\s*(?P<f>\d{4})$")
TIPOS_DE_CURSO = ("Bacharelado", "Licenciatura", "Tecnólogo", "Mestrado", "Doutorado", "MBA", "Especialização", "Pós-graduação", "Graduação")
RUIDO_DO_PERFIL = re.compile(r"^(mostrar (tudo|todas?)|exibir|ver mais|…\s*ver mais|\d+º|·\s*\d+º|·\s*você|seguir|conectar|mensagem|mais)\b", re.I)


def _mes(m, ano):
    n = MESES.get((m or "")[:3].lower())
    return f"{ano}-{n:02d}" if n else None


def _secoes(linhas):
    posicoes = [(i, l.lower()) for i, l in enumerate(linhas) if l.lower() in TITULOS]
    saida = {}
    for k, (i, nome) in enumerate(posicoes):
        fim = posicoes[k + 1][0] if k + 1 < len(posicoes) else len(linhas)
        saida.setdefault(nome, linhas[i + 1:fim])
    return saida, (posicoes[0][0] if posicoes else len(linhas))


def _vinculo(linha):
    t = linha.lower()
    return t in VINCULOS or any(t.startswith(v + " ·") for v in VINCULOS)


def _cabecalho_de_grupo(linha):
    return " · " in linha and bool(re.search(r"\d+\s+(anos?|mes(es)?)", linha)) and not DATA.match(linha)


def _inicio_do_bloco(linhas, i):
    """Linha onde começa o bloco da experiência cuja data está em `i`: cargo, e antes dele o cabeçalho do grupo da empresa."""
    if _vinculo(linhas[i - 1]) if i >= 1 else False:
        inicio = i - 2
        return inicio - 1 if inicio >= 1 and _cabecalho_de_grupo(linhas[inicio - 1]) else inicio
    return i - 2


def _experiencias(linhas, avisos):
    datas = [i for i, l in enumerate(linhas) if DATA.match(l)]
    itens = []
    for k, i in enumerate(datas):
        m = DATA.match(linhas[i])
        proximo = _inicio_do_bloco(linhas, datas[k + 1]) if k + 1 < len(datas) else len(linhas)
        anterior = linhas[i - 1] if i >= 1 else ""
        cargo = linhas[i - 2] if i >= 2 else None
        if _vinculo(anterior):
            empresa = next((linhas[j].split(" · ")[0] for j in range(i - 3, -1, -1) if _cabecalho_de_grupo(linhas[j])), None)
        else:
            empresa = anterior.split(" · ")[0] if anterior else None
        inicio = _mes(m.group("mi"), m.group("ai")) if m.group("mi") else None
        fim = None if m.group("atual") else (_mes(m.group("mf"), m.group("af")) if m.group("mf") else "")
        if not cargo or not empresa or not inicio or fim == "":
            avisos.append(f"Experiência {len(itens) + 1}: não consegui ler cargo, empresa ou mês de início e fim ({linhas[i]})")
            continue
        corpo = [l for l in linhas[i + 1:max(i + 1, proximo)] if not RUIDO_DO_PERFIL.match(l) and not l.lower().startswith("competências:")]
        if corpo and (" · " in corpo[0] and len(corpo[0]) <= 60):
            corpo = corpo[1:]
        e = {"empresa": empresa, "cargo": cargo, "inicio": inicio, "fim": fim}
        if corpo:
            e["descricao"] = " ".join(corpo)
        itens.append(e)
    return itens


def _formacao(linhas, avisos):
    itens, i = [], 0
    linhas = [l for l in linhas if not RUIDO_DO_PERFIL.match(l)]
    while i < len(linhas):
        inst = linhas[i]
        curso = linhas[i + 1] if i + 1 < len(linhas) else None
        j = i + 2
        anos = ANOS.match(linhas[j]) if j < len(linhas) else None
        if curso is None or ANOS.match(curso):
            break
        item = {"curso": curso, "instituicao": inst}
        for t in TIPOS_DE_CURSO:
            if curso.startswith(t + " em "):
                item["tipo"], item["curso"] = t, curso[len(t) + 4:]
                break
        if anos:
            avisos.append(f"Formação {item['curso']}: só o ano de conclusão ({anos.group('f')}), sem o mês")
            j += 1
        itens.append(item)
        i = j
    return itens


def _idiomas(linhas):
    niveis = ("nativo", "fluência", "competência", "básic", "elementar", "limitad", "avançad", "intermediári")
    itens, i = [], 0
    while i + 1 < len(linhas):
        if any(linhas[i + 1].lower().startswith(n) for n in niveis):
            itens.append({"idioma": linhas[i], "nivel": linhas[i + 1]})
            i += 2
        else:
            i += 1
    return itens


def perfil(texto):
    """Perfil lido de `main.innerText` da página do perfil. Estrutura típica do LinkedIn, a conferir na etapa H."""
    b = bloqueio(texto)
    if b:
        return {"estado": b}
    linhas = [l for l in _sem_repetidas([l.strip() for l in texto.splitlines() if l.strip()])]
    secoes, primeiro_titulo = _secoes(linhas)
    abertura = [l for l in linhas[:primeiro_titulo] if not RUIDO_DO_PERFIL.match(l)]
    if not abertura:
        return {"estado": "quebrada"}
    avisos = []
    experiencias = _experiencias(secoes.get("experiência", []), avisos)
    if not experiencias:
        avisos.append("Nenhuma experiência foi lida do perfil")
    localidade = next((l.split(" · ")[0] for l in abertura[2:] if "Brasil" in l or "informações de contato" in l.lower()), None)
    sobre = " ".join(l for l in secoes.get("sobre", []) if not l.lower().startswith("principais competências"))
    comp = []
    for l in secoes.get("competências", []):
        if len(l) <= 60 and not re.search(r"endoss|pessoas|·|mostrar|\d", l, re.I) and l not in comp:
            comp.append(l)
    p = {"nome": abertura[0], "titulo": abertura[1] if len(abertura) > 1 else None, "localidade": localidade, "resumo": sobre or None,
         "experiencias": experiencias, "formacao": _formacao(secoes.get("formação acadêmica", []), avisos), "competencias": comp,
         "idiomas": _idiomas(secoes.get("idiomas", []))}
    if avisos:
        p["avisos"] = avisos
    leitura_falha = not experiencias or any(a.startswith(("Experiência", "Nenhuma experiência")) for a in avisos)
    return {"estado": "incompleto" if leitura_falha else "ok", "perfil": p}
