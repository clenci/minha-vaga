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
| `desenvolvimento/` | Para quem altera o produto: regras dos testes, proteção dos esperados e os dois agentes isolados |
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

**724 testes**, 34 arquivos, cerca de 6.400 linhas, rodando em menos de um minuto e sem rede. As técnicas:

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

### Agentes de contexto isolado

Dois agentes, em `desenvolvimento/` (fora de `.claude/`, para não irem ao computador do usuário), dão a independência que a pesquisa de práticas de teste com agentes de código pede: quem escreveu o código não é o único juiz dele.

- **Gerador de testes:** escreve os testes de um módulo a partir dos documentos (o contrato), vendo do código só nomes e assinaturas (`desenvolvimento/interface.py`). Não lê a implementação nem os testes já existentes do módulo. Cada teste cita a afirmação do contrato em que se apoia, e teste que falha continua falhando: a falha é o achado.
- **Avaliador de resultados:** somente leitura. Revisa a mudança e as falhas, procura teste enfraquecido ou que só confirma o código, confere se cada esperado mudado tem causa explicada e classifica cada falha (defeito do código, teste errado, esperado desatualizado, ambiguidade do contrato ou ambiente). Pode alterar uma cópia temporária do projeto para provar que um teste detecta defeito. Nunca aprova esperado.

O limite é dito com franqueza no roteiro: o isolamento é por instrução, não por permissão, e os agentes variam entre rodadas. Eles são segunda opinião, não bloqueio automático. Roteiros e fluxo em [desenvolvimento/README.md](desenvolvimento/README.md).

Teste que falhou durante o desenvolvimento virou regra: por exemplo, a deduplicação de uma listagem compartilhada entre alvos, a leitura de vagas manuais fora do catálogo e a resolução de caminhos de dados trocados nos testes.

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
