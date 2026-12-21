"""Lista global de controles proibidos (salvaguarda S.1) e a conferência feita antes de qualquer clique.

O produto nunca se candidata, salva, conecta, segue, envia nem cria alerta. O driver confere o texto do
controle contra esta lista antes de `revelar`, e o teste dos playbooks falha se um controle declarado casar.

Uso:
  python produto/scripts/proibidos.py verificar --texto "Ver mais"
  python produto/scripts/proibidos.py listar
Saída em JSON. `verificar` sai com código 1 quando o controle é proibido.
"""
import argparse
import json
import re
import sys
import unicodedata

PROIBIDOS = ("candidat", "candidate-se", "apply", "easy apply", "salvar", "save", "conectar", "connect", "seguir", "follow",
             "enviar", "send", "submit", "alerta", "alert", "mensagem", "message")


def _normalizar(texto):
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


def casa(texto):
    """O termo proibido que o texto contém, no começo de uma palavra, ou None."""
    t = _normalizar(texto)
    for termo in PROIBIDOS:
        if re.search(r"(?<![a-z0-9])" + re.escape(termo), t):
            return termo
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    v = sub.add_parser("verificar")
    v.add_argument("--texto", required=True)
    sub.add_parser("listar")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.comando == "listar":
        print(json.dumps(list(PROIBIDOS), ensure_ascii=False))
        return 0
    termo = casa(args.texto)
    print(json.dumps({"texto": args.texto, "permitido": termo is None, "termo": termo}, ensure_ascii=False))
    return 0 if termo is None else 1


if __name__ == "__main__":
    sys.exit(main())
