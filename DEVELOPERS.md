# minha-vaga: como foi construído

Este documento é para quem quer entender a construção do produto: o problema, o processo, as decisões, a arquitetura e como cada parte foi verificada. Para usar o produto, leia o [README](README.md).

## 1. O que é

Um fluxo de busca de emprego para profissionais em recolocação, entregue como um projeto do Claude Code: **cinco skills, dois agentes, 38 scripts em Python (biblioteca padrão), templates e schemas**. Não há servidor, banco de dados nem aplicativo à parte. A instalação é copiar a pasta, e os dados da pessoa ficam em arquivos legíveis numa subpasta ignorada pelo versionamento.

Restrições que moldaram tudo:

| Restrição | Consequência |
|---|---|
| O produto lida com dados pessoais (carreira, salário, candidaturas) | Tudo local, sem telemetria, em `dados/`, com duas camadas contra publicação acidental |
| Lê sites de terceiros por meio de um agente com navegador | Leitura apenas, lista de controles proibidos, um site por vez, prompt injection tratado como risco de projeto |
| Quem usa não é técnico | Pré-requisitos verificados e instalados pelo próprio produto, telas prontas e perguntas de opções fixas |
| O texto que o usuário lê varia pouco | Quase tudo sai de templates, com versão widget e versão texto |
| Sites mudam sem aviso | Acesso por contrato, com um playbook por fonte, diagnóstico e extratores testados contra páginas de amostra |
| O julgamento é do Claude, a regra é do código | Nota, resumo e lacunas são do modelo, dentro de regras fixas; prazos, filtros, cálculos e estados são de scripts testados |

## 2. Como o trabalho foi conduzido

O desenvolvimento seguiu um ciclo de vida em fases, com documento antes de código e aprovação a cada passagem:

![Ciclo de vida do desenvolvimento: planejamento, documentos, código e testes, e a etapa final de teste de ponta a ponta](docs/diagramas/ciclo-de-vida.png)

- **Documentos primeiro.** O [plano de produto](docs/plano-de-produto.md) fixa quem usa, a jornada e os jobs de cada fase, com critério de "pronto". O [plano técnico](docs/plano-tecnico.md) escolhe o desenho e o divide em etapas. A [estrutura técnica](docs/estrutura-tecnica.md) fecha os contratos de dados. A [interface](docs/interface.md) registra cada tela, aprovada uma a uma. Só depois vem o código.
- **Decisões humanas, execução assistida.** As decisões de produto e as aprovações de cada etapa foram do autor. O Claude Code redigiu os documentos e escreveu o código e os testes a partir delas. Cada divergência entre o plano e o que se descobriu na implementação voltou ao documento, em tabelas de decisões por etapa (seção 12 da estrutura técnica).
- **Uma etapa só fecha com tudo verde.** Cada etapa terminou com a suíte completa passando, o verificador das skills limpo e o registro das decisões no documento, antes de entrar no histórico do projeto.
- **O que não pôde ser verificado fica escrito.** A lista "a verificar" (seção 11 da estrutura técnica) acompanha o projeto e é o roteiro da etapa H.
- **Dados fictícios em todo lugar.** Amostras, testes, telas e as imagens do README usam empresas inventadas (como "Empresa A") e pessoas inventadas. Nenhum dado de pessoa ou empresa real entra no repositório.

## 3. Etapas

