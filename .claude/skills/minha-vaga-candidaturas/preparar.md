# Preparar a candidatura

Cobre a fase 4: o CV do alvo (4.1), o ajuste leve por vaga (4.2), a aprovação e o PDF (4.3) e a pretensão (4.4). Termina com a vaga **preparada** e o PDF pronto para a pessoa enviar.

## Passos

1. **Escolha a vaga.** `python produto/scripts/candidaturas.py a-preparar`. A lista traz as vagas marcadas para candidatar (`estado` `candidatar`) e as já preparadas, cada uma com `alvo` e `cv_base` (se o alvo já tem CV base aprovado).
   - Lista vazia: diga que não há vaga marcada para candidatar e ofereça "decidir as vagas".
   - A pessoa citou uma empresa: ache-a na lista. Sem citar, ou com mais de uma candidata, pergunte qual (`AskUserQuestion`, até 4 opções, com título e empresa).
2. **Vaga já preparada.** Mostre `python produto/scripts/candidaturas.py pronto --id ID --formato <formato>` e pare. O preparo fechado não se refaz por aqui: se a pessoa quiser refazer, confirme numa pergunta que nomeia o efeito ("Voltar a vaga de Título · Empresa para candidatar? O CV e a pretensão preparados saem do preparo.") e rode `python produto/scripts/estados.py corrigir --id ID`. Depois recomece pelo passo 1.
3. **Sem CV base.** Se `cv_base` for falso, o preparo não começa: o CV da vaga parte do CV base do alvo. Diga isso e ofereça montar o CV base do alvo (skill `minha-vaga-alvos`). Volte a este passo quando ele estiver aprovado.
4. **Rascunho anterior.** Se `dados/preparo/<id>/ajuste.json` já existe, é um rascunho de uma conversa anterior. Mostre-o com `python produto/scripts/candidaturas.py ficha --id ID --formato <formato>` e pergunte "Continuar dele" ou "Refazer o ajuste".
5. **CV da vaga.** Siga a fase 4 de `produto/procedimentos/cv.md`: ajuste leve dentro dos fatos, rascunho guardado, ficha com só o que mudou, aprovação da pessoa e PDF. Não gere o PDF antes do "ok".
6. **Pretensão.** Só depois do PDF, siga a fase 4 de `produto/procedimentos/pretensao.md`. Sem alvo salarial definido, leve a pessoa a defini-lo (skill `minha-vaga-alvos`) e volte.
7. **Feche o preparo.** Com o PDF, as páginas e a decisão de pretensão:

   ```
   python produto/scripts/candidaturas.py preparar --id ID --pdf dados/preparo/<id>/<arquivo>.pdf --paginas N --regime clt --valor 35000 --ajuste dados/preparo/<id>/ajuste.json
   ```

   Com "Não informar", troque `--regime` e `--valor` por `--nao-informar`. Omita `--ajuste` quando o CV saiu igual ao base e não houve rascunho.
8. **Mostre o resultado.** `python produto/scripts/candidaturas.py pronto --id ID --formato <formato>`. A tela traz o CV, a pretensão e o link da vaga original. Lembre em uma frase que a pessoa se candidata por conta própria e que, depois, ela diz "enviei a da <empresa>" para registrar.
9. `python produto/scripts/armazem.py limpar-brutos`.

## Cuidados

- Mais de uma vaga a preparar: faça uma de cada vez, até o fim. Pergunte no final se segue para a próxima.
- Se `preparar` recusar (PDF ausente, pretensão indefinida), mostre a mensagem como está e volte ao passo que falta. Nada foi gravado.
- Se a pessoa desistir no meio, nada fica registrado além do rascunho do ajuste. A vaga continua em `candidatar`.
