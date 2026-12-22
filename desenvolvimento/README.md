# Para quem altera o minha-vaga

Esta pasta é de quem **desenvolve** o produto, não de quem o usa. Quem só usa o minha-vaga pode ignorá-la. Ela fica fora de `.claude/` de propósito: o que está em `.claude/` vai para o computador de todo usuário e entra no contexto das conversas dele.

## Regras dos testes

1. **Nunca apague, pule nem enfraqueça um teste para a suíte passar.** Se um teste falha, ou o código está errado, ou o teste contradiz o contrato. Corrija o código, ou justifique pelo documento por que o teste está errado.
2. **Os arquivos esperados (`esperado.*`) só mudam com revisão.** Eles são gerados pelo próprio código (`ATUALIZAR=1`), então regravá-los sem olhar esconde erros. Por isso existe a lista de aprovados (`produto/testes/esperados.sha256`) e um teste que falha se algum esperado mudar sem aprovação.
3. **Antes de dar uma mudança por concluída:** a suíte inteira passando, `python produto/scripts/skills.py conferir` limpo e `python desenvolvimento/esperados.py verificar` sem diferença.
4. **Para rodar um arquivo só:** `python -m unittest produto.testes.test_<nome>` a partir da raiz, com `PYTHONIOENCODING=utf-8`.

## Mudou um template ou uma regra de propósito

```
ATUALIZAR=1 python -m unittest produto.testes.test_telas      # regrava os esperados e avisa quais mudaram
python desenvolvimento/esperados.py diferencas                  # mostra o que mudou
python desenvolvimento/esperados.py aprovar --revisado          # só depois de revisar
```

O `aprovar` pede `--revisado` para lembrar que a diferença precisa ter sido lida por uma pessoa. Um agente nunca deve rodá-lo por conta própria.

## Os dois agentes de contexto isolado

Cada agente começa sem a conversa de quem o chamou: só tem o próprio roteiro e os arquivos. Isso evita que quem escreveu o código escreva também o teste que o julga.

| Agente | Roteiro | Para quê |
|---|---|---|
| Gerador de testes | [agentes/gerador-de-testes.md](agentes/gerador-de-testes.md) | Escreve testes de um módulo a partir do contrato (os documentos), **sem ler o código do módulo** nem os testes que já existem para ele |
| Avaliador de resultados | [agentes/avaliador-de-resultados.md](agentes/avaliador-de-resultados.md) | Revisa a mudança e as falhas: testes enfraquecidos, testes que só confirmam o código, esperados mudados sem causa, e de quem é a culpa de cada falha. Não edita nada |

**Como chamar** (em uma sessão do Claude Code nesta pasta):

- "Gere testes caixa-preta do módulo `silencio` com o agente gerador."
- "Avalie os resultados com o agente avaliador." (revisão da mudança atual) ou "Faça a triagem das falhas com o agente avaliador."

O Claude abre um agente novo com a instrução "siga o roteiro `desenvolvimento/agentes/<agente>.md`" e entrega o resumo dele.

### Fluxo sugerido

1. O gerador escreve `produto/testes/test_<módulo>_caixa_preta.py`. Testes que falham **ficam falhando**: a falha é o achado.
2. O avaliador faz a triagem: defeito do código, teste errado, esperado desatualizado, ambiguidade do contrato ou ambiente.
3. A pessoa decide cada caso. Defeito: corrige o código. Teste errado: corrige o teste, citando o contrato. Ambiguidade: decide e registra no documento.
4. Antes de commitar, o avaliador revisa a mudança inteira e a suíte roda por completo.

### Limites

- O isolamento do gerador é por instrução, não por permissão: nada impede tecnicamente que ele abra o código do módulo. Por isso o resumo dele lista o que leu, e a revisão do que ele escreveu faz parte do processo.
- O avaliador é somente leitura por instrução. Confirme com `git status` que nada mudou.
- Agentes variam entre rodadas. Use-os como segunda opinião independente, não como bloqueio automático.

## Ferramentas

| Comando | O que faz |
|---|---|
| `python desenvolvimento/interface.py <módulo>` | Mostra só nomes, assinaturas e descrições de um módulo de `produto/scripts/`, sem o corpo. É o que o gerador vê do código |
| `python desenvolvimento/interface.py --listar` | Módulos disponíveis |
| `python desenvolvimento/esperados.py verificar` | Compara os esperados com a lista de aprovados |
| `python desenvolvimento/esperados.py diferencas` | Mostra o que mudou |
| `python desenvolvimento/esperados.py aprovar --revisado` | Aprova o estado atual dos esperados |