| Etapa | Objetivo | Entregue | Decisões que marcaram |
|---|---|---|---|
| **A. Estrutura técnica** | Pastas, convenções, contratos de dados e de fontes | Estrutura técnica; esquemas das entidades | JSON para dados e Markdown para texto longo; vaga em dois arquivos (estado e descrição); validador próprio, sem biblioteca externa |
| **B. Interface** | Desenhar cada tela com o usuário antes de escrever template | Catálogo de telas aprovado, com os estados vazios e de erro | Unidade de busca é o **alvo**; pretensão em passo próprio depois do CV aprovado; escolha de fontes em três perguntas de três opções |
| **C. Templates e renderização** | Versões widget e texto de cada tela, e o CV | Motor de templates próprio, componentes, galeria de conferência em tema claro e escuro, CV em coluna única em português e inglês, com PDF | Motor sem lógica e sem dependência; só variáveis de tema nos templates, com teste automático que recusa cor fixa |
| **D. Regras fixas** | O que é regra vira script | Armazém com validação e escrita atômica, estados com correção, descoberta e filtro, pretensão, fila, candidaturas, silêncio, retomada | Toda escrita passa pelo armazém, valida antes de gravar e registra evento; correção restaura o estado sem apagar histórico; prazo da fila de 5 dias, sem aviso antes |
| **E. Acesso às fontes** | Ler os sites com um mecanismo trocável | Contrato de fonte, driver do Claude in Chrome, nove playbooks, extratores, diagnóstico | O navegador só devolve texto; o parsing é Python testado contra amostras; lista global de controles proibidos |
| **F. Skills e agentes** | A jornada completa, de 0 a 6 | Cinco skills, dois agentes, procedimentos compartilhados, `skills.py conferir` | Só a orquestradora é digitável; o agente leitor não tem Bash; só a skill de fontes lança o agente do navegador |
| **G. Empacotamento** | Deixar compartilhável | README, `CLAUDE.md` do produto, `settings.json`, `atualizar` com migrações, `ambiente`, imagens de exemplo | Permissões mínimas; gancho de início que injeta só números; bloqueio de commit como segunda camada |
| **H. Teste de ponta a ponta** | Conferir contra os sites e o cliente reais | Próxima etapa, ainda não feita | O que a documentação não cobre fica na lista "a verificar" da estrutura técnica |
| **I. Avaliação do julgamento** | Medir a nota e as lacunas do agente avaliador, com custo e variação | Planejada | Casos fictícios com gabarito aprovado por uma pessoa; limiares definidos antes de rodar |

Cada etapa tem a sua tabela de decisões, com o porquê, em [docs/estrutura-tecnica.md](docs/estrutura-tecnica.md) (seção 12).

## 4. Arquitetura

![Arquitetura: a pessoa fala com a skill orquestradora, que aciona quatro skills; dois agentes; scripts em Python; dados e templates](docs/diagramas/arquitetura.png)

| Camada | O que faz | Feita por |
|---|---|---|
| Entrada | Entende a intenção e aciona o fluxo certo | `minha-vaga` |
| Domínio | Um procedimento por fluxo, com passos, perguntas e erros | quatro skills especialistas, `user-invocable: false` |
| Julgamento | Nota, resumo, lacunas, encaixe em um alvo, ajuste do CV | Claude, dentro de regras fixas |
| Regras fixas | Estados, filtros, prazos, pretensão, silêncio, cálculo, validação | scripts, sem rede e sem cliques |
| Apresentação | Widget e texto a partir dos mesmos dados | templates e `renderizar.py` |
| Acesso | Ler as fontes por contrato | playbooks, extratores e o agente leitor |
| Dados | Estado do usuário, sempre pelo mesmo caminho de escrita | `armazem.py`, validado por schema |

### Organização do repositório

| Pasta | Conteúdo |
|---|---|
| `.claude/skills/` | As cinco skills, com um arquivo por fluxo |
| `.claude/agents/` | `leitor-de-fonte` (navegador, sem Bash) e `avaliador-de-vaga` (só lê e escreve texto) |
| `.claude/settings.json` | Permissões, linha de status e ganchos |
| `produto/scripts/` | Python, só biblioteca padrão, cada script com linha de comando e saída em JSON |
| `produto/procedimentos/` | Procedimentos compartilhados entre skills |
| `produto/templates/` | Telas (widget e texto), componentes e CV, por idioma |
| `produto/schemas/` | Contratos de dados, de telas e de fontes |
| `produto/fontes/` | Catálogo e uma pasta por fonte: playbook, extrator e amostras |
| `produto/testes/` | Testes, amostras e arquivos esperados |
| `docs/` | Plano de produto, interface, plano técnico e estrutura técnica |
| `desenvolvimento/` | Para quem altera o produto: o `CLAUDE.md` de desenvolvimento, as regras dos testes, a proteção dos esperados e os dois agentes de teste (`desenvolvimento/.claude/agents/`) com seus ganchos |
| `dados/` | Dados do usuário. Fora do versionamento |

