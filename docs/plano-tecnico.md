# minha-vaga: plano técnico

Decisões técnicas e etapas de construção da primeira versão. Parte do [plano de produto](plano-de-produto.md), que define o que o produto faz (jornada, jobs e funcionalidades, citadas aqui pelos mesmos números). Este documento define **como será construído**, em nível de desenho. Ainda não há implementação.

## 1. Diretrizes de partida

1. **Pouca variação na apresentação.** A maioria do que o usuário lê sai de templates, para variar o mínimo possível.
2. **Sistema todo baseado em skills, templates e scripts.** Uma skill orquestradora, a única que o usuário digita (`/minha-vaga`), e quatro especialistas por domínio, acionadas por ela ou por frases em texto natural. Sem servidor, sem aplicativo à parte.
3. **Instalação por clone.** O usuário clona o repositório e começa a usar, sem instalar marketplace nem plugin.
4. **Acesso às fontes por um único mecanismo, o Claude in Chrome, centralizado e trocável.** Se ele parar de funcionar ou for substituído, a troca deve ser fácil.
5. **Aproveitar os recursos do Claude Code e do cliente** para uma boa experiência.

## 2. Distribuição

O Claude Code lê `CLAUDE.md`, `.claude/skills`, `.claude/commands`, `.claude/agents` e `.claude/settings.json` da pasta do projeto. Por isso o clone funciona sem plugin.

- **Forma padrão: clone.** Não exige conta no GitHub. A atualização é um `git pull` mais as migrações de formato, executados pelo argumento `atualizar` da skill `minha-vaga`.
- **Regra que torna a atualização limpa:** o usuário nunca edita arquivo rastreado pelo git. Toda personalização vive em `dados/`.
- **Dados pessoais ficam em `dados/`, ignorada pelo git.** Há um script que bloqueia o commit se qualquer arquivo de `dados/` estiver na área de preparação.
- **Template do GitHub:** opção para quem quiser backup privado na própria conta. Não é o caminho padrão.
- **Plugin:** possibilidade futura, se houver demanda. A estrutura de skills é a mesma, então migrar é barato.

**Pré-requisitos que o clone não traz** (o README deve listá-los):
- Claude Code;
- extensão Claude in Chrome (versão 1.0.36 ou mais nova) e Chrome logado nas fontes. Exige plano direto da Anthropic (Pro, Max, Team ou Enterprise) e login com `/login`: não funciona com chave de API, Bedrock, Google Cloud ou Foundry, nem no WSL. No Windows, o Claude Code precisa rodar nativo. Ativa-se com `claude --chrome` ou `/chrome`, e o `settings.json` do projeto não consegue ativá-lo;
- aceitar a confiança na pasta ao abri-la, porque as permissões `allow` e a linha de status só valem depois disso;
- Python 3.10 ou mais novo, incluindo como instalá-lo no Windows;
- para os widgets, um cliente que tenha a ferramenta de widgets (seção 6).

**Risco de dados pessoais no repositório.** Para terceiros é baixo: quem clona não consegue gravar no repositório original. Os pontos reais são:
- o autor, que tem permissão de escrita e deve usar o produto em uma pasta separada da de desenvolvimento;
- forks, que de repositório público são sempre públicos;
- falhas do `.gitignore` (arquivo já rastreado antes, ou `git add -f`).

## 3. Arquitetura em camadas

| Camada | Responsabilidade | Feita por |
|---|---|---|
| Entrada | A skill `minha-vaga` entende a intenção e aciona a skill do domínio, que dispara o procedimento de cada fase | skills |
| Julgamento | Nota, resumo, lacunas, encaixe em um alvo, rascunho do CV | Claude, dentro de regras fixas |
| Regra fixa | Pretensão, fila, expiração, regra de silêncio, duplicidade, resumo | scripts |
| Apresentação | Tudo o que o usuário lê | templates preenchidos por script |
| Dados | Estado do usuário | arquivos em `dados/` |
| Acesso a fontes | Navegar e extrair | contrato + driver + playbooks (seção 4) |

**Princípio:** o que pode ser script, é script. O Claude produz dados estruturados (por exemplo, a avaliação de uma vaga em JSON validado por schema) e um script os insere no template. O usuário nunca vê texto livre onde existe template.

## 4. Acesso às fontes

Três peças separadas:

