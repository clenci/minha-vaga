# Playbook: Michael Page

## Identificação

- **Fonte:** Michael Page. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** não exige login para ler. Os botões "Candidate-se" e "Salvar Vaga" não são usados.
- **Origem do que se sabe:** página da vaga: **verificado** em 10/11/2026 nas duas vagas enviadas. Listagem: **registrado**, com paginação e filtros não testados. Marcadores de verificação: **não verificada**.
- **Característica:** devolve de 1 a 3 vagas relevantes por busca, de empresas anônimas ("empresa do segmento de...").
- **Estados:** `ok`, `verificacao` e `quebrada`.

## Consultas

A fonte não tem busca por termo no que se conhece: use a listagem de tecnologia, `https://www.michaelpage.com.br/jobs/tecnologia` (o endereço sai de `leitura.py busca-url`). Ela traz cerca de 60 links `job-detail` de vários níveis. Os termos da consulta filtram depois, pelo título, no próprio `leitura.py lista --termo ...`, que mantém o que combina e, na dúvida, mantém. `local` e `modalidade` da consulta não se aplicam à listagem.

## Extratores

- **Lista** (modo script): rode `lista.js` na listagem. Ele devolve, em `window.__l`, uma linha por vaga: o caminho (`/job-detail/<slug>/ref/<jn-...>`, sem o domínio) e o título. Leia em fatias de 900 caracteres, grave no arquivo bruto e rode `leitura.py lista --fonte michael-page --bruto <arquivo> --termo <cargo> ...`. O id da vaga é a referência `jn-...`, em minúsculas.
- **Vaga** (modo texto): `document.body.innerText` (não há elemento `main`), cerca de 5.000 caracteres, em 6 fatias de 900. A ordem do texto é estável: `Voltar à pesquisa`, cargo, local, tipo (`Permanente`) e `home office` quando remoto; `Salvar Vaga` e as abas; `Atualizada dd/mm/aaaa` (data de atualização da página, não de publicação); `Sobre nosso cliente` (a empresa é anônima); `Descrição` e as atribuições; `Perfil desejável`; `O que está sendo ofertado`; `Contato`, `Referência da Vaga` e `Resumo da vaga` (setor, local, tipo e modelo de trabalho).
  - **Descrição = de `Sobre nosso cliente` até o fim da seção `O que está sendo ofertado`** (o contrato PJ ou CLT aparece aí). Os `Empregos Similares` são outras vagas e ficam de fora.
  - Modalidade: `home office` no topo é remoto. Sem ele, vale o `Modelo de trabalho` do `Resumo da vaga`. Sem nenhum dos dois, `nao_informada`.
  - Salário não aparece (só "pacote de benefícios").
  - Rode `leitura.py vaga --fonte michael-page --id-fonte <jn-...> --bruto <arquivo> --saida <arquivo_saida>`.

## Controles de leitura

Nenhum controle de leitura: a fonte é lida só com endereços, rolagem e extração.

## Leitura de vaga

1. Para achar a URL de uma vaga conhecida só pela referência `JN-...`, abra a listagem e procure o link cujo caminho contém a referência: o `<slug>` vem do cargo e não dá para montar a URL só com a referência.
2. A página da vaga é `https://www.michaelpage.com.br/job-detail/<slug>/ref/<jn-...>`.
3. Abra, espere 3 segundos, extraia o texto em fatias, grave o bruto e rode `leitura.py vaga`.
4. A saída de uma fatia pode ser bloqueada (`[BLOCKED: Cookie/query string data]`) quando mistura o texto com a contagem ou outros valores. Devolva só a fatia, sem prefixo, e repita em metades.
5. **Data de atualização antiga** (a de uma vaga de educação digital estava em 11/08/2026) indica risco de vaga já preenchida. A data fica em `publicada`, e a avaliação avisa.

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
| Atualização muito antiga | Vaga possivelmente preenchida | Registrar a data em `publicada` |

## Amostras

Páginas fictícias em `produto/fontes/michael-page/amostras/`: `vaga.txt`, `vaga-hibrida-no-resumo.txt`, `vaga-so-cabecalho.txt`, `lista.txt` e `lista-vazia.txt`.