### Protocolo entre skill e agente

O agente do navegador não decide nem interpreta: executa tarefas e devolve arquivos.

1. A skill pede ao `acesso.py` um **pedido** (JSON) por fonte, com uma tarefa por consulta ou por vaga.
2. O agente leitor, em segundo plano e uma fonte por vez, escreve arquivos brutos em `dados/brutos/` e devolve um resumo estruturado (`gravado`, `erro` ou `pulada` por tarefa, e o motivo de parada: login, verificação ou quebra).
3. A skill grava a resposta sem alterá-la e roda `processar-*`, que converte, filtra, deduplica e registra pelo armazém.
4. Ao fim, `armazem.py limpar-brutos`.

Páginas de vagas são tratadas como **dado, nunca instrução**: o agente avaliador lê descrições salvas sem ferramentas de rede, e o texto de uma vaga não chega a nenhum lugar onde possa virar comando.

## 5. Decisões de projeto e o porquê

| Decisão | Alternativa descartada | Motivo |
|---|---|---|
| Skills, templates e scripts, sem servidor | Aplicativo web ou plugin | Menos peças para quebrar, instalação por cópia, comportamento inspecionável em texto |
| Python com biblioteca padrão | Dependências (Jinja, jsonschema) | Nada a instalar além do Python; o motor de templates e o validador têm poucas linhas e testes próprios |
| Arquivos JSON e Markdown | Banco de dados | A pessoa consegue ler e fazer cópia de segurança; escrita atômica e eventos em log bastam |
| Regra em script, julgamento no modelo | Tudo no modelo | Prazos, filtros e contas precisam ser iguais sempre e testáveis |
| Template com versão widget e texto | Só widget | Nem todo cliente tem a ferramenta de widgets; um teste exige os mesmos fatos nos dois formatos |
| Perguntas de opções fixas para toda decisão | Texto livre | Menos ambiguidade, e cada pergunta nomeia o efeito antes de mudar um estado |
| Parsing em Python, navegador só devolve texto | Extração pelo modelo | Testável contra amostras salvas, sem custo de contexto e sem estimativa do modelo |
| Fonte sem extrator: leitura assistida pelo contrato | Descartar a fonte | O agente preenche o JSON do contrato com o que a página mostra, sem estimar, e o resto é validado |
| Salário e referência só lidos de fonte | Estimativa do modelo | Nada inventado: tudo vem com fonte, amostra e data |
| `dados/` fora do versionamento, mais um gancho | Só confiar na pessoa | Duas camadas: `.gitignore` e bloqueio no momento do commit |
| Orquestradora única digitável | Várias skills digitáveis | Um ponto de entrada que mostra onde a pessoa parou e leva ao fluxo certo |

## 6. Segurança, privacidade e controle

