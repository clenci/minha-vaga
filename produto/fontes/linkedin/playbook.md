# Playbook: LinkedIn

## Identificação

- **Fonte:** LinkedIn. Grupo e operações atendidas: ver `produto/fontes/catalogo.json`. É a única que lê o perfil (`ler_perfil_linkedin`).
- **Sessão:** exige a pessoa logada no Chrome. A barra de navegação mostra Notificações, Mensagens e "Eu". Sem isso, o estado é `login_necessario`.
- **Origem do que se sabe:**
  - página de uma vaga e leitura pelo texto: **verificado** em 10/11/2026;
  - busca, rolagem do painel e interface nova (`/jobs/search-results/`): **registrado** em sessões anteriores;
  - marcadores de login, verificação e vaga fora do ar: **registrado**, palavras prováveis a conferir na etapa H;
  - perfil (`ler_perfil_linkedin`): **não verificada**. O extrator segue a estrutura típica da página, e o resultado vem sempre como rascunho para a pessoa conferir.
- **Estados:** `ok`, `login_necessario`, `verificacao` e `quebrada`.

## Consultas

O endereço de busca sai do script, nunca montado à mão: `python produto/scripts/leitura.py busca-url --fonte linkedin --consulta '<JSON da consulta>' --termo '<cargo>' [--pagina 2]`. Ele usa palavras-chave, localização, modalidade (`f_WT`: 2 remoto, 3 híbrido, 1 presencial) e período (`f_TPR` em segundos).

- **Um termo por busca**, na ordem dos cargos do alvo. Os termos de apoio nunca entram.
- **No máximo 2 páginas por consulta** (a segunda com `start=25`). Cada busca mostra 25 cartões.
- Abra e espere 3 segundos. O painel só renderiza os primeiros cartões até rolar: role o painel de resultados de 3 a 5 vezes, com pausa de 2 a 3 segundos, até parar de aparecer cartão novo.
- **Interface nova** (`/jobs/search-results/`): o redirecionamento descarta `f_WT` e `location`, e o LinkedIn pode acrescentar um filtro de salário sozinho. Se os filtros da página não corresponderem à consulta, aplique modalidade e localização pelos controles da seção "Controles de leitura" (só marcar o filtro, nada que grave) e confira o resultado antes de extrair.

## Extratores

Todo extrator roda em Python, em `produto/fontes/linkedin/extrator.py`. O agente só grava o texto bruto e chama `python produto/scripts/leitura.py`.

- **Lista** (modo script): rode `lista.js` na página. Ele deixa o resultado em `window.__l`, com uma linha por cartão (`<id>`, tabulação e as linhas do cartão separadas por ` ¶ `). Leia em fatias de 900 caracteres (`__l.length`, `__l.slice(0, 900)`, `__l.slice(900, 1800)`...) e grave tudo, sem alterar, no arquivo bruto. Depois: `leitura.py lista --fonte linkedin --bruto <arquivo>`. O título é a primeira linha do cartão, a empresa a segunda e o local a terceira. Os ids saem dos links `/jobs/view/<id>` ou do atributo `componentkey` (`job-card-component-ref-<id>`).
- **Vaga** (modo texto): `main.innerText` da página da vaga, em fatias de 900 caracteres, gravado no arquivo bruto. Depois: `leitura.py vaga --fonte linkedin --id-fonte <id> --bruto <arquivo> --saida <arquivo_saida>`. A ordem do texto é estável:
  1. empresa; 2. título; 3. `local · há X · N pessoas clicaram em Candidate-se` (a data é relativa); 4. `Promovida por quem está contratando` (às vezes); 5. modalidade (`Remoto`, `Híbrido`, `Presencial`) e tipo (`Tempo integral`...); 6. botões de candidatura e de salvar e o bloco de contatos; 7. o marcador **`Sobre a vaga`**, seguido da descrição; 8. depois dela: `… mais`, `Benefícios do seu anúncio de vaga`, `Ative um alerta para vagas semelhantes`, `Faça sua candidatura se destacar`; 9. estatísticas e `Sobre a empresa`.
  - A descrição vai de `Sobre a vaga` até o primeiro marcador de fim, ou até `Sobre a empresa`.
  - Modalidade ausente vira `nao_informada`. Salário só quando uma linha do cabeçalho traz `R$`. Dias presenciais só quando a descrição os diz de forma inequívoca.
  - Descrição que termina no meio de uma frase, com o rótulo `… mais`, devolve `incompleta`.
