# minha-vaga: estrutura técnica (etapa A)

Detalha a estrutura do produto: pastas, convenções, configuração, entidades de dados, estados, contrato de fontes, skills e agente. Parte do [plano técnico](plano-tecnico.md) e do [plano de produto](plano-de-produto.md), cujos números de funcionalidade (0.1, 1.3, S.1 e assim por diante) são citados aqui.

Os schemas completos, em arquivos de validação, são escritos na implementação. Este documento define o conteúdo de cada um.

## 1. Estrutura de pastas

```
minha-vaga/
  CLAUDE.md                  regras do produto para o Claude
  README.md                  pré-requisitos, instalação, uso e avisos
  .gitignore                 ignora dados/
  .claude/
    settings.json            permissões, linha de status, gancho de início
    skills/<comando>/SKILL.md   uma pasta por comando
    agents/leitor-de-fonte.md   único agente com ferramentas do navegador
  produto/                   tudo versionado e atualizável
    scripts/                 Python, só biblioteca padrão
    templates/pt-BR/         widgets, textos e CV (outros idiomas ao lado)
    fontes/<fonte>/          playbook, extratores e páginas de amostra
    drivers/                 claude-in-chrome.md
    schemas/                 contratos de dados
    testes/
  dados/                     ignorada pelo git; criada pelo /comecar
```

| Pasta | Dono | Quem escreve |
|---|---|---|
| `.claude/`, `produto/`, `CLAUDE.md`, `README.md` | Produto | Só o autor do repositório |
| `dados/` | Usuário | Os scripts do produto, sempre pelo mesmo caminho de escrita |

**Regra:** o usuário nunca edita nada fora de `dados/`. Isso mantém a atualização (`git pull`) limpa.

## 2. Convenções

- **Formato:** JSON para tudo o que script lê, porque o Python padrão lê JSON e YAML exigiria biblioteca. Texto longo (a descrição de uma vaga) vai em Markdown ao lado.
- **Nomes de arquivo:** minúsculos, sem acento, com hífen.
- **Datas:** `AAAA-MM-DD`. Horários em UTC, em ISO 8601.
- **Codificação:** UTF-8 sem BOM.
- **Escrita atômica:** grava em arquivo temporário e renomeia, para uma queda no meio não corromper o dado.
- **Scripts:** `python produto/scripts/<modulo>.py <comando>`, com saída em JSON e código de saída diferente de zero em caso de erro.
- **Versão do formato:** todo arquivo de dados leva `versao_formato`, e o `/atualizar` roda migrações quando ela mudar.
- **Identidade da vaga:** `<fonte>-<id da fonte>`, por exemplo `linkedin-4482151173`.
- **Chave de duplicidade:** empresa e título normalizados (minúsculas, sem acento, sem pontuação, sem sufixos como "ltda"), no formato `empresa|titulo`. Serve para reconhecer a mesma vaga em fontes diferentes.

## 3. Configuração

`dados/config.json`:

```json
{
  "versao_formato": 1,
  "idioma": "pt-BR",
  "expiracao_dias": 45,
  "fator_conversao": 1.35,
  "driver": "claude-in-chrome",
  "fontes_ativas": ["linkedin", "gupy", "catho", "indeed"]
}
```

| Campo | Tipo | Origem | Observação |
|---|---|---|---|
| `idioma` | texto | 0.8 | Padrão `pt-BR`. Vale para o produto e para o CV |
| `expiracao_dias` | inteiro | 0.9 | Sugestão de 45 |
| `fator_conversao` | número | 0.3 | Equivalência entre CLT e PJ. Valor padrão ajustável |
| `driver` | texto | — | Nome do arquivo em `produto/drivers/` |
| `fontes_ativas` | lista | 1.1 | Nomes das pastas em `produto/fontes/` |

Os prazos da regra de silêncio (aviso aos 14 dias e encerramento com cerca de 45) são constantes do produto, e não configuração, porque o processo é fixo.

