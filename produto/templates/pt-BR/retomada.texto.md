**{{titulo}}**

{{#metricas}}
- {{rotulo}}: {{valor}}
{{/metricas}}
{{#proxima_acao}}

**Próxima ação:** {{titulo}}{{#detalhe}}. {{.}}{{/detalhe}} Diga: "{{frase}}".
{{/proxima_acao}}
{{#avisos}}

**{{titulo}}**{{#linhas}} {{.}}{{/linhas}}
{{/avisos}}
{{#candidaturas}}

| Vaga | Alvo | Dias | Situação |
|---|---|---|---|
{{#linhas}}
| {{vaga}} ({{empresa}}) | {{alvo}} | {{dias}} | {{situacao}} |
{{/linhas}}
{{/candidaturas}}
