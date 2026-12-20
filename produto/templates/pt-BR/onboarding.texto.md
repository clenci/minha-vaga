**{{titulo}}** ({{progresso}})

{{#etapas}}
{{numero}}. {{nome}} ({{estado_rotulo}}): {{detalhe}}
{{/etapas}}
{{#pergunta}}

**{{titulo}}** {{texto}}
{{#opcoes}}
- **{{nome}}**: {{detalhe}}{{#chips}} [{{rotulo}}]{{/chips}}
{{/opcoes}}
{{#nota}}

{{.}}
{{/nota}}
{{/pergunta}}