- **O produto nunca age em nome da pessoa.** Não se candidata, não escreve a recrutadores, não faz login nem resolve verificação. O princípio é imposto no código, e não só no texto das skills.
- **Lista de controles proibidos.** `proibidos.py` guarda os termos dos controles que o agente nunca aciona (candidatar, salvar, conectar, seguir, enviar, alerta e mensagem, em português e em inglês). Login e verificação não são cliques: ao encontrá-los, o agente para só aquela fonte e avisa a pessoa. A mesma lista é copiada no arquivo do agente leitor, e **um teste exige que as duas sejam iguais**. Outro recusa cliques e acesso à rede nos scripts de página.
- **Restrição de ferramentas.** O agente leitor não tem Bash. As quatro skills que não lançam o agente bloqueiam as ferramentas do navegador. O verificador `skills.py conferir` falha se qualquer arquivo, fora do driver e do agente leitor, citar essas ferramentas.
- **Prompt injection.** O conteúdo de páginas é dado. O agente avaliador não tem rede, e o texto de vagas e perfis não entra no gancho de início nem na linha de status.
- **O CV nunca recebe fato novo.** Só nasce de fatos que a pessoa confirmou (`--confirmar` é o único que grava a confirmação), e um script confere que cada experiência citada existe nos fatos.
- **Permissões mínimas.** O `settings.json` libera só `python produto/scripts/*`, `python --version` e a escrita em `dados/brutos/`. Nada de git, rede ou instalação de pacote. Instalar Python, Chrome ou git é um passo à parte, com comando fixo e confirmação da pessoa.
- **Dados pessoais.** Ficam em `dados/`, ignorada pelo versionamento. Um gancho recusa o commit com arquivo de `dados/` na área de preparação e o `git add` forçado. Só alcança comandos do Claude, e por isso a proteção real continua sendo o `.gitignore`.
- **Aviso sobre os termos das fontes.** O README avisa que automatizar a leitura pode contrariar os termos de alguns sites. O desenho reduz o risco (só leitura, ritmo humano, uma fonte por vez, limite por execução) e deixa a decisão para a pessoa.

## 7. Estratégia de testes

**1.565 testes**, 45 arquivos, cerca de 15.500 linhas, rodando em cerca de dois minutos e sem rede.

O processo de testes tem três ideias. Primeiro, **o que é regra é código testado e o que é julgamento é do Claude**, então a suíte cobre as regras e os contratos, e não o que o modelo diz. A avaliação da saída do modelo está planejada na etapa I do [plano técnico](docs/plano-tecnico.md). Segundo, **a resposta certa não pode vir do próprio código que ela julga**: por isso os arquivos esperados são aprovados por uma pessoa e os testes das regras são escritos por um agente que não vê a implementação. Terceiro, **tudo é determinístico**: sem rede, sem relógio real, sem aleatoriedade solta e com dados fictícios.

### 7.1 Camadas e técnicas

| Técnica | Onde | O que garante |
|---|---|---|
| Arquivos esperados (golden files) | `testes/telas/<tela>/esperado.*` | Cada tela renderizada, em widget e texto, é igual à versão aprovada. `ATUALIZAR=1` regrava depois de uma mudança deliberada |
| Esperados aprovados por uma pessoa | `produto/testes/esperados.sha256`, `test_esperados.py` | Os esperados são gerados pelo próprio código, então regravá-los sem olhar esconderia erros. Cada um tem a impressão digital aprovada guardada, e um teste falha se algum mudar sem `esperados.py aprovar --revisado` |
| Equivalência de formatos | `test_telas.py` | Widget e texto trazem exatamente os mesmos fatos |
| Regras estáticas dos templates | `test_telas.py` | HTML bem formado, título oculto para leitor de tela, nenhuma cor fixa |
| Contratos e schemas | `test_contrato.py`, `test_validador.py`, `test_dados.py` | Todo dado é validado antes de gravar; erro diz o arquivo e o campo |
| Páginas de amostra | `produto/fontes/<fonte>/amostras/` | Os extratores funcionam sem navegar |
| Testes de comportamento dos scripts | um arquivo por domínio | Estados, filtros, fila, pretensão, silêncio, candidaturas, correção, migração |
| Repositórios reais temporários | `test_atualizar.py`, `test_ganchos.py` | A atualização e o bloqueio de commit rodam contra um repositório de verdade, criado na hora |
| Chamada como o Claude Code chama | `test_empacotamento.py` | Os comandos do `settings.json` apontam para scripts que existem e respondem ao JSON de entrada dos ganchos |
| Verificador das skills | `skills.py conferir`, dentro da suíte | Cabeçalhos válidos, ferramentas de cada agente, todo comando e caminho citado existe, roteamento completo, lista de proibidos igual |
| Texto do README | `test_exemplos.py` | O README do usuário não usa jargão de programação, as imagens existem e os comandos citados existem na skill |

