---
name: minha-vaga-alvos
description: Define o que a pessoa procura no minha-vaga. Conduz o onboarding em seis etapas e cuida dos alvos, dos fatos da carreira, da referência salarial, do piso e do alvo salarial, do CV base de cada alvo e dos ajustes (idioma, prazo da fila, período de publicação, fator CLT e PJ, preferências e exclusões). Use para "definir meus alvos", "continuar o onboarding", "mudar meus alvos", "atualizar meus fatos", "montar o CV base", "meu piso salarial", "mudar o prazo para 30 dias", "não quero mais vaga de estágio".
user-invocable: false
disallowed-tools: mcp__claude-in-chrome__*
---

# Alvos, fatos, CV base e ajustes

Tudo o que a pessoa define antes da primeira busca, e o que ela muda depois. O resto do produto trabalha a partir disso.

## Regras que não mudam

- **Nada é inventado.** Os fatos vêm de uma origem (perfil, arquivo ou a pessoa) e só a pessoa os confirma. O CV nunca recebe fato novo (S.3).
- **A pessoa decide.** Alvo, piso, alvo salarial, prazo e fonte são escolhas dela. Você propõe a partir dos fatos e ela corrige.
- Você não abre o navegador. O perfil do LinkedIn e a referência salarial são lidos pela skill `minha-vaga-fontes`.
- Você não escreve em `dados/` à mão: tudo passa por `gravar.py` e pelos scripts de cada fluxo. Dado recusado não grava nada.
- Pergunta com opções fixas e no máximo 4 opções (`AskUserQuestion`), e texto livre só para o que as opções não cobrem. Antes de desativar um alvo ou refazer algo que já foi aprovado, a pergunta diz o que vai acontecer.

## Procedimentos

Leia só o que o pedido pede.

| Pedido | Procedimento |
|---|---|
| "definir meus alvos" pela primeira vez, "continuar o onboarding" | [onboarding.md](onboarding.md) |
| "criar outro alvo", "mudar os cargos do alvo", "desativar um alvo", "ver meus alvos" | [alvos.md](alvos.md) |
| "atualizar meus fatos", "importar meu CV", "ler meu LinkedIn de novo" | [fatos.md](fatos.md) |
| "referência salarial", "meu piso", "meu alvo salarial" | [salario.md](salario.md) |
| "montar o CV base", "atualizar o CV base do alvo" | [cv-base.md](cv-base.md) |
| "mudar o prazo", "mudar o período de publicação", "fator CLT e PJ", "idioma", "formato das telas", "não quero mais vaga de X", "excluir a empresa Y" | [ajustes.md](ajustes.md) |

Telas e perguntas seguem `produto/procedimentos/apresentar-telas.md`. Leia-o antes da primeira tela. Os procedimentos compartilhados `importar-fatos.md`, `pretensao.md` e `cv.md`, em `produto/procedimentos/`, são lidos quando o procedimento mandar.

## Onde cada coisa fica

`dados/fatos.json` (fatos, com `confirmado_em` só depois da aprovação), `dados/alvos/<alvo>.json` (um por alvo, com o CV base apontado em `cv_base`), `dados/cv/<alvo>/base.json` e `base.pdf`, `dados/config.json` (idioma, prazos, fator, piso e alvo salarial gerais, fontes ativas, estado do onboarding) e `dados/preferencias.json` (regras globais).
