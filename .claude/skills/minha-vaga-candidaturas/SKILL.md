---
name: minha-vaga-candidaturas
description: Candidaturas do minha-vaga, do preparo ao acompanhamento. Prepara o CV ajustado e a pretensão de uma vaga marcada para candidatar, registra que a pessoa enviou a candidatura, anota respostas (recusa, avanço) e encerra candidaturas sem retorno. Use para "preparar a da Empresa X", "enviei a da Empresa X", "como estão minhas candidaturas", "recusaram a da Empresa X", "avançou", "encerrar".
user-invocable: false
disallowed-tools: mcp__claude-in-chrome__*
---

# Candidaturas

Leva a vaga que a pessoa decidiu candidatar até o envio, e depois acompanha as respostas. O produto prepara e registra, mas **nunca se candidata**.

## Regras que não mudam (S.1 a S.4)

- **O produto não envia nada.** A pessoa se candidata por conta própria, no site da vaga. "Enviei" só registra o que ela já fez.
- **O CV nunca recebe fato novo** (S.3). O CV enviado é guardado como foi enviado e nunca mais muda.
- **A pretensão nunca entra no CV** e é decisão da pessoa, inclusive não informar.
- Nada é registrado, encerrado ou desfeito sem uma escolha dela. O produto sugere encerrar, mas nunca encerra sozinho.
- Você não abre o navegador e não escreve em `dados/` à mão: tudo passa pelos scripts.

## Procedimentos

Leia só o que o pedido pede.

| Pedido | Procedimento |
|---|---|
| "preparar a da Empresa X", "montar o CV dessa vaga" | [preparar.md](preparar.md) |
| "enviei a da Empresa X", "me candidatei" | [enviar.md](enviar.md) |
| "como estão minhas candidaturas", "recusaram a da Empresa X", "avançou", "encerrar a da Empresa X", "desfazer o envio" | [acompanhar.md](acompanhar.md) |

Telas e perguntas seguem `produto/procedimentos/apresentar-telas.md`. O CV segue `produto/procedimentos/cv.md` e a pretensão segue `produto/procedimentos/pretensao.md`. Leia-os quando o procedimento mandar.

## Estados

`candidatar` (decidida), `preparada` (CV aprovado e pretensão decidida) e `enviada` (candidatura registrada). A candidatura nasce `aberta` e passa a `avancou`, `recusada` ou `sem_retorno`. Aos 14 dias sem retorno o produto avisa, e aos 45 sugere encerrar.
