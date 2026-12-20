**{{titulo}}** ({{subtitulo}})

{{#cv_base}}{{rotulo}}.{{/cv_base}}

**O que muda em relação ao CV base:**
{{#mudancas}}
- {{rotulo}}: {{#de}}~~{{.}}~~ → {{/de}}{{para}}
{{/mudancas}}
{{#fatos_novos}}
- Fatos novos: {{rotulo}}. {{texto}}
{{/fatos_novos}}