## 4. Entidades de dados

### 4.1 Perfil: `dados/perfis/<nome>.json`

| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `nome` | texto | sim | Nome do perfil |
| `ativo` | booleano | sim | Perfil inativo não entra na busca |
| `papeis` | lista de textos | sim | Papéis buscados |
| `titulos_busca` | lista de textos | sim | Títulos usados nas consultas |
| `nivel` | texto | não | Nível desejado |
| `restricoes.locais` | lista de textos | sim | Locais aceitos |
| `restricoes.modalidades` | lista (`remoto`, `hibrido`, `presencial`) | sim | Modalidades aceitas |
| `restricoes.dias_presenciais_max` | inteiro | não | Máximo de dias presenciais por semana |
| `restricoes.exclusoes` | objeto (`empresas`, `termos_titulo`, `tipos`) | não | O que nunca deve entrar |
| `pretensao.regime` | `clt` ou `pj` | sim | Regime de referência |
| `pretensao.alvo_mensal` | número | sim | Valor-alvo mensal nesse regime |
| `pretensao.piso_mensal` | número | sim | Abaixo disso a pessoa não se candidata |
| `cv_base` | texto | sim | Caminho do CV base do perfil |

### 4.2 Fatos da carreira: `dados/fatos.json`

| Campo | Tipo | Descrição |
|---|---|---|
| `pessoa` | objeto | Nome, localidade e contatos (e-mail, telefone, LinkedIn) |
| `experiencias` | lista | `id`, `empresa`, `cargo`, `inicio`, `fim` (ou `null`), `resumo`, `resultados` |
| `formacao` | lista | `instituicao`, `curso`, `ano` |
| `idiomas` | lista | `idioma`, `nivel` |
| `competencias` | lista de textos | Competências confirmadas |
| `origem` | objeto | `fonte` (`linkedin` ou `manual`) e `lido_em` |
| `confirmado_em` | data | Quando a pessoa aprovou o conjunto. Sem essa data, nada entra no CV |

### 4.3 CV base: `dados/cv/<perfil>/base.json` e `base.pdf`

| Campo | Tipo | Descrição |
|---|---|---|
| `perfil` | texto | Nome do perfil a que pertence |
| `idioma` | texto | Idioma do CV |
| `resumo` | texto | Resumo profissional |
| `qualificacoes` | lista de textos | Qualificações principais |
| `experiencias` | lista | `experiencia_id` (de `fatos.json`) e `destaques` |
| `competencias_agrupadas` | lista | `grupo` e `itens` |
| `gerado_em` | data | Quando foi aprovado |

### 4.4 Vaga: `dados/vagas/<id>.json` e `dados/vagas/<id>.md`

O Markdown guarda só a descrição integral. O JSON guarda todo o resto.

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | texto | `<fonte>-<id da fonte>` |
| `fonte`, `id_fonte`, `url` | texto | Origem da vaga |
| `chave_duplicidade` | texto | Ver seção 2 |
| `empresa`, `titulo`, `local` | texto | Dados básicos |
| `modalidade` | `remoto`, `hibrido`, `presencial` ou `nao_informada` | |
| `dias_presenciais` | inteiro ou `null` | |
| `salario`, `publicada` | texto ou `null` | Como veio na fonte |
| `candidaturas_na_fonte` | inteiro ou `null` | Quando a fonte informa |
| `estado` | ver seção 5 | |
| `motivo` | texto ou `null` | Para `filtrada`, `descartada` e `expirada` |
| `perfil` | texto ou `null` | Perfil em que a vaga encaixa |
| `capturada_em`, `lida_em`, `decidida_em` | data ou `null` | |
| `avaliacao.nota` | inteiro de 1 a 5 | |
| `avaliacao.fatores` | objeto | `modalidade`, `nivel`, `salario`, `encaixe` |
| `avaliacao.lacunas` | lista de até 3 | Cada item: `vaga_pede` e `seu_registro` |
| `avaliacao.atencao` | lista de textos | Só o que pesa contra ou exige ação |
| `avaliacao.leitura` | texto | Uma frase com o encaixe e o motivo |
| `descricao_arquivo` | texto | Caminho do `.md` |

