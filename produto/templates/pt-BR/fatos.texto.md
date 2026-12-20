**{{titulo}}** ({{origem.rotulo}}). {{subtitulo}}
{{#aviso}}

**{{titulo}}:**{{#linhas}} {{.}}{{/linhas}}
{{/aviso}}
{{#pessoa}}

Pessoa:
{{#linhas}}
- {{rotulo}}: {{valor}}
{{/linhas}}
{{/pessoa}}
{{#experiencias}}

{{rotulo}}:
{{#itens}}
{{numero}}. {{cargo}}, {{empresa}}, {{periodo}}. {{resumo}}{{#resultados}} Resultados:{{#itens}} {{.}}{{/itens}}{{/resultados}}{{#alerta}} [{{.}}]{{/alerta}}
{{/itens}}
{{/experiencias}}
{{#outros}}

Formação, idiomas e competências:
{{#linhas}}
- {{rotulo}}: {{valor}}
{{/linhas}}
{{/outros}}
