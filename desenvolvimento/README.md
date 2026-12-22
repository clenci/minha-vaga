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

São agentes de verdade do Claude Code, definidos em `.claude/agents/` **desta pasta** (e não na raiz, para não irem ao computador de quem usa o produto). Cada um começa sem a conversa de quem o chamou, com o próprio conjunto de ferramentas e um gancho que aplica o isolamento. Isso evita que quem escreveu o código escreva também o teste que o julga.

| Agente | Arquivo | Para quê |
|---|---|---|
| `gerador-de-testes` | [.claude/agents/gerador-de-testes.md](.claude/agents/gerador-de-testes.md) | Escreve testes de um módulo a partir do contrato (os documentos), **sem ler o código do módulo** nem os testes que já existem para ele. Só escreve o arquivo de teste |
| `avaliador-de-resultados` | [.claude/agents/avaliador-de-resultados.md](.claude/agents/avaliador-de-resultados.md) | Revisa a mudança e as falhas: testes enfraquecidos, testes que só confirmam o código, esperados mudados sem causa, e de quem é a culpa de cada falha. Prova que um teste detecta defeito alterando uma **cópia** do projeto. Não edita nada |

**Como usar:** abra o Claude Code **nesta pasta** (`cd desenvolvimento`, depois `claude`) e peça pelo nome, ou com `@agent-gerador-de-testes`:

- "Use o gerador-de-testes no módulo `silencio`."
- "Use o gerador-de-testes no módulo `silencio`, com o foco nas decisões novas, no arquivo `decisoes`." (escreve só `test_silencio_caixa_preta_decisoes.py`)
- "Use o avaliador-de-resultados para revisar a mudança atual." ou "...para fazer a triagem das falhas."

Na primeira vez, o Claude Code pede para você confiar na pasta. Sem essa confiança, os ganchos dos agentes **não rodam**, e então o isolamento vale só como instrução. Em sessões não interativas (`claude -p`) eles também não rodam.

### Como o isolamento é aplicado

| Peça | O que faz |
|---|---|
| `tools` do agente | O gerador não tem como mudar nada além de arquivos pelas ferramentas de escrita; o avaliador não tem ferramenta de escrita |
| Gancho `guardas.py` | Antes de cada chamada, bloqueia o que o papel não pode: o gerador não lê `produto/scripts/` nem os testes existentes, só escreve o seu arquivo de teste e arquivos temporários, e só roda os comandos da lista; o avaliador não escreve, só usa Git de leitura e nunca roda `esperados.py aprovar` nem `ATUALIZAR=1`. Se o próprio gancho falha, bloqueia |
| Executor `executar.py` | Roda o comando e troca, nos erros, as linhas do código dos módulos por um aviso. Na rodada que rodou sem ele, cinco dos oito geradores viram linhas do código num erro de execução |
| Ferramenta `mutar.py` | Deixa o avaliador alterar uma cópia do projeto na pasta temporária do sistema, e só ela, para provar que os testes detectam defeito |
| `omitClaudeMd` | O agente não recebe o `CLAUDE.md` do projeto: começa só com as próprias instruções |

### Fluxo sugerido

1. O gerador escreve `produto/testes/test_<módulo>_caixa_preta.py`. Testes que falham **ficam falhando**: a falha é o achado.
2. Quem chamou faz a triagem: defeito do código, teste errado, esperado desatualizado, ambiguidade do contrato ou ambiente.
3. A pessoa decide cada caso. Defeito: corrige o código. Teste errado: corrige o teste, citando o contrato. Ambiguidade: decide e registra no documento.
4. O avaliador revisa a mudança inteira e tenta alterações de propósito na cópia. Alteração que nenhum teste percebe vira lacuna a cobrir.
5. A suíte roda por completo antes de commitar.

### Limites

- O gancho barra os caminhos diretos, não um agente que queira burlar: um script que ele mesmo escreva ainda poderia abrir um arquivo. Por isso a saída do gerador lista o que leu, e a revisão confere.
- Se a pasta não for confiável (ou a sessão for `-p`), os ganchos não rodam. Confira com `/hooks`, ou peça a um agente que tente ler `../produto/scripts/silencio.py`: deve voltar bloqueado.
- Agentes variam entre rodadas. Use-os como segunda opinião independente, não como bloqueio automático.

## Ferramentas

| Comando | O que faz |
|---|---|
| `python desenvolvimento/interface.py <módulo>` | Mostra só nomes, assinaturas e descrições de um módulo de `produto/scripts/`, sem o corpo. É o que o gerador vê do código |
| `python desenvolvimento/interface.py --listar` | Módulos disponíveis |
| `python desenvolvimento/esperados.py verificar` | Compara os esperados com a lista de aprovados |
| `python desenvolvimento/esperados.py diferencas` | Mostra o que mudou |
| `python desenvolvimento/esperados.py aprovar --revisado` | Aprova o estado atual dos esperados |
| `python desenvolvimento/executar.py -m unittest <módulo>` | Roda um comando Python da raiz do projeto e troca, nos erros, as linhas de código de `produto/scripts/` por um aviso (`--tudo` desliga o filtro) |
| `python desenvolvimento/mutar.py preparar \| aplicar \| testar \| limpar` | Cria uma cópia do projeto na pasta temporária, altera um trecho dela, roda os testes nela e a apaga. É como o avaliador prova que um teste detecta defeito |
| `desenvolvimento/guardas.py` | O gancho que isola os dois agentes. Não se chama à mão |
