# minha-vaga: interface visual (etapa B, em andamento)

Registra o desenho das telas aprovadas com o usuário, tela por tela, com dados fictícios. Parte do [plano técnico](plano-tecnico.md), seção 6. Os campos exibidos vêm das entidades da [estrutura técnica](estrutura-tecnica.md).

## 1. Regras gerais

- **Todo template tem duas versões:** widget e texto. O texto é a contingência para clientes sem a ferramenta de widgets.
- **O widget só exibe.** Botões, quando existem, colocam um texto na caixa de mensagem do usuário.
- **Decisão e seleção ficam em perguntas de opções fixas,** com até 4 opções por pergunta.
- **Campo sem conteúdo some,** em vez de aparecer vazio.
- **Cores:** uma cor de destaque, sem gradiente. Estados usam os selos de sucesso, atenção e neutro do tema do cliente, para o modo escuro funcionar sozinho.
- **Texto em frase normal,** sem emoji, e linguagem direta.
- **O script monta a tela** a partir do template e dos dados, e o Claude a entrega sem alterar.

## 2. Telas aprovadas

### 2.1 Lote de vagas

- **Tamanho:** 4 vagas por lote.
- **Estrutura:** quadro-resumo no topo e um cartão por vaga, sempre na mesma ordem.
- **Cartão da vaga:**
  - título, número e selo da nota;
  - linha da origem: fonte, publicada, candidaturas na fonte e alvo;
  - uma frase sobre o que é a vaga (`avaliacao.resumo`);
  - fatores: modalidade, nível, salário e encaixe. O **salário some quando a vaga não informa**;
  - "O que encaixa", incluindo os sinais de termos, porte e setor do alvo, quando a vaga traz a informação e ela bate;
  - "Lacuna", no formato "a vaga pede X / o seu registro tem Y", com no máximo 3;
  - "Atenção", só quando houver;
  - "Minha leitura";
  - link da vaga.
- **Decisão:** pergunta de opções fixas, candidatar ou descartar, uma por vaga. No descarte, uma segunda pergunta traz o motivo: "Fora do que busco", "Salário abaixo do piso", "Local ou modalidade" e "Nível ou escopo", mais campo livre.

### 2.2 Régua de pretensão

- Mostrada em `preparar` e ao fim do onboarding.
- Régua alinhada em CLT e PJ pelo fator de conversão, com o piso e o alvo salarial, em uma só cor de destaque, sem gradiente.
- A pretensão sugerida é o alvo salarial. Não há marcador da vaga, porque as vagas quase nunca informam salário.

### 2.3 Referência salarial por cargo

- Uma barra por cargo, em escala comum, com mínimo, máximo, fonte, tamanho da amostra e data.
- Sem média consolidada.
- Oferecida na fase 0, para cada alvo. A pessoa pode recusar e digitar os valores.

### 2.4 Meus alvos

- **Topo:** piso geral (quando o escopo é geral), período de publicação e prazo de expiração.
- **Um cartão por alvo,** com as linhas: cargos, nível, formatos (em pares de local e formato), regimes, preferências, exclusões, alvo salarial (regime de referência e equivalente no outro regime) e o selo do CV base aprovado, com a data.
- **Preferências** reúne termos de apoio, porte e setor, sob o aviso "só sinalizam, não filtram". As linhas sem conteúdo somem.
- **Regras:**
  - porte em três faixas fixas (pequeno, médio, grande) e setor em lista livre digitada pela pessoa;
  - termos, porte e setor só aparecem em "O que encaixa" e nunca alteram a nota;
  - o sinal só aparece quando a vaga ou a empresa informa o dado e ele bate. O produto não adivinha.
- **Quando aparece:** ao fim do onboarding, para a pessoa confirmar o que definiu, e na edição de alvos (0.6).

### 2.5 Fontes e diagnóstico

- **Uma tela para os dois usos:** a tela de fontes mostra o catálogo, e o diagnóstico preenche a coluna do estado do teste.
- **Colunas:** fonte, situação (ativa ou inativa), se exige login e estado do teste.
- **As 12 fontes sempre visíveis,** em três grupos: primária, sugeridas e disponíveis.
- **Estados do teste:**

| Estado | Selo | O que o produto diz |
|---|---|---|
| Ok | verde | Nada |
| Login necessário | amarelo | "Abra [fonte] no Chrome e entre na sua conta" |
| Verificação pedida | amarelo | "Abra [fonte] no Chrome e resolva a verificação" |
| Quebrada | vermelho | "O acesso a [fonte] parou de funcionar. Rode `atualizar`; se persistir, avise o autor do produto" |
| Não testada | cinza | Só para fontes inativas, que não são testadas |

- **Rodapé de aviso:** lista o que a pessoa precisa fazer por fonte e diz que o produto nunca faz login nem resolve verificação. A fonte com problema para sozinha, e as outras seguem.
- **Alteração das fontes ativas:** a tela vem antes, mostrando o que está ativo. Depois, três perguntas de múltipla escolha, uma por bloco de quatro fontes, com o texto "marque as que quer ativas". A resposta substitui a lista.
- **O LinkedIn** vem como primária, mas pode ser desativado na busca. A leitura do perfil dele no onboarding independe disso.

### 2.6 Resumo de retomada

- Cartões de métrica (a decidir, candidaturas abertas, última busca), uma próxima ação sugerida e a tabela de situação. Formato já aprovado, e detalhado na seção 3 para os estados vazios e de erro.

## 3. Telas que faltam

- **Ficha do CV** (`preparar`): o que muda na vaga e a pretensão.
- **Painel de candidaturas,** com os estados de silêncio e encerramento.
- **Confirmações de registro:** decisão, envio e resposta.
- **Estados vazios e de erro:** primeira vez, nenhuma vaga nova, fila vazia, fonte bloqueada e erro do resumo de retomada.
- **Fluxo do onboarding:** a sequência de perguntas da fase 0, com a tela de importação de fatos, que lista os tipos de arquivo disponíveis.
- **Verificação em modo escuro** de todas as telas e a **versão em texto** de cada uma.
- **Biblioteca de componentes compartilhados:** cartão, selo, tabela e régua.
