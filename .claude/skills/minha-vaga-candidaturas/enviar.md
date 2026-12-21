# Registrar o envio

Cobre o link da vaga original (5.1), marcar como enviada com a data (5.2), guardar o CV exatamente como foi enviado (5.3) e a pretensão informada (5.4). O produto não envia a candidatura: ele registra o que a pessoa já fez.

## Passos

1. **Ache a vaga.** `python produto/scripts/candidaturas.py a-preparar` e fique com as de `estado` `preparada`. Se a pessoa citou a empresa, use-a. Com mais de uma candidata, pergunte qual.
   - Vaga ainda em `candidatar`: o produto só registra envio de vaga preparada, porque guarda o CV enviado. Diga isso e ofereça [preparar.md](preparar.md). Não registre nada.
   - Nenhuma vaga preparada: diga que não há o que registrar e ofereça preparar.
2. **A data.** O padrão é hoje. Se a pessoa disse "ontem" ou uma data, converta para AAAA-MM-DD. Data futura não vale.
3. **Confirme.** Pergunta que nomeia o efeito (`AskUserQuestion`): "Registrar que você enviou Título · Empresa em <data>? O CV aprovado fica guardado como foi enviado e não muda mais." Opções: **Registrar** e **Cancelar**.
4. **Registre.** `python produto/scripts/candidaturas.py enviar --id ID [--data AAAA-MM-DD] --formato <formato>`. Copie a tela de confirmação, que já traz a próxima ação.
5. Se o script recusar, mostre a mensagem como está.

## Cuidados

- Se a pessoa disser que enviou, mas ainda quer o link da vaga ou o CV, o `pronto` os mostra: `python produto/scripts/candidaturas.py pronto --id ID --formato <formato>`.
- A pretensão registrada é a que a pessoa decidiu no preparo. O registro do envio só confirma se ela informou o valor combinado com a empresa. Não pergunte valor aqui.
