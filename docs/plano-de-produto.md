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

- **O processo é fixo e igual para todos.** O que muda de pessoa para pessoa fica só na configuração: perfis de vaga e preferências.
- **A decisão é sempre do usuário.** O produto sugere, não decide.
- **O produto nunca age em nome do usuário.** Não se candidata, não escreve a recrutador, não faz login nem preenche formulário.
- **O CV é aprovado uma vez, na fase 0.** O ajuste por vaga só reordena e enfatiza o que já existe, e nunca acrescenta fato.
- **Todo estado é registrado na hora.** Nada espera um "fim de sessão".

## 4. Jornada

A jornada é um ciclo, não uma linha reta: o usuário entra e sai dela várias vezes.

| # | Fase | O usuário quer... | Decisão que é só dele |
|---|---|---|---|
| 0 | **Definir o alvo** | descrever um ou mais perfis de vaga, com a pretensão de cada um e o CV base | o que conta como boa vaga |
| 1 | **Descobrir** | encontrar vagas novas sem rever as que já viu | quais fontes usar |
| 2 | **Avaliar** | saber se a vaga encaixa em algum perfil, com razões claras e lacunas honestas | nenhuma (recebe uma leitura) |
| 3 | **Decidir** | escolher entre **candidatar** e **descartar** | tudo |
| 4 | **Preparar** | ter o CV do perfil da vaga, com ajuste leve, e a pretensão calculada | aprovar o que vai enviar |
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

## 5. Jobs por fase

Cada job traz o critério de "pronto".

| # | Fase | Job (quando... quero... para...) | Pronto quando |
|---|---|---|---|
| 0 | Definir o alvo | Quando começo a busca, quero descrever que tipo de vaga procuro, o que não aceito e quanto espero ganhar, para que o resto do processo trabalhe a meu favor sem eu repetir isso a cada vaga. | Tenho ao menos um perfil completo: papéis, restrições, pretensão e CV base. |
| 1 | Descobrir | Quando quero ver vagas novas, quero que apareçam só as que ainda não vi e que têm chance de encaixar, para não gastar tempo com repetição nem ruído. | Recebi uma lista de vagas novas, sem duplicadas e sem as que violam minhas restrições. |
| 2 | Avaliar | Quando uma vaga parece promissora, quero saber se ela encaixa em algum dos meus perfis, com razões e lacunas ditas com franqueza, para decidir sem ler a descrição inteira. | Sei em qual perfil a vaga cai, o que encaixa e o que pesa contra. |
| 3 | Decidir | Quando já tenho a leitura de uma vaga, quero escolher candidatar ou descartar sem estado intermediário, para manter a fila limpa e não carregar pendências. | A vaga saiu da fila com uma das duas saídas, e o motivo do descarte ficou registrado. |
| 4 | Preparar | Quando decido candidatar, quero o CV do perfil da vaga, com um ajuste leve, e a pretensão calculada, para enviar rápido sem inventar nada e sem refazer o CV do zero. | Tenho o CV final aprovado e o valor de pretensão em mãos. |
| 5 | Candidatar-se | Quando envio a candidatura, quero registrá-la na hora com data, CV usado e pretensão informada, para não perder o rastro do que mandei. | A candidatura está registrada com os três dados. |
| 6 | Acompanhar | Quando as candidaturas ficam sem resposta, quero ver o que está aberto e há quanto tempo, e ter uma regra para encerrar o que esfriou, para não carregar culpa nem pendência indefinida. | Sei o estado de cada candidatura e encerrei as que passaram do prazo. |
| ↻ | Retomar | Quando volto depois de dias, quero ver onde parei e o que merece atenção agora, para não gastar a sessão me reorientando. | Em um resumo curto, sei o que fazer a seguir. |
| Config | Preferências | Quando percebo um padrão na minha busca (um motivo de descarte que se repete, uma fonte que não rende), quero registrar isso como preferência, para que o processo passe a respeitar sem eu repetir. | A preferência vale para as próximas vagas sem eu lembrar de reaplicá-la. |

## 6. Funcionalidades da primeira versão

Nada fora desta lista entra na primeira versão.

### Fase 0: Definir o alvo

