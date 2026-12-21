# Playbook: Indeed

## Identificação

- **Fonte:** Indeed. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** não exige login nem passa por CAPTCHA para ler uma vaga. O banner de cookies não precisa de clique.
- **Origem do que se sabe:** abertura direta da vaga e leitura do texto: **verificado** em 17/11/2026, sem login. A estrutura exata do cabeçalho é **registrada** de forma parcial. Busca e marcadores de verificação: **não verificada**.
- **Estados:** `ok`, `verificacao` e `quebrada`.

## Consultas

A vaga abre direto em `https://br.indeed.com/viewjob?jk=<id>` (id de 16 caracteres hexadecimais). O endereço de busca ainda não foi verificado: na etapa H, o agente monta a busca pela própria página inicial do Indeed, sem filtro que grave, e a lista sai em leitura assistida. Os termos de apoio nunca entram.

## Extratores

- **Lista:** **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.
- **Vaga** (modo texto): `document.body.innerText`, cortado do marcador `Início do conteúdo principal` até `Denunciar anúncio`, em fatias de 900 caracteres. O cabeçalho traz cargo, empresa e local, `Home Office` quando é remoto, e o tipo e o salário em `Dados da vaga`. A descrição vem depois de `Descrição completa da vaga`. A página não mostra data de publicação.
  - Rode `leitura.py vaga --fonte indeed --id-fonte <jk> --bruto <arquivo> --saida <arquivo_saida>`.

## Controles de leitura

Nenhum controle de leitura: a fonte é lida só com endereços, rolagem e extração.

## Leitura de vaga

1. Abra `https://br.indeed.com/viewjob?jk=<id>`, espere 3 segundos e extraia o texto em fatias de 900 caracteres.
2. Grave o bruto e rode `leitura.py vaga`. `carregando` pede nova leitura; na última tentativa use `--ultima-tentativa`.
3. Salário só quando a página traz um valor em `Dados da vaga`.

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

Páginas fictícias em `produto/fontes/indeed/amostras/`: `vaga.txt`, `vaga-sem-salario.txt`, `vaga-verificacao.txt` e `vaga-fora-do-ar.txt`.
