"""Motor de templates mínimo, sem lógica, só com a biblioteca padrão.

Sintaxe:
  {{campo}}                  valor, com escape de HTML quando o formato é widget
  {{campo.sub}}              caminho com pontos
  {{campo | filtro "arg"}}   aplica um filtro de formatação
  {{#nome}}...{{/nome}}      repete para lista, ou mostra uma vez se houver valor
  {{^nome}}...{{/nome}}      mostra só quando o valor está vazio ou ausente
  {{.}}                      o item corrente
  {{> parcial a=b c="x"}}    inclui um componente, com argumentos opcionais

Valor vazio é None, False, texto vazio, lista vazia e objeto vazio. O número 0 não é vazio.
"""
import html
import re
from pathlib import Path


class ErroTemplate(Exception):
    pass


_AUSENTE = object()
_ETIQUETA = re.compile(r"\{\{\s*([#^/>]?)\s*(.*?)\s*\}\}", re.S)
_ARGUMENTO = re.compile(r'(\w+)=(?:"([^"]*)"|([\w.]+))')
_TOKEN_FILTRO = re.compile(r'"([^"]*)"|(\S+)')


def _vazio(valor):
    return valor is None or valor is False or valor == "" or valor == [] or valor == {}


def _tokenizar(texto):
    tokens = []
    pos = 0
    for m in _ETIQUETA.finditer(texto):
        tipo, conteudo = m.group(1), m.group(2)
        ini, fim = m.start(), m.end()
        if tipo in ("#", "^", "/"):
            inicio_linha = texto.rfind("\n", 0, ini) + 1
            fim_linha = texto.find("\n", fim)
            fim_linha = len(texto) if fim_linha == -1 else fim_linha
            if texto[inicio_linha:ini].strip() == "" and texto[fim:fim_linha].strip() == "":
                ini = inicio_linha
                fim = min(fim_linha + 1, len(texto))
        if ini > pos:
            tokens.append(("txt", texto[pos:ini]))
        pos = fim
        if tipo == "#":
            tokens.append(("sec", conteudo))
        elif tipo == "^":
            tokens.append(("inv", conteudo))
        elif tipo == "/":
            tokens.append(("fim", conteudo))
        elif tipo == ">":
            tokens.append(("parc", conteudo))
        else:
            tokens.append(("var", conteudo))
    if pos < len(texto):
        tokens.append(("txt", texto[pos:]))
    return tokens


def _arvore(tokens):
    raiz = []
    pilha = [(None, raiz)]
    for tipo, valor in tokens:
        if tipo in ("sec", "inv"):
            filhos = []
            pilha[-1][1].append((tipo, valor, filhos))
            pilha.append((valor, filhos))
        elif tipo == "fim":
            if len(pilha) == 1 or pilha[-1][0] != valor:
                raise ErroTemplate(f"fechamento inesperado: {{{{/{valor}}}}}")
            pilha.pop()
        else:
            pilha[-1][1].append((tipo, valor))
    if len(pilha) != 1:
        raise ErroTemplate(f"seção não fechada: {pilha[-1][0]}")
    return raiz


def _buscar(nome, pilha):
    if nome == ".":
        return pilha[-1]
    partes = nome.split(".")
    for contexto in reversed(pilha):
        if isinstance(contexto, dict) and partes[0] in contexto:
            valor = contexto[partes[0]]
            for parte in partes[1:]:
                if isinstance(valor, dict) and parte in valor:
                    valor = valor[parte]
                else:
                    return _AUSENTE
            return valor
    return _AUSENTE


class Motor:
    def __init__(self, dir_parciais, extensao, escapar, filtros=None):
        self.dir_parciais = Path(dir_parciais)
        self.extensao = extensao
        self.escapar = escapar
        self.filtros = filtros or {}
        self._cache = {}

    def renderizar(self, texto, dados):
        return "".join(self._saida(_arvore(_tokenizar(texto)), [dados]))

    def renderizar_arquivo(self, caminho, dados):
        return self.renderizar(Path(caminho).read_text(encoding="utf-8"), dados)

    def _parcial(self, nome):
        if nome not in self._cache:
            arquivo = self.dir_parciais / (nome + self.extensao)
            if not arquivo.is_file():
                raise ErroTemplate(f"componente não encontrado: {nome}")
            self._cache[nome] = _arvore(_tokenizar(arquivo.read_text(encoding="utf-8")))
        return self._cache[nome]

    def _saida(self, nos, pilha):
        partes = []
        for no in nos:
            tipo = no[0]
            if tipo == "txt":
                partes.append(no[1])
            elif tipo == "var":
                partes.append(self._variavel(no[1], pilha))
            elif tipo == "sec":
                valor = _buscar(no[1], pilha)
                if valor is _AUSENTE or _vazio(valor):
                    continue
                itens = valor if isinstance(valor, list) else [valor]
                for item in itens:
                    partes.extend(self._saida(no[2], pilha + [item]))
            elif tipo == "inv":
                valor = _buscar(no[1], pilha)
                if valor is _AUSENTE or _vazio(valor):
                    partes.extend(self._saida(no[2], pilha))
            elif tipo == "parc":
                partes.extend(self._incluir(no[1], pilha))
        return partes

    def _incluir(self, especificacao, pilha):
        nome = especificacao.split()[0] if especificacao.split() else ""
        argumentos = {}
        for m in _ARGUMENTO.finditer(especificacao[len(nome):]):
            chave = m.group(1)
            if m.group(2) is not None:
                argumentos[chave] = m.group(2)
            else:
                valor = _buscar(m.group(3), pilha)
                argumentos[chave] = "" if valor is _AUSENTE else valor
        return self._saida(self._parcial(nome), pilha + [argumentos])

    def _variavel(self, expressao, pilha):
        partes = [p.strip() for p in expressao.split("|")]
        valor = _buscar(partes[0], pilha)
        if valor is _AUSENTE:
            raise ErroTemplate(f"campo ausente nos dados: {partes[0]}")
        for chamada in partes[1:]:
            tokens = [a or b for a, b in _TOKEN_FILTRO.findall(chamada)]
            nome, argumentos = tokens[0], tokens[1:]
            if nome not in self.filtros:
                raise ErroTemplate(f"filtro desconhecido: {nome}")
            valor = self.filtros[nome](valor, *argumentos)
        if valor is None:
            return ""
        texto = str(valor)
        return html.escape(texto, quote=True) if self.escapar else texto
