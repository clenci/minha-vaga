# minha-vaga: plano de produto

Plano de produto da primeira versão. Descreve **quem usa, por que usa, por quais fases passa e o que o produto faz**. Não descreve implementação.

## 1. Quem usa

Um profissional experiente que está em processo de recolocação. Ele perdeu ou deixou o emprego e busca outro.

- Busca por semanas ou meses, de forma intermitente.
- Tem pouco tempo e muita informação dispersa.
- Seu maior risco é o cansaço: a busca vira trabalho repetitivo e a qualidade das decisões cai com o tempo.
- Quer chegar à vaga certa, e não ao maior número de candidaturas. Quer sentir que avança, mesmo nas semanas sem resposta.

## 2. Job principal

**Quando** estou em recolocação, com pouco tempo e energia, **quero** conduzir minha busca de vagas de forma organizada e consistente, **para** chegar às vagas certas sem me desgastar e sem perder o fio entre uma sessão e outra.

## 3. Princípios

- **O processo é fixo e igual para todos.** O que muda de pessoa para pessoa fica só na configuração: alvos e preferências.
- **A decisão é sempre do usuário.** O produto sugere, não decide.
- **O produto nunca age em nome do usuário.** Não se candidata, não escreve a recrutador, não faz login nem preenche formulário.
- **Nada é inventado.** O CV é aprovado uma vez, na fase 0, e o ajuste por vaga só reordena e enfatiza o que já existe. A referência salarial é lida de uma fonte, com data e amostra, e nunca estimada pelo produto.
- **Todo estado é registrado na hora.** Nada espera um "fim de sessão".

## 4. Termos usados

| Termo | Significado |
|---|---|
| **Alvo** | Um alvo de busca: cargos, formatos de atuação, regimes, preferências e o CV base. A pessoa tem um ou mais |
| **Perfil do LinkedIn** | A página da pessoa no LinkedIn, lida no onboarding para montar os fatos da carreira. Não é um alvo |
| **Fila** | As vagas avaliadas que aguardam decisão |
| **Referência salarial** | Mínimo e máximo de mercado por cargo e local, lidos de uma fonte |
| **Piso** | Valor mensal abaixo do qual a pessoa não se candidata |
| **Alvo salarial** | Valor mensal que a pessoa quer receber, e que o produto sugere como pretensão |

## 5. Jornada

A jornada é um ciclo, não uma linha reta: o usuário entra e sai dela várias vezes.

| # | Fase | O usuário quer... | Decisão que é só dele |
|---|---|---|---|
| 0 | **Definir o alvo** | descrever um ou mais alvos de busca, com a referência e a pretensão salarial e o CV base de cada um | o que conta como boa vaga |
| 1 | **Descobrir** | encontrar vagas novas sem rever as que já viu | quais fontes usar |
| 2 | **Avaliar** | saber se a vaga encaixa em algum alvo, com razões claras e lacunas honestas | nenhuma (recebe uma leitura) |
| 3 | **Decidir** | escolher entre **candidatar** e **descartar** | tudo |
| 4 | **Preparar** | ter o CV do alvo da vaga, com ajuste leve, e a pretensão calculada | aprovar o que vai enviar |
| 5 | **Candidatar-se** | enviar e registrar o envio | enviar |
| 6 | **Acompanhar** | saber o que está aberto e o que esfriou, e encerrar o que não voltou | quando desistir |
| ↻ | **Retomar** | voltar depois de dias e saber onde parou | o que fazer na sessão |

**Momentos críticos:**

- **Fase 0:** sem alvo claro, todas as fases seguintes ficam fracas.
- **Fase 1:** se a busca não for automática, o usuário não tem motivo para usar o produto.
- **Fase 2:** nota sem justificativa não é confiável, e o usuário volta a ler tudo à mão.
- **Fase 4:** um CV com afirmação inventada destrói a confiança no produto inteiro.
- **Fase 6:** o silêncio. A maioria das candidaturas não recebe resposta, e o usuário precisa de uma regra para encerrar sem culpa.
- **Retomar:** se o usuário não souber onde parou, abandona o fluxo.

