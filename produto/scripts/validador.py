"""Validador mínimo de JSON por schema, só com a biblioteca padrão.

Subconjunto aceito do JSON Schema: type (texto ou lista), enum, required, properties,
additionalProperties (booleano), items, minItems, maxItems, minimum, maximum, pattern e
$ref para "#/definicoes/<nome>".

Uso: python produto/scripts/validador.py <schema.json> <dados.json>
Saída: JSON com "valido" e "erros". Código de saída 1 quando há erros.
"""
import json
import re
import sys

_TIPOS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}


def validar(dados, schema, caminho="$", raiz=None):
    raiz = schema if raiz is None else raiz
    if "$ref" in schema:
        nome = schema["$ref"].rsplit("/", 1)[-1]
        return validar(dados, raiz["definicoes"][nome], caminho, raiz)
    erros = []
    tipos = schema.get("type")
    if tipos is not None:
        lista = tipos if isinstance(tipos, list) else [tipos]
        if not any(_TIPOS[t](dados) for t in lista):
            return [f"{caminho}: esperado {'/'.join(lista)}"]
    if "enum" in schema and dados not in schema["enum"]:
        erros.append(f"{caminho}: valor fora da lista permitida {schema['enum']}")
    if isinstance(dados, (int, float)) and not isinstance(dados, bool):
        if "minimum" in schema and dados < schema["minimum"]:
            erros.append(f"{caminho}: abaixo do mínimo {schema['minimum']}")
        if "maximum" in schema and dados > schema["maximum"]:
            erros.append(f"{caminho}: acima do máximo {schema['maximum']}")
    if isinstance(dados, str) and "pattern" in schema and not re.search(schema["pattern"], dados):
        erros.append(f"{caminho}: formato inválido")
    if isinstance(dados, list):
        if "minItems" in schema and len(dados) < schema["minItems"]:
            erros.append(f"{caminho}: mínimo de {schema['minItems']} itens")
        if "maxItems" in schema and len(dados) > schema["maxItems"]:
            erros.append(f"{caminho}: máximo de {schema['maxItems']} itens")
        if "items" in schema:
            for i, item in enumerate(dados):
                erros += validar(item, schema["items"], f"{caminho}[{i}]", raiz)
    if isinstance(dados, dict):
        for campo in schema.get("required", []):
            if campo not in dados:
                erros.append(f"{caminho}: campo obrigatório ausente: {campo}")
        propriedades = schema.get("properties", {})
        for campo, valor in dados.items():
            if campo in propriedades:
                erros += validar(valor, propriedades[campo], f"{caminho}.{campo}", raiz)
            elif schema.get("additionalProperties") is False:
                erros.append(f"{caminho}: campo não previsto: {campo}")
    return erros


def main(argv):
    if len(argv) != 3:
        print(json.dumps({"erro": "uso: validador.py <schema.json> <dados.json>"}), file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        schema = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        dados = json.load(f)
    erros = validar(dados, schema)
    print(json.dumps({"valido": not erros, "erros": erros}, ensure_ascii=False))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
