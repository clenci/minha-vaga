---
name: minha-vaga
description: Ponto de entrada do minha-vaga, o fluxo de busca de emprego. Mostra onde a pessoa parou (vagas a decidir, candidaturas abertas, última busca), sugere a próxima ação e leva ao fluxo certo. Use para "/minha-vaga", "retomar a busca de emprego", "onde parei", "o que falta fazer", "buscar vagas", "avaliar vagas", "decidir as vagas", "preparar a candidatura", "como estão minhas candidaturas", "definir meus alvos", "ajustar fontes", "ajustar configurações", "preparar o ambiente", "o que preciso instalar" e "instalar o Python".
argument-hint: "[ambiente | alvos | buscar | avaliar | preparar | candidaturas | fontes | ajustes | atualizar]"
disallowed-tools: mcp__claude-in-chrome__*
---

# minha-vaga

Entrada única do produto. Não faz o trabalho dos fluxos: mostra onde a pessoa parou e a leva à skill certa, que cuida do resto.

## Regras que não mudam

- **A pessoa decide.** O produto sugere a próxima ação, mas não a executa sem a escolha dela.
- **O produto nunca se candidata**, não escreve a recrutadores, não faz login nem resolve verificação.
- Telas e perguntas seguem `produto/procedimentos/apresentar-telas.md`. Leia-o antes da primeira tela.
- Você não abre o navegador e não escreve em `dados/` à mão. Só a skill `minha-vaga-fontes` lança o agente que lê as fontes.

Argumento recebido: `$ARGUMENTS`

## Sem argumento: retomar

1. Mostre onde a pessoa parou: `python produto/scripts/resumo.py retomar --formato <formato>`. O script já expira as vagas que passaram do prazo da fila e avisa. Sem dados ainda, ele mostra a tela de primeira vez.
2. Pergunte a próxima ação. `python produto/scripts/resumo.py proxima` devolve a sugerida (`id`, `titulo`, `detalhe`, `frase`). Pergunte (`AskUserQuestion`) **Fazer isso agora** (o título da ação) ou **Outra coisa**. Em "Outra coisa", pergunte o que ela quer, com as ações da tabela abaixo.
3. Ao aceitar, leve ao fluxo da ação sugerida.

| `id` da sugestão | Fluxo |
|---|---|
| `onboarding` | `minha-vaga-alvos` |
| `buscar` | `minha-vaga-triagem` (buscar) |
| `decidir` | `minha-vaga-triagem` (decidir) |
| `preparar`, `enviar` | `minha-vaga-candidaturas` |
| `encerrar`, `acompanhar` | `minha-vaga-candidaturas` (acompanhar) |

## Com argumento ou por frase

Leve ao fluxo pelo argumento ou, se a pessoa só escreveu uma frase, pelo sentido dela. Use a ferramenta de skills para acionar a skill do destino. Se a ferramenta não estiver disponível, leia `.claude/skills/<skill>/SKILL.md` e siga-o.

| Argumento | O que faz | Skill |
|---|---|---|
| `alvos` | Definir ou revisar os alvos: onboarding, fatos, CV base e pretensão | `minha-vaga-alvos` |
| `buscar` | Buscar vagas nas fontes ativas, avaliar e levar a decidir | `minha-vaga-triagem` |
| `avaliar` | Avaliar as vagas capturadas e decidir entre candidatar e descartar | `minha-vaga-triagem` |
| `preparar` | Preparar o CV e a pretensão de uma vaga marcada para candidatar | `minha-vaga-candidaturas` |
| `candidaturas` | Ver o painel, registrar envio e respostas, encerrar | `minha-vaga-candidaturas` |
| `fontes` | Escolher as fontes e testar o acesso a cada uma | `minha-vaga-fontes` |
| `ajustes` | Mudar configurações: idioma, prazo da fila, período de publicação, fator CLT e PJ, formato das telas | `minha-vaga-alvos` |
| `ambiente` | Conferir o que o produto precisa no computador e instalar o que o Claude Code pode instalar | esta skill, em `ambiente.md` |
| `atualizar` | Trazer a versão mais nova do produto | esta skill, em `atualizar.md` |

Com argumento e texto depois ("preparar Empresa A"), passe o texto à skill de destino como o pedido.

## Ambiente

Siga [ambiente.md](ambiente.md): ele confere Python, Chrome, a extensão e o resto, e instala o que falta com a confirmação da pessoa.

## Atualizar

Siga [atualizar.md](atualizar.md): ele verifica o repositório, mostra o que mudou, pede a confirmação e roda a atualização e as migrações de formato.

## Quando não há dados

Sem `dados/`, a primeira vez da pessoa começa pelo ambiente: rode `python produto/scripts/ambiente.py verificar` e, se `pronto` for falso, siga [ambiente.md](ambiente.md) antes de qualquer coisa. Se `python` nem existir, o comando falha: o passo 1 de `ambiente.md` trata esse caso. Com o ambiente pronto, ou com `dados/` já criado e o onboarding incompleto, a única ação sugerida é definir os alvos: leve a `minha-vaga-alvos`. Nenhum outro fluxo faz sentido sem alvo.
