# Escolher as fontes

A escolha (funcionalidade 1.1) vale até a pessoa mudá-la. O catálogo aparece sempre inteiro, e cada fonte pode ser ativada ou tirada, inclusive o LinkedIn.

## Passos

1. Mostre a tela de fontes: `python produto/scripts/fontes.py tela --formato <formato>` (formato conforme `apresentar-telas.md`). Ela traz as fontes por grupo, o que está ativo e o estado do último teste.
2. Leia o catálogo: `python produto/scripts/fontes.py catalogo`. Ele dá o `id` e o `nome` de cada fonte, na ordem da tela.
3. Pergunte com **três perguntas de múltipla escolha**, uma por bloco de três fontes, na ordem do catálogo. Cada pergunta diz "Marque as que quer ativas" e lista as três fontes do bloco, pelo nome. A pessoa marca as que quer; o que ela deixa sem marcar fica de fora.
4. Junte as marcadas das três perguntas e grave a lista inteira: `python produto/scripts/fontes.py ativar --fontes linkedin,gupy,indeed`. A lista substitui a anterior. Ela pode ficar vazia.
5. Mostre a tela de fontes de novo, já com a escolha.

## Cuidados

- Se a pessoa pediu uma mudança pontual ("ative o Indeed"), parta das fontes ativas hoje, aplique só essa mudança e **confirme a lista final antes de gravar**, numa pergunta que a nomeia ("Ativar LinkedIn, Gupy e Indeed e deixar as outras fora?"). Pule as três perguntas nesse caso.
- Lista vazia: avise que sem fonte ativa a busca não roda e que sobra a entrada manual (`buscar.md` da triagem). Peça confirmação antes de gravar.
- Fonte recém-ativada ainda não foi testada. Ofereça `testar as fontes` ([diagnostico.md](diagnostico.md)) como próximo passo, sem rodar sozinho.
- O LinkedIn tirado da busca continua podendo ser lido no onboarding, para montar os fatos. Não precisa reativá-lo.
