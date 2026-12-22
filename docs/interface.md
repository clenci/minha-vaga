# minha-vaga: interface visual (etapa B)

Registra o desenho das telas aprovadas com o usuário, tela por tela, com dados fictícios. Parte do [plano técnico](plano-tecnico.md), seção 6. Os campos exibidos vêm das entidades da [estrutura técnica](estrutura-tecnica.md).

## 1. Regras gerais

- **Todo template tem duas versões:** widget e texto. O texto é a contingência para clientes sem a ferramenta de widgets.
- **O widget só exibe.** Botões, quando existem, colocam um texto na caixa de mensagem do usuário.
- **Decisão e seleção ficam em perguntas de opções fixas,** com até 4 opções por pergunta.
- **Campo sem conteúdo some,** em vez de aparecer vazio.
- **Cores só por variáveis do tema,** nunca por valor escrito no template, para o modo escuro funcionar sozinho. Uma cor de destaque, sem gradiente. Os papéis são: verde para ok, amarelo para atenção, azul para "em processo", vermelho para quebrado ou erro e cinza para encerrado ou neutro. Um teste automático recusa cor escrita direto.
- **Texto em frase normal,** sem emoji, e linguagem direta: título sem ponto final, verbo primeiro nos botões, sem "por favor" nem "com sucesso".
- **O script monta a tela** a partir do template e dos dados, e o Claude a entrega sem alterar.
- **Erro nunca é técnico.** A mensagem diz o arquivo, o campo e o que fazer, sem trecho de código.

## 2. Biblioteca de componentes

| Componente | Onde aparece | Cor |
|---|---|---|
| Selo de situação | Fontes, candidaturas, lote, CV base aprovado | Fundo e texto do papel (ok, atenção, em processo, erro, neutro) |
| Cartão de métrica | Retomada e painel | Fundo neutro, sem borda |
| Cartão | Alvos, lote, ficha, confirmações, estados | Superfície elevada com borda fina |
| Linha de rótulo e valor | Cartões em geral | Rótulo em texto secundário |
| Aviso | Fontes, candidaturas, rascunho dos fatos | Fundo de atenção (ou de erro) |
| Tabela | Fontes, candidaturas | Linhas separadas por borda fina |
| Régua | Pretensão e referência salarial | Marcadores na cor de destaque, faixa de mercado só em contorno |

## 3. Telas

### 3.1 Resumo de retomada

Cartões de métrica (a decidir, candidaturas abertas, última busca), uma próxima ação sugerida e a tabela de situação.

### 3.2 Lote de vagas

- **Tamanho:** 4 vagas por lote.
- **Estrutura:** quadro-resumo no topo e um cartão por vaga, sempre na mesma ordem.
- **Cartão da vaga:**
  - título, número e selo da nota;
  - linha da origem: fonte, publicada, candidaturas na fonte e alvo;
  - uma frase sobre o que é a vaga (`avaliacao.resumo`);
  - fatores: modalidade, nível, salário e encaixe. O **salário some quando a vaga não informa**;
  - "O que encaixa", incluindo os sinais de termos, porte e setor do alvo, quando a vaga traz a informação e ela bate;
  - "Lacuna", no formato "a vaga pede X / no seu registro: Y", com no máximo 3;
  - "Atenção", só quando houver;
  - "Minha leitura";
  - link da vaga.
- **Decisão:** pergunta de opções fixas, candidatar ou descartar, uma por vaga. No descarte, uma segunda pergunta traz o motivo: "Fora do que busco", "Salário abaixo do piso", "Local ou modalidade" e "Nível ou escopo", mais campo livre.

### 3.3 Referência salarial por cargo

- Uma barra por cargo, em escala comum, com mínimo, máximo, fonte, tamanho da amostra e data.
- Sem média consolidada.
- Oferecida na fase 0, para cada alvo. A pessoa pode recusar e digitar os valores.

### 3.4 Meus alvos

- **Topo:** piso geral (quando o escopo é geral), período de publicação e prazo de expiração.
- **Um cartão por alvo,** com as linhas: cargos, nível, formatos (em pares de local e formato), regimes, preferências, exclusões, alvo salarial (regime de referência e equivalente no outro regime) e o selo do CV base aprovado, com a data.
- **Preferências** reúne termos de apoio, porte e setor, sob o aviso "só sinalizam, não filtram". As linhas sem conteúdo somem.
- **Regras:**
  - porte em três faixas fixas (pequeno, médio, grande) e setor em lista livre digitada pela pessoa;
  - termos, porte e setor só aparecem em "O que encaixa" e nunca alteram a nota;
  - o sinal só aparece quando a vaga ou a empresa informa o dado e ele bate. O produto não adivinha.
- **Quando aparece:** ao fim do onboarding, para a pessoa confirmar o que definiu, e na edição de alvos (0.6).

### 3.5 Fontes e diagnóstico

- **Uma tela para os dois usos:** a tela de fontes mostra o catálogo, e o diagnóstico preenche a coluna do estado do teste.
- **Colunas:** fonte, situação (ativa ou inativa), se exige login e estado do teste.
- **As 9 fontes sempre visíveis,** em três grupos: primária, sugeridas e disponíveis.
- **Estados do teste:**

