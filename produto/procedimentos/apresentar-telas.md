# Apresentar telas

Tudo o que a pessoa lê num fluxo do produto sai de um script, já pronto. Este procedimento vale para todas as skills.

## Regra

**Copie a saída do script sem alterar.** Não reescreva, resuma, reordene nem "melhore" a tela. Se a tela está errada, o erro é do script ou do template, e a correção é lá.

O que você escreve com as próprias palavras é só a ligação entre telas, em uma ou duas frases: sem emoji, sem "por favor", sem "com sucesso", verbo primeiro nas ofertas de ação.

## Escolher o formato

1. Leia `telas` em `dados/config.json`. Se for `texto`, use sempre `--formato texto`.
2. Se for `auto`, use `--formato widget` quando o cliente tiver a ferramenta de widgets. No app desktop do Claude ela se chama `show_widget`, e exige chamar `read_me` uma vez por sessão antes da primeira tela. Sem a ferramenta, use `--formato texto`.
3. Se a chamada do widget falhar, repita a tela com `--formato texto`. Não tente consertar o HTML.

## Widget

- A saída do script é o HTML inteiro. Entregue-o à ferramenta de widgets sem mudar um caractere, com um título curto em snake_case que diga qual tela é (`lote_de_vagas_2`, `fontes_e_diagnostico`).
- Uma tela por vez. Não repita o conteúdo do widget em texto. Se a tela traz uma ação ("Próximo"), não a repita.
- O widget só exibe. Quem decide é a pessoa, pela pergunta que vem depois.

## Texto

Mostre a saída do script como veio, em Markdown, sem acrescentar cabeçalho nem comentário no meio.

## Decisão depois da tela

Toda escolha da pessoa é uma pergunta de opções fixas (`AskUserQuestion`), com no máximo 4 opções por pergunta e rótulos curtos, com verbo primeiro. O texto livre fica para o que as opções não cobrem ("Outro valor", a nota do descarte).

- Nunca decida pela pessoa nem trate silêncio como "sim".
- Antes de apagar, encerrar, descartar em lote ou mudar um estado, a pergunta nomeia o que vai acontecer.

## Quando o script falha

O script sai com código 1 e escreve um JSON em `stderr`, com o campo `erro`. A mensagem já é para a pessoa: diz o arquivo, o campo e que nada foi gravado. Mostre-a como está e ofereça o caminho:

- **Dado derivado** (uma avaliação, um resumo): ofereça refazer.
- **Dado que só a pessoa fornece** (fatos, alvos, candidaturas): peça a correção do campo apontado. Não refaça sozinho.

Falha parcial não cancela o resto: siga com o que deu certo e diga o que ficou de fora.

## Regras comuns

- Nunca monte uma tela à mão, nem com dados que não vieram de um script ou da pessoa.
- Idioma: o dos templates, definido em `dados/config.json`. A conversa de ligação segue o idioma da pessoa.
- Não cite nomes de empresas reais em exemplos, ajuda ou mensagens de erro que você escreva.