## 6. Jobs por fase

Cada job traz o critério de "pronto".

| # | Fase | Job (quando... quero... para...) | Pronto quando |
|---|---|---|---|
| 0 | Definir o alvo | Quando começo a busca, quero descrever que tipo de vaga procuro, o que não aceito e quanto espero ganhar, para que o resto do processo trabalhe a meu favor sem eu repetir isso a cada vaga. | Tenho ao menos um alvo completo: cargos, formatos, regimes, pretensão e CV base. |
| 1 | Descobrir | Quando quero ver vagas novas, quero que apareçam só as que ainda não vi e que têm chance de encaixar, para não gastar tempo com repetição nem ruído. | Recebi uma lista de vagas novas, sem duplicadas e sem as que violam meus alvos. |
| 2 | Avaliar | Quando uma vaga parece promissora, quero saber se ela encaixa em algum dos meus alvos, com razões e lacunas ditas com franqueza, para decidir sem ler a descrição inteira. | Sei em qual alvo a vaga cai, o que encaixa e o que pesa contra. |
| 3 | Decidir | Quando já tenho a leitura de uma vaga, quero escolher candidatar ou descartar sem estado intermediário, para manter a fila limpa e não carregar pendências. | A vaga saiu da fila com uma das duas saídas, e o motivo do descarte ficou registrado. |
| 4 | Preparar | Quando decido candidatar, quero o CV do alvo da vaga, com um ajuste leve, e a pretensão calculada, para enviar rápido sem inventar nada e sem refazer o CV do zero. | Tenho o CV final aprovado e o valor de pretensão em mãos. |
| 5 | Candidatar-se | Quando envio a candidatura, quero registrá-la na hora com data, CV usado e pretensão informada, para não perder o rastro do que mandei. | A candidatura está registrada com os três dados. |
| 6 | Acompanhar | Quando as candidaturas ficam sem resposta, quero ver o que está aberto e há quanto tempo, e ter uma regra para encerrar o que esfriou, para não carregar culpa nem pendência indefinida. | Sei o estado de cada candidatura e encerrei as que passaram do prazo. |
| ↻ | Retomar | Quando volto depois de dias, quero ver onde parei e o que merece atenção agora, para não gastar a sessão me reorientando. | Em um resumo curto, sei o que fazer a seguir. |
| Config | Preferências | Quando percebo um padrão na minha busca (um motivo de descarte que se repete, uma fonte que não rende), quero registrar isso como preferência, para que o processo passe a respeitar sem eu repetir. | A preferência vale para as próximas vagas sem eu lembrar de reaplicá-la. |

## 7. Funcionalidades da primeira versão

Nada fora desta lista entra na primeira versão.

### Fase 0: Definir o alvo

- **0.1 Alvo de busca.** Cadastrar um ou mais alvos. Cada alvo tem:
  - nome, cargos buscados e nível;
  - **formatos de atuação, em pares de local e formato** (remoto, híbrido ou presencial), com o máximo de dias presenciais por semana quando for híbrido;
  - **regimes aceitos** (CLT, PJ ou ambos);
  - exclusões (empresas e termos de título que nunca devem entrar);
  - preferências (termos de apoio, porte e setor da empresa), usadas só na avaliação, e que apenas sinalizam em "O que encaixa". Não filtram a busca e nunca baixam a nota.