| Estado | Selo | O que o produto diz |
|---|---|---|
| Ok | verde | Nada |
| Login necessário | amarelo | "Abra [fonte] no Chrome e entre na sua conta" |
| Verificação pedida | amarelo | "Abra [fonte] no Chrome e resolva a verificação" |
| Quebrada | vermelho | "O acesso a [fonte] parou de funcionar. Rode `atualizar`; se persistir, avise o autor do produto" |
| Não testada | cinza | Só para fontes inativas, que não são testadas |

- **Rodapé de aviso:** lista o que a pessoa precisa fazer por fonte e diz que o produto nunca faz login nem resolve verificação. A fonte com problema para sozinha, e as outras seguem.
- **Alteração das fontes ativas:** a tela vem antes, mostrando o que está ativo. Depois, três perguntas de múltipla escolha, uma por bloco de três fontes, com o texto "marque as que quer ativas". A resposta substitui a lista.
- **O LinkedIn** vem como primária, mas pode ser desativado na busca. A leitura do perfil dele no onboarding independe disso.

### 3.6 Onboarding

Seis etapas, com a pessoa podendo parar a qualquer momento. O estado fica em `config.onboarding`, e o resumo de retomada mostra quantas etapas faltam.

| Etapa | Funcionalidades | O que a pessoa faz |
|---|---|---|
| 1. Sobre você | 0.8, 0.4 | Confirma o idioma (padrão pt-BR), escolhe a origem dos fatos e aprova o rascunho |
| 2. O que procura | 0.1 | Define cada alvo, a partir de uma proposta tirada dos fatos |
| 3. Quanto espera | 0.2, 0.3 | Aceita ou recusa a referência salarial por alvo e define piso e alvo salarial (cada um geral ou por alvo) |
| 4. Seu CV | 0.5 | Revisa e aprova o CV base de cada alvo, e o produto gera o PDF |
| 5. Como busca | 0.9, 0.10, 1.1 | Define o prazo de expiração, o período de publicação e as fontes ativas |
| 6. Confirmar | 0.1 a 0.10 | Vê a tela "Meus alvos" e confirma |

**Origem dos fatos:** pergunta de opções fixas com "Perfil do LinkedIn", "Arquivo de CV" e "Preencher à mão". PDF, TXT e DOCX aceitos, com a orientação de salvar como PDF para qualquer outro tipo. Se o LinkedIn pede login, a tela mostra o aviso padrão das fontes e oferece as outras duas origens.

### 3.7 Rascunho dos fatos

- **Origem no topo,** em selo: LinkedIn, arquivo (com nome e tipo) ou preenchimento à mão, e a data.
- **Itens para conferir:** aviso amarelo só com o que o produto não achou ou achou incompleto (data de término ausente, experiência sem resultado). Nada é preenchido por inferência. Sem itens, o aviso some.
- **Blocos fixos:** pessoa, experiências (numeradas, da mais recente para a mais antiga), formação, idiomas e competências. Bloco sem conteúdo some.
- **Decisão:** "Aprovar tudo", "Ajustar uma experiência" (pergunta qual número e o que corrigir) ou "Refazer a leitura". A aprovação grava `confirmado_em`.
- **Experiência sem resultado:** o produto só avisa. A pessoa digita resultados ou aprova assim, e o produto nunca sugere resultados.
- **No preenchimento à mão,** a tela começa vazia e cresce a cada experiência digitada.

### 3.8 Ficha do CV (`preparar`)

- **Cabeçalho:** vaga, empresa, alvo, idioma e selo do CV base aprovado.
- **O que muda em relação ao CV base:** só os campos que mudaram, cada um em "de, para": resumo, palavras-chave e ênfase. A linha "Fatos novos: nenhum" aparece sempre, como garantia de que nada foi inventado.
- **Decisão:** "Aprovar e gerar o PDF", "Ajustar" (campo livre, restrito aos fatos aprovados) ou "Voltar".
- **Sem pretensão nesta tela.** Ela vem no passo seguinte.

### 3.9 Pretensão e tudo pronto

- **Passo de pretensão,** depois do CV aprovado e do PDF gerado, logo antes de ficar tudo pronto. Mostra o alvo salarial sugerido (do alvo, ou o geral) em CLT e PJ, o piso e a faixa de mercado na régua, e diz que não entra no CV.
- **Decisão por pergunta de opções fixas,** montada pelos regimes aceitos no alvo: valor sugerido em CLT, equivalente em PJ (só se o alvo aceita PJ), "Outro valor" (valor e regime em campo livre) e "Não informar". Valor abaixo do piso: aviso uma vez, e a pessoa decide.
- **Tela "tudo pronto":** o CV aprovado (PDF e número de páginas), a pretensão, o link da vaga original e o aviso de que o produto não envia nada. A vaga passa a `preparada`.

### 3.10 Painel de candidaturas

