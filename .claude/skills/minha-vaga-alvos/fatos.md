# Fatos da carreira

Cobre os fatos (0.4) e a edição deles (0.6). Os fatos são o único conteúdo que pode entrar no CV. Quem confirma é a pessoa, e só a confirmação grava `confirmado_em`.

## Montar os fatos

Siga `produto/procedimentos/importar-fatos.md`, que cobre as três origens (perfil do LinkedIn, arquivo de CV e preenchimento à mão), o rascunho, o ajuste experiência por experiência e a aprovação.

- A pergunta de origem é a tela da etapa 1 do onboarding: `python produto/scripts/cadastro.py onboarding --formato <formato>`. Fora do onboarding, mostre-a só se a pessoa quiser reimportar.
- A leitura do perfil do LinkedIn é da skill `minha-vaga-fontes` (`perfil-e-referencia.md`), como o procedimento manda.
- **Nunca invente, infira nem complete.** Término ausente fica ausente, e nunca vira "atual".

## Ver os fatos

`python produto/scripts/cadastro.py fatos --formato <formato>`. Sem fatos, o script diz que ainda não há.

## Mudar os fatos depois da aprovação

Uma mudança volta os fatos para rascunho e pede nova aprovação, porque os CV base se apoiam neles.

1. Leia `dados/fatos.json`. Pergunte o que mudar: **Ajustar uma experiência**, **Acrescentar uma experiência** ou **Reimportar de uma origem**.
2. Mude **só o que a pessoa disse**. Os `id` das experiências (`e1`, `e2`, ...) **não mudam**: os CV base apontam para eles. Uma experiência nova recebe o próximo número livre.
3. Grave o rascunho: `python produto/scripts/gravar.py fatos --dados dados/brutos/fatos-rascunho.json` (sem `--confirmar`), mostre a tela e peça a aprovação de novo.
4. Aprovado: `gravar.py fatos --dados dados/brutos/fatos-rascunho.json --confirmar`.
5. **Confira os CV base.** Para cada alvo com `cv_base`, rode `python produto/scripts/cv.py montar --fatos dados/fatos.json --base dados/<cv_base do alvo> --saida dados/brutos/conferencia-<alvo>.json`. Se o script recusar (experiência removida, destaque que saiu dos fatos), diga qual alvo está afetado e ofereça refazer o CV base ([cv-base.md](cv-base.md)). Se passar, o CV base continua válido.
6. `python produto/scripts/armazem.py limpar-brutos`.