- **0.2 Referência salarial.** Para cada alvo, o produto oferece consultar mínimo e máximo de mercado por cargo e local em Glassdoor e outras fontes. A pessoa pode recusar e digitar os valores. O resultado aparece por cargo, com fonte, data e tamanho da amostra, sem média consolidada.
- **0.3 Piso e alvo salarial.** Duas perguntas separadas: o **piso** é geral ou por alvo? O **alvo salarial** é geral ou por alvo? A pessoa define os valores olhando a referência e indica em que regime pensa (CLT ou PJ). O outro regime é calculado pelo fator de conversão.
- **0.4 Fatos da carreira.** Três origens possíveis: o perfil do LinkedIn, um arquivo de CV importado (PDF e TXT, e DOCX quando o ambiente do usuário souber ler) ou preenchimento à mão. O produto monta um rascunho enxuto (cargos, períodos, resultados), e a pessoa ajusta o que estiver errado ou faltando. Esse ajuste é a confirmação.
- **0.5 CV base por alvo.** Montado a partir dos fatos confirmados, revisado e aprovado pela pessoa, com PDF gerado.
- **0.6 Edição de alvos e fatos.** Alterar o que foi definido, a qualquer momento.
- **0.7 Onboarding guiado,** em seis etapas: sobre você (idioma e fatos), o que procura (alvos), quanto espera (referência, piso e alvo salarial), seu CV, como busca (prazos e fontes) e confirmação. Parte do LinkedIn, de um arquivo ou do preenchimento manual, propõe um rascunho de fatos e de alvos, e a pessoa só corrige. A conversa existe apenas para o que as origens não trazem. A pessoa pode parar a qualquer momento e continuar de onde parou.
- **0.8 Idioma.** O padrão é português (pt-BR). A pessoa pode escolher outro idioma, uma vez, e a escolha vale para o produto e para o CV.
- **0.9 Prazo de expiração.** Pergunta explícita: quantos dias uma vaga parada na fila leva para ser considerada expirada. É o prazo da fila, e não o da vaga na fonte. Sugestão: 5 dias.
- **0.10 Período de publicação.** Configuração global: a busca considera vagas publicadas nos últimos N dias. Sugestão: 30 dias.

### Fase 1: Descobrir

- **1.1 Escolha de fontes.** O catálogo de 12 fontes aparece sempre inteiro, com o padrão marcado (seção 9). A pessoa ativa e desativa fontes sem custo, inclusive o LinkedIn.
- **1.2 Consultas sugeridas.** O produto monta as consultas só com os cargos e os pares de local e formato de cada alvo, usando o período de publicação global. A pessoa aprova antes de rodar.
- **1.3 Captura automática.** Coleta o essencial de cada vaga (título, empresa, local, link) nas fontes ativas. É a parte central do produto.
- **1.4 Memória do que já foi visto.** Remove vagas já vistas, decididas ou enviadas. Reconhece a mesma vaga entre fontes por empresa e título, e não só pelo id da fonte.
- **1.5 Filtro pelos alvos.** Descarta o que viola os formatos, as exclusões e as preferências de exclusão, sem ocupar a pessoa.
- **1.6 Entrada manual.** Exceção: colar o link ou o texto de uma vaga que a pessoa encontrou por conta própria (indicação, recrutador).

### Fase 2: Avaliar

- **2.1 Leitura da descrição completa,** guardada, porque a vaga pode sair do ar.
- **2.2 Encaixe em um único alvo.** A vaga é atribuída ao alvo de melhor encaixe, para o CV não ficar ambíguo. A pessoa pode trocar o alvo na hora de decidir.
- **2.3 Nota de 1 a 5,** com fatores lado a lado: modalidade, nível e encaixe. O salário só aparece quando a vaga o informa.
- **2.4 Resumo, o que encaixa, lacunas e atenção.** Uma frase sobre o que é a vaga. "O que encaixa" inclui os termos, o porte e o setor das preferências do alvo, quando a descrição os traz e eles batem. Lacunas ficam no formato "a vaga pede X / o seu registro tem Y", com no máximo 3. Campo sem conteúdo não aparece.
- **2.5 Apresentação em lotes de 4 vagas,** com quadro-resumo no topo e formato fixo.

### Fase 3: Decidir

- **3.1 Duas saídas:** candidatar ou descartar.
- **3.2 Motivo do descarte.** Quatro motivos fixos (fora do que busco, salário abaixo do piso, local ou modalidade, nível ou escopo) mais campo livre.
- **3.3 Fila única de decisão,** sem estado intermediário.
- **3.4 Expiração.** A vaga que passa do prazo definido em 0.9 sem decisão expira sozinha como descarte "expirada". Não há aviso antes: a pessoa é avisada quando a vaga expira, e a vaga continua guardada com a descrição.

### Fase 4: Preparar

