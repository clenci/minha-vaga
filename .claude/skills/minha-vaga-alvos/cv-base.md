# CV base de cada alvo

Cobre o CV base por alvo (0.5): montado dos fatos confirmados, revisado e aprovado pela pessoa, com PDF gerado. Siga a fase 0 de `produto/procedimentos/cv.md`, que traz a regra de ouro: o CV nunca recebe fato novo.

## Antes de começar

1. **Fatos confirmados.** `dados/fatos.json` precisa ter `confirmado_em`. Se não tem, leve a pessoa a [fatos.md](fatos.md) primeiro. O script recusa CV base sem fatos confirmados.
2. **Alvo gravado.** O CV base nasce de um alvo ([alvos.md](alvos.md)).
3. **Quais alvos.** `python produto/scripts/cadastro.py alvos --formato <formato>` mostra o selo de cada um. Monte o CV base dos alvos que ainda não têm, ou do que a pessoa pediu para refazer.

## Montar e aprovar

Um alvo por vez, até o fim. Siga os passos da fase 0: rascunho só com os fatos, prévia em PDF, a pergunta **Aprovar o CV base**, **Ajustar** ou **Refazer**, e a gravação com `gravar.py cv-base`, que devolve onde o PDF final deve ficar.

- O idioma é o de `config.idioma`.
- O CV deve caber em 2 páginas (o máximo aceito é 3). Se a prévia passar disso, ofereça compactar as experiências mais antigas.
- Mostre o resultado com `cadastro.py alvos`: o selo muda para "CV base aprovado em <data>".

## Refazer

Refazer o CV base de um alvo não mexe nas candidaturas já enviadas: o CV enviado é guardado como foi enviado. Vagas ainda não preparadas passam a usar o novo CV base. Confirme numa pergunta que nomeia o efeito: "Refazer o CV base de <alvo>? As vagas que ainda não foram preparadas passam a usar o novo."

## No onboarding

Etapa 4: faça um CV base por alvo ativo, e pergunte se a pessoa quer parar entre um e outro. Ao terminar o último, marque a etapa 5 (`gravar.py onboarding --etapa 5`).

Ao final, `python produto/scripts/armazem.py limpar-brutos`.
