# Playbook: Gupy

## Identificação

- **Fonte:** Gupy. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** não exige login para ler.
- **Origem do que se sabe:** **registrado** em sessões anteriores. Os seletores não foram reverificados.
- **Estados:** `ok`, `verificacao` e `quebrada`.

## Consultas

O portal geral busca por termo em `https://portal.gupy.io/job-search/term=<termo>`, um termo por busca. A busca por termo devolve poucas vagas do nível. As páginas de empresa (`<empresa>.gupy.io`) têm lista paginada de 10 em 10, carregada por script: espere o texto aparecer antes de extrair. A busca dentro da página de uma empresa só vale quando a pessoa indicar a empresa.

## Extratores

- **Lista e vaga:** **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.

## Controles de leitura

Nenhum controle de leitura: a fonte é lida só com endereços, rolagem e extração.

## Leitura de vaga

1. Abra o endereço da vaga que veio na candidata e espere o texto carregar.
2. A vaga some da lista quando é preenchida ou encerrada: se o id não for achado, a leitura devolve `fora_do_ar`.
3. A Gupy também serve de sistema de candidaturas de empresas. Só a leitura da vaga é feita aqui.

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
