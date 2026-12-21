# Playbook: InfoJobs

## Identificação

- **Fonte:** InfoJobs. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** não exige login para ler.
- **Origem do que se sabe:** abertura do painel de detalhe e leitura: **verificado** em 17/11/2026. Seletores completos: **registrado**.
- **Estados:** `ok`, `verificacao` e `quebrada`.

## Consultas

Abra a busca em `https://www.infojobs.com.br/vagas-de-emprego-<termo>.aspx` (termo no padrão registrado do endereço), um termo por busca.

## Extratores

- **Lista e vaga:** **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.
- O cartão de cada vaga tem o id `vacancy<id>`, que serve de id da vaga. O painel de detalhe tem a descrição depois do marcador `Sobre a vaga:`.

## Controles de leitura

O clique no cartão abre só o painel de detalhe.

| Controle | Texto visível | Seletor | Efeito |
|---|---|---|---|
| abrir_detalhe | (título do cartão da vaga) | `#vacancy<id>` | Abre o painel de detalhe da vaga |

## Leitura de vaga

1. Localize o cartão por `document.getElementById('vacancy<id>')` e clique (só abre o painel). O título do cartão passa pela conferência da lista de proibidos antes do clique.
2. Leia o painel a partir de `Sobre a vaga:`.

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
