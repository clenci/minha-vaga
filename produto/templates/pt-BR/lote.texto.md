**{{titulo}}**

| # | Vaga | Alvo | Nota |
|---|---|---|---|
{{#quadro}}
| {{numero}} | {{titulo}} ({{empresa}}) | {{alvo}} | {{nota_rotulo}} |
{{/quadro}}
{{#vagas}}

**{{numero}}. {{titulo}} · {{empresa}}** ({{nota_rotulo}})
{{fonte}}{{#publicada}} · publicada em {{publicada | data}}{{/publicada}}{{#candidaturas_na_fonte}} · {{candidaturas_na_fonte | plural "candidatura" "candidaturas"}}{{/candidaturas_na_fonte}} · alvo {{alvo}}

{{resumo}}

{{#fatores}}
- {{rotulo}}: {{valor}}
{{/fatores}}
{{#encaixa}}

O que encaixa:
{{#itens}}
- {{.}}
{{/itens}}
{{/encaixa}}
{{#lacunas}}

Lacuna:
{{#itens}}
- A vaga pede {{vaga_pede}}. O seu registro tem {{seu_registro}}.
{{/itens}}
{{/lacunas}}
{{#atencao}}

Atenção:
{{#itens}}
- {{.}}
{{/itens}}
{{/atencao}}
{{#leitura}}

Minha leitura: {{.}}
{{/leitura}}
{{#url}}

{{.}}
{{/url}}
{{/vagas}}