### 4.5 Candidatura: `dados/candidaturas/<id>/`

`registro.json`:

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | texto | O mesmo id da vaga |
| `perfil` | texto | |
| `enviada_em` | data | |
| `cv_enviado` | texto | Caminho do PDF congelado |
| `pretensao_informada` | objeto ou `null` | `regime` e `valor` |
| `estado` | `aberta`, `avancou`, `recusada` ou `sem_retorno` | |
| `respostas` | lista | `data`, `tipo` (`negativa` ou `avanco`) e `nota` |
| `encerrada_em`, `motivo_encerramento` | data e texto, ou `null` | |

`ajuste.json` (o ajuste leve da fase 4): `palavras_chave`, `resumo` e `alteracoes` (lista de `campo`, `de` e `para`), para mostrar o que mudou. Junto fica `cv-enviado.pdf`, que nunca é alterado depois do envio.

### 4.6 Preferência: `dados/preferencias.json`

Lista de regras, cada uma com `id`, `tipo`, `valor`, `criada_em` e `origem` (`manual` ou o id da vaga cujo descarte a motivou). Tipos: `excluir_empresa`, `excluir_termo_titulo`, `excluir_modalidade`, `excluir_fonte` e `nota_livre`. Os quatro primeiros são aplicados por script. `nota_livre` é lida pelo Claude na avaliação.

### 4.7 Evento: `dados/eventos.jsonl`

Uma linha por mudança de estado: `ts`, `tipo`, `id`, `de`, `para`, `detalhe`. Tipos: `busca`, `captura`, `filtro`, `leitura`, `avaliacao`, `decisao`, `expiracao`, `preparo`, `envio`, `resposta`, `encerramento` e `config`. É a base da salvaguarda S.2 e do resumo de retomada.

## 5. Estados e transições

**Vaga**

| Estado | Significado | Vai para |
|---|---|---|
| `nova` | Capturada, sem leitura | `filtrada`, `avaliada` |
| `filtrada` | Barrada por restrição ou preferência, guardada só para a memória do que já foi visto | (fim) |
| `avaliada` | Na fila de decisão | `candidatar`, `descartada`, `expirada` |
| `candidatar` | Decidida, CV a preparar | `preparada` |
| `preparada` | CV e pretensão prontos | `enviada` |
| `descartada` | Saiu da fila, com motivo | (fim) |
| `expirada` | Passou do prazo de `expiracao_dias` sem decisão | (fim) |
| `enviada` | A partir daqui a vida passa para a candidatura | — |

**Candidatura**

| Estado | Significado | Vai para |
|---|---|---|
| `aberta` | Enviada, sem resposta | `avancou`, `recusada`, `sem_retorno` |
| `avancou` | Houve avanço no processo | `recusada`, `sem_retorno` |
| `recusada` | Resposta negativa | (fim) |
| `sem_retorno` | Encerrada por silêncio, com cerca de 45 dias | (fim) |

**Regras:** nenhuma vaga muda de estado fora dessas transições. Todo script que muda estado grava o evento correspondente. A memória do que já foi visto (1.4) considera todos os estados, inclusive `filtrada`.

## 6. Contrato de fontes

### 6.1 Operações

Entrada e saída em JSON, validadas por schema.

| Operação | Entrada | Saída |
|---|---|---|
| `estado_sessao` | `fonte` | `estado`: `ok`, `login_necessario`, `verificacao` ou `quebrada` |
| `buscar` | `fonte`, `consulta` (`termos`, `local`, `modalidade`, `periodo_dias`), `limite` | `resultado` (`completo`, `parcial` ou `bloqueio`), `candidatas` (`id_fonte`, `titulo`, `empresa`, `local`, `url`), `vistas`, `erros` |
| `ler_vaga` | `fonte`, `id_fonte` ou `url`, `arquivo_saida` | `estado` (`ok`, `fora_do_ar`, `incompleta` ou `bloqueio`) e os metadados da vaga. A descrição é **gravada direto em `arquivo_saida`** e não volta na resposta |
| `ler_perfil_linkedin` | (nenhuma) | `estado` e `perfil` (título, resumo, experiências, formação, competências, idiomas) |