1. **Contrato.** Cinco operações, com entrada e saída em JSON validado por schema: buscar vagas, ler uma vaga, ler o perfil do LinkedIn, consultar a referência salarial e verificar o estado da sessão da fonte. Nenhuma skill fala com o navegador diretamente, só com o contrato, e só a skill `minha-vaga-fontes` aciona o agente leitor.
2. **Driver.** O único arquivo que traduz ações abstratas (abrir endereço, esperar, rolar, extrair) nas ferramentas do navegador. O padrão é o Claude in Chrome. Trocar de mecanismo é escrever outro driver e mudar uma linha da configuração. Candidatos futuros: o navegador embutido do app desktop ou um navegador automatizado.
3. **Playbook por fonte.** O passo a passo de cada site em ações abstratas, mais os extratores. A fragilidade fica isolada aqui: quando um site muda, só o playbook dele muda.

**Regras de desenho:**

- **Um agente leitor único** tem acesso ao navegador. A restrição de ferramentas vale para o agente. Para a sessão principal, a garantia vem do `disallowed-tools` das skills ativas e de convenção.
- **Não existe clique livre.** A ação `revelar` clica só em controles de leitura declarados no playbook ("ver mais", painel de detalhe, próxima página), com uma lista global de proibidos (candidatar, salvar, conectar, seguir, enviar). O Claude in Chrome não tem barreira técnica contra cliques, então a proteção S.1 vem do contrato, de testes automáticos e da disciplina do agente. Detalhes na [estrutura técnica](estrutura-tecnica.md).
- **Estados padronizados por fonte:** `ok`, `login_necessario`, `verificacao`, `quebrada`. O produto para só aquela fonte, avisa e segue com as outras. Nunca faz login.
- **Uma fonte logada por vez,** ritmo humano e limite de vagas por execução.
- **Economia de contexto:** a descrição lida vai direto para arquivo, e o agente devolve só metadados.
- **Diagnóstico de fontes** (argumento `fontes`): testa cada fonte ativa com uma sondagem leve, mostra qual playbook quebrou e o que a pessoa precisa fazer para destravar a fonte.
- **Duplicidade entre fontes** é reconhecida por empresa e título, porque os ids não coincidem.

## 5. Dados

Arquivos legíveis em `dados/`, e não um banco de dados:

- `config`: idioma, fontes ativas, prazo de expiração, período de publicação, piso e alvo salarial gerais, driver de acesso;
- `alvos/`: um por alvo, com cargos, formatos, regimes, preferências, referência salarial e CV base;
- `fatos`: os fatos da carreira confirmados;
- `vagas/`: um arquivo por vaga, com estado e descrição completa;
- `candidaturas/`: um registro por candidatura, com o CV congelado;
- `preferencias`: regras globais;
- `fontes-estado`: resultado do último teste de cada fonte;
- `eventos`: log só de acréscimo, base da salvaguarda S.2 e do resumo de retomada.

O resumo de retomada é calculado por script a partir desses arquivos, e não "lembrado" pelo Claude. Cada arquivo leva um número de versão do formato, e o `atualizar` roda migrações quando o formato mudar. Os contratos detalhados estão na [estrutura técnica](estrutura-tecnica.md).

## 6. Interface

### Templates

Tudo o que o usuário lê sai de um template: resumo de retomada, lote de vagas, meus alvos, fontes, ficha do CV, pretensão, painel de candidaturas, mensagens de bloqueio de fonte e confirmações de registro. O desenho de cada tela está em [interface](interface.md). Os templates ficam por idioma (`templates/pt-BR/` e equivalentes). O idioma padrão é pt-BR, e outros idiomas entram como traduções dos templates.

### Widgets

O painel é um **widget exibido dentro da conversa**, e não um arquivo a abrir no navegador. O script monta o HTML a partir do template e dos dados, e a skill o entrega à ferramenta de widgets do cliente.

**Restrições a respeitar:**

1. **Depende do cliente.** A ferramenta de widgets existe no app desktop. Em outros clientes, a disponibilidade deve ser verificada. Por isso **todo template tem duas versões, widget e texto**, e a skill usa o texto quando a ferramenta não está disponível.
2. **O widget só exibe.** No máximo tem botões que colocam um texto (por exemplo, `/minha-vaga avaliar`) na caixa de mensagem do usuário, para ele enviar. Não grava nada.
3. **Decisão e seleção ficam em perguntas com opções fixas,** que aceitam até 4 opções por pergunta. Por isso o lote de vagas tem 4 vagas. A escolha de fontes (são 9 no catálogo) usa três perguntas de múltipla escolha, uma por bloco de três, depois de a tela mostrar o que está ativo.
4. **O Claude escreve o HTML na chamada.** Isso custa tokens e abre pequena chance de variação. Mitigação: widgets compactos, poucos pontos variáveis e instrução de copiar a saída do script sem alterar.
5. **O tema vem do cliente.** Modo claro e escuro são automáticos, desde que o template use as variáveis de cor do cliente.
6. **Os widgets seguem uma biblioteca comum** (cartão de métrica, selo de situação, tabela, régua), para o visual ficar consistente.

