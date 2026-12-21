# Ajustes

Mudanças de configuração e preferências, a qualquer momento. Cada ajuste é uma escolha da pessoa, e vale daqui para a frente.

## Configuração

| Pedido | Comando | Observação |
|---|---|---|
| Prazo da fila (0.9) | `gravar.py configurar --campo expiracao_dias --valor 7` | Prazo da fila, e não da vaga na fonte. Encurtar faz vagas que já passaram do novo prazo expirarem na próxima abertura: confirme antes, nomeando isso |
| Período de publicação (0.10) | `gravar.py configurar --campo periodo_publicacao_dias --valor 30` | Vale para as próximas buscas |
| Fator CLT e PJ | `gravar.py configurar --campo fator_conversao --valor 1.35` | Padrão 1,35. Muda os equivalentes mostrados e as sugestões de pretensão |
| Formato das telas | `gravar.py configurar --campo telas --valor '"texto"'` | `"auto"` usa o widget quando o cliente tem a ferramenta, `"texto"` força o texto |
| Idioma (0.8) | `gravar.py configurar --campo idioma --valor '"en"'` | Aceita `"pt-BR"` e `"en"` |
| Fontes ativas (1.1) | skill `minha-vaga-fontes`, `escolher.md` | Não passa por `configurar` |

Quando a pessoa disser só o que quer ("mudar o prazo para 30 dias"), faça a pergunta de confirmação com o valor e o efeito, e grave. Depois de gravar, diga o valor novo em uma frase.

**Idioma.** A pessoa o escolhe uma vez, no onboarding. Se pedir para mudar depois, diga que vale para as telas e para os próximos CV, e que os CV base já aprovados continuam no idioma em que foram gerados: para tê-los no novo idioma, é preciso refazê-los ([cv-base.md](cv-base.md)). Só grave depois da confirmação.

O piso e o alvo salarial têm conversa própria: [salario.md](salario.md).

## Preferências e exclusões (P.1 a P.3)

Regras que a pessoa registra à parte dos alvos e que valem para todos. Quatro tipos são aplicados por script, e um é lido na avaliação.

| Tipo | Valor | Exemplo de pedido |
|---|---|---|
| `excluir_termo_titulo` | Termo que não pode aparecer no título | "não quero mais vaga de estágio" |
| `excluir_empresa` | Nome da empresa | "não mostre mais a Empresa X" |
| `excluir_modalidade` | `remoto`, `hibrido` ou `presencial` | "não quero presencial" |
| `excluir_fonte` | `id` da fonte, do catálogo (`python produto/scripts/fontes.py catalogo`) | "não quero vagas do Catho" |
| `nota_livre` | Texto livre, lido pelo avaliador | "prefiro empresas com time de dados" |

- **Listar:** `python produto/scripts/preferencias.py listar`. Mostre as regras como lista curta, com o `id`, o tipo e o valor.
- **Adicionar:** `python produto/scripts/preferencias.py adicionar --tipo excluir_termo_titulo --valor "estágio"`. Confirme a regra em uma frase antes ("Excluir vagas com 'estágio' no título, em todos os alvos?"). Se o script disser que ela já existe, diga isso.
- **Editar:** `preferencias.py editar --id r3 --valor "novo valor"`.
- **Remover:** `preferencias.py remover --id r3`, depois de uma pergunta que nomeia a regra e diz que ela deixa de valer a partir da próxima busca.
- A regra vale para a próxima busca e para as próximas avaliações. As vagas que já foram barradas ou avaliadas não mudam.
- Uma exclusão de **um alvo só** fica no alvo, em [alvos.md](alvos.md). Termos de apoio, porte e setor também ficam no alvo: só sinalizam, e nunca filtram.
