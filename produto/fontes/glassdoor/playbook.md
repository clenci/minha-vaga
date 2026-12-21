# Playbook: Glassdoor

## Identificação

- **Fonte:** Glassdoor. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`. É a fonte de referência salarial do produto (`consultar_referencia_salarial`).
- **Sessão:** a vaga abre direto, sem login.
- **Origem do que se sabe:** leitura de uma vaga pelo endereço direto: **verificado** em 17/11/2026, sem login. Busca e referência salarial: **não verificada**.
- **Estados:** `ok`, `verificacao` e `quebrada`.

## Consultas

A vaga abre em `https://www.glassdoor.com.br/job-listing/j.htm?jl=<id>` (id numérico começando por 1010). A busca ainda não foi verificada e não faz parte desta etapa.

**Referência salarial:** lê só o que a página de salários mostra para o cargo e o local, com mínimo, máximo, regime e tamanho da amostra, e nunca estima. Quando a página não traz esses valores, a resposta é `sem_dados`.

## Extratores

- **Vaga** (modo texto): leia o texto do `body` e corte em `Visão geral da empresa`. **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.
- **Referência salarial:** o agente devolve a lista `referencias` do contrato, com a data da consulta.

## Controles de leitura

Nenhum controle de leitura: a fonte é lida só com endereços, rolagem e extração.

## Leitura de vaga

1. Abra `https://www.glassdoor.com.br/job-listing/j.htm?jl=<id>` e espere o texto carregar.
2. Leia o texto do `body` e corte em `Visão geral da empresa`.

## Limites

- No máximo **40 candidatas novas por execução** de busca e **10 vagas por execução** de leitura.
- Pausas: 2 a 3 segundos entre rolagens, 5 a 10 segundos entre consultas e 4 a 8 segundos entre vagas.
- No máximo 5 minutos por consulta e 3 minutos por vaga.
- Uma aba, uma vaga por vez, sem abas em paralelo.

## Problemas conhecidos

| Sintoma | Causa provável | Ação |
|---|---|---|
| `[BLOCKED: Cookie/query string data]` | A saída parece URL ou query string | Devolver só números e trechos curtos, ampliando aos poucos |
| Login, verificação ou aviso de atividade incomum | Sessão caída ou proteção anti-bot | Parar só esta fonte, relatar, nunca tentar resolver |
| Anúncio removido | Vaga preenchida ou encerrada | `fora_do_ar` |

## Amostras

Sem amostras: a fonte está em leitura assistida e ganha amostras reais na etapa H.