- **4.1 Seleção do CV do alvo** da vaga.
- **4.2 Ajuste leve por vaga.** Palavras-chave e ênfase do resumo, sempre dentro dos fatos já confirmados, com o que mudou à vista.
- **4.3 Aprovação e PDF final,** só depois do "ok" da pessoa.
- **4.4 Pretensão,** em passo próprio, depois da aprovação do CV e do PDF, logo antes de ficar tudo pronto. O produto sugere o alvo salarial do alvo (ou o geral), em CLT e PJ, numa régua com o piso e a referência de mercado, e a pessoa decide: usar um dos valores sugeridos, digitar outro valor e regime, ou não informar. Abaixo do piso, o produto avisa uma vez. **Nunca entra no CV**.

### Fase 5: Candidatar-se

- **5.1 Link da vaga original,** para a pessoa se candidatar por conta própria.
- **5.2 Marcar como enviada,** com a data.
- **5.3 Guardar o CV exatamente como foi enviado,** sem alteração posterior.
- **5.4 Registrar a pretensão informada** (regime e valor), decidida em 4.4. No registro do envio, o produto só confirma se a pessoa informou o valor combinado. Fica vazia quando ela escolheu não informar.

### Fase 6: Acompanhar

- **6.1 Painel de candidaturas abertas,** com dias desde o envio.
- **6.2 Registro de resposta:** resposta negativa ou avanço no processo, com data e nota livre (por exemplo, a data de uma entrevista).
- **6.3 Regra de silêncio, fixa.** Aviso aos 14 dias sem retorno e sugestão de encerrar com cerca de 45 dias, que pede a confirmação da pessoa.
- **6.4 Encerramento.** "Sem retorno" ou recusa, sempre com data e motivo.

### Retomar

- **R.1 Resumo de onde parei:** fila a decidir, candidaturas abertas e última busca.
- **R.2 Próxima ação sugerida,** uma só.

### Preferências

- **P.1 Registrar preferência,** manualmente, a partir de um padrão que a pessoa percebeu (por exemplo, excluir uma empresa ou um termo de título).
- **P.2 Aplicação automática** das preferências na descoberta e na avaliação.
- **P.3 Editar e remover preferências.**

### Salvaguardas (valem para tudo)

- **S.1** O produto nunca se candidata, escreve a recrutador, faz login nem preenche formulário pela pessoa.
- **S.2** Toda mudança de estado é registrada na hora.
- **S.3** O CV base é aprovado pela pessoa na fase 0. O ajuste por vaga só reordena e enfatiza o que já existe, e nunca acrescenta fato.
- **S.4** A pessoa pode corrigir o último registro de uma vaga ou candidatura. A correção é um evento a mais no log, que restaura o estado anterior sem apagar o histórico.

## 8. Pretensão salarial

A pretensão tem três partes, todas definidas na fase 0:

1. **Referência de mercado (0.2).** Mínimo e máximo por cargo e local, lidos de fontes como Glassdoor, com fonte, data e amostra. É só uma referência de terceiros: não entra em nenhum cálculo.
2. **Piso (0.3).** Geral ou por alvo, à escolha da pessoa.
3. **Alvo salarial (0.3).** Geral ou por alvo, à escolha da pessoa.

O regime de referência da pretensão (CLT ou PJ) é uma escolha da pessoa. O equivalente no outro regime sai de **um único fator de conversão**, com valor padrão que ela pode ajustar. A pretensão sugerida de cada vaga é o alvo salarial, porque as vagas quase nunca informam salário, e quando informam é tarde no processo. Não há parâmetros de deslocamento, de degraus nem de histórico.

## 9. Fontes de vagas

O produto tem um catálogo de 12 fontes que sabe consultar, sempre visível por inteiro. Não há classificação de qualidade, porque ela depende do alvo de cada pessoa.

| Grupo | Fontes | Comportamento |
|---|---|---|
| **Primária (padrão)** | LinkedIn | Já vem selecionada, mas pode ser desativada |
| **Sugeridas (padrão)** | Gupy, Catho, Indeed | Já vêm sugeridas na escolha de fontes, e a pessoa pode tirá-las |
| **Disponíveis** | Michael Page, Jobgether, Glassdoor, InfoJobs, Vagas.com, Thoughtworks, EY, PwC | A pessoa adiciona se quiser |

