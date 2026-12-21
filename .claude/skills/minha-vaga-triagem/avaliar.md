# Avaliar as vagas

Cobre o encaixe em um alvo (2.2), a nota e os fatores (2.3) e o resumo, o que encaixa, as lacunas e a atenção (2.4). Quem avalia é o agente `avaliador-de-vaga`, que lê só arquivos e não usa o navegador. Quem valida e grava é um script.

## Passos

1. **Veja o que espera avaliação.** `python produto/scripts/acesso.py pendentes`. A lista `a_avaliar` tem as vagas novas já lidas. Vazia: não há o que avaliar. Se a fila de decisão tem vagas, siga para [decidir.md](decidir.md); se não, mostre `python produto/scripts/vazios.py fila-vazia --formato <formato>`.
   - `a_ler` não vazio: há vagas capturadas sem descrição, que ficaram para outra execução. Diga quantas, e ofereça lê-las (acesso das fontes, só a leitura).
2. **Divida em lotes de até 4 vagas**, na ordem da lista.
3. **Lance o agente por lote**, em segundo plano. Os lotes não escrevem nos mesmos arquivos, então podem rodar juntos. O pedido de cada lote:

   > Avalie estas vagas: `<id1>`, `<id2>`. Devolva só o JSON da resposta.

4. **Registre cada lote.** Grave a resposta do agente, sem alterar, em `dados/brutos/avaliacao-resposta-<n>.json` e rode `python produto/scripts/fila.py avaliar-lote --resposta dados/brutos/avaliacao-resposta-<n>.json`. A saída tem `registradas` (id, nota, alvo) e `erros`. O script valida cada avaliação antes de gravar, e uma falha não cancela as outras.
5. **Erros.** A avaliação é dado derivado: mostre a mensagem do script como está e ofereça refazer **só as vagas com erro**, uma vez. Se o erro se repetir, a vaga continua como nova e entra na próxima avaliação. Diga qual.
6. `python produto/scripts/armazem.py limpar-brutos`.
7. **Siga para a decisão**: diga quantas vagas entraram na fila e a nota mais alta, em uma frase, e vá para [decidir.md](decidir.md).

## Cuidados

- Você não corrige nem reescreve avaliações: se a leitura do agente parece errada, é a avaliação que se refaz, e quem decide é a pessoa, no lote.
- A nota nunca depende de salário, porte, setor nem de termos de apoio (veja o agente). Não peça isso ao agente.
- A pessoa pode trocar o alvo da vaga na hora de decidir. Não pergunte antes.