- **Métricas:** abertas, em processo, pedem atenção e encerradas. "Abertas" é tudo o que não foi encerrado e inclui as em processo, então "Em processo" é um subconjunto. Pedem atenção as abertas com 14 dias ou mais sem retorno e qualquer aberta, em processo ou não, com 45 dias ou mais sem novidade.
- **Tabela de abertas e em processo,** da mais antiga para a mais recente, com vaga, empresa, data de envio, alvo, dias e situação.
- **Situações:**

| Situação | Selo | Quando |
|---|---|---|
| Aberta | verde | Menos de 14 dias sem retorno |
| Sem retorno há N dias | amarelo | 14 dias ou mais |
| Em processo | azul | Houve avanço, com o próximo passo quando informado |
| Recusada | cinza | Resposta negativa registrada |
| Sem retorno, encerrada | cinza | Encerrada por silêncio |

- **Aviso de silêncio:** bloco amarelo com as candidaturas que esfriaram e quanto falta para os 45 dias (no mínimo 0).
- **Encerramento por silêncio:** aos 45 dias o produto não encerra sozinho. Pergunta, com opções fixas, "Encerrar como sem retorno" ou "Manter aberta mais um pouco".
- **Encerradas:** abaixo, em cinza, as mais recentes primeiro, no máximo 10, com a contagem total. Sem encerradas, a seção some.
- **Registrar resposta:** pergunta de opções fixas ("Recusou", "Avançou no processo", "Outra coisa"), gravada com a data de hoje ou outra informada. A nota livre também guarda o próximo passo, como a data de uma entrevista, sem cálculo.

### 3.11 Confirmações de registro

Molde fixo para decisão do lote, envio e resposta: selo e título (sempre com vaga e empresa, ou com as contagens no caso do lote), linhas de rótulo e valor e uma linha "Próximo:" com uma só ação, calculada por script.

- **Decisões do lote:** vagas a candidatar, descartadas com o motivo e quantas ficam na fila. A linha de um tipo sem decisões some.
- **Envio:** data, CV guardado, pretensão informada (some se não houver) e as datas do aviso de silêncio e da sugestão de encerrar.
- **Resposta:** tipo, data, nota e a situação resultante.
- **Correção:** a pessoa pode desfazer o último registro ("errei, a Empresa B não recusou"). O script grava um evento de correção, sem apagar o histórico, e a confirmação mostra o estado restaurado.

### 3.12 Estados vazios e de erro

| Estado | Quando | Ação sugerida |
|---|---|---|
| Primeira vez | Não existe `dados/` nem alvo | Definir os alvos |
| Busca sem vagas novas | A busca terminou sem vaga nova | Esperar a próxima busca ou ativar mais fontes. Mostra quantas foram vistas e filtradas |
| Fila vazia | Nenhuma vaga avaliada aguardando | Buscar vagas novas |
| Fonte bloqueada | Login, verificação ou fonte quebrada durante a busca | O aviso da fonte. A busca segue com as outras |
| Sem candidaturas | Nenhum registro de candidatura | Aponta para a vaga marcada para candidatar, se houver |
| Erro nos dados | O validador recusa um arquivo | Diz o arquivo e o campo, afirma que nada foi gravado e oferece a correção |

**Erro nos dados:** quando o arquivo é derivado (como uma avaliação, que pode ser calculada de novo), o produto oferece refazer. Quando o dado só a pessoa pode fornecer (fatos, alvos, candidaturas), o produto não refaz sozinho: mostra o erro e pede para a pessoa corrigir o campo apontado.

**Regras comuns:** falha parcial não cancela o resto, e o resumo de retomada só mostra o estado vazio quando ele é a informação principal.

### 3.13 Preparação do ambiente

Tela da primeira vez, e de `/minha-vaga ambiente`. Confere o que o produto precisa no computador, para uma pessoa que não é técnica.

- **Topo:** um selo com o resumo ("Falta 1 item obrigatório", "Falta confirmar o Claude in Chrome" ou "Tudo pronto").
- **Tabela:** sistema, Python, Google Chrome, Claude in Chrome, gerador de PDF, atualizações e pasta dos dados. Cada linha traz o nome, para que serve (em palavras simples), a situação (Pronto, Falta instalar, Confirmar, Depois do Chrome ou Não suportado) e um detalhe.
- **Aviso "O que falta":** só quando há pendência. Diz o que o Claude pode instalar se a pessoa autorizar e o que só ela pode fazer. A tela não instala nada: a instalação é uma pergunta à parte, com o efeito nomeado.
- O Claude in Chrome aparece como "Confirmar", porque só a pessoa sabe se a extensão está instalada. O teste das fontes confirma o acesso de fato. Sem o Chrome, a extensão aparece como "Depois do Chrome": ela é uma extensão do Chrome e não existe sem ele.
- Sem o Python, nenhum script roda e esta tela não pode ser montada pelo produto. O Claude mostra a mesma tela em texto, escrita à mão, com o Python como "Falta instalar" e os outros itens como "Conferir depois", e propõe instalar o Python.

## 4. Pendente

- **Conferência visual no modo escuro:** feita para todas as telas pela galeria de conferência (etapa C). A conferência com as variáveis reais do cliente fica para o primeiro uso.
