"""Resumo de retomada (R.1) e próxima ação sugerida (R.2), calculados dos arquivos de dados.

A próxima ação é uma só, escolhida por esta ordem: onboarding incompleto, vaga pronta para enviar,
vaga a preparar, fila a decidir, candidatura a encerrar, candidaturas que esfriaram e, por fim,
buscar vagas novas. Ao retomar, a fila expira o que passou do prazo, e a pessoa é avisada.

Uso:
  python produto/scripts/resumo.py retomar [--formato widget|texto|json]
  python produto/scripts/resumo.py proxima
Saída em JSON, exceto a tela pronta. Erros saem em JSON, em stderr, com código 1.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import armazem  # noqa: E402
import candidaturas  # noqa: E402
import fila  # noqa: E402
import silencio  # noqa: E402
import telas  # noqa: E402
import vazios  # noqa: E402
from armazem import ErroDados  # noqa: E402


def ultima_busca(hoje=None):
    """Dias desde a última busca, ou None se nunca houve."""
    hoje = hoje or armazem.hoje()
    datas = [e["ts"][:10] for e in armazem.ler_eventos() if e["tipo"] == "busca"]
    return (hoje - date.fromisoformat(max(datas))).days if datas else None


def proxima_acao(hoje=None):
    hoje = hoje or armazem.hoje()
    f = telas.filtros()
    config = armazem.ler_config()
    vagas = armazem.listar_vagas()
    if not armazem.existe_dados() or config["onboarding"]["concluido_em"] is None:
        etapa = config["onboarding"]["etapa"]
        if not armazem.existe_dados():
            return {"id": "onboarding", "titulo": "Definir os seus alvos", "detalhe": "Ainda não há dados.", "frase": "definir meus alvos"}
        return {"id": "onboarding", "titulo": f"Continuar o onboarding, etapa {etapa} de 6",
                "detalhe": f"Faltam {f['plural'](7 - etapa, 'etapa', 'etapas')}.", "frase": "continuar o onboarding"}
    prontas = sorted([v for v in vagas if v["estado"] == "preparada"], key=lambda v: (v["decidida_em"] or "", v["id"]))
    if prontas:
        v = prontas[0]
        return {"id": "enviar", "titulo": f"Candidatar-se à vaga da {v['empresa']} e registrar o envio",
                "detalhe": "O CV e a pretensão já estão prontos.", "frase": f"enviei a da {v['empresa']}"}
    a_preparar = sorted([v for v in vagas if v["estado"] == "candidatar"], key=lambda v: (v["decidida_em"] or "", v["id"]))
    if a_preparar:
        v = a_preparar[0]
        return {"id": "preparar", "titulo": f"Preparar o CV da {v['empresa']}", "detalhe": "Vaga marcada para candidatar.",
                "frase": f"preparar {v['empresa']}"}
    na_fila = fila.fila()
    if na_fila:
        mais_antiga = fila.dias_na_fila(na_fila[0], hoje)
        for v in na_fila:
            mais_antiga = max(mais_antiga, fila.dias_na_fila(v, hoje))
        n = len(na_fila)
        detalhe = "A mais antiga entrou hoje." if mais_antiga == 0 else f"A mais antiga espera {f['ha_dias'](mais_antiga)}."
        return {"id": "decidir", "titulo": "Decidir a vaga avaliada" if n == 1 else f"Decidir as {n} vagas avaliadas",
                "detalhe": detalhe, "frase": "tenho vagas para decidir?"}
    registros = armazem.listar_candidaturas()
    a_encerrar = [r for r in registros if silencio.sugerir_encerrar(r, hoje)]
    if a_encerrar:
        r = max(a_encerrar, key=lambda x: silencio.dias_sem_novidade(x, hoje))
        v = armazem.ler_vaga(r["id"])
        return {"id": "encerrar", "titulo": f"Decidir se encerra a candidatura da {v['empresa']}",
                "detalhe": f"Sem novidade há {silencio.dias_sem_novidade(r, hoje)} dias.", "frase": "como estão minhas candidaturas?"}
    frias = [r for r in registros if silencio.esfriou(r, hoje)]
    if frias:
        return {"id": "acompanhar", "titulo": "Acompanhar a candidatura sem retorno" if len(frias) == 1 else f"Acompanhar as {len(frias)} candidaturas sem retorno",
                "detalhe": f"Passaram de {silencio.AVISO_DIAS} dias sem resposta.", "frase": "como estão minhas candidaturas?"}
    dias = ultima_busca(hoje)
    detalhe = "Ainda não houve busca." if dias is None else f"A última busca foi {f['ha_dias'](dias)}."
    return {"id": "buscar", "titulo": "Buscar vagas novas", "detalhe": detalhe, "frase": "buscar vagas"}


def texto_da_acao(acao):
    """A ação como complemento de frase, para o 'Próximo:' das confirmações."""
    t = acao["titulo"]
    return t[0].lower() + t[1:] + "."


def _aviso_de_expiradas(expiradas):
    if not expiradas:
        return None
    f = telas.filtros()
    return {"titulo": "1 vaga expirou" if len(expiradas) == 1 else f"{len(expiradas)} vagas expiraram", "papel": "neutro",
            "linhas": [f"{e['titulo']} · {e['empresa']} ({f['plural'](e['dias'], 'dia', 'dias')} na fila)" for e in expiradas],
            "rodape": "Continuam guardadas, mas saíram da fila de decisão."}


def montar_tela_retomada(expiradas=None, hoje=None):
    hoje = hoje or armazem.hoje()
    f = telas.filtros()
    registros = armazem.listar_candidaturas()
    abertas = sorted([r for r in registros if silencio.aberta(r)], key=lambda r: (r["enviada_em"], r["id"]))
    atencao = sum(1 for r in abertas if silencio.pede_atencao(r, hoje))
    dias = ultima_busca(hoje)
    tela = {"titulo": "Onde você parou", "metricas": [
        {"rotulo": "A decidir", "valor": str(len(fila.fila()))},
        {"rotulo": "Candidaturas abertas", "valor": str(len(abertas))},
        {"rotulo": "Pedem atenção", "valor": str(atencao)},
        {"rotulo": "Última busca", "valor": "nunca" if dias is None else f["ha_dias"](dias)}],
        "proxima_acao": {k: v for k, v in proxima_acao(hoje).items() if k != "id"}}
    if atencao:
        tela["metricas"][2]["destaque"] = True
    vagas = candidaturas._vagas_por_id(registros) if registros else {}
    avisos = [a for a in (_aviso_de_expiradas(expiradas), candidaturas.aviso_de_silencio(registros, vagas, hoje)) if a]
    if avisos:
        tela["avisos"] = avisos
    if abertas:
        linhas = candidaturas.linhas_do_painel(abertas[:5], vagas, hoje)
        tela["candidaturas"] = {"linhas": [{k: v for k, v in l.items() if k != "enviada_em"} for l in linhas]}
    return tela


def retomar(formato="json"):
    """Expira o que passou do prazo e mostra onde a pessoa parou."""
    if not armazem.existe_dados():
        telas.imprimir("estado", vazios.primeira_vez(), formato)
        return
    expiradas = fila.expirar()
    telas.imprimir("retomada", montar_tela_retomada(expiradas), formato)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="comando", required=True)
    r = sub.add_parser("retomar")
    r.add_argument("--formato", choices=["widget", "texto", "json"], default="json")
    sub.add_parser("proxima")
    args = ap.parse_args(argv)
    armazem.preparar_saida()
    try:
        if args.comando == "retomar":
            retomar(args.formato)
        else:
            print(json.dumps(proxima_acao(), ensure_ascii=False))
    except (ErroDados, OSError) as ex:
        print(json.dumps({"erro": str(ex)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
