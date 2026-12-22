# CLAUDE.md — desenvolvimento do minha-vaga

Esta pasta é de quem **altera** o produto. Abra o Claude Code aqui (`cd desenvolvimento`, depois `claude`) para ter os dois agentes de teste e as regras abaixo. O `CLAUDE.md` e o `.claude/` da **raiz** são do produto: vão para o computador de todo usuário e entram no contexto das conversas dele. Regra, gancho ou agente de desenvolvimento não entra lá; entra aqui.

A raiz do projeto é `..`. Os comandos do produto rodam dela (`python produto/scripts/<módulo>.py ...`), e as ferramentas desta pasta funcionam de qualquer lugar.

@README.md

## Regras para o Claude

**Testes**
- Siga as regras dos testes do README acima. A principal: nunca apague, pule nem enfraqueça um teste para a suíte passar; se um teste falha, ou o código está errado, ou o teste contradiz o contrato.
- Esperado (`esperado.*`) só muda com revisão de uma pessoa. Nunca rode `esperados.py aprovar` por conta própria, e não use `ATUALIZAR=1` sem mostrar a diferença depois.
- Para rodar: `PYTHONIOENCODING=utf-8 python -m unittest discover -s produto/testes`, a partir da raiz. Uma mudança só está concluída com a suíte inteira passando, `python produto/scripts/skills.py conferir` limpo e `python desenvolvimento/esperados.py verificar` sem diferença.

**Agentes de teste** (definidos em `.claude/agents/`)
- Testes independentes de um módulo: chame `gerador-de-testes`, pelo nome. Passe **só** o módulo, e, se for o caso, o foco e o nome do arquivo. Nunca cole código nem a causa de um defeito no pedido: isso destrói a independência que ele existe para dar.
- Revisão da mudança ou triagem de falhas: chame `avaliador-de-resultados`. Ele é somente leitura. Confira o que ele relata com `git status`.
- O gerador deixa os testes que falham falhando, e a falha é o achado. Quem chamou faz a triagem, decide com a pessoa o que é defeito, teste errado ou ambiguidade do contrato, e corrige o código ou registra a decisão no documento. Não conserte o teste para passar.
- Os agentes são segunda opinião, não bloqueio automático. O isolamento deles é por gancho (`guardas.py`) e por executor (`executar.py`): barra o acidente, não um agente que queira burlar. A lista de leituras na saída do gerador é conferida.

**Dados e texto**
- Nenhum nome de empresa cliente e nenhum dado pessoal em documento, amostra ou teste do repositório: só dados fictícios ("Empresa A").
- `dados/` é da pessoa que usa e nunca vai para o git.
- Edite arquivos em UTF-8 com a ferramenta de edição, `sed -i` ou Python com `encoding="utf-8"`. Depois de uma troca em lote, procure por `Ã` e `â€` (acento corrompido).

**Git**
- Faça commit e push só quando a pessoa pedir. Escreva a mensagem em um arquivo e use `git commit -F`.
- Nunca `git add -A`: liste os caminhos (`.claude CLAUDE.md DEVELOPERS.md README.md docs produto desenvolvimento`).
