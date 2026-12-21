# Onboarding

Seis etapas (0.7), que a pessoa pode interromper a qualquer momento e retomar de onde parou. O estado fica em `config.onboarding`. O produto parte de uma origem, propõe um rascunho e a pessoa só corrige: a conversa existe para o que as origens não trazem.

| Etapa | O que a pessoa faz | Procedimento |
|---|---|---|
| 1. Sobre você | Confirma o idioma, escolhe a origem dos fatos e aprova o rascunho | abaixo e [fatos.md](fatos.md) |
| 2. O que procura | Define os alvos | [alvos.md](alvos.md) |
| 3. Quanto espera | Referência, piso e alvo salarial | [salario.md](salario.md) |
| 4. Seu CV | Aprova o CV base de cada alvo | [cv-base.md](cv-base.md) |
| 5. Como busca | Prazo da fila, período de publicação e fontes | abaixo |
| 6. Confirmar | Vê a tela "Meus alvos" e confirma | abaixo |

## Como conduzir

1. **Onde parou.** Mostre `python produto/scripts/cadastro.py onboarding --formato <formato>`. Ela traz as seis etapas e a atual (sem dados ainda, a atual é a 1). Se as seis já estão feitas, diga que o onboarding terminou e ofereça [ajustes.md](ajustes.md) e [alvos.md](alvos.md).
2. **O que já existe.** Dentro da etapa atual, confira o que está feito e não repita: fatos confirmados em `dados/fatos.json`, alvos em `dados/alvos/`, valores em `dados/config.json`. A pessoa pode ter parado no meio da etapa.
3. **Ao fechar cada etapa**, marque a seguinte: `python produto/scripts/gravar.py onboarding --etapa N` (N é a próxima). Só marque quando a etapa terminou.
4. **Se a pessoa quiser parar**, diga em que etapa ela fica e que "continuar o onboarding" retoma dali. Nada se perde.

## Etapa 1: sobre você

1. **Idioma.** Pergunte uma vez (padrão pt-BR): **Português (pt-BR)** ou **English**. Vale para o produto e para o CV. Grave: `python produto/scripts/gravar.py configurar --campo idioma --valor '"en"'` (aspas simples por fora, aspas duplas dentro). Em pt-BR, não precisa gravar: é o padrão.
2. **Fatos.** Siga [fatos.md](fatos.md), que mostra a pergunta de origem (a tela da etapa 1) e leva ao rascunho aprovado.
3. Com os fatos confirmados, marque a etapa 2.

## Etapa 5: como busca

1. **Prazo da fila (0.9).** Pergunte quantos dias uma vaga parada na fila leva para expirar: **5 dias (sugerido)**, **3 dias**, **7 dias** ou outro valor. Grave: `python produto/scripts/gravar.py configurar --campo expiracao_dias --valor 5`. Explique em uma frase: é o prazo da fila, e não o da vaga na fonte, e só se avisa quando a vaga expira.
2. **Período de publicação (0.10).** A busca considera vagas publicadas nos últimos N dias: **30 dias (sugerido)**, **15 dias**, **60 dias** ou outro. Grave: `python produto/scripts/gravar.py configurar --campo periodo_publicacao_dias --valor 30`.
3. **Fontes (1.1).** Peça à skill `minha-vaga-fontes` o procedimento `escolher.md` (se a chamada entre skills não funcionar, leia `.claude/skills/minha-vaga-fontes/escolher.md` e siga-o). Ofereça testar o acesso, sem rodar sozinho.
4. Marque a etapa 6.

## Etapa 6: confirmar

1. Mostre `python produto/scripts/cadastro.py alvos --formato <formato>`: os alvos, o piso, os prazos e o selo do CV base de cada um.
2. Pergunte: **Confirmar** ou **Ajustar algo**. Em "Ajustar algo", pergunte o que e leve ao procedimento certo (alvos, salário, CV base ou prazos), e volte a esta tela.
3. Confirmar: `python produto/scripts/gravar.py onboarding --concluir`. Diga o próximo passo em uma frase: "buscar vagas".
4. `python produto/scripts/armazem.py limpar-brutos`.
