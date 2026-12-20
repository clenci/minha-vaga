**{{titulo}}** ({{ativas}} ativas de {{total}}{{#testadas_em}}, testadas em {{testadas_em | data_hora}}{{/testadas_em}})

| Fonte | Grupo | Situação | Exige login | Estado do teste |
|---|---|---|---|---|
{{#grupos}}
{{#fontes}}
| {{nome}} | {{grupo}} | {{situacao}} | {{exige_login}} | {{teste}} |
{{/fontes}}
{{/grupos}}
{{#precisam_de_voce}}

**{{titulo}}:**{{#linhas}} {{.}}{{/linhas}}{{#rodape}} {{.}}{{/rodape}}
{{/precisam_de_voce}}