### Telas candidatas a widget

| Tela | Formato | Observação |
|---|---|---|
| Resumo de retomada e painel de candidaturas | Widget | Cartões de métrica, próxima ação e tabela com selos de situação |
| Lote de vagas (nota, fatores, lacunas) | Widget para ler, pergunta para decidir | Lote de 4 |
| Pretensão salarial | Widget em régua | Piso, alvo e equivalente CLT e PJ; sem gradiente de cores |
| Fontes e diagnóstico | Widget para ver, perguntas para alterar | As 9 fontes sempre visíveis, em três grupos, com situação, login exigido e estado do teste (ok, login necessário, verificação, quebrada, não testada) |
| Meus alvos | Widget | Piso e prazos no topo, e um cartão por alvo: cargos, formatos, regimes, preferências, exclusões e alvo salarial |
| Referência salarial | Widget | Uma barra por cargo, em escala comum, com fonte, amostra e data |
| Linha de status | Texto | Visível no rodapé do terminal, e não no aplicativo para computador: "N a decidir · M candidaturas abertas · última busca há X dias" |

### Outros recursos de experiência

- **Perguntas com opções fixas** para as decisões (candidatar ou descartar, e o motivo do descarte).
- **Gancho de início de sessão** que injeta o resumo de retomada no contexto do Claude. O gancho **não mostra nada ao usuário**: no terminal, o que ele vê sozinho é a linha de status; no aplicativo, nada aparece sozinho, e o painel surge ao digitar `/minha-vaga` ou perguntar "onde parei?".
- **Linha de status** com o estado da fila.
- **Lista de tarefas visível** durante a captura, para o usuário ver o avanço.
- **Aviso automático** quando a busca em segundo plano termina.

## 7. Skills e uso

Detalhe na [estrutura técnica](estrutura-tecnica.md), seção 7. O critério de divisão é domínio mais restrição de ferramentas e contexto.

| Skill | Domínio | Quem a aciona |
|---|---|---|
| `minha-vaga` | Orquestração: retomar, roteamento, atualizar | O usuário (`/minha-vaga` ou frase natural) |
| `minha-vaga-alvos` | Alvos, fatos, CV base, pretensão, preferências e ajustes | A orquestradora, ou frase natural |
| `minha-vaga-fontes` | Catálogo, seleção, diagnóstico e acesso às fontes | A orquestradora, a triagem e os alvos, ou frase natural |
| `minha-vaga-triagem` | Buscar, avaliar e decidir vagas | A orquestradora, ou frase natural |
| `minha-vaga-candidaturas` | Preparar, enviar e acompanhar | A orquestradora, ou frase natural |

Dois agentes isolados: `leitor-de-fonte` (único com o navegador) e `avaliador-de-vaga` (lê descrições salvas, sem navegador).

**Argumentos da `minha-vaga`:** nenhum (retomar), `alvos`, `buscar`, `avaliar`, `preparar <vaga>`, `candidaturas`, `fontes`, `ajustes` e `atualizar`. Cada um também dispara por frases em português, como "tenho vagas para decidir?" ou "enviei a da Empresa A".

**Segurança:** com o disparo por frase natural, nenhuma skill usa `disable-model-invocation`. A proteção fica dentro dos procedimentos: confirmação antes de apagar, encerrar ou mudar estado, e nada externo é feito sem o usuário.

## 8. Runtime, PDF e plataformas

- **Python 3.10 ou mais novo, só com a biblioteca padrão.** Um único runtime para todos os scripts.
- **Extratores em JavaScript,** guardados como texto nos playbooks e executados pelo navegador, e não pelo Python.
- **PDF pelo Chrome sem interface.** O Chrome já é pré-requisito, então não há dependência nova, e funciona em Windows, Mac e Linux. O gerador conta as páginas, e o template segue as regras de PDF legível por sistemas de triagem de CV.
- **A pretensão é script puro,** sem o Claude no meio.

