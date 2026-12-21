# Buscar vagas

Cobre as consultas aprovadas (1.2), a captura (1.3 a 1.5) e a entrada manual (1.6).

## Buscar nas fontes

1. **Confira o que há para buscar.** Sem alvo ativo, não há consulta: diga que a busca parte dos alvos e ofereça defini-los ("definir meus alvos"). Sem fonte ativa, ofereça "ajustar fontes". Ambos os avisos saem do script do passo 2, que para com uma mensagem clara.
2. **Monte as consultas.** `python produto/scripts/acesso.py plano-busca [--alvo NOME ...]`. A saída traz `consultas`, uma linha por fonte, alvo e consulta (cargos, local, modalidade e período). Elas usam só os cargos e os pares de local e formato de cada alvo, e o período de publicação global. Termos de apoio nunca entram.
3. **A pessoa aprova antes de rodar.** Mostre as consultas como o script as deu, em lista, e pergunte (`AskUserQuestion`): "Rodar essas buscas", "Buscar só em um alvo" ou "Mudar as consultas". Detalhes:
   - "Buscar só em um alvo": pergunte qual (nomes dos alvos ativos), rode `plano-busca --alvo NOME` de novo e mostre as consultas novas. Não peça nova aprovação do mesmo alvo.
   - "Mudar as consultas": os cargos e os formatos vêm do alvo. Diga isso e ofereça "ajustar alvo". Não edite consulta à mão.
4. **Rode a captura.** Use a skill `minha-vaga-fontes`, no procedimento de acesso: busca e depois leitura. Se a invocação de skill não estiver disponível, leia `.claude/skills/minha-vaga-fontes/acesso.md` e siga-o. Passe os `--alvo` aprovados. O que você faz com o resultado:
   - A skill de fontes devolve o resumo, os avisos de fonte bloqueada e a tela de busca sem vagas novas, quando for o caso. Mostre-os como vieram.
   - Bloqueio de uma fonte não cancela a busca: as outras seguem.
5. **Avalie o que ficou pronto**: [avaliar.md](avaliar.md). Se não sobrou vaga nova, a busca termina aqui, com a tela de busca sem vagas novas.

## Entrada manual

Para uma vaga que a pessoa achou por conta própria (indicação, recrutador).

1. Peça o que falta: **título**, **empresa**, o **texto da descrição** colado e, se houver, o link e o local. Não deduza título nem empresa do texto sem confirmar: mostre o que entendeu e pergunte se está certo.
2. Sem o texto da descrição, a vaga não pode ser avaliada: o produto não abre links por conta própria. Peça o texto. Se a pessoa não tiver, diga que a vaga fica de fora.
3. Grave o texto em `dados/brutos/manual-descricao.md` e registre: `python produto/scripts/descoberta.py manual --titulo "..." --empresa "..." [--url ...] [--local ...] --descricao dados/brutos/manual-descricao.md`.
4. Resultados: `registrada` (vá para [avaliar.md](avaliar.md), só com essa vaga) ou `duplicada` (diga que a vaga já existe e em que estado está; não registre de novo).
5. A entrada manual **não passa pelos filtros** dos alvos: a pessoa já escolheu a vaga.
6. `python produto/scripts/armazem.py limpar-brutos` ao terminar.
