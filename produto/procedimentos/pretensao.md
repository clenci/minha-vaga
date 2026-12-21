# Pretensão salarial

Usado em dois momentos: na fase 0 (referência, piso e alvo salarial) e na fase 4 (pretensão da vaga). O cálculo é de script. Você só conduz a conversa e leva a decisão à pessoa.

## Regras que não mudam

- **A referência de mercado só é exibida.** Não entra em nenhum cálculo, e o produto nunca estima valor de mercado por conta própria.
- **A pretensão sugerida é o alvo salarial** (do alvo ou o geral, conforme o escopo). O outro regime sai de um único fator de conversão, arredondado ao R$ 50 mais próximo.
- **Nunca entra no CV.**
- O salário que a vaga informa não altera a pretensão nem aparece na régua.

## Fase 0: referência, piso e alvo salarial

1. **Referência por alvo (0.2).** Ofereça consultar. Se a pessoa aceitar, peça a consulta à skill `minha-vaga-fontes`, no procedimento `perfil-e-referencia.md` (se a chamada entre skills não funcionar, leia `.claude/skills/minha-vaga-fontes/perfil-e-referencia.md` e siga-o). A fonte é a que atende `consultar_referencia_salarial` (hoje, o Glassdoor, se estiver ativa e sem bloqueio). O script já valida e grava as referências no alvo. Se a pessoa recusar, ou a fonte estiver bloqueada, ela digita os valores (cargo, local, mínimo, máximo, regime) e cada valor é gravado com `gravar.py referencia-manual --alvo NOME --cargo C --local L --minimo N --maximo N --regime clt|pj`. O script marca "informado pela pessoa" como fonte, `0` como amostra e a data de hoje, e mantém as outras referências do alvo.
2. **Mostrar.** `pretensao.py referencia --alvo NOME --formato <formato>`. Uma barra por cargo, sem média consolidada.
3. **Piso e alvo salarial (0.3), em duas perguntas separadas.** Cada um é geral ou por alvo. A pessoa informa o valor mensal e o regime em que pensa (CLT ou PJ). Valor geral: `gravar.py configurar --campo pretensao.piso_mensal --valor N` (e `pretensao.alvo_mensal`, `pretensao.regime`, `pretensao.escopo_piso`, `pretensao.escopo_alvo`). Valor por alvo: vai no campo `pretensao` do alvo, por `gravar.py alvo`.
4. O fator de conversão tem valor padrão, e a pessoa só o muda se pedir: `gravar.py configurar --campo fator_conversao --valor 1.35`.

## Fase 4: pretensão da vaga

Passo próprio, **depois** do CV aprovado e do PDF gerado.

1. `pretensao.py tela --vaga ID --formato <formato>`: o alvo salarial em CLT e PJ, o piso e a faixa de mercado numa régua, com o aviso de que não entra no CV.
2. `pretensao.py opcoes --vaga ID` devolve as opções da pergunta, já montadas pelos regimes que o alvo aceita: valor em CLT, equivalente em PJ (só se o alvo aceita PJ), "Outro valor" e "Não informar". Use os rótulos como vieram.
3. **"Outro valor":** pergunte valor e regime. Rode `pretensao.py avaliar --vaga ID --regime R --valor N`. Se `abaixo_do_piso` for verdadeiro, avise **uma vez**, diga o piso no mesmo regime e deixe a pessoa decidir. Ela pode manter o valor.
4. A decisão segue para `candidaturas.py preparar` (`--regime` e `--valor`, ou `--nao-informar`). "Não informar" grava vazio e é uma escolha legítima.

## Se faltar dado

- Sem alvo salarial definido, `opcoes` e `tela` falham com a mensagem do que falta. Leve a pessoa a defini-lo (skill `minha-vaga-alvos`) e volte.
- Sem piso, a régua sai sem ele e nenhum aviso de "abaixo do piso" é dado.
