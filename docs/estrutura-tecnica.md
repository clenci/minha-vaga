# minha-vaga: estrutura técnica

Detalha a estrutura do produto: pastas, convenções, configuração, entidades de dados, estados, contrato de fontes, skills e agentes. Parte do [plano técnico](plano-tecnico.md) e do [plano de produto](plano-de-produto.md), cujos números de funcionalidade (0.1, 1.3, S.1 e assim por diante) são citados aqui. As telas estão em [interface](interface.md).

Os schemas completos, em arquivos de validação, são escritos na implementação. Este documento define o conteúdo de cada um.

## 1. Estrutura de pastas

```
minha-vaga/
  CLAUDE.md                  regras do produto para o Claude
  README.md                  guia para quem usa: instalação, uso com imagens e avisos
  DEVELOPERS.md          como o produto foi construído: etapas, arquitetura, decisões e testes
  desenvolvimento/           para quem altera o produto: CLAUDE.md de desenvolvimento, regras dos testes, esperados aprovados e agentes de teste com ganchos
  .gitignore                 ignora dados/
  .claude/
    settings.json            permissões, linha de status, gancho de início e bloqueio de commit
    skills/
      minha-vaga/            orquestradora: a única que o usuário digita
        SKILL.md             roteamento e regras gerais
        <fluxo>.md           um procedimento por argumento (retomar, atualizar)
      minha-vaga-alvos/      alvos, fatos, CV base, pretensão, preferências, ajustes
      minha-vaga-fontes/     catálogo, seleção, diagnóstico e acesso às fontes
      minha-vaga-triagem/    buscar, avaliar e decidir vagas
      minha-vaga-candidaturas/   preparar, enviar e acompanhar
    agents/
      leitor-de-fonte.md     único agente com ferramentas do navegador
      avaliador-de-vaga.md   avalia descrições salvas, sem navegador
  produto/                   tudo versionado e atualizável
    scripts/                 Python, só biblioteca padrão
    procedimentos/           procedimentos compartilhados entre skills
    templates/pt-BR/         widgets, textos e CV (outros idiomas ao lado)
    fontes/                  catalogo.json e uma pasta por fonte: playbook.md, extrator.py (quando há),
                             lista.js e amostras/
    drivers/                 claude-in-chrome.md
    schemas/                 contratos de dados
    testes/
  dados/                     ignorada pelo git; criada no primeiro uso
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
- **Versão do formato:** todo arquivo de dados leva `versao_formato`, e o `atualizar` roda migrações quando ela mudar.
- **Identidade da vaga:** `<fonte>-<id da fonte>`, por exemplo `linkedin-4482151173`.
- **Chave de duplicidade:** empresa e título normalizados (minúsculas, sem acento, sem pontuação, sem sufixos como "ltda"), no formato `empresa|titulo`. Serve para reconhecer a mesma vaga em fontes diferentes.

## 3. Configuração

`dados/config.json`:

```json
{
  "versao_formato": 1,
  "idioma": "pt-BR",
  "expiracao_dias": 5,
  "periodo_publicacao_dias": 30,
  "fator_conversao": 1.35,
  "pretensao": {
    "regime": "clt",
    "escopo_piso": "geral",
    "escopo_alvo": "por_alvo",
    "piso_mensal": 28000,
    "alvo_mensal": null
  },
  "driver": "claude-in-chrome",
  "fontes_ativas": ["linkedin", "gupy", "catho", "indeed"],
  "telas": "auto",
  "onboarding": {"etapa": 1, "concluido_em": null}
}
```

| Campo | Tipo | Origem | Observação |
|---|---|---|---|
| `idioma` | texto | 0.8 | Padrão `pt-BR`. Vale para o produto e para o CV |
| `expiracao_dias` | inteiro | 0.9 | Prazo da fila, não da vaga na fonte. Sugestão de 5. Conta da avaliação (`avaliada_em`) |
| `periodo_publicacao_dias` | inteiro | 0.10 | Global. Sugestão de 30. Entra em toda consulta |
| `fator_conversao` | número | 0.3 | Equivalência entre CLT e PJ. Valor padrão ajustável |
| `pretensao.regime` | `clt` ou `pj` | 0.3 | Regime em que a pessoa pensa os valores. O outro sai do fator |
| `pretensao.escopo_piso` | `geral` ou `por_alvo` | 0.3 | Define onde o piso vive |
| `pretensao.escopo_alvo` | `geral` ou `por_alvo` | 0.3 | Define onde o alvo salarial vive |
| `pretensao.piso_mensal` | número ou `null` | 0.3 | Usado quando `escopo_piso` é `geral` |
| `pretensao.alvo_mensal` | número ou `null` | 0.3 | Usado quando `escopo_alvo` é `geral` |
| `driver` | texto | — | Nome do arquivo em `produto/drivers/` |
| `fontes_ativas` | lista | 1.1 | Nomes das pastas em `produto/fontes/`. Pode ficar vazia, inclusive sem o LinkedIn |
| `telas` | `auto` ou `texto` | ajustes | `auto` usa o widget quando o cliente tem a ferramenta e o texto quando não tem. `texto` força o texto |
| `onboarding` | objeto | 0.7 | `etapa` (de 1 a 6, a próxima a fazer) e `concluido_em`. Base da retomada do onboarding |

Os prazos da regra de silêncio (aviso aos 14 dias e encerramento com cerca de 45) são constantes do produto, e não configuração, porque o processo é fixo.

## 4. Entidades de dados

### 4.1 Alvo: `dados/alvos/<nome>.json`

| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `nome` | texto | sim | Nome do alvo |
| `ativo` | booleano | sim | Alvo inativo não entra na busca |
| `cargos` | lista de textos | sim | Cargos buscados. Com os formatos, são a única entrada das consultas |
| `nivel` | texto | não | Nível desejado |
| `formatos` | lista de pares | sim | Cada par: `local`, `modalidade` (`remoto`, `hibrido` ou `presencial`) e `dias_presenciais_max` (inteiro ou `null`, só para híbrido) |
| `regimes` | lista (`clt`, `pj`) | sim | Regimes aceitos neste alvo |
| `exclusoes` | objeto (`empresas`, `termos_titulo`) | não | O que nunca deve entrar. Aplicado por script no filtro 1.5 |
| `preferencias.termos` | lista de textos | não | Termos de apoio. Só avaliação, nunca consulta nem filtro |
| `preferencias.porte` | lista (`pequeno`, `medio`, `grande`) | não | Três faixas fixas |
| `preferencias.setor` | lista de textos | não | Lista livre, digitada pela pessoa |
| `pretensao.piso_mensal` | número | só se `escopo_piso` for `por_alvo` | No regime de `config.pretensao.regime` |
| `pretensao.alvo_mensal` | número | só se `escopo_alvo` for `por_alvo` | No regime de `config.pretensao.regime` |
| `referencia_salarial` | lista | não | Uma entrada por cargo e local (ver abaixo) |
| `cv_base` | texto | sim | Caminho do CV base do alvo |

**Entrada de `referencia_salarial`:** `cargo`, `local`, `minimo`, `maximo`, `regime` (como a fonte informa), `fonte`, `consultada_em` e `amostra` (inteiro, tamanho da amostra da fonte). Sem média consolidada: cada cargo é uma linha. A referência só é exibida, não entra em cálculo.

**Preferências do alvo só sinalizam.** `termos`, `porte` e `setor` são usados na avaliação para compor "O que encaixa" e nunca alteram a nota. O sinal só aparece quando a descrição ou os dados da empresa trazem a informação e ela bate. Nada é adivinhado.

### 4.2 Fatos da carreira: `dados/fatos.json`

| Campo | Tipo | Descrição |
|---|---|---|
| `pessoa` | objeto | `nome`, `localidade`, `email`, `telefone` e `linkedin` |
| `experiencias` | lista | `id`, `empresa` (só o nome), `cargo`, `inicio` e `fim` em `AAAA-MM` (`fim` `null` para o cargo atual), `resumo` e `resultados` |
| `formacao` | lista | `tipo`, `curso`, `instituicao` por extenso, `situacao` (`concluido`, `em_andamento` ou `incompleto`) e `conclusao` em `AAAA-MM` |
| `certificacoes` | lista | `titulo`, `emissor`, `emitida_em` e `validade` (opcional), em `AAAA-MM` |
| `idiomas` | lista | `idioma`, `nivel` |
| `competencias` | lista de textos | Competências confirmadas |
| `origem` | objeto | `fonte` (`linkedin`, `arquivo` ou `manual`) e `lido_em`. Para `arquivo`, também o `tipo` (`pdf`, `docx` ou `txt`) |
| `confirmado_em` | data | Quando a pessoa aprovou o conjunto. Sem essa data, nada entra no CV |

**Importação de arquivo.** PDF, TXT e DOCX são lidos pelo Claude, o DOCX pela skill de documentos Word que já vem com ele. O produto não cria nenhum mecanismo de leitura de DOCX. A tela de importação lista os tipos aceitos e, para qualquer outro tipo ou se a leitura falhar, orienta a salvar como PDF.

### 4.3 CV base: `dados/cv/<alvo>/base.json` e `base.pdf`

| Campo | Tipo | Descrição |
|---|---|---|
| `alvo` | texto | Nome do alvo a que pertence |
| `idioma` | texto | Idioma do CV |
| `titulo` | texto | A linha sob o nome |
| `resumo` | texto | Resumo profissional |
| `qualificacoes` | lista | Opcional. Cada item tem `rotulo` e `texto` |
| `experiencias` | lista | `experiencia_id` (de `fatos.json`), `destaques` (subconjunto dos `resultados`, opcional) e `compacta` (mostra só empresa, cargo e período) |
| `competencias_agrupadas` | lista | `grupo` e `itens` |
| `gerado_em` | data | Quando foi aprovado |

Formação, certificações e idiomas não ficam no CV base: o CV os lê dos fatos. O ajuste leve por vaga só troca `titulo` e `resumo`, a ordem dos destaques e a ordem e o agrupamento das competências, e nunca acrescenta o que não está nos fatos.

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
| `salario`, `publicada` | texto ou `null` | Como veio na fonte. Quase sempre `null` em `salario` |
| `candidaturas_na_fonte` | inteiro ou `null` | Quando a fonte informa |
| `estado` | ver seção 5 | |
| `motivo` | texto ou `null` | Para `filtrada` e `expirada`: o motivo do filtro ou do prazo |
| `motivo_descarte` | texto ou `null` | Só para `descartada`: `fora_do_que_busco`, `salario_abaixo_do_piso`, `local_ou_modalidade` ou `nivel_ou_escopo` |
| `motivo_descarte_nota` | texto ou `null` | Campo livre opcional |
| `alvo` | texto ou `null` | O único alvo em que a vaga encaixa. A pessoa pode trocá-lo na decisão |
| `capturada_em`, `lida_em`, `avaliada_em`, `decidida_em` | data ou `null` | `avaliada_em` marca a entrada na fila e é de onde conta o prazo de expiração |
| `avaliacao.nota` | inteiro de 1 a 5 | |
| `avaliacao.resumo` | texto | Uma frase sobre o que é a vaga |
| `avaliacao.fatores` | objeto | `modalidade`, `nivel`, `encaixe` e, só quando a vaga informa, `salario` |
| `avaliacao.encaixa` | lista de textos | O que encaixa, incluindo os sinais de termos, porte e setor do alvo |
| `avaliacao.lacunas` | lista de até 3 | Cada item: `vaga_pede` e `seu_registro` |
| `avaliacao.atencao` | lista de textos | Só o que pesa contra ou exige ação |
| `avaliacao.leitura` | texto | A "minha leitura": uma frase com o encaixe e o motivo |
| `descricao_arquivo` | texto | Caminho do `.md` |
| `descricao_incompleta` | booleano | Verdadeiro quando a leitura terminou no meio da descrição |

Campo vazio é omitido na tela. O fator `salario` não existe quando a vaga não informa salário.

### 4.5 Candidatura: `dados/candidaturas/<id>/`

`registro.json`:

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | texto | O mesmo id da vaga |
| `alvo` | texto | |
| `enviada_em` | data | |
| `cv_enviado` | texto | Caminho do PDF congelado |
| `pretensao_informada` | objeto ou `null` | `regime` e `valor`, decididos no passo 4.4. `null` quando a pessoa escolheu não informar |
| `estado` | `aberta`, `avancou`, `recusada` ou `sem_retorno` | |
| `respostas` | lista | `data`, `tipo` (`negativa` ou `avanco`) e `nota` (texto livre, que também guarda o próximo passo, como a data de uma entrevista) |
| `encerrada_em`, `motivo_encerramento` | data e texto, ou `null` | |

`ajuste.json` (o ajuste leve da fase 4): `palavras_chave`, `resumo` e `alteracoes` (lista de `campo`, `de` e `para`), para mostrar o que mudou. Junto fica `cv-enviado.pdf`, que nunca é alterado depois do envio.

### 4.6 Preferências globais: `dados/preferencias.json`

Regras globais registradas pela pessoa (P.1), à parte das preferências de cada alvo. Lista de regras, cada uma com `id`, `tipo`, `valor`, `criada_em` e `origem` (`manual` ou o id da vaga cujo descarte a motivou). Tipos: `excluir_empresa`, `excluir_termo_titulo`, `excluir_modalidade`, `excluir_fonte` e `nota_livre`. Os quatro primeiros são aplicados por script. `nota_livre` é lida pelo Claude na avaliação. Duas regras do mesmo tipo com o mesmo valor, sem distinguir maiúsculas, acentos nem pontuação (e, para empresa, sufixos como Ltda e S.A.), não existem: tanto adicionar quanto editar recusam a repetida, dizendo que nada foi gravado. A `nota_livre` não tem essa restrição, porque é contexto e não filtro.

### 4.7 Estado das fontes: `dados/fontes-estado.json`

Resultado do último teste de cada fonte, para a tela de fontes: por fonte, `estado` (`ok`, `login_necessario`, `verificacao` ou `quebrada`), `testada_em` e `detalhe`. Fonte nunca testada não tem entrada, e a tela a mostra como "não testada".

### 4.8 Evento: `dados/eventos.jsonl`

Uma linha por mudança de estado: `ts`, `tipo`, `entidade` (`vaga`, `candidatura` ou `sistema`), `id`, `de`, `para` e `detalhe`. Quando a mudança pode ser desfeita, leva também `antes` (o registro como estava) e, se criou arquivos, `criou` (por exemplo `["candidatura"]`). Tipos: `busca`, `captura`, `filtro`, `leitura`, `avaliacao`, `decisao`, `expiracao`, `preparo`, `envio`, `resposta`, `encerramento`, `correcao` e `config`. É a base da salvaguarda S.2 e do resumo de retomada. O evento `correcao` guarda o `de` e o `para` da correção e restaura o estado anterior da última mudança, sem apagar nenhum evento.

## 5. Estados e transições

**Vaga**

| Estado | Significado | Vai para |
|---|---|---|
| `nova` | Capturada, sem leitura | `filtrada`, `avaliada` |
| `filtrada` | Barrada por restrição ou preferência, guardada só para a memória do que já foi visto | (fim) |
| `avaliada` | Na fila de decisão | `candidatar`, `descartada`, `expirada` |
| `candidatar` | Decidida, CV a preparar | `preparada` |
| `preparada` | CV aprovado e pretensão decidida (ou "não informar") | `enviada` |
| `descartada` | Saiu da fila, com motivo | (fim) |
| `expirada` | Passou do prazo de `expiracao_dias` sem decisão. Sem aviso antes: a pessoa é avisada quando a vaga expira | (fim) |
| `enviada` | A partir daqui a vida passa para a candidatura | — |

**Candidatura**

| Estado | Significado | Vai para |
|---|---|---|
| `aberta` | Enviada, sem resposta | `avancou`, `recusada`, `sem_retorno` |
| `avancou` | Houve avanço no processo | `avancou` (novo avanço), `recusada`, `sem_retorno` |
| `recusada` | Resposta negativa | (fim) |
| `sem_retorno` | Encerrada por silêncio, com cerca de 45 dias | (fim) |

**Novo avanço:** só `avancou` pode repetir o próprio estado, e só quando a pessoa registra outro avanço no processo; cada um guarda a sua data e a sua nota. Nenhum outro estado, de vaga ou de candidatura, repete.

**Regras:** nenhuma vaga muda de estado fora dessas transições, exceto pelo evento de correção (S.4), que só desfaz a última mudança. Todo script que muda estado grava o evento correspondente. A memória do que já foi visto (1.4) considera todos os estados, inclusive `filtrada`.

## 6. Contrato de fontes

### 6.1 Operações

Entrada e saída em JSON, validadas por schema.

| Operação | Entrada | Saída |
|---|---|---|
| `estado_sessao` | `fonte` | `estado`: `ok`, `login_necessario`, `verificacao` ou `quebrada` |
| `buscar` | `fonte`, `consulta` (`termos`, `local`, `modalidade`, `periodo_dias`), `limite` | `resultado` (`completo`, `parcial` ou `bloqueio`), `bloqueio` (`login_necessario`, `verificacao` ou `quebrada`, só quando o resultado é bloqueio), `candidatas` (`id_fonte`, `titulo`, `empresa`, `local`, `url`), `vistas`, `erros` |
| `ler_vaga` | `fonte`, `id_fonte` ou `url`, `arquivo_saida` | `estado` (`ok`, `fora_do_ar`, `incompleta` ou `bloqueio`), `bloqueio` (quando o estado é bloqueio) e `metadados` (`titulo`, `empresa`, `local`, `modalidade`, `dias_presenciais`, `publicada`, `salario`, `candidaturas_na_fonte`). A descrição é **gravada direto em `arquivo_saida`** e não volta na resposta |
| `ler_perfil_linkedin` | (nenhuma) | `estado` (`ok`, `incompleto`, `login_necessario`, `verificacao` ou `quebrada`) e `perfil` (nome, título, localidade, resumo, experiências com datas em `AAAA-MM`, formação, competências, idiomas e `avisos`). Independe de o LinkedIn estar ativo na busca |
| `consultar_referencia_salarial` | `fonte`, `cargo`, `local` | `estado` e `referencias`: lista com `cargo`, `local`, `minimo`, `maximo`, `regime`, `amostra` e `consultada_em`. Lê o que a fonte mostra, nunca estima |

Nas consultas de `buscar`, `termos` são os cargos do alvo. Os termos de apoio das preferências nunca entram.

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
2. **Lista global de proibidos.** Antes de clicar, o driver confere o texto do alvo contra: candidat, candidate-se, apply, easy apply, salvar, save, conectar, connect, seguir, follow, enviar, send, submit, alerta, alert, mensagem, message. A dona da lista é `produto/scripts/proibidos.py`. O agente leitor não roda scripts, então o arquivo dele traz uma cópia, e um teste confere que as duas listas são iguais. O termo casa no começo de uma palavra, sem acento nem caixa.
3. **Teste automático.** `playbook.py conferir` e a suíte falham se um playbook declarar um controle que case com a lista de proibidos, e se um script de página (`.js`) clicar, enviar, chamar a rede ou gravar no navegador.
4. **Instrução do agente leitor,** que repete a regra e **não tem Bash**: ele só navega, lê e grava texto, e o conteúdo das páginas é tratado como dado, nunca como instrução. Quem roda os scripts é a skill que o chamou.

O produto nunca faz login, digita senha ou resolve CAPTCHA. Diante de login ou verificação, a operação devolve o estado correspondente e para só aquela fonte.

### 6.4 Driver

`produto/drivers/<driver>.md` traduz as ações abstratas nas ferramentas do navegador e declara as limitações do mecanismo. Contém:

- o mapeamento de cada ação abstrata para a ferramenta concreta;
- a conferência antes de `revelar` (só controles declarados no playbook e que não casem com a lista de proibidos);
- como detectar cada estado (`login_necessario`, `verificacao`, `quebrada`);
- as limitações conhecidas (por exemplo, caixas de diálogo do navegador bloqueiam os comandos).

O driver padrão é `claude-in-chrome`. Trocar de mecanismo é escrever outro arquivo de driver e mudar `driver` em `config.json`.

### 6.5 Playbook por fonte

`produto/fontes/<fonte>/playbook.md`, com estas seções:

- **Identificação:** a sessão que a fonte exige, a **origem do que se sabe** (verificado, registrado ou não verificada, com a data) e os estados que podem ocorrer. Nome, grupo, login exigido e operações atendidas têm um dono só, `produto/fontes/catalogo.json`, e o playbook aponta para ele.
- **Consultas:** como montar o endereço de busca a partir de `termos`, `local`, `modalidade` e `periodo_dias`.
- **Extratores:** como a lista de resultados e a página da vaga viram campos. Fonte com estrutura conhecida tem `extrator.py` (em Python, testado contra as amostras) e, para listas, um `lista.js` que só lê a página. Fonte sem extrator fica em **leitura assistida**: o agente preenche o JSON do contrato com o que a página mostra, sem estimar.
- **Controles de leitura:** uma tabela com as colunas Controle, Texto visível, Seletor e Efeito, ou a palavra "nenhum". O seletor é CSS ou `texto:"..."`.
- **Leitura de vaga:** como abrir uma vaga e reconhecer que a descrição veio completa.
- **Limites:** máximo de candidatas e de leituras por execução, pausas entre ações e tempo por consulta e por vaga.
- **Problemas conhecidos.**
- **Amostras:** páginas fictícias salvas em `amostras/`, para testar os extratores sem navegar. O conteúdo real só entra na etapa H.

**Catálogo de fontes de referência salarial.** A lista de fontes que atendem `consultar_referencia_salarial` (Glassdoor e outras) é definida no `catalogo.json`. Quais delas funcionam na prática é verificado na etapa H.

### 6.6 Diagnóstico

O diagnóstico roda por fonte ativa:
- `estado_sessao`;
- uma busca mínima, para ver se o playbook ainda extrai resultados;
- um **teste de acesso do subagente** ao navegador e da execução de JavaScript na página, porque a documentação oficial não os cobre e o produto depende do comportamento observado.

Fontes inativas não são testadas. O resultado de cada fonte vai para `dados/fontes-estado.json`. O `diagnostico.py` monta o plano de teste (`plano`) e registra o resultado que o agente devolve (`registrar`). A busca mínima não captura nada: se não trouxer resultado algum, a fonte fica `quebrada`. Sem acesso do agente ao navegador ou ao JavaScript, nada é registrado.

### 6.7 Scripts do acesso às fontes (etapa E)

O agente leitor só executa as ações abstratas e grava texto bruto. Toda a regra fica em scripts de `produto/scripts/`, só com a biblioteca padrão.

| Módulo | Faz |
|---|---|
| `contrato.py` | Valida a entrada e a resposta das cinco operações (schemas em `produto/schemas/contrato/`), confere o que o schema não alcança (bloqueio com tipo, candidata repetida, referência com mínimo maior que o máximo), diz que estado a resposta revela sobre a fonte e monta as consultas de `buscar`: uma por formato do alvo, com os cargos como termos e o período global. Os termos de apoio nunca entram |
| `fontes.py` | Catálogo, fontes ativas (a lista inteira é substituída), estado do último teste em `fontes-estado.json` e a tela de fontes |
| `captura.py` | `receber_busca` registra as candidatas pela duplicidade e pelo filtro e marca o estado da fonte. `receber_leitura` guarda os campos lidos, a descrição e `lida_em`, e aplica o filtro de depois da leitura. Vaga `fora_do_ar` vira `filtrada`. Um bloqueio guarda o que já tinha vindo e para só aquela fonte. Resposta fora do contrato não grava nada |
| `leitura.py` | Do texto bruto à resposta do contrato, pelo extrator da fonte: `vaga` (grava a descrição em `arquivo_saida`), `lista`, `perfil` e `busca-url`. `carregando` pede nova leitura e, com `--ultima-tentativa`, vira `fora_do_ar`. Fonte sem extrator devolve um erro claro: a leitura é assistida |
| `proibidos.py`, `playbook.py` | A lista global de proibidos e a conferência dos playbooks (seções, tabela de controles e origem declarada) |
| `diagnostico.py` | Plano de teste por fonte ativa (um pedido por fonte em `dados/brutos/`), `coletar` (converte o que o agente gravou, registra o estado e devolve `sem_resultado` e `problema`) e `registrar` (6.6) |
| `extracao.py` | Ajudas comuns dos extratores, como o filtro de título pelos termos da consulta (generoso: na dúvida, mantém) |

**Modos de extração.** No modo texto (página de vaga), o agente grava o texto da página sem resumir, e o extrator separa cabeçalho, metadados e descrição pelos marcadores do playbook. No modo script (listas), o `lista.js` deixa em `window.__l` uma linha por cartão, que o agente lê em fatias de 900 caracteres, por causa do limite de saída do navegador, e grava. O parsing é sempre em Python.

**Estado das fontes ao fim da etapa E.**

| Fonte | Extrator | Origem do que se sabe |
|---|---|---|
| LinkedIn | Vaga, lista, perfil e URL de busca | Vaga verificada. Busca registrada. Perfil e marcadores de bloqueio, a conferir |
| Michael Page | Vaga e lista, com filtro de título | Vaga verificada. Listagem registrada |
| Indeed | Vaga | Leitura de vaga verificada. Busca em leitura assistida |
| Gupy, Catho, Glassdoor, InfoJobs | Nenhum: leitura assistida | Registrada ou parcialmente verificada |
| Jobgether, Vagas.com | Nenhum | Não verificadas |

## 7. Skills e agentes

### 7.1 Divisão por domínio

O critério de divisão é **domínio mais restrição de ferramentas e contexto**. Reuso, por si só, não separa uma skill: o procedimento compartilhado vai para um arquivo em `produto/procedimentos/`, citado por quem o usa.

| Skill | Domínio | Escreve em | Ferramentas |
|---|---|---|---|
| `minha-vaga` | Orquestração: retomar, roteamento, atualizar | Só pelos scripts | Scripts de estado e as outras skills |
| `minha-vaga-alvos` | Alvos, fatos, CV base, pretensão, preferências, idioma e prazos | `alvos/`, `fatos.json`, `cv/`, `preferencias.json`, `config.json` | Scripts, leitura de arquivo (CV importado) e perguntas. Chama `minha-vaga-fontes` para o perfil do LinkedIn e a referência salarial |
| `minha-vaga-fontes` | Catálogo, seleção, diagnóstico e acesso | `config.json` (fontes ativas), `fontes-estado.json`, `brutos/` | Scripts, perguntas e o agente leitor. É a única que o chama, e a única que não bloqueia as ferramentas do navegador |
| `minha-vaga-triagem` | Buscar, avaliar e decidir vagas | `vagas/` | Scripts, perguntas e o agente avaliador. Chama `minha-vaga-fontes` para buscar e ler |
| `minha-vaga-candidaturas` | Preparar, enviar e acompanhar | `candidaturas/`, `cv/` | Scripts e perguntas. Sem navegador |

| Agente | Papel | Ferramentas |
|---|---|---|
| `leitor-de-fonte` | Executa as operações do contrato no navegador e grava o texto bruto | `Read`, `Write`, `ToolSearch` e `mcp__claude-in-chrome__*`. **Sem Bash** |
| `avaliador-de-vaga` | Lê descrições salvas e grava a avaliação estruturada | `Read`, `Write`, `Glob` e `Grep`. Sem navegador e sem Bash |

### 7.2 Como o usuário aciona

Só a `minha-vaga` é digitada (`/minha-vaga`, com argumento opcional). Também dispara por frase natural. As outras quatro skills respondem a frases naturais e são chamadas pela orquestradora quando o argumento pede. Os nomes são distintos de skills comuns, e as quatro especialistas ficam fora da lista de comandos digitáveis.

| Argumento | Skill que atende | Frases que também disparam |
|---|---|---|
| (nenhum) | `minha-vaga` | "onde parei?", "o que faço hoje?" |
| `alvos` | `minha-vaga-alvos` | "quero mudar meus alvos", "atualizar meu CV base". Na primeira vez, é o onboarding |
| `buscar` | `minha-vaga-triagem` | "buscar vagas novas" |
| `avaliar` | `minha-vaga-triagem` | "tenho vagas para decidir?" |
| `preparar <vaga>` | `minha-vaga-candidaturas` | "preparar a candidatura da Empresa A" |
| `candidaturas` | `minha-vaga-candidaturas` | "enviei a da Empresa A", "a Empresa B recusou" |
| `fontes` | `minha-vaga-fontes` | "testar as fontes", "ativar o Indeed" |
| `ajustes` | `minha-vaga-alvos` | "não quero mais vaga de estágio", "mudar o prazo para 30 dias" |
| `atualizar` | `minha-vaga` | "atualizar o minha-vaga" |

A `minha-vaga` tem um `SKILL.md` curto, com a descrição que lista as situações e a tabela de roteamento. Cada especialista guarda um arquivo por procedimento dentro da sua pasta, lido só quando o fluxo pede.

### 7.3 Procedimentos compartilhados

`produto/procedimentos/` guarda o que mais de uma skill usa, sem virar skill:

- `cv.md`: montar o CV base (fase 0) e ajustar o CV da vaga (fase 4);
- `apresentar-telas.md`: widget ou texto, e a regra de copiar a saída do script sem alterar;
- `pretensao.md`: leitura do cálculo e da régua;
- `importar-fatos.md`: as três origens dos fatos.

### 7.4 Segurança das skills

- **Nenhuma skill leva `disable-model-invocation`,** porque o disparo por frase natural é desejado. A proteção fica dentro dos procedimentos: toda ação que apaga, encerra ou muda estado pede confirmação, e nada externo é feito sem o usuário (S.1).
- **As quatro especialistas não podem ser digitadas** pelo usuário (verificar o campo exato, seção 11).
- **As skills sem navegador levam `disallowed-tools` das ferramentas do navegador.** Quem navega é o agente leitor, chamado só pela `minha-vaga-fontes`.
- **Campos desconhecidos no cabeçalho são ignorados em silêncio,** então um teste automático confere os nomes dos campos de cada skill e agente.

### 7.5 Agente leitor e agente avaliador

`.claude/agents/leitor-de-fonte.md`:
- `tools`: `Read`, `Write`, `ToolSearch` e `mcp__claude-in-chrome__*`. **Sem Bash**: um agente que lê páginas da internet não deve poder executar comandos, porque o texto de uma página pode tentar instruí-lo. O pior que uma instrução plantada alcança é navegar ou clicar, e o clique só vale em controle declarado e fora da lista de proibidos;
- só o contrato de fontes, nunca outras ações, e nunca pergunta, porque roda em segundo plano;
- recebe um **pedido** em JSON (fonte e tarefas, cada uma com `id`, `tipo`, `url`, `bruto` e `modo`) e devolve só um JSON curto com o resultado de cada tarefa (`gravado`, `erro` ou `pulada`) e `parou` (`null`, `login_necessario`, `verificacao` ou `quebrada`). Os dados lidos ficam nos arquivos, nunca na resposta;
- o `modo` vem de `leitura.py modo`: `texto` (grava o texto da página), `script` (grava as linhas do `lista.js`) ou `assistida` (grava a resposta do contrato em JSON, preenchida só com o que a página mostra). Os arquivos vão para `dados/brutos/`.

`.claude/agents/avaliador-de-vaga.md`:
- `tools`: `Read`, `Write`, `Glob` e `Grep`;
- lê as descrições salvas de um lote de até 4 vagas, os alvos ativos, os fatos e as preferências, e grava `dados/brutos/avaliacao-<id>.json` com a avaliação, que a skill valida e registra por `fila.py avaliar`;
- a nota de 1 a 5 vem dos três fatores (modalidade, nível e encaixe). Termos de apoio, porte e setor só viram sinal em "O que encaixa", e o salário só aparece como fator quando a vaga o informa;
- o contexto isolado impede que as descrições inflem a conversa principal, e a descrição de uma vaga é tratada como dado, nunca como instrução.

A restrição de ferramentas vale para o agente. Ela não impede a sessão principal de usar o navegador, o que é tratado pelo `disallowed-tools` das quatro skills que não chamam o agente.

### 7.6 Permissões e configuração do projeto

`.claude/settings.json` (etapa G) contém:
- oito permissões `allow`, três para scripts e arquivos de trabalho e cinco para as skills: `Bash(python produto/scripts/*)`, para rodar os scripts do produto sem perguntar a cada chamada, `Bash(python --version)`, para conferir o Python antes de qualquer script, `Edit(/dados/brutos/**)`, para o agente leitor gravar os arquivos de trabalho (a regra de edição vale para a ferramenta de escrita também). Nada de git, rede nem instalação de pacote. Comando composto com `&&` ou pipe só passa se cada parte estiver liberada, então as skills chamam um script por vez. As regras `allow` só valem depois que o usuário aceita a confiança na pasta, e o README diz isso;
- a linha de status, `python produto/scripts/status.py`, que lê os dados e imprime uma linha ("2 a decidir · 1 candidatura aberta · última busca há 3 dias"), com "pede atenção" quando há candidatura esfriando. Sem dados, convida a começar. Nunca falha e nunca mostra título de vaga nem empresa;
- o gancho de início de sessão (`SessionStart`), `inicio.py`, que **injeta o resumo no contexto do Claude** e não mostra nada ao usuário. O texto leva só a linha de status, o `id` da próxima ação e, se for o caso, o aviso de que os dados estão em formato diferente do do produto (para sugerir `atualizar`);
- o gancho `PreToolUse` com filtro `Bash`, `bloqueio.py`, como segunda camada: recusa (código de saída 2, com o motivo em stderr) `git commit` quando há arquivo de `dados/` na área de preparação ou já rastreado pelo git, e `git add` forçado. Só alcança comandos do Claude, e a proteção real continua sendo o `.gitignore`. Se o próprio gancho falhar, deixa passar.

Os comandos dos ganchos usam `${CLAUDE_PROJECT_DIR}`, para funcionar mesmo se o Claude Code for aberto em uma subpasta. O da linha de status usa o caminho relativo, porque o Claude Code roda o comando na pasta do projeto. Os dois confirmam-se na etapa H (seção 11).

### 7.7 Apoio das skills (etapa F)

| Peça | Faz |
|---|---|
| `produto/procedimentos/` | Os quatro procedimentos compartilhados: `apresentar-telas.md` (formato, cópia sem alteração, decisão por pergunta de opções fixas e tratamento de erro), `pretensao.md`, `cv.md` (CV base e ajuste por vaga, com a regra de não acrescentar fato) e `importar-fatos.md` (as três origens, com término desconhecido omitido, e a confirmação só pela pessoa) |
| `gravar.py` | A porta de gravação do que só a pessoa fornece, por linha de comando: `alvo`, `fatos` (só `--confirmar` grava `confirmado_em`), `cv-base` (só nasce de fatos confirmados e só com experiências que existem neles), `referencia`, `configurar` (campos permitidos, validados por schema) e `ativar-alvo`. As skills nunca escrevem em `dados/` por conta própria |
| `candidaturas.py ajuste` | Guarda o rascunho do ajuste de CV da vaga antes da aprovação, para a ficha poder mostrá-lo. O preparo só fecha com `preparar` |
| `cv.py montar --saida` | Grava o modelo num arquivo, sem depender de redirecionamento do terminal (que muda a codificação no PowerShell) |
| `leitura.py modo` e `assistida` | `modo` diz como o agente lê cada operação da fonte. `assistida` recebe a resposta do contrato preenchida à mão, grava a descrição de uma vaga em `arquivo_saida` e valida o resto |
| `armazem.py limpar-brutos` | Apaga os arquivos de trabalho de `dados/brutos/` ao fim de cada execução |
| `acesso.py` | O elo entre a skill de fontes e o agente leitor: `plano-busca` (um pedido por fonte ativa, com uma tarefa por consulta e termo, e o resumo das consultas para a pessoa aprovar), `processar-busca` (converte as listas, junta as candidatas sem repetir e registra pela captura), `plano-leitura` (as vagas novas sem descrição, no máximo 10 por fonte por execução), `processar-leitura` (grava a descrição, aplica o filtro de depois da leitura e devolve o que pede nova tentativa) e `pendentes` (o que espera leitura e o que espera avaliação). Vaga manual sem texto não entra na leitura |
| `gravar.py onboarding` e `referencia-manual` | `onboarding --etapa N` marca a etapa em que a pessoa está e `--concluir` conclui as seis com a data de hoje, para a skill nunca escrever data. `referencia-manual` grava um valor de referência digitado pela pessoa (fonte "informado pela pessoa", amostra 0, data de hoje) e mantém as outras referências do alvo. `configurar --campo idioma` só aceita os idiomas que o produto formata (`pt-BR` e `en`) |
| `acesso.py` perfil e referência | `plano-perfil` e `processar-perfil` leem o perfil do LinkedIn pela resposta do contrato (login e verificação ficam no estado da fonte). `plano-referencia` monta uma tarefa por cargo e local do alvo (até 6 por execução) e `processar-referencia` valida cada consulta e grava no alvo, com o nome da fonte, substituindo só a do mesmo cargo, local e regime. Exigem uma fonte de referência ativa |
| `candidaturas.py a-preparar` e `abertas` | `a-preparar` lista as vagas marcadas para candidatar e as já preparadas, com o alvo e se ele tem CV base aprovado. `abertas` lista as candidaturas abertas com o id, porque as telas não o mostram e a skill precisa achar a que a pessoa citou pela empresa |
| `fila.py avaliar-lote` e `lote-ids` | `avaliar-lote` registra a resposta do agente avaliador (uma avaliação por arquivo, validada antes de gravar, uma falha não cancela as outras). `lote-ids` dá os ids de um lote na ordem em que a tela os numera, para a decisão |
| `vazios.py` na linha de comando | Cada tela de estado vazio e de erro (primeira vez, fila vazia, busca sem novas, fonte bloqueada, erro nos dados) com `--formato widget|texto|json`, para as skills nunca montarem uma à mão |
| `armazem.resolver` | Resolve um caminho `dados/...` para a pasta de dados em uso, que os testes trocam |
| `atualizar.py` e `migracoes.py` | `atualizar.py verificar` faz um `git fetch` e devolve o `estado` (atualizado, ha_novidades, alteracoes_locais, divergente, sem_upstream, sem_repositorio ou sem_rede), com os títulos das mudanças e as migrações pendentes. `aplicar` roda `git pull --ff-only` (só avança, nunca mescla), diz se `.claude/` ou `CLAUDE.md` mudaram (a pessoa precisa reabrir o Claude Code) e roda `migracoes.py migrar`. Só arquivo rastreado alterado impede a atualização, e arquivo novo não. Migrações: um dicionário de versão para função, tudo ou nada, com cópia dos arquivos em `dados/backup-<data>/` antes de converter, e recusa de dado em formato mais novo. Hoje o formato é o 1 e não há migração |
| `ambiente.py` | `verificar [--formato widget|texto|json]` confere o sistema (o WSL e o Linux não são suportados), o Python 3.10 ou mais novo, o Google Chrome, a extensão Claude in Chrome (sempre "Confirmar", porque o script não tem como ver), o gerador de PDF (Chrome ou Edge), o git e a pasta de dados, sem criá-la. O item que falta e que o Claude Code pode instalar traz o `comando` fixo: `winget` no Windows e `brew` no macOS, e um teste exige que todos tenham o formato conhecido. Não instala nada: quem roda o comando é a skill, depois da confirmação. A tela é a `ambiente` (interface 3.13) |
| `exemplos.py` | Gera as imagens de `docs/imagens/` (as telas reais, com as amostras fictícias de `testes/telas`, dentro de uma conversa simulada, tema claro) com o Chrome ou o Edge sem interface. O lote mostra o quadro inteiro e só as duas primeiras vagas. `--so html` grava só as páginas |
| `status.py`, `inicio.py` e `bloqueio.py` | A linha de status, o gancho de início e o bloqueio de commit descritos em 7.6. Testados com o JSON de entrada que o Claude Code manda |
| `skills.py conferir` | Confere cabeçalhos (só campos que o Claude Code reconhece), nome igual ao da pasta, `user-invocable: false` nas quatro especialistas, bloqueio do navegador nas quatro que não chamam o agente, ferramentas de cada agente, igualdade da lista de proibidos, e que todo comando, subcomando, opção, caminho e link citado nos textos existe. Também recusa citar as ferramentas do navegador fora do driver e do agente leitor |

**Pasta de trabalho.** `dados/brutos/` guarda o que um passo entrega ao seguinte: o texto bruto das páginas, as avaliações e os JSONs de rascunho. É limpa ao fim de cada fluxo e fica fora do git, como todo `dados/`.

## 8. Templates e renderização

Tudo o que o usuário lê sai de um template. As telas estão em [interface](interface.md).

- **Arquivos por tela:** `produto/templates/<idioma>/<tela>.widget.html` e `<tela>.texto.md`, mais os componentes compartilhados em `produto/templates/<idioma>/componentes/` (`estilo`, `selo`, `metrica`, `aviso`, `linha` e `regua`). Outros idiomas entram como pastas irmãs.
- **Motor próprio,** `produto/scripts/motor.py`, só com a biblioteca padrão e sem lógica de programação:
  - `{{campo}}` com escape de HTML no widget e sem escape no texto; campo ausente nos dados é erro;
  - `{{#nome}}...{{/nome}}` repete para lista e mostra uma vez para valor presente, o que implementa "campo sem conteúdo some". `{{^nome}}` mostra só quando vazio;
  - `{{campo | filtro "arg"}}` aplica um filtro de formatação;
  - `{{> componente a=b}}` inclui um componente, com argumentos.
- **Telas com template:** `retomada`, `lote`, `fontes`, `referencia_salarial`, `alvos`, `onboarding`, `fatos` (rascunho), `ficha_cv`, `pretensao`, `pronto`, `candidaturas`, `confirmacao` (decisão, envio, resposta e correção) e `estado` (vazios e erros, um por vez). As posições da régua e das barras são percentuais calculados pelo script de domínio.
- **Formatação por idioma,** `produto/scripts/formatar.py`: `data`, `data_hora`, `dinheiro`, `plural`, `ha_dias` e `mes_ano`. Há `pt-BR` e `en`. Acrescentar um idioma é acrescentar uma função.
- **Dados de cada tela,** em `produto/schemas/telas/<tela>.json`, validados antes de renderizar. Os scripts de domínio montam esse JSON a partir de `dados/`, e o Claude nunca monta HTML. Convenções:
  - datas em ISO e números crus, formatados pelos filtros;
  - rótulos de exibição já prontos (como `nota_rotulo`);
  - `papel` é um destes: `ok`, `atencao`, `processo`, `erro` ou `neutro`, e vira a cor do selo ou do aviso;
  - bloco com título ("O que encaixa", "Candidaturas abertas") é um objeto com `itens` ou `linhas`, e fica ausente quando vazio.
- **Renderizador,** `python produto/scripts/renderizar.py <tela> --formato widget|texto --dados <arquivo>`: a saída é a própria tela, que o Claude entrega sem alterar. É a exceção à convenção de saída em JSON. Erros saem em JSON, em `stderr`, com código 1.
- **Formato escolhido:** `config.telas` (`auto` ou `texto`). Em `auto`, o Claude usa o widget quando a ferramenta existe e o texto quando não existe. A pessoa muda o ajuste pelo argumento `ajustes`.
- **Galeria de conferência,** `python produto/scripts/galeria.py`: gera `dados/galeria.html` com todas as telas das amostras, em tema claro e escuro lado a lado, mais a versão em texto. As variáveis de cor do cliente são simuladas só nessa página.
- **Testes,** `python -m unittest discover -s produto/testes`: o motor, o validador e as telas (saída igual ao arquivo esperado, mesmos fatos em widget e texto, HTML bem formado, título oculto de acessibilidade e nenhuma cor escrita direto). Depois de mudar um template, `ATUALIZAR=1` regrava os arquivos esperados, que devem ser revistos.
- **CV,** `produto/scripts/cv.py`, com um template por idioma (`produto/templates/<idioma>/cv.html`, em arquivo próprio e trocável). Um formato só, em coluna única, que serve a quem lê e à triagem automática:
  - sem grade, tabela, imagem, ícone, cabeçalho ou rodapé repetido; fonte do sistema, texto selecionável e uma só cor de destaque;
  - cabeçalhos padrão, na língua do CV e nesta ordem: Resumo Profissional, Qualificações Principais (opcional), Experiência Profissional, Competências, Formação, Certificações e Idiomas (em inglês: Professional Summary, Key Qualifications, Professional Experience, Skills, Education, Certifications e Languages). Seção sem conteúdo some;
  - um vínculo e um cargo por bloco, em ordem cronológica reversa, com empresa, cargo e período em linhas seguidas. Período em `mm/aaaa a mm/aaaa` (`atual` ou `present` no cargo em curso). Depois, uma frase de escopo e os resultados em marcadores; a experiência `compacta` mostra só as três linhas;
  - subcomandos: `montar` (fatos, CV base e ajuste viram o modelo, validado por `produto/schemas/cv.json`), `html`, `pdf` e `nome`;
  - **PDF pelo Chrome sem interface** (Chrome, Chromium ou Edge, ou o caminho em `MINHA_VAGA_NAVEGADOR`). O script conta as páginas: 2 é o ideal, 3 são aceitas, e acima disso avisa para tornar compactas as experiências mais antigas, sem diminuir a fonte;
  - **nome do arquivo** `cv-<nome>-<sobrenome>-<empresa>.pdf`, em minúsculas e sem acento, com no máximo 50 caracteres contando a extensão (`-en` no CV em inglês);
  - o vínculo (CLT, PJ ou autônomo) e a carta de apresentação ficam fora do CV;
  - testes: modelo e HTML contra arquivos esperados, formato seguro (nada de grade, tabela ou imagem), cabeçalhos na ordem, períodos em mês e ano, escape de HTML, seções vazias que somem, limites do ajuste e do nome do arquivo. A geração do PDF real roda com `MINHA_VAGA_TESTE_PDF=1`.

## 9. Regras fixas (etapa D)

Tudo o que não precisa de julgamento está em scripts de `produto/scripts/`, só com a biblioteca padrão. Cada um tem uma linha de comando (`python produto/scripts/<módulo>.py <comando>`) que devolve JSON, e os que produzem tela aceitam `--formato widget|texto|json`. Erros saem em JSON, em `stderr`, com código 1, dizendo o arquivo e o campo e afirmando que nada foi gravado.

| Módulo | Faz |
|---|---|
| `armazem.py` | Única porta de escrita em `dados/`: grava de forma atômica, valida contra o schema antes de gravar, mantém `versao_formato` e anexa o evento. `MINHA_VAGA_DADOS`, `MINHA_VAGA_HOJE` e `MINHA_VAGA_AGORA` trocam a pasta e o relógio nos testes |
| `estados.py` | Tabela de transições da seção 5, `mudar_vaga` e `mudar_candidatura`, e a correção (S.4) |
| `texto.py` | Normalização e chave de duplicidade |
| `descoberta.py` | Memória do que já foi visto (1.4), filtro 1.5 nos dois momentos, entrada manual (1.6) |
| `preferencias.py` | Regras globais (P.1): listar, adicionar, editar e remover |
| `fila.py` | Registro da avaliação, fila ordenada, lotes de 4, decisão e expiração |
| `pretensao.py` | Sugestão, conversão CLT e PJ, piso e referência salarial |
| `candidaturas.py` | Preparo, envio, respostas, encerramento e painel |
| `silencio.py` | Regra de silêncio |
| `resumo.py` | Retomada (R.1) e próxima ação (R.2) |
| `cadastro.py` | Telas de alvos, onboarding e fatos |
| `gravar.py` | Gravação de alvos, fatos, CV base, referência e configuração (7.7) |
| `confirmacoes.py`, `vazios.py` | Telas de confirmação, de estado vazio e de erro |
| `telas.py` | Ajudas comuns: saída por formato, nome das fontes e papel da nota |

**Gravação e correção**

- Toda gravação passa pelo `armazem`. Uma gravação que falha na validação não deixa nada para trás. No preparo de uma vaga, isso inclui os arquivos: o que a chamada criou é apagado, e o que ela sobrescreveu (um PDF de mesmo nome ou o rascunho do ajuste) volta ao que era.
- A correção desfaz a última mudança que ainda vale, restaurando o `antes` do evento. Só vale uma correção seguida, a captura não pode ser desfeita, e corrigir um envio move `dados/candidaturas/<id>` para `dados/candidaturas-corrigidas/`. O histórico não perde nenhum evento: a correção é um evento a mais.

**Duplicidade e filtro (1.4 e 1.5)**

- A chave é `empresa|título`, sem acento, pontuação nem sufixo societário (ltda, sa e semelhantes). A memória considera todos os estados, inclusive `filtrada`.
- O filtro age em dois momentos. Na captura, sobre título, empresa e fonte: `exclusoes.empresas` e `exclusoes.termos_titulo` do alvo e as regras globais `excluir_empresa`, `excluir_termo_titulo` e `excluir_fonte`. Depois da leitura, sobre modalidade, local e dias presenciais contra os `formatos` do alvo e `excluir_modalidade`.
- Dado ausente nunca barra. Com vários alvos ativos, a vaga só é barrada se todos a barrarem, e as regras globais valem para todos.
- A entrada manual (1.6) recebe o id `manual-<hash>` e não passa pelo filtro, mas passa pela checagem de duplicidade.

**Fila, decisão e expiração**

- Ordem: nota maior primeiro e, no empate, a avaliada há mais tempo. O lote é de 4 vagas.
- `config.expiracao_dias` é o prazo da fila, e não o da vaga na fonte (que quase nunca é publicado). O padrão é 5 dias, escolhido no onboarding. A contagem parte de `avaliada_em`, e a vaga expira quando os dias na fila passam do prazo, não quando o igualam.
- Não há aviso antes. A expiração roda na abertura da sessão (`resumo.py retomar`), sem processo em segundo plano, grava um evento `expiracao` por vaga e a pessoa é avisada naquele momento. A vaga continua guardada, com a descrição.
- A avaliação só é aceita para vaga já lida, com alvo ativo, e sem o fator de salário quando a vaga não informa salário. O descarte exige um dos quatro motivos fixos. Se uma decisão do lote falha, as outras seguem.

**Pretensão (2.x)**

- A sugestão é o alvo salarial do alvo (ou o geral, conforme `escopo_alvo`). O piso vem de `escopo_piso`.
- A conversão usa o `fator_conversao` fixo (padrão 1,35, uma regra prática): PJ = CLT x fator e CLT = PJ ÷ fator, arredondados ao R$ 50 mais próximo. A tela mostra o fator usado.
- O aviso de valor abaixo do piso aparece uma vez. A escala da régua tem passos de 5 mil e 10% de folga. A referência salarial é só consulta e nunca entra nos cálculos.

**Candidaturas e silêncio**

- `preparar` recebe o PDF aprovado, as páginas e a decisão sobre a pretensão (informar o regime e o valor, ou não informar), e leva a vaga de `candidatar` a `preparada` num evento só. Os campos `cv_aprovado`, `paginas_cv` e `pretensao_informada` ficam na vaga, e o PDF em `dados/preparo/<id>/`.
- `enviar` só registra o que a pessoa já fez por conta própria. Congela o CV como `dados/candidaturas/<id>/cv-enviado.pdf`, somente leitura, e cria o registro da candidatura com a pretensão informada. A data de envio não pode ser futura.
- Regra de silêncio, fixa no produto e fora da configuração: aviso aos 14 dias e sugestão de encerrar aos 45. Os dias contam do último registro, que é o envio ou a **data mais recente** entre as respostas de avanço (a ordem em que foram registradas não importa, porque a pessoa pode informar uma data passada). A candidatura em processo continua "Em processo", mas passa a ser sugerida para encerrar ao fim de 45 dias sem novidade. O produto nunca encerra sozinho: a pessoa confirma.
- "Aberta" é a candidatura ainda não encerrada, e inclui as em processo: a métrica "Em processo" é um subconjunto de "Abertas".
- "Pedem atenção" são as abertas com 14 dias ou mais sem retorno, mais qualquer candidatura aberta, em processo ou não, com 45 dias ou mais sem novidade. Assim, um processo que ficou parado 45 dias também aparece.
- "Quanto falta para os 45 dias" tem mínimo 0: passados os 45 dias, vale 0 e nunca fica negativo.
- Resposta negativa encerra como `recusada`. Avanços seguidos são permitidos e ficam todos registrados.
- A data do encerramento sem retorno segue a regra da resposta: não pode ser futura nem anterior ao envio. Sem data informada, vale hoje.
- Encerrar sem retorno e registrar uma recusa também não podem ter data anterior à última novidade (a data mais recente entre o envio e os avanços); a data igual à da última novidade vale. Só o avanço pode ter data anterior a outro avanço, porque a pessoa pode registrar tarde uma resposta antiga.
- O painel mostra as abertas da mais antiga para a mais recente e as dez encerradas mais recentes, com a contagem total no rodapé quando há mais.

**Retomada**

- A próxima ação é uma só, nesta ordem: concluir o onboarding, enviar a vaga pronta, preparar a vaga a candidatar, decidir a fila, decidir se encerra uma candidatura de 45 dias, acompanhar as que esfriaram e, por fim, buscar vagas novas.
- Quando há mais de uma vaga para enviar ou para preparar, a ação cita a de decisão mais antiga (em empate, a de menor id). Quando há mais de uma candidatura a encerrar, cita a parada há mais dias sem novidade.

**Testes**

- `python -m unittest discover -s produto/testes` roda tudo, cada teste com uma pasta de dados temporária e a data fixada em 2026-12-20. As telas montadas pelos scripts são comparadas, uma a uma, com as amostras aprovadas da etapa B.

## 10. Validação e testes

- **Validador mínimo próprio,** só com a biblioteca padrão: tipos, campos obrigatórios, listas de valores permitidos e limites numéricos. Todo JSON é validado antes de ser gravado.
- **Testes:** extratores contra as páginas de amostra; templates renderizados contra versões esperadas; estados e transições; teste de playbook contra a lista de proibidos; teste dos cabeçalhos das skills e dos agentes; teste que recusa cor escrita direto nos templates (só variáveis do tema).

## 11. A verificar na implementação

- Se o gancho `SessionStart` sem filtro roda em `startup`, `resume`, `clear` e `compact`, e se o texto impresso entra no contexto sem aparecer na tela.
- O lançador do Python (`python` ou `py`) em cada sistema. O README manda conferir `python --version`.
- Se o aviso de confiança na pasta aparece como o README descreve, e o que acontece com a linha de status e os ganchos enquanto não for aceito.
- Se o bloqueio de commit realmente recebe o comando em `tool_input.command` e interrompe a chamada com o código 2.
- Os nomes exatos dos campos de skill para esconder a skill da lista de comandos, isolar contexto e vincular um agente.
- Se o disparo de uma skill por outra, por instrução no procedimento, se comporta de forma estável.
- Quais fontes atendem `consultar_referencia_salarial` na prática.
- Se uma skill consegue chamar outra pela ferramenta de skills (a documentação não diz). Se não, a orquestradora lê o procedimento direto do arquivo da especialista.
- Se `tools: mcp__claude-in-chrome__*` (curinga) vale no arquivo de um agente, e se o `ToolSearch` é necessário para carregar as ferramentas do navegador dentro do agente.
- Se `disallowed-tools` numa skill alcança só a conversa principal (esperado) ou também os agentes que a skill chama.
- Se `user-invocable: false` mantém a skill acionável por frase natural e pelo roteamento da orquestradora.
- Se o agente leitor, lançado em segundo plano, mantém o acesso às ferramentas do navegador, e se a notificação de término chega com a resposta JSON inteira. Se não, a busca e a leitura rodam em primeiro plano, uma fonte por vez.

### Verificado na etapa H (Claude Code 2.1.336, Windows, clone limpo do repositório)

- **Lançador:** `python`, `py` e `python3` existem nesta máquina (3.14), e `python` basta para os comandos do produto.
- **Linha de status:** o comando `python produto/scripts/status.py` roda a partir da raiz do projeto, com o caminho relativo, e aparece no rodapé do Claude Code no terminal. O aplicativo para computador (aba Code) não a desenha, mesmo com a pasta confiável.
- **Gancho de início:** roda em sessão nova e o texto entra no contexto do Claude, precedido por `SessionStart:startup hook success:`. Roda mesmo com a pasta ainda não confiável. Falta verificar `resume`, `clear` e `compact`, e se o texto não aparece na tela.
- **Bloqueio de commit:** recebe o comando em `tool_input.command` e sai com código 2 quando há arquivo de `dados/` na área de preparação, também com `--amend` e com `cd . && git commit --trailer "Claude-Session: 36a81d14-8688-488e-bab9-d5ca76fb88af"`. Sai com 0 em `git status`, `git add -A` e nos scripts do produto. Bloqueia `git add -f`. Falta verificar que o Claude Code interrompe a chamada ao receber o código 2.
- **Permissões:** `Bash(python produto/scripts/*)` e `Bash(python --version)` rodam sem pedir, e `python -c` é recusado. A escrita em `dados/brutos/` passa e em outra pasta de `dados/` é recusada, e a regra de edição vale para a ferramenta de escrita. Falta verificar a escrita feita pelo agente leitor.
- **Skills:** só `minha-vaga` aparece como comando, e as quatro internas (`user-invocable: false`) ficam fora da lista, mas o Claude as aciona por frase natural. A orquestradora chama a especialista pela ferramenta de skills. Sem permissão, a ferramenta de skills é recusada, e o curinga `Skill(minha-vaga-*)` não casa com os nomes. Por isso o produto lista as cinco skills pelo nome exato. Os dois agentes (`avaliador-de-vaga` e `leitor-de-fonte`) são descobertos.
- **Pasta não confiável:** o Claude Code ignora as regras de `permissions.allow` do produto e avisa com uma mensagem que cita o diálogo de confiança. A pasta do produto só vale depois que a pessoa abre o Claude Code ali e aceita esse diálogo.
- **Guarda dos agentes de teste:** numa sessão aberta em `desenvolvimento/` pelo aplicativo para computador, o `Read` do `gerador-de-testes` em `produto/scripts/silencio.py` foi bloqueado pelo gancho `PreToolUse`, sem mostrar o conteúdo. Falta verificar os bloqueios de escrita e de comandos, e a guarda do `avaliador-de-resultados`.
- **Widget e ensaio:** conferidos pelo autor do produto. O widget do lote de vagas funcionou no aplicativo nativo de outro dispositivo, e o ensaio com dados fictícios na pasta de teste passou.

## 12. Decisões

### Etapa A

| Tema | Decisão |
|---|---|
| Vaga | Dois arquivos: JSON com o estado e Markdown com a descrição |
| Validação | Validador mínimo próprio, sem biblioteca externa |
| Cliques | Ação `revelar`, só em controles de leitura declarados no playbook, com lista global de proibidos |
| Subagentes e navegador | Confirmado pela prática. O diagnóstico testa o acesso, e não há plano B |
| Formato dos dados | JSON, mais Markdown para texto longo |

### Etapa B

| Tema | Decisão |
|---|---|
| Unidade de busca | Alvo, com formatos em pares, regimes por alvo e preferências (termos, porte, setor) que só sinalizam |
| Pretensão | Piso e alvo salarial com escopo geral ou por alvo, em `config.pretensao`, e valores por alvo no arquivo do alvo |
| Referência salarial | Quinta operação do contrato, guardada no alvo com fonte, data e amostra |
| Fatos | Três origens (LinkedIn, arquivo, manual). DOCX lido pela skill de documentos Word do Claude, com PDF como alternativa |
| Fontes | Catálogo de 9 sempre visível, LinkedIn desativável, estado do teste em `fontes-estado.json` |
| Salário da vaga | Fator omitido quando a vaga não informa |
| Skills | Cinco skills por domínio e dois agentes. Só a `minha-vaga` é digitável, e as demais respondem a frases |
| Descarte | Quatro motivos fixos mais nota livre |
| Pretensão | Passo próprio depois do CV aprovado. `pretensao_informada` pode ficar `null` |
| Correção | Evento `correcao` no log, que restaura o estado anterior sem apagar histórico |
| Onboarding | Seis etapas, com a etapa atual em `config.onboarding` |
| Cores | Só variáveis do tema nos templates, com teste automático |
| Motor de templates | Próprio, sem lógica, só com a biblioteca padrão. Jinja seria dependência externa |
| Formato das telas | `config.telas`: `auto` ou `texto` |

### Etapa D

| Tema | Decisão |
|---|---|
| Prazo da fila | Padrão de 5 dias, configurável no onboarding. É o prazo do produto, não o da vaga na fonte |
| Aviso de expiração | Nenhum antes. A pessoa é avisada quando a vaga expira, na abertura da sessão |
| Silêncio | Aviso aos 14 dias e sugestão de encerrar aos 45, contados do último registro. Constantes do produto |
| Conversão CLT e PJ | Fator fixo `fator_conversao` (padrão 1,35), arredondando ao R$ 50 mais próximo |
| Escrita | Só pelo `armazem`, com validação antes de gravar e evento em `eventos.jsonl` |
| Exclusões do alvo | `empresas` e `termos_titulo`. O campo `tipos` foi retirado, porque nenhum plano o definia |
| Ordem dos alvos | Alfabética pelo nome |

### Etapa E

| Tema | Decisão |
|---|---|
| Catálogo | 9 fontes. Thoughtworks, EY e PwC saíram. A escolha de fontes usa três perguntas de três opções |
| Dono dos dados da fonte | `catalogo.json` guarda nome, grupo, login e operações. O playbook guarda só o que é da leitura do site |
| Onde fica o parsing | Em Python, por fonte, testado contra páginas de amostra. O navegador só devolve texto |
| Fonte sem extrator | Leitura assistida: o agente preenche o JSON do contrato com o que a página mostra, sem estimar |
| Vaga fora do ar | Vira `filtrada` com motivo |
| Bloqueio | Para só aquela fonte, guarda o que já veio e registra o estado |
| Amostras | Fictícias. A conferência contra os sites vivos fica para a etapa H |
| Proteção S.1 | Lista de proibidos em `proibidos.py`, conferida antes de `revelar` e em `playbook.py conferir`. Os testes também recusam clique e rede nos scripts de página |

### Etapa G

| Tema | Decisão |
|---|---|
| Atualização | Um procedimento, `.claude/skills/minha-vaga/atualizar.md`: verifica, mostra as mudanças, pergunta com o efeito nomeado e só então aplica. `git pull --ff-only`, sem mesclar. Alteração em arquivo rastreado impede, e o procedimento nunca roda `git restore` pela pessoa |
| Migração de formato | Estrutura pronta e sem migração registrada (formato 1). Tudo ou nada, com cópia em `dados/backup-<data>/`. O gancho de início sugere `atualizar` quando os dados estão em formato diferente |
| Linha de status | Sem título de vaga nem empresa, porque esses textos vêm de páginas de terceiros |
| Gancho de início | Injeta só números e o `id` da próxima ação. A frase sugerida tem nome de empresa e por isso fica fora |
| Bloqueio de commit | Também recusa `git add -f`, o caminho para o `.gitignore` falhar. Não bloqueia por defeito próprio |
| Permissões | Só scripts do produto e a pasta de brutos. Nenhuma liberação de git, rede ou instalação |
| CLAUDE.md | Regras para quem usa o produto (nunca se candidata, decisão da pessoa, CV sem fato novo, dados em `dados/`) e um parágrafo para quem desenvolve |
| README | Escrito para quem não é técnico e usa o aplicativo do Claude para computador: sem git, commit nem terminal. Instalação pedindo ao Claude ou pelo arquivo ZIP, imagens das telas com dados fictícios, privacidade, aviso sobre os termos das fontes, atualização (a cópia ZIP não se atualiza sozinha) e dúvidas comuns. Um teste recusa jargão de programação nele, exige que toda imagem citada exista e que todo comando `/minha-vaga` citado esteja na skill |
| DEVELOPERS | `DEVELOPERS.md`: o problema, o processo por etapas, a arquitetura, as decisões e o porquê, a segurança, a estratégia de testes e o que falta verificar |
| Ambiente | Procedimento `ambiente.md` na orquestradora, com a tela `ambiente`. O Python é o primeiro passo e se confere por `python --version`, porque sem ele nenhum script roda. Só instala o que o `ambiente.py` indica, com o comando exato, depois da confirmação. A extensão Claude in Chrome e a conta só a pessoa instala |
| Primeira vez | Sem `dados/`, a orquestradora roda o `ambiente.py` antes do onboarding |
| Cópia sem git | A atualização vira orientação manual: baixar a versão nova e copiar a pasta `dados`. O produto não tenta consertar a pasta |
| Linha de status | Continua no `settings.json`, mas o README do usuário não a promete: ela foi desenhada para o terminal, e a etapa H confirmou que aparece no terminal e não aparece no aplicativo para computador. No aplicativo, quem situa a pessoa é o gancho de início, com o painel de `/minha-vaga` ou a pergunta "onde parei?" |

### Etapa F

| Tema | Decisão |
|---|---|
| Onde ficam os arquivos | `produto/` guarda scripts, templates, schemas, fontes e procedimentos. `.claude/` guarda só o que o Claude Code descobre sozinho: skills, agentes e, na etapa G, o `settings.json` |
| Agente leitor | Sem Bash. Navega, lê e grava texto em `dados/brutos/`. A skill de fontes roda `leitura.py` e `captura.py` na conversa principal |
| Proibidos | A lista do `proibidos.py` é copiada no arquivo do agente, e um teste exige que as duas sejam iguais |
| Gravação pelas skills | Só por `gravar.py` e pelos scripts de cada fluxo, com validação antes de gravar |
| Fatos | Só `--confirmar` grava `confirmado_em`. Término desconhecido é omitido, e nunca vira "atual" |
| CV base | Só nasce de fatos confirmados e só cita experiências que existem neles |
| Ajuste do CV | Rascunho guardado antes da ficha, PDF só depois do "ok", pretensão em passo próprio depois |
| Nota da vaga | Três fatores (modalidade, nível e encaixe). Preferências, porte, setor e salário não mudam a nota |
| Verificação | `skills.py conferir` roda na suíte: cabeçalhos, ferramentas, comandos e caminhos citados (de `produto/` e de `.claude/`) |
| Skill de fontes (F2) | Três procedimentos: `escolher` (três perguntas de múltipla escolha, uma por bloco de três fontes, que substituem a lista ativa), `diagnostico` e `acesso`. O acesso é um procedimento completo, chamado pela triagem, e a triagem tem como alternativa ler o `acesso.md` se a chamada entre skills não funcionar |
| Agente em fonte por vez | O leitor roda uma fonte de cada vez, em segundo plano na busca e na leitura. O navegador tem uma aba de trabalho, e fontes com login não rodam juntas. A skill grava a resposta do agente sem alterá-la, e os scripts fazem o resto |
| Skill de candidaturas (F3) | Três procedimentos: `preparar` (escolhe a vaga, exige CV base do alvo, segue `cv.md` e `pretensao.md` e fecha com `candidaturas.py preparar`), `enviar` (confirma o efeito e a data antes de registrar, e só aceita vaga preparada) e `acompanhar` (painel, resposta, encerramento por sugestão e desfazer). Toda escolha que muda um estado é pergunta que nomeia o efeito |
| Roteamento verificado | `skills.py` confere que toda skill citada no roteamento da orquestradora existe |
| Orquestradora (F3) | `minha-vaga` é a única digitável. Sem argumento, mostra `resumo.py retomar` e pergunta se faz a ação de `resumo.py proxima`. Com argumento ou frase, aciona a skill do destino, ou lê o `SKILL.md` dela se a chamada entre skills não funcionar. Um teste exige que toda ação que o resumo pode sugerir apareça na tabela. `atualizar` só orientava o `git pull` até a etapa G |
| Skill de alvos (F4) | Seis procedimentos: `onboarding` (seis etapas retomáveis, etapa marcada ao fechar cada uma), `alvos` (proposta tirada dos fatos, formatos em pares de local e modalidade, desativar em vez de apagar), `fatos` (mudar depois da aprovação volta a rascunho, mantém os `id` das experiências e confere os CV base com `cv.py montar`), `salario` (referência, regime, piso e alvo salarial, cada escopo à parte), `cv-base` e `ajustes` (configuração e preferências globais). Perfil e referência são lidos pela skill de fontes, que é a única que lança o agente do navegador |
| Skill de triagem (F2) | Três procedimentos: `buscar` (consultas aprovadas pela pessoa, captura e entrada manual com texto colado), `avaliar` (lotes de até 4 pelo agente avaliador) e `decidir` (uma pergunta por vaga, motivo do descarte com quatro opções fixas, correção por `estados.py corrigir`). Vaga não decidida fica na fila e expira no prazo |

### Revisão por testes independentes

Agentes escreveram testes de módulos a partir dos documentos, sem ler o código, e outros revisaram o resultado (veja `desenvolvimento/README.md`). Os pontos que o contrato não definia foram decididos assim:

| Tema | Decisão |
|---|---|
| "Aberta" e "em processo" | Aberta é a não encerrada e inclui as em processo. "Em processo" é um subconjunto de "Abertas" no painel, na retomada e na linha de status |
| Pedem atenção | Abertas com 14 dias ou mais sem retorno, e qualquer aberta (inclusive em processo) com 45 dias ou mais sem novidade |
| Quanto falta para os 45 dias | Mínimo 0 |
| Última resposta de avanço | A de data mais recente, e não a última da lista. Corrige o aviso que chegava antes da hora quando uma resposta antiga era registrada depois de uma mais nova |
| Preferência duplicada | Duas regras do mesmo tipo e valor não existem: adicionar e editar recusam a repetida. A `nota_livre` fica de fora |
| Vaga ou candidatura citada pela próxima ação | A vaga de decisão mais antiga (em empate, o menor id) para enviar e preparar, e a candidatura parada há mais dias para encerrar |
| Novo avanço | `avancou` para `avancou` é transição prevista: cada novo avanço guarda a sua data e a sua nota. Nenhum outro estado repete |
| Data do encerramento sem retorno | Não pode ser futura nem anterior ao envio, como a data da resposta |
| Encerramento e recusa depois de avanço | Não podem ter data anterior à última novidade. O avanço continua livre para datas antigas |
| Preparo recusado | Apaga o que criou e devolve o que sobrescreveu (PDF de mesmo nome e rascunho do ajuste) |
