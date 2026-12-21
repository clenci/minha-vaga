# Referência, piso e alvo salarial

Cobre a referência salarial (0.2) e o piso e o alvo salarial (0.3). Siga `produto/procedimentos/pretensao.md` (fase 0), que traz as regras: a referência só é exibida e não entra em nenhum cálculo, a pretensão sugerida de cada vaga é o alvo salarial, e nada disso entra no CV.

## Referência por alvo (0.2)

Para cada alvo, pergunte: **Consultar o mercado**, **Digitar os valores** ou **Pular**.

- **Consultar o mercado:** peça à skill `minha-vaga-fontes` o procedimento `perfil-e-referencia.md` (seção de referência). Ela devolve `gravadas`, `sem_dados`, `erros` e `bloqueio`. Sem fonte de referência ativa, ou com bloqueio, diga o que houve e ofereça **Digitar os valores**.
- **Digitar os valores:** para cada cargo e local, pergunte mínimo, máximo e regime (CLT ou PJ), em texto, e grave: `python produto/scripts/gravar.py referencia-manual --alvo "Nome" --cargo "..." --local "..." --minimo N --maximo N --regime clt`. O script marca "informado pela pessoa" e a data de hoje.
- **Pular:** a régua sai sem a faixa de mercado. É uma escolha válida.

Mostre: `python produto/scripts/pretensao.py referencia --alvo "Nome" --formato <formato>`. Uma barra por cargo, com fonte, data e amostra, sem média consolidada.

## Piso e alvo salarial (0.3)

São **duas perguntas separadas**, nesta ordem, com a referência à vista.

1. **Regime de referência.** Pergunte em que regime a pessoa pensa os valores: **CLT** ou **PJ**. O outro regime sai de um único fator de conversão (padrão 1,35; muda em [ajustes.md](ajustes.md)), arredondado ao R$ 50 mais próximo. Grave: `python produto/scripts/gravar.py configurar --campo pretensao.regime --valor '"pj"'`.
2. **Piso.** Pergunte se é **Geral** ou **Por alvo**, e depois o valor mensal (texto livre). O piso é opcional: sem piso, a régua sai sem ele e nenhum aviso de "abaixo do piso" é dado.
3. **Alvo salarial.** Mesma pergunta: **Geral** ou **Por alvo**, e o valor mensal. É obrigatório para preparar uma candidatura.
4. **Gravar.**
   - Escopo: `gravar.py configurar --campo pretensao.escopo_piso --valor '"geral"'` e `--campo pretensao.escopo_alvo` (`"geral"` ou `"por_alvo"`).
   - Valor geral: `gravar.py configurar --campo pretensao.piso_mensal --valor 25000` e `pretensao.alvo_mensal`.
   - Valor por alvo: leia `dados/alvos/<alvo>.json`, acrescente `"pretensao": {"piso_mensal": 25000, "alvo_mensal": 35000}` (qualquer um pode ser `null`) e grave o JSON inteiro com `gravar.py alvo --dados ...`.
5. Mostre `cadastro.py alvos --formato <formato>`: o piso e o alvo aparecem nos dois regimes.

## Mudar depois

A mesma conversa serve. Mudar o piso ou o alvo não altera vagas já preparadas: a pretensão delas foi decidida no preparo.