Exemplo de saída de `buscar`:

```json
{
  "fonte": "linkedin",
  "resultado": "completo",
  "candidatas": [
    {"id_fonte": "4482151173", "titulo": "Head de Engenharia", "empresa": "Empresa A", "local": "São Paulo, SP", "url": "https://..."}
  ],
  "vistas": 25,
  "erros": []
}
```

### 6.2 Ações abstratas

O playbook só pode usar estas ações:

| Ação | Efeito |
|---|---|
| `abrir(endereco)` | Abre o endereço na aba do agente |
| `esperar(segundos)` | Pausa, com o ritmo humano exigido |
| `rolar(alvo, vezes)` | Rola a página ou um painel |
| `extrair(extrator)` | Lê dados estruturados da página. O driver tem duas implementações: por script na página e, como alternativa, por leitura do texto |
| `revelar(controle)` | Clica em um **controle de leitura declarado no playbook**, como "ver mais", "abrir painel de detalhe" ou "próxima página" |
| `fechar_aba()` | Encerra a aba do agente |

**Não existe clique livre.** A paginação por endereço continua sendo a forma preferida, e o `revelar` só entra quando a fonte não oferece outro caminho (por exemplo, o painel de detalhe de algumas fontes).

### 6.3 Proteção da salvaguarda S.1

O Claude in Chrome não tem barreira técnica contra cliques. A proteção vem do contrato, dos testes e da disciplina do agente, em quatro camadas:

1. **Controles declarados.** O driver recusa `revelar` em qualquer controle que o playbook não tenha declarado.
2. **Lista global de proibidos.** Antes de clicar, o driver confere o texto do alvo contra: candidat, candidate-se, apply, easy apply, salvar, save, conectar, connect, seguir, follow, enviar, send, submit, alerta, alert, mensagem, message.
3. **Teste automático.** Falha se um playbook declarar um controle que case com a lista de proibidos.
4. **Instrução do agente leitor,** que repete a regra.

O produto nunca faz login, digita senha ou resolve CAPTCHA. Diante de login ou verificação, a operação devolve o estado correspondente e para só aquela fonte.

### 6.4 Driver

`produto/drivers/<driver>.md` traduz as ações abstratas nas ferramentas do navegador e declara as limitações do mecanismo. Contém:

- o mapeamento de cada ação abstrata para a ferramenta concreta;
- a lista global de proibidos e a verificação antes de `revelar`;
- como detectar cada estado (`login_necessario`, `verificacao`, `quebrada`);
- as limitações conhecidas (por exemplo, caixas de diálogo do navegador bloqueiam os comandos).

O driver padrão é `claude-in-chrome`. Trocar de mecanismo é escrever outro arquivo de driver e mudar `driver` em `config.json`.

### 6.5 Playbook por fonte

`produto/fontes/<fonte>/playbook.md`, com estas seções:

- **Identificação:** nome, se exige login e quais estados podem ocorrer.
- **Consultas:** como montar o endereço de busca a partir de `termos`, `local`, `modalidade` e `periodo_dias`.
- **Extratores:** os extratores da lista de resultados e da página da vaga, em arquivos ao lado.
- **Controles de leitura:** os controles que o `revelar` pode acionar, cada um com seletor e efeito esperado.
- **Leitura de vaga:** como abrir uma vaga e reconhecer que a descrição veio completa.
- **Limites:** máximo de vagas por execução, pausas entre ações.
- **Problemas conhecidos.**
- **Amostras:** páginas salvas para testar os extratores sem navegar.