## 9. Segurança, privacidade e testes

- **Salvaguardas por construção:** cliques só em controles de leitura declarados, com lista de proibidos; restrição de ferramentas do agente leitor; e `dados/` fora do git.
- **Privacidade:** o produto não envia dados a ninguém além do que o Claude e as fontes já recebem. O README deve dizer isso com clareza.
- **Testes:** páginas de fonte salvas como amostra para testar os extratores sem navegar; comparação dos templates renderizados com versões esperadas; validação de todo JSON por schema antes de gravar.

## 10. Riscos técnicos

1. **Fragilidade das fontes:** os sites mudam sem aviso. Mitigação: playbooks isolados, diagnóstico de fontes e testes com páginas salvas.
2. **Dependência do Claude in Chrome:** é uma extensão com pré-requisitos próprios. Mitigação: driver trocável.
3. **Termos de uso das fontes:** automatizar a leitura de alguns sites, o LinkedIn em especial, pode contrariar os termos e levar a restrição da conta. O desenho reduz o risco (só leitura, ritmo humano, uma fonte por vez, limite por execução), mas não o elimina. O README deve avisar isso com clareza, e a decisão de usar é do usuário.
4. **Contexto e custo em buscas grandes:** mitigados pelo limite por execução e pela gravação direta em arquivo.
5. **Widgets indisponíveis em alguns clientes:** mitigado pela versão em texto de todo template.
6. **Dependência de comportamento não documentado:** o uso do navegador por subagentes em segundo plano e a execução de JavaScript na página funcionam na prática, mas a documentação oficial não os cobre. Mitigação: o diagnóstico de fontes testa os dois.
7. **Pré-requisitos do Claude in Chrome:** plano direto da Anthropic, sem WSL, e a ativação não pode ser feita pelo projeto. Mitigação: README claro e driver trocável.
8. **Julgamento do modelo sem medição:** a suíte cobre regras e contratos, e não o que o modelo responde. Nota e lacunas podem mudar entre rodadas e entre modelos sem que nada falhe. Mitigação: a avaliação da etapa I.

## 11. Decisões registradas

| Tema | Decisão |
|---|---|
| Instalação | Clone puro; `dados/` ignorada pelo git; `atualizar` (argumento da `minha-vaga`) = `git pull` mais migrações |
| Template do GitHub | Opcional, só para quem quiser backup privado |
| Runtime | Python 3.10 ou mais novo, biblioteca padrão |
| Idioma das instruções internas | Português, com templates por idioma já preparados |
| Painel | Widget dentro da conversa, com versão em texto como contingência |
| Acesso às fontes | Contrato + driver + playbooks; Claude in Chrome como driver padrão |
| Dados | Arquivos legíveis em `dados/`, e não um banco |
| Decisão do usuário | Perguntas com opções fixas; lote de 4 vagas |
| Skills | Cinco skills por domínio e dois agentes. Só a `minha-vaga` é digitável; as demais respondem a frases |
| Unidade de busca | Alvo, no lugar de perfil |
| Fontes | Catálogo de 9 sempre visível; LinkedIn desativável; escolha por três perguntas de três opções |
| Referência salarial | Quinta operação do contrato, lida da fonte, sem estimativa |
| DOCX | O produto não cria leitor; usa a skill de documentos Word que já vem com o Claude |
| Cliques nas fontes | Ação `revelar`, só em controles de leitura declarados, com lista global de proibidos |
| Subagentes e navegador | Confirmado pela prática; o diagnóstico de fontes testa o acesso |
| Dados de cada vaga | Dois arquivos: JSON com o estado e Markdown com a descrição |
| Validação | Validador mínimo próprio, sem biblioteca externa |
| Resumo ao abrir a sessão | Linha de status no terminal e painel por `/minha-vaga` ou "onde parei?" (o gancho não mostra mensagem ao usuário, e o aplicativo não desenha a linha de status) |

## 12. Etapas de construção

