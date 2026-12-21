"""Gancho de início de sessão: injeta no contexto do Claude o resumo de retomada, sem mostrá-lo à pessoa.

O que sai pela saída padrão entra no contexto. O texto leva só números e o `id` da próxima ação: nunca título de
vaga nem nome de empresa, que vêm de páginas de terceiros. Não muda nenhum dado e nunca falha.

Uso:
  python produto/scripts/inicio.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ORIENTACAO = ("Se a pessoa perguntar onde parou, o que falta fazer ou pedir para buscar, avaliar, decidir ou preparar vagas, "
              "use a skill minha-vaga. Não repita este resumo sem que ela peça.")


def contexto():
    import armazem
    import migracoes
    import resumo
    import status
    linhas = ["minha-vaga, resumo de retomada: " + status.linha()]
    if armazem.existe_dados():
        proxima = resumo.proxima_acao()
        linhas.append(f"Próxima ação sugerida: {proxima['id']}.")
        situacao = migracoes.pendentes()
        if situacao["antigos"]:
            linhas.append("Os dados estão em formato anterior ao do produto: sugira \"/minha-vaga atualizar\" antes de qualquer outro fluxo.")
        if situacao["mais_novos"]:
            linhas.append("Os dados estão em formato mais novo que o do produto: sugira \"/minha-vaga atualizar\" e não grave nada antes.")
    else:
        linhas.append("Ainda não há dados: se a pessoa quiser começar, use a skill minha-vaga, que confere o ambiente e leva ao onboarding.")
    linhas.append(ORIENTACAO)
    return "\n".join(linhas)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(contexto())
    except Exception:  # o gancho nunca pode atrapalhar o início da sessão
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