### 6.6 Diagnóstico

O comando `/diagnostico` roda por fonte:
- `estado_sessao`;
- uma busca mínima, para ver se o playbook ainda extrai resultados;
- um **teste de acesso do subagente** ao navegador e da execução de JavaScript na página, porque a documentação oficial não os cobre e o produto depende do comportamento observado.

## 7. Skills e agente

### 7.1 Skills

Uma pasta por comando em `.claude/skills/<comando>/SKILL.md`. Os comandos separados do formato antigo foram unificados com as skills, e o nome da pasta vira o comando.

| Skill | Fase | Grava dados |
|---|---|---|
| `vaga` | Retomar | Não |
| `comecar` | 0 | Sim |
| `buscar` | 1 | Sim |
| `avaliar` | 2 e 3 | Sim |
| `preparar` | 4 | Sim |
| `enviei` | 5 | Sim |
| `acompanhar` | 6 | Sim |
| `preferencias` | Config | Sim |
| `fontes` | Config | Sim |
| `diagnostico` | Config | Não |
| `atualizar` | Manutenção | Sim |

- **Toda skill que grava dados leva `disable-model-invocation: true`,** para só rodar quando o usuário a invocar.
- **Skills que usam o navegador levam `disallowed-tools` das ferramentas do navegador,** para a sessão principal não navegar. Quem navega é o agente leitor.
- **Campos desconhecidos no cabeçalho são ignorados em silêncio,** então um teste automático confere os nomes dos campos de cada skill e agente.

### 7.2 Agente leitor

`.claude/agents/leitor-de-fonte.md`:
- `tools`: as ferramentas do navegador (`mcp__claude-in-chrome__*`) e as de leitura e gravação estritamente necessárias;
- só o contrato de fontes, nunca outras ações;
- devolve só o JSON da operação, e grava a descrição direto no arquivo indicado.

Essa restrição vale para o agente. Ela não impede a sessão principal de usar o navegador, o que é tratado pelo `disallowed-tools` das skills.

### 7.3 Permissões e configuração do projeto

`.claude/settings.json` contém:
- permissões para rodar os scripts do produto sem perguntar a cada chamada. As regras `allow` só valem depois que o usuário aceita a confiança na pasta, e o README deve dizer isso;
- a linha de status, por um script do produto que lê os dados e imprime a linha;
- o gancho de início de sessão, que **injeta o resumo no contexto do Claude**, mas não o mostra ao usuário (ver o plano técnico);
- o gancho que bloqueia `git commit` quando há arquivo de `dados/` na área de preparação, como segunda camada. O bloqueio só alcança commits feitos pelo Claude, e a proteção real continua sendo o `.gitignore`.

## 8. Validação e testes

- **Validador mínimo próprio,** só com a biblioteca padrão: tipos, campos obrigatórios, listas de valores permitidos e limites numéricos. Todo JSON é validado antes de ser gravado.
- **Testes:** extratores contra as páginas de amostra; templates renderizados contra versões esperadas; estados e transições; teste de playbook contra a lista de proibidos; teste dos cabeçalhos das skills e dos agentes.

## 9. A verificar na implementação

- A sintaxe exata da regra de permissão para rodar scripts Python.
- O formato completo do gancho de início de sessão.
- O comando da linha de status no Windows, que usa barras normais no caminho.
- O lançador do Python (`python` ou `py`) em cada sistema.

## 10. Decisões da etapa A

| Tema | Decisão |
|---|---|
| Vaga | Dois arquivos: JSON com o estado e Markdown com a descrição |
| Validação | Validador mínimo próprio, sem biblioteca externa |
| Cliques | Ação `revelar`, só em controles de leitura declarados no playbook, com lista global de proibidos |
| Subagentes e navegador | Confirmado pela prática. O `/diagnostico` testa o acesso, e não há plano B |
| Comandos | Só skills, com o nome da pasta como comando |
| Formato dos dados | JSON, mais Markdown para texto longo |
