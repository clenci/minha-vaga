# Driver: Claude in Chrome

Traduz as ações abstratas do contrato nas ferramentas do Claude in Chrome (`mcp__claude-in-chrome__*`). É o único arquivo que conhece essas ferramentas: o playbook de cada fonte fala só em ações abstratas. Trocar de mecanismo é escrever outro arquivo nesta pasta e mudar `driver` em `config.json`.

Quem executa é o agente leitor (`leitor-de-fonte`), que **não tem Bash**: ele navega, lê e grava arquivos de texto, e quem roda os scripts é a skill `minha-vaga-fontes`, na conversa principal. A sessão principal e as demais skills nunca navegam.

## Preparação

1. Se as ferramentas do navegador estiverem adiadas, carregue-as com **uma** chamada de ToolSearch: `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__browser_batch,mcp__claude-in-chrome__tabs_close_mcp`.
2. `tabs_context_mcp` com `createIfEmpty: true`. Anote as abas que já existem e **não toque nelas**.
3. `tabs_create_mcp` cria a aba do agente. Todo o trabalho acontece nela, e `fechar_aba` fecha só ela.
4. Use `browser_batch` para encadear abrir, esperar, rolar e extrair numa só chamada.

## Ações abstratas

| Ação | Ferramenta | Observações |
|---|---|---|
| `abrir(endereco)` | `navigate` na aba do agente | Espere o carregamento antes de extrair. Uma aba só, uma página por vez |
| `esperar(segundos)` | `computer`, ação `wait` | Em lotes de até 10 segundos. As pausas entre ações vêm do playbook |
| `rolar(alvo, vezes)` | `computer`, ação `scroll`, ou `scrollBy` por `javascript_tool` | Painéis internos só rolam com o ponteiro sobre eles |
| `extrair(extrator)` | `javascript_tool` | Dois modos, abaixo |
| `revelar(controle)` | `javascript_tool` com `.click()` no controle, ou `computer` | Só para controle declarado no playbook, depois da conferência abaixo. O seletor é CSS ou `texto:"..."`, que é o elemento visível com esse texto na região citada |
| `fechar_aba()` | `tabs_close_mcp` na aba do agente | Também ao parar por bloqueio |

### `extrair`

- **Modo texto** (o padrão para a página de uma vaga): devolve o texto da página (`main.innerText` ou `document.body.innerText`, conforme o playbook). O agente grava esse texto, sem resumir, no arquivo bruto indicado (ferramenta `Write`), e a skill roda o `leitura.py`, que extrai campos e descrição pelos marcadores do playbook.
- **Modo script** (listas de resultados): o playbook traz um trecho de JavaScript que devolve linhas compactas, com o id e o texto de cada cartão. O agente grava as linhas num arquivo bruto, e o mesmo script separa título, empresa e local.
- Em ambos, a análise do texto acontece em Python e não no navegador. Quando um site muda, só o playbook e o seu extrator mudam.

### Limites da saída do navegador

- A saída de `javascript_tool` trunca em cerca de 1.000 a 1.500 caracteres. Texto longo sai em pedaços: guardar em `window.__t`, devolver `__t.length` e ler `__t.slice(0, 900)`, `__t.slice(900, 1800)` e assim por diante, até o fim.
- A ferramenta bloqueia saída que pareça URL, cookie ou query string (`[BLOCKED: Cookie/query string data]`). Não devolver `location`, `href` completo nem `document.title`. Ids saem como dígitos. Quando o bloqueio disparar sem motivo claro, devolver só números e trechos curtos e ampliar aos poucos.
- Use ` ¶ ` no lugar das quebras de linha (`texto.replace(/\n+/g, ' ¶ ')`) para ver a estrutura em poucas linhas.
- Nunca use leitura de página inteira em listagens. Em página de vaga única, só como último recurso, se o JavaScript falhar.
- Caixas de diálogo do navegador (`alert`, `confirm`, `beforeunload`) bloqueiam os comandos. Evite ações que as disparem e, se uma aparecer, pare e relate.

## Revelar: conferência obrigatória (S.1)

O Claude in Chrome não tem barreira técnica contra cliques. Antes de **qualquer** `revelar`:

1. Confirme que o controle está declarado na seção "Controles de leitura" do playbook da fonte, com o texto visível e o seletor.
2. Confira que o texto do elemento que será clicado é o declarado e que não casa com nenhum termo da lista de proibidos, que está no próprio arquivo do agente. Se casar, **não clique**.
3. Se o elemento não for achado do jeito que o playbook descreve, não improvise: siga sem revelar e registre o erro.

Nunca clique em candidatura, candidatura simplificada, salvar, conectar, seguir, enviar, alerta ou mensagem, nem em botão algum que grave ou envie algo. A dona da lista é `produto/scripts/proibidos.py`. Como o agente não roda scripts, o arquivo dele traz uma cópia, e um teste confere que as duas são iguais. Nunca faça login, digite senha, resolva CAPTCHA ou envie mensagem.

## Estados da fonte

| Estado | Como detectar | O que fazer |
|---|---|---|
| `ok` | A página esperada carregou e o extrator achou o que o playbook descreve | Seguir |
| `login_necessario` | Redirecionamento para entrada, formulário de login, ou a barra de sessão esperada pelo playbook não aparece | Parar só aquela fonte, fechar a aba, devolver `bloqueio: login_necessario` |
| `verificacao` | Desafio de segurança, CAPTCHA, aviso de atividade incomum ou pedido de confirmação de identidade | Parar só aquela fonte, fechar a aba, devolver `bloqueio: verificacao`, com o que já foi coletado |
| `quebrada` | A página abre, mas o extrator não acha nada do que o playbook descreve (marcadores ausentes, lista vazia sem aviso de "nenhum resultado") | Devolver `bloqueio: quebrada` e o que faltou nos `erros` |

Vaga fora do ar (anúncio removido ou mensagem de "vaga não encontrada") não é bloqueio: a leitura devolve `fora_do_ar`.

## Conduta

- Uma aba, uma vaga por vez, com as pausas do playbook. Nada de abas em paralelo em fonte logada: o risco é a restrição da conta da pessoa.
- Decida sozinho dentro das regras e não faça perguntas: o agente roda em segundo plano.
- Máximo de 3 minutos por vaga e de 5 minutos por consulta. Passou disso, registre o erro e siga para a próxima.
- Uma consulta ou vaga com erro não derruba as outras.
- Pare todo o trabalho da fonte ao ver verificação, login ou aviso de atividade incomum, e devolva o que já coletou.
- Não escreva em nenhum arquivo além dos indicados nas tarefas (os de `dados/brutos/` e as descrições de vaga).
- Ao terminar ou ao parar, feche **só** a aba que você criou.

## Limitações conhecidas

| Sintoma | Causa provável | Ação |
|---|---|---|
| `[BLOCKED: Cookie/query string data]` | A saída parece URL ou query string | Devolver só números e trechos curtos, ampliando aos poucos |
| Seletor devolve vazio | Classes embaralhadas do site | Usar o texto da página e os marcadores do playbook |
| Página só com o cabeçalho | Conteúdo ainda carregando | Esperar, rolar, ler de novo, e usar a alternativa do playbook |
| Aba travada | Página pesada | Fechar a aba do agente e abrir outra |
| Comandos sem resposta | Caixa de diálogo do navegador aberta | Parar e relatar |