**Fora do catálogo:** Revelo e buscas de executive search, que não têm listagem pública de vagas. O recrutador que escreve diretamente entra pela entrada manual (1.6).

**Fontes de referência salarial:** uma lista à parte, com Glassdoor e outras, definida e testada na construção.

**Regras de produto:**

- Nas fontes que exigem a pessoa logada ou pedem verificação anti-robô, o produto para só aquela fonte, avisa o que fazer e segue com as outras. Ele nunca faz o login.
- Cada fonte do catálogo declara o que exige (por exemplo, login).
- O LinkedIn desativado na busca continua podendo ser lido no onboarding, para montar os fatos.

## 10. Fora do escopo

Nada disto entra na primeira versão nem está planejado:

- Observar vaga, guardar vaga como meta ou qualquer estado intermediário de decisão.
- Fase de estudo das lacunas, preparação para entrevista e negociação salarial.
- Carta de apresentação.
- Histórico de buscas, aviso de vaga que reaparece após descarte, sinalização de vaga fora do ar e conferência se a vaga segue no ar.
- Contadores de progresso.
- Duplicar e desativar alvos.
- Sugestão automática de preferências a partir de padrões.
- Fluxo de desfecho positivo: quem é contratado simplesmente para de usar o sistema.
- Remuneração anterior como base para a pretensão.
- Faixa salarial observada nas vagas e salário da vaga como marcador na régua.
- Estimativa de mercado feita pelo próprio produto, sem fonte.
- Mecanismo próprio de leitura de DOCX: a importação depende do que o Claude do usuário já sabe ler.
- Porte, setor e termos de apoio como filtro de busca.

## 11. Decisões registradas

| Tema | Decisão |
|---|---|
| Unidade de busca | "Alvo", com cargos, formatos em pares de local e formato, regimes aceitos por alvo, exclusões e preferências |
| Vaga e alvo | Uma vaga pertence a um único alvo, o de melhor encaixe |
| Preferências do alvo | Termos de apoio, porte e setor só sinalizam em "O que encaixa". Nunca filtram nem baixam a nota |
| Período de publicação | Configuração global, sugestão de 30 dias |
| Referência salarial | Lida de fontes na fase 0, por cargo, com fonte, data e amostra. Sem média consolidada |
| Piso e alvo salarial | Duas perguntas separadas, cada uma geral ou por alvo |
| Salário da vaga | Aparece só quando informado. Não entra na régua nem altera a pretensão |
| Pretensão sugerida da vaga | O alvo salarial, nunca no CV |
| Ajuste do CV por vaga | Ajuste leve é permitido; o CV base nasce na fase 0 |
| Carta de apresentação | Fora |
| Decidir | Só candidatar ou descartar, com quatro motivos de descarte mais campo livre |
| Expiração da fila | Sim, com prazo perguntado na fase 0 (sugestão: 5 dias), sem aviso antes. Avisa só quando expira |
| Idioma | pt-BR por padrão, outro idioma escolhido na fase 0 |
| Fatos da carreira | Três origens: LinkedIn, arquivo ou manual, sempre com ajuste da pessoa |
| Captura de vagas | Automática no LinkedIn e em mais fontes; entrada manual só como exceção |
| Fontes | Catálogo de 12 sempre visível. Padrão: LinkedIn primária; Gupy, Catho e Indeed sugeridas. O LinkedIn pode ser desativado |
| Lote de vagas | 4 vagas, com quadro-resumo |
| Pretensão | Passo próprio depois do CV aprovado. A pessoa decide o valor e o regime, ou escolhe não informar |
| Encerramento por silêncio | Sugerido aos 45 dias, e sempre confirmado pela pessoa |
| Correção de registro | Incluída: evento de correção que restaura o estado anterior |
| Onboarding | Seis etapas, com retomada de onde parou |
| Erro nos dados | Dado derivado pode ser refeito pelo produto. Dado que só a pessoa fornece, ela corrige |