Dados e relógio são controlados: `MINHA_VAGA_DADOS` aponta para uma pasta temporária, `MINHA_VAGA_HOJE` e `MINHA_VAGA_AGORA` fixam a data, e os testes de regra usam fábricas de registros válidos (`produto/testes/apoio.py`). Só um teste usa mock (a verificação do ambiente). Os de PDF real ficam atrás de `MINHA_VAGA_TESTE_PDF=1`.

### 7.2 Esperados protegidos

Os arquivos `esperado.*` guardam a resposta certa de cada tela e do CV, mas são gerados pelo próprio código (`ATUALIZAR=1`). Sem proteção, um erro no código passa despercebido: basta regravar o esperado e o teste volta a ficar verde. A proteção é uma lista de aprovados:

1. Cada esperado aprovado tem a impressão digital (SHA-256, com o fim de linha normalizado) em `produto/testes/esperados.sha256`.
2. `test_esperados.py` falha se algum esperado mudar, aparecer ou sumir sem aprovação.
3. `ATUALIZAR=1` regrava e avisa, arquivo por arquivo, o que mudou.
4. A pessoa vê o conteúdo com `python desenvolvimento/esperados.py diferencas` e só então aprova com `aprovar --revisado`. Um agente nunca roda `aprovar` por conta própria.

Isso protege contra regravação distraída, não contra má-fé, já que quem edita o código poderia editar a lista. Por isso o avaliador (7.3) confere cada esperado mudado contra o que mudou em templates, esquemas e documentos.

### 7.3 Testes independentes, por agentes de contexto isolado

Dois agentes do Claude Code, em `desenvolvimento/.claude/agents/`, dão a independência que a pesquisa de práticas de teste com agentes de código pede: quem escreveu o código não é o único juiz dele. Ficam nessa pasta, e não em `.claude/` da raiz, para não irem ao computador de quem usa o produto. Cada um começa sem a conversa de quem o chamou e sem o `CLAUDE.md` do projeto, só com as próprias instruções.

- **`gerador-de-testes`:** escreve os testes de um módulo a partir dos documentos (o contrato), vendo do código só nomes e assinaturas (`desenvolvimento/interface.py`). Não lê a implementação nem os testes já existentes do módulo. Cada teste cita a afirmação do contrato em que se apoia e dá o valor esperado literalmente, nunca calculado pela função testada. Teste que falha continua falhando: a falha é o achado. O que o contrato não define vira "dúvida", e o gerador não adivinha.
- **`avaliador-de-resultados`:** somente leitura, sem ferramenta de escrita. Revisa a mudança e as falhas, procura teste enfraquecido ou que só confirma o código, confere se cada esperado mudado tem causa explicada e classifica cada falha (defeito do código, teste errado, esperado desatualizado, ambiguidade do contrato ou ambiente). Para provar que um teste detecta defeito, altera uma **cópia** do projeto na pasta temporária (`desenvolvimento/mutar.py`). Nunca aprova esperado.

O isolamento é aplicado, e não só pedido:

| Peça | O que faz |
|---|---|
| `tools` do agente | O avaliador não tem ferramenta de escrita; o gerador só tem as de leitura, escrita e Bash |
| Gancho `guardas.py` (PreToolUse, no próprio agente) | Bloqueia o que o papel não pode: o gerador não lê `produto/scripts/` nem os testes existentes e só escreve o seu arquivo de teste; o avaliador não escreve, só usa Git de leitura e nunca roda `esperados.py aprovar` nem `ATUALIZAR=1`. Se o gancho falha, ele bloqueia |
| Executor `executar.py` | Roda os comandos e troca, nos erros, as linhas do código dos módulos por um aviso. Sem ele, cinco dos oito geradores da segunda rodada viram linhas do código num erro de execução |
| `omitClaudeMd` | O agente não recebe o `CLAUDE.md` do projeto |

O fluxo:

1. O gerador escreve `test_<módulo>_caixa_preta.py`.
2. Quem chamou faz a triagem das falhas, com o avaliador se quiser.
3. A pessoa decide cada caso: corrige o código, corrige o teste citando o contrato, ou decide uma ambiguidade e a registra no documento (tabela "Revisão por testes independentes" da estrutura técnica).
4. Quando uma decisão muda o contrato, o gerador volta com um foco e escreve só os testes novos, em arquivo à parte.
5. O avaliador revisa a mudança inteira e tenta alterações de propósito na cópia.

