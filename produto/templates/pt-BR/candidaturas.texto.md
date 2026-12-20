**{{titulo}}**

{{#metricas}}
- {{rotulo}}: {{valor}}
{{/metricas}}
{{#abertas}}

**Abertas e em processo**

| Vaga | Alvo | Dias | Situação |
|---|---|---|---|
{{#linhas}}
| {{vaga}} ({{empresa}}, enviada em {{enviada_em | data}}) | {{alvo}} | {{dias}} | {{situacao}} |
{{/linhas}}
{{/abertas}}
{{#aviso}}

**{{titulo}}:**{{#linhas}} {{.}}{{/linhas}}
{{/aviso}}
{{#encerradas}}

**Encerradas**

| Vaga | Alvo | Dias | Situação |
|---|---|---|---|
{{#linhas}}
| {{vaga}} ({{empresa}}, enviada em {{enviada_em | data}}) | {{alvo}} | {{dias}} | {{situacao}} |
{{/linhas}}
{{#rodape}}

{{.}}
{{/rodape}}
{{/encerradas}}
