**{{titulo}}** ({{resumo.rotulo}})

| Item | Para que serve | Situação | Detalhe |
|---|---|---|---|
{{#itens}}
| {{nome}} | {{para}} | {{situacao}} | {{detalhe}} |
{{/itens}}
{{#precisam_de_voce}}

**{{titulo}}:**{{#linhas}} {{.}}{{/linhas}}{{#rodape}} {{.}}{{/rodape}}
{{/precisam_de_voce}}
