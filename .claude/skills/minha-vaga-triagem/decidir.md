# Decidir as vagas

Cobre a fila única (3.3), as duas saídas, candidatar ou descartar (3.1), o motivo do descarte (3.2) e a expiração (3.4). A fila é única e sem estado intermediário: a vaga avaliada espera até a pessoa candidatar ou descartar. Vaga que a pessoa não decide continua na fila, e passa do prazo, expira.

## Passos

1. **Expire o que passou do prazo**: `python produto/scripts/fila.py expirar`. Para cada vaga em `expiradas`, avise numa frase ("Expirou sem decisão: Título · Empresa, depois de N dias na fila. Fica guardada com a descrição."). Só avisa quando expira, e não antes.
2. **Mostre o lote.** `python produto/scripts/fila.py lote --numero 1 --formato <formato>` e, em seguida, `python produto/scripts/fila.py lote-ids --numero 1`. Os `ids` seguem a numeração da tela: a vaga 1 da tela é o primeiro id. A fila vem ordenada por nota, e em empate pela mais antiga. Sem vaga na fila (`ids` vazio): `python produto/scripts/vazios.py fila-vazia --formato <formato>` e pare.
3. **Pergunte uma vaga por pergunta** (`AskUserQuestion`, até 4 perguntas, uma por vaga do lote, com o título e a empresa no texto): **Candidatar**, **Descartar** ou **Candidatar em outro alvo**. A vaga que a pessoa não quer decidir agora fica sem resposta: ela continua na fila.
   - "Candidatar em outro alvo": pergunte o alvo, entre os ativos (`dados/alvos/`), e guarde-o em `alvo` na decisão.
4. **Motivo de cada descarte.** Para cada vaga a descartar, pergunte o motivo, com as **quatro opções fixas**: "Fora do que busco" (`fora_do_que_busco`), "Salário abaixo do piso" (`salario_abaixo_do_piso`), "Local ou modalidade" (`local_ou_modalidade`), "Nível ou escopo" (`nivel_ou_escopo`). Se a pessoa escolher "Outro" e escrever um texto, grave-o em `nota` e pergunte de novo qual dos quatro motivos se aplica.
5. **Registre as decisões.** Grave `dados/brutos/decisoes.json` com uma entrada por vaga decidida, e rode `python produto/scripts/fila.py decidir --decisoes dados/brutos/decisoes.json --formato <formato>`:

   ```json
   [{"id": "linkedin-4482151173", "decisao": "candidatar"},
    {"id": "linkedin-4482151174", "decisao": "candidatar", "alvo": "Arquitetura"},
    {"id": "linkedin-4482151175", "decisao": "descartar", "motivo": "local_ou_modalidade", "nota": "pede 4 dias presenciais"}]
   ```

   A saída é a tela de confirmação, com o que ficou decidido. Copie-a. Se houver `erros` (uma falha não cancela as outras), mostre a mensagem de cada um e diga o que ficou de fora.
6. **Próximo lote.** Se a fila ainda tem vagas, pergunte "Ver o próximo lote" ou "Parar por aqui". Mostre o lote seguinte com `--numero` maior. Depois de decidir, as vagas decididas saem da fila: se a pessoa decidiu tudo no lote 1, o próximo lote volta a ser o 1.
7. `python produto/scripts/armazem.py limpar-brutos`.
8. **Ao terminar**, se há vagas marcadas para candidatar, diga que dá para preparar o CV ("preparar <empresa>"). Não prepare sem pedido.

## Corrigir uma decisão

Cobre o "desfazer" (S.4): volta a última mudança de uma vaga. O histórico não é apagado.

1. Pergunte, se preciso, qual vaga. Confirme numa pergunta que nomeia o efeito: "Desfazer a decisão de Título · Empresa? Ela volta para <estado anterior>." (as opções são "Desfazer" e "Manter").
2. `python produto/scripts/estados.py corrigir --id ID`. Só uma mudança por vez pode ser desfeita. Se o script recusar, mostre a mensagem como está.
3. Diga o novo estado em uma frase. Uma vaga de volta à fila entra no próximo lote, e o prazo continua contando da data da avaliação.
