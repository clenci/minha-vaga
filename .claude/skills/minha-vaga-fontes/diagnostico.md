# Testar as fontes

O teste confere, para cada fonte ativa, se a sessão está aberta e se uma busca mínima devolve resultado. Não captura nada: só registra o estado de cada fonte. Também confirma uma vez que o agente alcança o navegador e executa JavaScript.

## Passos

1. Monte o plano: `python produto/scripts/diagnostico.py plano`. Sem fonte ativa, o script avisa: ofereça [escolher.md](escolher.md). O plano grava um pedido por fonte em `dados/brutos/diag-<fonte>-pedido.json`, e o teste de acesso vai só no pedido da primeira fonte.
2. Para cada fonte do plano, **uma por vez**, lance o agente `leitor-de-fonte` com este pedido, trocando `<fonte>`:

   > Execute o pedido `dados/brutos/diag-<fonte>-pedido.json`. Devolva só o JSON da resposta.

   Espere a resposta antes de lançar o agente da fonte seguinte: o navegador tem uma aba de trabalho por vez, e fontes com login não rodam juntas. Se o agente devolver `parou`, siga para a próxima fonte: o script lê o que ele gravou.
3. Colete: `python produto/scripts/diagnostico.py coletar`. O script converte o que o agente gravou, valida e registra o estado de cada fonte. A saída tem `registradas`, `sem_resultado` e `problema`.
   - `problema` preenchido (o agente não alcançou o navegador ou o JavaScript): nada foi registrado. Diga qual recurso faltou e que o diagnóstico depende dele. Veja `produto/drivers/claude-in-chrome.md` para a causa mais comum (extensão desconectada).
   - `sem_resultado` não vazio: o agente não gravou nada para essas fontes. Diga quais e ofereça testar de novo só elas.
4. Mostre a tela: `python produto/scripts/fontes.py tela --formato <formato>`. Ela traz o estado de cada fonte e o que a pessoa faz quando há login ou verificação pendente.
5. `python produto/scripts/armazem.py limpar-brutos`.

## Cuidados

- Login ou verificação pedidos não são falha do produto: a tela diz o que fazer. Não tente resolver nem insista.
- Fonte `quebrada` quer dizer que o acesso parou de funcionar. A tela diz o que fazer (`atualizar`, ou avisar o autor do produto).
- O teste não grava vagas nem mexe nos alvos.
