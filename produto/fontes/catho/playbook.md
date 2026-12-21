# Playbook: Catho

## Identificação

- **Fonte:** Catho. Grupo, login exigido e operações atendidas: ver `produto/fontes/catalogo.json`.
- **Sessão:** exige a pessoa logada no Chrome. Sem isso, o estado é `login_necessario`.
- **Origem do que se sabe:** **registrado**, com baixo rendimento: muita vaga de vendas, administração e arquitetura civil, e salário muitas vezes "a combinar". Seletores não reverificados.
- **Estados:** `ok`, `login_necessario`, `verificacao` e `quebrada`.

## Consultas

`https://www.catho.com.br/vagas/<cargo>/<cidade-uf>/`, com a pessoa logada, um cargo por vez, no padrão registrado do endereço (cargo e cidade-uf em minúsculas, sem acento e com hífens). O tratamento da modalidade remota não foi verificado: na etapa H, confira como a fonte mostra vagas remotas.

## Extratores

- **Lista e vaga:** **Leitura assistida: esta fonte ainda não tem extrator em Python.** O agente lê o texto da página (modo texto), grava a descrição integral, sem resumir, direto no `arquivo_saida` e preenche os metadados e as candidatas no JSON da operação, que `contrato.py` valida. Preencha só o que a página mostra: o que não aparecer fica `null` (ou `nao_informada` na modalidade). Nada é estimado. O extrator em Python entra na etapa H, quando houver uma página real para testar.

## Controles de leitura

O detalhe da vaga aparece no painel da direita ao clicar no cartão. O clique abre só o painel.

| Controle | Texto visível | Seletor | Efeito |
|---|---|---|---|
| abrir_painel | (título do cartão da vaga) | O cartão da vaga na lista | Mostra o detalhe da vaga no painel da direita |

## Leitura de vaga

1. Abra a lista, clique no cartão e leia o painel da direita. O título do cartão passa pela conferência da lista de proibidos antes do clique.
2. Salário "a combinar" fica como veio, em `salario`.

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