- **0.1 Perfil de vaga.** Cadastrar um ou mais perfis, cada um com nome, papéis e títulos buscados e nível.
- **0.2 Restrições do perfil.** Local, modalidade aceita e exclusões (tipos de vaga, empresas).
- **0.3 Pretensão do perfil.** Os parâmetros descritos na seção 7.
- **0.4 Fatos da carreira.** O produto lê o perfil do LinkedIn da pessoa e monta um rascunho enxuto dos fatos (cargos, períodos, resultados citados). A pessoa ajusta o que estiver errado ou faltando. Esse ajuste é a confirmação.
- **0.5 CV base por perfil.** Montado a partir dos fatos confirmados, revisado e aprovado pela pessoa, com PDF gerado.
- **0.6 Edição de perfis.** Alterar um perfil já criado.
- **0.7 Onboarding guiado.** Parte do perfil do LinkedIn, propõe um rascunho de perfis, fatos e CV base, e a pessoa só corrige. A conversa existe apenas para o que o LinkedIn não traz: restrições, pretensão, prazo de expiração e idioma.
- **0.8 Idioma.** O padrão é português (pt-BR). A pessoa pode escolher outro idioma, uma vez, e a escolha vale para o produto e para o CV.
- **0.9 Prazo de expiração.** Pergunta explícita: quantos dias uma vaga parada na fila leva para ser considerada expirada. Sugestão: 45 dias.

### Fase 1: Descobrir

- **1.1 Escolha de fontes.** A tela abre com o padrão marcado (seção 8), e a pessoa adiciona ou remove fontes sem custo.
- **1.2 Consultas sugeridas.** O produto propõe consultas a partir dos perfis, e a pessoa aprova antes de rodar.
- **1.3 Captura automática.** Coleta o essencial de cada vaga (título, empresa, local, link) nas fontes escolhidas. É a parte central do produto.
- **1.4 Memória do que já foi visto.** Remove vagas já vistas, decididas ou enviadas. Reconhece a mesma vaga entre fontes por empresa e título, e não só pelo id da fonte.
- **1.5 Filtro por restrições.** Descarta o que viola as restrições do perfil e as preferências, sem ocupar a pessoa.
- **1.6 Entrada manual.** Exceção: colar o link ou o texto de uma vaga que a pessoa encontrou por conta própria (indicação, recrutador).

### Fase 2: Avaliar

- **2.1 Leitura da descrição completa,** guardada, porque a vaga pode sair do ar.
- **2.2 Encaixe em perfil.** Indica em qual perfil a vaga cai, ou que não cai em nenhum.
- **2.3 Nota de 1 a 5,** com fatores lado a lado: modalidade, nível, salário (mesmo ausente) e encaixe.
- **2.4 Lacunas e pontos de atenção,** ditos com franqueza e baseados nos fatos confirmados.
- **2.5 Apresentação em lotes pequenos,** em formato fixo, para a pessoa decidir sem se perder.

### Fase 3: Decidir

- **3.1 Duas saídas:** candidatar ou descartar.
- **3.2 Motivo do descarte.** Lista curta mais campo livre.
- **3.3 Fila única de decisão,** sem estado intermediário.
- **3.4 Expiração.** A vaga que passa do prazo definido em 0.9 sem decisão expira sozinha como descarte "expirada", com aviso antes.

### Fase 4: Preparar

- **4.1 Seleção do CV do perfil** da vaga.
- **4.2 Ajuste leve por vaga.** Palavras-chave e ênfase do resumo, sempre dentro dos fatos já confirmados, com o que mudou à vista.
- **4.3 Aprovação e PDF final,** só depois do "ok" da pessoa.
- **4.4 Pretensão sugerida da vaga** (CLT e PJ), mostrada à parte e **nunca dentro do CV**.

### Fase 5: Candidatar-se

- **5.1 Link da vaga original,** para a pessoa se candidatar por conta própria.
- **5.2 Marcar como enviada,** com a data.
- **5.3 Guardar o CV exatamente como foi enviado,** sem alteração posterior.
- **5.4 Registrar a pretensão informada** (regime e valor).

### Fase 6: Acompanhar

