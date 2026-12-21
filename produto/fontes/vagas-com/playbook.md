# Playbook: Vagas.com

## Identificação

- **Fonte:** Vagas.com. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** sem exigência de login conhecida.
- **Origem do que se sabe:** **não verificada**. A fonte está no catálogo, mas nunca foi testada. Aparece como "não testada" no diagnóstico até a etapa H.
- **Estados:** `ok`, `login_necessario`, `verificacao` e `quebrada`.

## Consultas

A definir na etapa H, com a página real em mãos.

## Extratores

- **Lista e vaga:** **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.

## Controles de leitura

Nenhum controle de leitura: a fonte é lida só com endereços, rolagem e extração.

## Leitura de vaga

A definir na etapa H. Enquanto isso, valem o contrato e a leitura assistida.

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

Nenhuma amostra ainda.