- **Perfil** (modo texto): `main.innerText` da página do perfil da pessoa, gravado no arquivo bruto, e depois `leitura.py perfil --bruto <arquivo>`. O que não for lido com segurança sai em `avisos`, e a tela de fatos mostra para a pessoa conferir.
- **Classes CSS são embaralhadas e mudam.** Não confie em seletor de classe: `h1`, `#job-details`, `.jobs-description__content`, `article` e `[class*=description]` não existem na página da vaga.

## Controles de leitura

O seletor `texto:"..."` indica o elemento visível com esse texto, dentro da região citada. Antes de qualquer clique, o driver confere o texto contra a lista de proibidos.

| Controle | Texto visível | Seletor | Efeito |
|---|---|---|---|
| ver_mais_descricao | … mais | `texto:"… mais"` na seção Sobre a vaga | Expande a descrição. Só quando a leitura devolver `incompleta`, e uma vez |
| filtro_local_trabalho | Tipo de local de trabalho | `texto:"Tipo de local de trabalho"` na barra de filtros | Abre a lista de modalidades |
| opcao_remoto | Remoto | `texto:"Remoto"` dentro da lista aberta | Marca a modalidade remota |
| opcao_hibrido | Híbrido | `texto:"Híbrido"` dentro da lista aberta | Marca a modalidade híbrida |
| opcao_presencial | Presencial | `texto:"Presencial"` dentro da lista aberta | Marca a modalidade presencial |
| aplicar_filtros | Mostrar resultados | `texto:"Mostrar resultados"` na lista aberta | Aplica o filtro marcado |

## Leitura de vaga

1. Abra `https://www.linkedin.com/jobs/view/<id>/` (sem query string) e espere 3 segundos.
2. Role 3 vezes e espere cerca de 3 segundos: logo após navegar, o texto de `Sobre a vaga` pode não estar em `main.innerText` (só o cabeçalho).
3. Extraia o texto, grave no arquivo bruto e rode `leitura.py vaga`.
4. Se a resposta for `carregando` (cabeçalho sem `Sobre a vaga`, ou rodapé de idiomas do LinkedIn no texto), espere e leia de novo. Se continuar, abra `https://www.linkedin.com/jobs/collections/recommended/?currentJobId=<id>` e repita. Na última tentativa, rode `leitura.py vaga` com `--ultima-tentativa`, que devolve `fora_do_ar`.
5. **O `… mais` é só rótulo de interface:** o texto já vem completo (verificado em 10/11/2026 em quatro vagas que terminavam nele). Não clique, a menos que a resposta seja `incompleta`.
6. A data de publicação é relativa (`há 2 semanas`) e fica como veio. Salário raramente aparece.

A descrição está completa quando a resposta é `ok`. O arquivo de saída recebe o texto integral, sem resumo.

## Limites

- No máximo **40 candidatas novas por execução**. Ao chegar a 40, pare as consultas restantes e diga quais não rodaram.
- No máximo **10 vagas por execução de leitura**.
- Pausas: 2 a 3 segundos entre rolagens, 5 a 10 segundos entre consultas, 4 a 8 segundos entre vagas.
- No máximo 5 minutos por consulta e 3 minutos por vaga.
- Uma aba, uma vaga por vez. Nada de abas em paralelo: o risco é a restrição da conta da pessoa.

## Problemas conhecidos

| Sintoma | Causa provável | Ação |
|---|---|---|
| `[BLOCKED: Cookie/query string data]` | A saída parece URL ou query string | Devolver só números e trechos curtos, ampliando aos poucos |
| Página só com o cabeçalho | Conteúdo ainda carregando | Esperar, rolar, ler de novo; depois a URL `collections/recommended` |
| Rodapé de idiomas no texto | A descrição ainda não carregou | Ler de novo |
| Cabeçalho vazio, vaga não encontrada ou não aceita mais candidaturas | Vaga fora do ar | `fora_do_ar` |
| Login, verificação ou aviso de atividade incomum | Sessão caída ou proteção anti-bot | Parar só o LinkedIn, relatar, nunca tentar resolver |
| Modalidade ausente | A vaga não informa | `nao_informada`, sem busca extra |
| Os mesmos cartões em duas buscas | Termos próximos | O script deduplica pelo id |

## Amostras

Páginas fictícias, em `produto/fontes/linkedin/amostras/`, que cobrem cada resposta do extrator:

- `vaga-hibrida.txt`, `vaga-sem-modalidade.txt`, `vaga-cortada.txt`, `vaga-so-cabecalho.txt`, `vaga-fora-do-ar.txt`, `vaga-encerrada.txt`, `vaga-login.txt`, `vaga-verificacao.txt`;
- `lista.txt`, `lista-vazia.txt`, `lista-quebrada.txt`, `lista-login.txt`;
- `perfil.txt`.
