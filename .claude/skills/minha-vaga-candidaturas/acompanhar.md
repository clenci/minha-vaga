# Acompanhar as candidaturas

Cobre o painel (6.1), as respostas (6.2), a regra de silêncio (6.3) e o encerramento (6.4). O produto avisa e sugere, e a pessoa decide.

## Ver o painel

`python produto/scripts/candidaturas.py painel --formato <formato>`. Sem candidaturas, o script mostra o estado vazio. A tela já traz o aviso de silêncio: aos 14 dias sem retorno, e a sugestão de encerrar aos 45. Copie-a sem alterar.

## Achar a candidatura

As telas não trazem o id. Para agir sobre uma candidatura que a pessoa citou pela empresa, rode `python produto/scripts/candidaturas.py abertas`, que lista as abertas e em processo com `id`, empresa, título e dias. Com mais de uma candidata, pergunte qual.

## Registrar uma resposta

1. Pergunte o tipo (`AskUserQuestion`): **Recusa** ou **Avanço** (entrevista, nova fase). Se a pessoa já disse, não pergunte. A data é hoje, a menos que ela diga outra, e não pode ser futura nem anterior ao envio.
2. Avanço: aceite uma nota curta e opcional ("entrevista com o RH na quinta"). Não invente nota.
3. Recusa encerra a candidatura. Confirme numa pergunta que nomeia o efeito: "Registrar a recusa de Título · Empresa e encerrar a candidatura?" Opções: **Registrar** e **Cancelar**. Avanço não precisa de confirmação.
4. `python produto/scripts/candidaturas.py resposta --id ID --tipo negativa|avanco [--data D] [--nota "..."] --formato <formato>`. Copie a tela de confirmação.

## Encerrar sem retorno

O produto sugere encerrar aos 45 dias sem novidade, e nunca encerra sozinho.

1. `python produto/scripts/candidaturas.py pendentes` lista as que chegaram aos 45 dias, com o `id` e os dias. A pessoa também pode pedir para encerrar uma candidatura antes disso: use `abertas`.
2. Para cada uma, pergunte (`AskUserQuestion`): **Encerrar como sem retorno** ou **Manter aberta**. A pergunta nomeia a candidatura e os dias sem novidade.
3. Encerrar: `python produto/scripts/candidaturas.py encerrar --id ID [--data D] --formato <formato>`. Manter aberta: não mude nada. A sugestão volta na próxima retomada.

## Desfazer um registro

Para um registro errado (envio na vaga errada, resposta no dia errado). Só a última mudança volta, e o histórico não é apagado.

1. Confirme numa pergunta que nomeia o efeito. Para o envio, diga que a candidatura sai da lista, e que a pasta dela fica guardada em `dados/candidaturas-corrigidas/`, com o CV enviado, e que a vaga volta para preparada.
2. `python produto/scripts/estados.py corrigir --id ID`. Se o script recusar, mostre a mensagem como está.
3. Diga o novo estado em uma frase. Se foi o envio, o registro certo se faz de novo com [enviar.md](enviar.md).