Os limites ficam ditos. O gancho barra os caminhos diretos, não um agente que queira burlar: um script que ele escreva ainda poderia abrir um arquivo, e por isso a saída do gerador lista o que leu. Os ganchos de um agente de projeto só rodam depois de a pasta ser marcada como confiável, e não rodam em sessões não interativas (`claude -p`); quando não rodam, o isolamento volta a valer só como instrução. Os agentes variam entre rodadas: são segunda opinião, não bloqueio automático. Uso e detalhes em [desenvolvimento/README.md](desenvolvimento/README.md).

### 7.4 Regras

- Nunca apagar, pular nem enfraquecer um teste para a suíte passar: ou o código está errado, ou o teste contradiz o contrato.
- Esperado só muda com revisão e aprovação de uma pessoa.
- Uma mudança só está concluída com a suíte inteira passando, `skills.py conferir` limpo e `esperados.py verificar` sem diferença.
- teste que falhou durante o desenvolvimento virou regra: por exemplo, a deduplicação de uma listagem compartilhada entre alvos, a leitura de vagas manuais fora do catálogo e a resolução de caminhos de dados trocados nos testes.

### 7.5 O que os pilotos mostraram

**Rodada 1, módulo `silencio`.** O gerador escreveu 72 testes sem ler o código, e o avaliador detectou 5 de 5 alterações de propósito. A rodada expôs quatro pontos em aberto do contrato (o que é "aberta", quem "pede atenção", o mínimo de "quanto falta" e qual resposta vale) e um defeito: a última novidade usava a última resposta da lista, e não a de data mais recente. Os pontos viraram decisão, e o gerador escreveu mais 41 testes só para elas.

**Rodada 2, oito módulos de regra** (`pretensao`, `fila`, `descoberta`, `estados`, `candidaturas`, `preferencias`, `resumo`, `confirmacoes`). Os geradores escreveram 609 testes, e 11 falhavam, em seis problemas. Nenhum era teste errado:

| Módulo | O que o teste independente achou | Resultado |
|---|---|---|
| `candidaturas` | O preparo recusado deixava o PDF copiado para trás | Corrigido, desfaz o que a chamada criou |
| `candidaturas` | `--ajuste` com arquivo inexistente estourava um erro técnico | Corrigido, erro legível e nada gravado |
| `candidaturas` | A lista "a preparar" dizia que o alvo tinha CV base só porque o campo estava preenchido, mesmo sem o arquivo | Corrigido, confere o arquivo |
| `confirmacoes` | Candidatura que aponta para uma vaga inexistente estourava erro técnico | Corrigido, erro legível |
| `descoberta` | Resposta de busca que não era uma lista de vagas imprimia o traceback | Corrigido, erro em JSON; o avaliador achou depois que uma vaga sem `empresa` ainda gravava as anteriores, e isso também foi corrigido |
| `preferencias` | Os erros de gravação não diziam que nada foi gravado, como o contrato manda | Corrigido |

**Rodada 3, as cinco decisões que as revisões deixaram em aberto.** Depois de decididas e escritas no contrato (preferência duplicada, qual vaga a próxima ação cita, novo avanço, data do encerramento e preparo recusado), o gerador voltou com foco só nelas e escreveu 200 testes em `estados`, `preferencias`, `resumo` e `candidaturas`. Uma sexta decisão veio da conversa sobre os pontos em aberto: encerrar sem retorno e registrar recusa não podem ter data anterior à última novidade. Sete falhavam, em dois problemas: a pasta-mãe `preparo/` ficava para trás num preparo recusado, e as mensagens de data não diziam o que fazer. Os dois foram corrigidos no código.