| Etapa | O que acontece | Resultado |
|---|---|---|
| **A. Estrutura técnica** (concluída) | Pastas, convenções, configuração, contratos de dados e contrato de fontes | [Estrutura técnica](estrutura-tecnica.md) |
| **B. Interface visual** (concluída) | Refinar com o usuário cada tela (detalhes abaixo) | [Interface](interface.md): catálogo de telas aprovado. A conferência no modo escuro fica para a etapa C |
| **C. Templates e renderização** (concluída) | Versões finais em widget e texto, e os scripts que as montam | Motor, validador, renderizador, componentes, galeria, os templates das 13 telas (conferidos em claro e escuro) e o CV em coluna única, em português e inglês, com geração de PDF |
| **D. Regras fixas** (concluída) | Scripts de pretensão, fila, expiração, regra de silêncio, duplicidade e resumo | Núcleo testado: armazém com validação, estados e correção, descoberta e filtro, pretensão, fila, candidaturas, silêncio, retomada e os montadores das telas. Detalhes na [estrutura técnica](estrutura-tecnica.md), seção 9 |
| **E. Acesso a fontes** (concluída) | Contrato, driver Claude in Chrome, playbook do LinkedIn, depois as demais fontes e o diagnóstico. O acesso por subagente, o JavaScript na página e a leitura das fontes já funcionam nas skills atuais, então a etapa é de adaptação ao contrato | Contrato validado, captura e filtro ligados, driver, nove playbooks (extratores de LinkedIn, Michael Page e Indeed) e diagnóstico. Detalhes na [estrutura técnica](estrutura-tecnica.md), seção 6.7. A conferência contra os sites vivos fica para a etapa H |
| **F. Skills e agentes** (concluída) | As cinco skills e os dois agentes, com um procedimento por fluxo, de 0 a 6. Fatias: F1 base (procedimentos compartilhados, agentes e o verificador `skills.py`, concluída), F2 fontes e triagem (concluída), F3 orquestradora e candidaturas (concluída), F4 alvos (concluída) | Jornada completa |
| **G. Empacotamento** (concluída) | README para quem não é técnico, com imagens das telas, e README técnico; verificação do ambiente com instalação do que o Claude Code pode instalar; `atualizar`; gancho de início, linha de status e bloqueio de commit | Pronto para compartilhar. Detalhes na [estrutura técnica](estrutura-tecnica.md), seções 7.6 e 12. O comportamento real dos ganchos, da linha de status e das permissões fica para a etapa H |
| **H. Teste de ponta a ponta** | Dados fictícios e depois o autor como primeiro usuário | Ajustes finais |
| **I. Avaliação do julgamento** | Medir a saída do agente `avaliador-de-vaga`, com custo e variação (detalhes abaixo) | Comando que roda a avaliação e relatório comparando pelo menos dois modelos |

### Etapa B: interface visual

Vem depois da A porque os widgets dependem dos contratos de dados, e antes da C porque os templates só são escritos quando o desenho for aprovado. Inclui:

- inventário de todas as telas, com a decisão de widget ou texto para cada uma;
- um exemplo de cada tela com dados fictícios, para aprovar ou corrigir;
- os estados que não são o caso feliz: tela vazia, erro, fonte bloqueada, nenhuma vaga nova;
- verificação em modo escuro e a versão em texto de cada widget;
- a biblioteca de componentes compartilhados (cartão, selo, tabela, régua);
- o desenho da escolha de fontes, dado o limite de opções das perguntas (resolvido: três perguntas de três opções).

O resultado, com todas as telas aprovadas, está em [interface](interface.md).

### Etapa I: avaliação do julgamento

Mede a qualidade, a variação e o custo das avaliações do agente `avaliador-de-vaga`.

- **Casos:** vagas e perfis fictícios, com a nota e as lacunas esperadas aprovadas por uma pessoa.
- **Critérios e limiares:** definidos antes da primeira rodada.
- **Conferências:** lacuna inventada e instrução plantada na descrição.
- **Variação:** várias rodadas do mesmo caso.
- **Custo:** tokens e tempo por vaga avaliada, comparados entre modelos.
- **Pronto quando:** um comando roda a avaliação, há um relatório com pelo menos dois modelos, o registro está nos documentos e a suíte continua passando.

O desenho (quantidade de casos e rodadas, modelos, forma de conferência, limiares e modo de execução) é decidido no início da etapa.

## 13. A verificar antes de implementar

- Disponibilidade da ferramenta de widgets em cada cliente suportado.
- A sintaxe exata da regra de permissão para rodar scripts Python, o formato completo do gancho de início de sessão, o comando da linha de status no Windows, os nomes dos campos de skill para esconder da lista e isolar contexto, e quais fontes atendem a referência salarial (lista completa na [estrutura técnica](estrutura-tecnica.md)).