- **6.1 Painel de candidaturas abertas,** com dias desde o envio.
- **6.2 Registro de resposta:** resposta negativa, avanço no processo ou sem retorno.
- **6.3 Regra de silêncio, fixa.** Aviso aos 14 dias sem retorno e encerramento com cerca de 45 dias.
- **6.4 Encerramento.** "Sem retorno" ou recusa, sempre com data e motivo.

### Retomar

- **R.1 Resumo de onde parei:** fila a decidir, candidaturas abertas e última busca.
- **R.2 Próxima ação sugerida,** uma só.

### Preferências

- **P.1 Registrar preferência,** manualmente, a partir de um padrão que a pessoa percebeu.
- **P.2 Aplicação automática** das preferências na descoberta e na avaliação.
- **P.3 Editar e remover preferências.**

### Salvaguardas (valem para tudo)

- **S.1** O produto nunca se candidata, escreve a recrutador, faz login nem preenche formulário pela pessoa.
- **S.2** Toda mudança de estado é registrada na hora.
- **S.3** O CV base é aprovado pela pessoa na fase 0. O ajuste por vaga só reordena e enfatiza o que já existe, e nunca acrescenta fato.

## 7. Pretensão salarial

Por perfil, três parâmetros:

1. **Regime de referência:** CLT ou PJ.
2. **Valor-alvo mensal** nesse regime.
3. **Piso mensal,** abaixo do qual a pessoa não se candidata.

O produto devolve o equivalente no outro regime por **um único fator de conversão**, com valor padrão que a pessoa pode ajustar. Não há parâmetros de deslocamento, de mercado, de degraus nem de histórico.

## 8. Fontes de vagas

O produto tem um catálogo de fontes que sabe consultar. Não há classificação de qualidade, porque ela depende do alvo de cada pessoa.

| Grupo | Fontes | Comportamento |
|---|---|---|
| **Primária (padrão)** | LinkedIn | Já vem selecionada |
| **Sugeridas (padrão)** | Gupy, Catho, Indeed | Já vêm sugeridas na escolha de fontes, e a pessoa pode tirá-las |
| **Disponíveis** | Michael Page, Jobgether, Glassdoor, InfoJobs, Vagas.com, carreiras de consultorias (Thoughtworks, EY, PwC) | A pessoa adiciona se quiser |

**Fora do catálogo:** Revelo e buscas de executive search, que não têm listagem pública de vagas. O recrutador que escreve diretamente entra pela entrada manual (1.6).

**Regras de produto:**

- Nas fontes que exigem a pessoa logada ou pedem verificação anti-robô, o produto para só aquela fonte, avisa e segue com as outras. Ele nunca faz o login.
- Cada fonte do catálogo declara o que exige (por exemplo, login).

## 9. Fora do escopo

Nada disto entra na primeira versão nem está planejado:

- Observar vaga, guardar vaga como meta ou qualquer estado intermediário de decisão.
- Fase de estudo das lacunas, preparação para entrevista e negociação salarial.
- Carta de apresentação.
- Histórico de buscas, aviso de vaga que reaparece após descarte, sinalização de vaga fora do ar e conferência se a vaga segue no ar.
- Contadores de progresso.
- Duplicar e desativar perfis.
- Sugestão automática de preferências a partir de padrões.
- Fluxo de desfecho positivo: quem é contratado simplesmente para de usar o sistema.

## 10. Decisões registradas

| Tema | Decisão |
|---|---|
| Ajuste do CV por vaga | Ajuste leve é permitido; o CV base nasce na fase 0 |
| Carta de apresentação | Fora |
| Decidir | Só candidatar ou descartar |
| Remuneração | Parte da definição do alvo, por perfil |
| Expiração da fila | Sim, com prazo perguntado na fase 0 (sugestão: 45 dias) |
| Idioma | pt-BR por padrão, outro idioma escolhido na fase 0 |
| Fatos da carreira | A partir do perfil do LinkedIn, com ajuste da pessoa |
| Captura de vagas | Automática no LinkedIn e em mais fontes; entrada manual só como exceção |
| Fontes padrão | LinkedIn primária; Gupy, Catho e Indeed sugeridas |