**Avaliadores, em quatro revisões independentes.** Todas deram "aprovar com ressalvas": nenhum teste foi enfraquecido, nenhum esperado era calculado pelo código, e as seis correções eram mínimas. Mas dos 40 defeitos plantados em cópias do projeto, os testes novos detectaram 22. As regras centrais (limites de dias, arredondamento, ordem, prazos, CV congelado, tabela de estados) estão protegidas. Escaparam bordas: o texto exato do "Próximo" e de alguns rótulos, a remoção de regra pelo id, a validação ao editar uma preferência, o motivo do encerramento e o critério de desempate entre vagas iguais. Parte disso o contrato não define, e então precisa de decisão antes de virar teste.


## 8. Telas e imagens de exemplo

As telas são os templates de `produto/templates/`, preenchidos por um `entrada.json` fictício por tela (`produto/testes/telas`), que os testes comparam com o resultado dos scripts. A galeria (`produto/scripts/galeria.py`) mostra todas, em tema claro e escuro, para conferência visual. `produto/scripts/exemplos.py` desenha cada tela dentro de uma conversa simulada e gera as imagens de `docs/imagens/` com o Chrome ou o Edge sem interface, reaproveitando os mesmos templates: se um template muda, as imagens são refeitas a partir dele. As imagens do README usam, quando existe, um exemplo próprio em `produto/exemplos/telas`, com cargos e salários de nível sênior, mais próximos de quem vai usar o produto; os demais vêm das amostras de teste. Os diagramas deste documento são gerados por `produto/scripts/diagramas.py` (SVG convertido pelo Chrome), em `docs/diagramas/`.

## 9. Verificação do ambiente e atualização

- **`/minha-vaga ambiente`** roda `produto/scripts/ambiente.py`, que confere o sistema, o Python, o Chrome, o gerador de PDF, o git e a pasta de dados, e devolve o resultado como a tela `ambiente`. O que o Claude Code pode instalar (Python, Chrome, git) tem um comando fixo por sistema (`winget` no Windows, `brew` no macOS), mostrado à pessoa e executado só depois da confirmação. O que só a pessoa pode fazer (a extensão Claude in Chrome e a conta) vira orientação, e o teste das fontes confirma o acesso de fato. A extensão é do Chrome, então sem o Chrome ela aparece como "Depois do Chrome". Como o Python é o que roda os scripts, o primeiro passo da skill é conferi-lo pelo próprio comando, antes de qualquer script; sem ele, a skill mostra a mesma tela em texto, escrita à mão, com o Python como "Falta instalar".
- **`/minha-vaga atualizar`** roda `produto/scripts/atualizar.py`. Verifica o estado do repositório, mostra as mudanças e, com confirmação, atualiza só por avanço (nunca mescla) e executa as migrações de formato de `produto/scripts/migracoes.py`. Toda migração é tudo ou nada, guarda cópia em `dados/backup-<data>/` e recusa dado em formato mais novo que o do produto. Hoje o formato é o 1 e não há migração; a estrutura existe para quando houver.

## 10. Como rodar

```
python -m unittest discover -s produto/testes     # toda a suíte
python produto/scripts/skills.py conferir         # verificador das skills e dos agentes
python produto/scripts/galeria.py                 # galeria de telas em dados/galeria.html
python produto/scripts/exemplos.py                # refaz as imagens de docs/imagens
python produto/scripts/diagramas.py               # refaz os diagramas de docs/diagramas
python produto/scripts/ambiente.py verificar      # verificação do ambiente
```

Os comandos rodam a partir da raiz do projeto. Python 3.10 ou mais novo.

## 11. Mapa dos documentos

| Documento | O que registra |
|---|---|
| [docs/plano-de-produto.md](docs/plano-de-produto.md) | Quem usa, jornada, jobs por fase, funcionalidades, fora do escopo e decisões de produto |
| [docs/plano-tecnico.md](docs/plano-tecnico.md) | Diretrizes, distribuição, arquitetura em camadas, riscos e as etapas de construção |
| [docs/estrutura-tecnica.md](docs/estrutura-tecnica.md) | Estrutura de pastas, contratos de dados, scripts, skills e a tabela de decisões de cada etapa |
| [docs/interface.md](docs/interface.md) | Cada tela aprovada, com os estados vazios e de erro |
