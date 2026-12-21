"""Linha de status do produto: uma linha curta com o estado da fila, lida dos dados, sem mudar nada.

É o que a pessoa vê sempre, ao pé da conversa. Nunca falha: qualquer problema vira uma linha neutra.
A linha não leva título de vaga nem nome de empresa.

Uso:
  python produto/scripts/status.py
O Claude Code manda um JSON pela entrada padrão, que este script ignora.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

NEUTRA = "minha-vaga · diga /minha-vaga"


def _plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def _ultima_busca(dias):
    if dias is None:
        return "sem busca ainda"
    if dias == 0:
        return "última busca hoje"
    if dias == 1:
        return "última busca ontem"
    return f"última busca há {dias} dias"


def linha(hoje=None):
    import armazem
    import fila
    import resumo
    import silencio
    if not armazem.existe_dados():
        return "minha-vaga · diga /minha-vaga para começar"
    hoje = hoje or armazem.hoje()
    abertas = [r for r in armazem.listar_candidaturas() if silencio.aberta(r)]
    partes = [f"{len(fila.fila())} a decidir", _plural(len(abertas), "candidatura aberta", "candidaturas abertas")]
    atencao = sum(1 for r in abertas if silencio.pede_atencao(r, hoje))
    if atencao:
        partes.append(_plural(atencao, "pede atenção", "pedem atenção"))
    partes.append(_ultima_busca(resumo.ultima_busca(hoje)))
    return " · ".join(partes)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        texto = linha()
    except Exception:  # a linha de status nunca pode quebrar a sessão
        texto = NEUTRA
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
