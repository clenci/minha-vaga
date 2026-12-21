# Alvos

Cobre o alvo de busca (0.1) e a edição de alvos (0.6). Um alvo descreve um tipo de vaga: os cargos buscados, os formatos de atuação, os regimes aceitos, as exclusões e as preferências. Cada vaga cai em um único alvo, e cada alvo tem o seu CV base.

## Ver os alvos

`python produto/scripts/cadastro.py alvos --formato <formato>`. Sem alvo, o script diz que ainda não há e que a pessoa deve começar pelo onboarding.

## Criar um alvo

Parta dos fatos, e não de uma pergunta aberta. A pessoa só corrige.

1. **Proposta.** Leia `dados/fatos.json` e proponha **um** alvo: um nome curto, os cargos das experiências mais recentes como cargos buscados e o nível que os fatos sustentam. Não acrescente cargo que os fatos não mostram: a pessoa os acrescenta. Mostre a proposta em poucas linhas e pergunte: **Usar essa proposta** ou **Ajustar** (a pessoa diz o que muda). Sem fatos confirmados, pergunte nome, cargos e nível diretamente.
2. **Formatos, em pares de local e formato.** Para cada par, pergunte a modalidade (**Remoto**, **Híbrido** ou **Presencial**), depois o local em texto ("Brasil", "São Paulo, SP"). Em híbrido, pergunte o máximo de dias presenciais por semana (**1**, **2**, **3** ou outro). Depois de cada par, pergunte **Adicionar outro par** ou **Seguir**. Pelo menos um par.
3. **Regimes aceitos.** **CLT**, **PJ** ou **Ambos**.
4. **Exclusões (opcional).** Pergunte se há empresas ou termos de título que nunca devem entrar (**Excluir empresas**, **Excluir termos de título**, **Pular**). Elas filtram a busca. Para uma exclusão que vale para todos os alvos, use a preferência global em [ajustes.md](ajustes.md).
5. **Preferências (opcional).** Termos de apoio, porte (**pequeno**, **médio**, **grande**, uma ou mais) e setor (lista livre). Diga uma vez que elas só sinalizam em "O que encaixa", não filtram a busca e nunca baixam a nota, e que os termos de apoio não entram na busca. **Pular** é uma resposta válida.
6. **Grave.** Monte `dados/brutos/alvo-<nome>.json` e rode `python produto/scripts/gravar.py alvo --dados dados/brutos/alvo-<nome>.json`:

   ```json
   {"versao_formato": 1, "nome": "Liderança de engenharia", "ativo": true,
    "cargos": ["Head de Engenharia", "Gerente de Engenharia"], "nivel": "Sênior a executivo",
    "formatos": [{"local": "Brasil", "modalidade": "remoto", "dias_presenciais_max": null},
                 {"local": "São Paulo, SP", "modalidade": "hibrido", "dias_presenciais_max": 2}],
    "regimes": ["clt", "pj"],
    "exclusoes": {"empresas": [], "termos_titulo": ["estágio"]},
    "preferencias": {"termos": ["plataforma"], "porte": ["grande"], "setor": ["fintech"]}}
   ```

   `nivel` pode ser `null`. Omita `exclusoes` e `preferencias` quando vazias. Não inclua `cv_base`: o script o cria vazio, e só o CV base aprovado o preenche. Se já existe `dados/alvos/<nome-sem-acento-em-minusculas-com-hifens>.json`, o script **substitui** o alvo (a resposta traz `criado: false`): avise antes, e confirme.
7. Mostre o resultado: `cadastro.py alvos --formato <formato>`. O selo "CV base ainda não aprovado" é esperado.

## Editar um alvo (0.6)

1. Leia o alvo em `dados/alvos/<nome-sem-acento-em-minusculas-com-hifens>.json`. Pergunte o que mudar, e mude **só isso**.
2. Grave de novo o JSON inteiro com `gravar.py alvo --dados ...`. O script mantém o CV base e a referência salarial que o alvo já tem.
3. Se mudaram os cargos ou o nível e o alvo já tem CV base aprovado, diga que o título do CV pode ter ficado desatualizado e ofereça refazê-lo ([cv-base.md](cv-base.md)).
4. Mostre `cadastro.py alvos`.

## Desativar e reativar

`python produto/scripts/gravar.py ativar-alvo --alvo "Nome" --ativo nao` (ou `sim`). O alvo desativado deixa de entrar na busca e na avaliação, mas continua guardado, com o CV base e as vagas dele. O produto não apaga alvos. Confirme numa pergunta que nomeia o efeito antes de desativar.
