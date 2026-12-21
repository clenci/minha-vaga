# minha-vaga

Um assistente para organizar a sua busca de emprego, que roda dentro do aplicativo do Claude no seu computador.

Ele procura vagas nos sites que você escolher, lê cada uma e diz se combina com o que você procura, ajuda você a decidir quais valem a pena, prepara o seu currículo para cada vaga e acompanha as candidaturas. **Você manda a candidatura por conta própria: o minha-vaga nunca envia nada por você.**

Feito para quem está em recolocação, tem pouco tempo e quer chegar à vaga certa sem se desgastar.

> As imagens deste guia usam dados fictícios (empresas inventadas, como "Empresa A"). Elas mostram como as telas aparecem na conversa.

## Como funciona

Você conversa com o Claude, em português, do jeito que falaria com uma pessoa. O minha-vaga guia cada passo e mostra as informações em telas dentro da conversa.

| Passo | O que acontece |
|---|---|
| 1. Definir o que você procura | Você conta sua experiência e o tipo de vaga que quer, quanto espera ganhar e o que não aceita. Monta-se um currículo base, que você aprova uma vez |
| 2. Buscar | O Claude lê as vagas novas nos sites que você ativou, sem repetir as que você já viu |
| 3. Avaliar | Cada vaga recebe uma nota de 1 a 5, com o que combina com você, o que falta e o que pede atenção |
| 4. Decidir | Você vê as vagas em grupos de quatro e escolhe: candidatar ou descartar |
| 5. Preparar | O currículo da vaga sai com um ajuste leve, usando só o que já está nos seus dados, e você recebe uma sugestão de pretensão salarial |
| 6. Candidatar-se e acompanhar | Você envia no site da vaga e registra aqui. O produto mostra o que está aberto e avisa quando uma candidatura esfria |

Depois de alguns dias parado, basta abrir e digitar `/minha-vaga`: ele mostra onde você parou e sugere o próximo passo.

## O que ele nunca faz

- Se candidatar a vagas, enviar mensagens a recrutadores ou preencher formulários.
- Entrar na sua conta ou digitar senhas. Se um site pedir login ou uma verificação ("não sou um robô"), ele para só naquele site e avisa você, que resolve no próprio Chrome.
- Colocar no seu currículo algo que você não confirmou. O currículo usa só os fatos que você aprovou.
- Decidir por você. Nada é descartado, enviado ou encerrado sem a sua escolha.

## O que você precisa

| Item | Para quê | Quem instala |
|---|---|---|
| **Aplicativo do Claude para computador** (Windows ou Mac), com a aba **Code** | É onde o minha-vaga roda | Você |
| **Plano pago do Claude** (Pro, Max, Team ou Enterprise), com login direto na conta | Exigido pela extensão que lê os sites. Não funciona com chave de API | Você |
| **Google Chrome** | Os sites de vagas são lidos por ele, na sua própria sessão | O Claude instala, se faltar |
| **Extensão "Claude in Chrome"** | Deixa o Claude ler os sites de vagas pelo seu Chrome | Você |
| **Python** | Faz os cálculos e guarda os seus dados no seu computador | O Claude instala, se faltar |
| **Conta nos sites de vagas** (LinkedIn e outros) | Alguns sites só mostram vagas e perfis para quem está logado | Você, no Chrome |

Você não precisa conferir nada disso sozinho: na primeira vez, o minha-vaga verifica o seu computador e mostra o que falta (veja o passo 3 da instalação).

## Instalar

**1. Baixe o minha-vaga.** Escolha um jeito:

- **Pedindo ao Claude (recomendado).** Na aba **Code** do aplicativo, escolha uma pasta de trabalho, como "Documentos", e escreva:

  > Baixe o projeto https://github.com/clenci/minha-vaga para esta pasta.

  Assim, as atualizações futuras chegam com um comando só. Se preferir, há também [um pedido pronto para copiar e colar](#instalar-com-um-pedido-só).
- **Baixando o arquivo.** Abra a página https://github.com/clenci/minha-vaga, clique no botão verde **Code**, depois em **Download ZIP**, e descompacte o arquivo onde quiser. Nesse caso, para ter uma versão nova você baixa de novo (veja "Atualizar").

**2. Abra a pasta no aplicativo.** Na aba **Code**, escolha a pasta **minha-vaga** que acabou de baixar. O aplicativo pergunta se você confia nela: **aceite**. Sem isso, o Claude pediria a sua aprovação a cada passo.

> Use esta pasta só para a sua busca de emprego. Os seus dados ficam dentro dela, numa subpasta chamada `dados`.

**3. Digite `/minha-vaga`.** Na primeira vez, ele confere o seu computador:

<img src="docs/imagens/01-ambiente.png" alt="Tela de preparação do ambiente, com a situação de cada item e o que falta" width="760">

O que faltar e puder ser instalado pelo Claude (Python, Chrome), ele propõe instalar, e **só instala depois de você dizer sim**. Se o Python precisar ser instalado, feche o aplicativo e abra de novo na mesma pasta; depois, digite `/minha-vaga ambiente` para repetir a conferência.

**4. Instale a extensão no Chrome.** O Claude não consegue fazer isso por você:

1. Abra o Chrome e procure **Claude in Chrome** na loja de extensões do Chrome. Instale.
2. Entre na extensão com a mesma conta do Claude que você usa no aplicativo.
3. No Chrome, entre nos sites de vagas que quiser usar (por exemplo, o LinkedIn).
4. Volte ao aplicativo. Se o Claude avisar que não encontra o Chrome, digite `/chrome` e siga as instruções.

Essa parte pode ficar para depois: definir o que você procura e montar o currículo funcionam sem ela. A leitura dos sites de vagas é que precisa dela.

### Instalar com um pedido só

Se você já está na aba **Code**, em qualquer pasta (por exemplo, "Documentos"), pode copiar o pedido abaixo e colar na conversa. O Claude baixa o minha-vaga, passa a trabalhar na pasta nova e confere o seu computador, parando para perguntar antes de instalar qualquer coisa.

```text
Quero usar o minha-vaga, um projeto que me ajuda na busca de emprego.
Baixe https://github.com/clenci/minha-vaga para uma pasta chamada minha-vaga dentro desta pasta.
Depois, passe a trabalhar dentro da pasta nova, leia o README.md dela e me guie pelos passos de instalação.
Confira o que o meu computador precisa e, antes de instalar qualquer coisa, me pergunte.
Não procure, não altere e não envie nenhum arquivo meu que esteja fora dessa pasta.
```

Quando terminar, o Claude diz o que você precisa fazer em seguida, como instalar a extensão do Chrome. Se ele não conseguir passar a trabalhar na pasta nova, abra a pasta **minha-vaga** na aba **Code**, aceite a confiança e digite `/minha-vaga`.

## Primeiro uso

Digite `/minha-vaga` e responda ao Claude. Ele guia você em **seis etapas curtas** e você pode parar e continuar depois de onde parou:

<img src="docs/imagens/02-comecar.png" alt="Tela de início do cadastro, com as seis etapas e a pergunta de onde vêm os dados da sua carreira" width="760">

1. **Sobre você:** de onde vêm os fatos da sua carreira (seu perfil do LinkedIn, um arquivo de currículo em PDF, Word ou texto, ou digitando).
2. **O que procura:** os cargos, o formato (remoto, híbrido ou presencial) e o que você não quer.
3. **Quanto espera:** o piso, abaixo do qual você não se candidata, e o valor que você quer receber.
4. **Seu currículo:** o currículo base de cada alvo, que você aprova.
5. **Como busca:** por quantos dias uma vaga espera a sua decisão e quais sites usar.
6. **Confirmar:** o resumo de tudo.

No fim, você vê o resumo dos seus alvos, e pode mudá-los quando quiser:

<img src="docs/imagens/03-alvos.png" alt="Tela com os alvos de busca, o piso salarial e os prazos" width="760">

## No dia a dia

Digite `/minha-vaga` para ver onde você parou, ou escreva direto o que quer:

<img src="docs/imagens/05-onde-parei.png" alt="Tela com o resumo: vagas a decidir, candidaturas abertas e o que pede atenção" width="760">

| Para... | Diga |
|---|---|
| Ver onde você parou | `/minha-vaga` ou "onde parei?" |
| Buscar vagas novas | "buscar vagas" |
| Decidir as vagas avaliadas | "tenho vagas para decidir?" |
| Preparar o currículo de uma vaga | "preparar a da Empresa A" |
| Registrar que você enviou, ou uma resposta | "enviei a da Empresa A", "a Empresa B recusou" |
| Ver as candidaturas | "como estão minhas candidaturas?" |
| Mudar os alvos, os fatos ou o salário | "quero mudar meus alvos" |
| Escolher e testar os sites de vagas | "testar as fontes" |
| Mudar prazos, idioma ou preferências | `/minha-vaga ajustes` |
| Conferir o computador de novo | `/minha-vaga ambiente` |
| Trazer a versão nova do produto | `/minha-vaga atualizar` |

### Os sites de vagas

São nove: LinkedIn, Gupy, Catho, Indeed, Michael Page, Jobgether, Glassdoor, InfoJobs e Vagas.com. Os quatro primeiros já vêm ativos, e você liga e desliga o que quiser, inclusive o LinkedIn. O teste mostra se cada um está funcionando e o que você precisa fazer no Chrome, quando for o caso:

<img src="docs/imagens/04-fontes.png" alt="Tela com os nove sites de vagas, a situação de cada um e o resultado do teste" width="760">

### Decidir

As vagas avaliadas chegam em grupos de quatro, com a nota, o que combina, o que falta e uma leitura curta. Para cada uma, você escolhe **candidatar** ou **descartar** (e, se descartar, o motivo). O Claude pergunta, nunca decide por você.

<img src="docs/imagens/06-decidir.png" alt="Tela de um grupo de vagas avaliadas, com nota, encaixe, lacunas e leitura de cada uma" width="760">

Vaga que fica sem decisão por mais dias que o prazo que você definiu sai da fila sozinha, e o produto avisa.

### Preparar o currículo e a pretensão

Para cada vaga marcada para candidatar, o produto ajusta o currículo base **só reordenando e enfatizando o que já está nos seus fatos**, e mostra exatamente o que mudou antes de gerar o PDF:

<img src="docs/imagens/07-preparar.png" alt="Tela com o que muda no currículo em relação ao currículo base, sem fatos novos" width="760">

Depois, vem a sugestão de pretensão salarial, que não entra no currículo. O valor sai do alvo salarial que você definiu, com o equivalente em CLT e PJ e a faixa de mercado lida de uma fonte, com data:

<img src="docs/imagens/08-pretensao.png" alt="Tela com a pretensão em CLT e PJ e a régua com o piso, a sugestão e a faixa de mercado" width="760">

### Acompanhar

Você envia a candidatura no site da vaga e avisa o Claude ("enviei a da Empresa A"). O currículo enviado fica guardado exatamente como foi enviado. Sem resposta, o produto avisa quando passam 14 dias e sugere encerrar perto dos 45, sempre pedindo a sua confirmação.

<img src="docs/imagens/09-candidaturas.png" alt="Tela com as candidaturas abertas, há quantos dias foram enviadas e quais pedem atenção" width="760">

### E se as telas não aparecerem?

Algumas versões do aplicativo não mostram telas desenhadas. Nesse caso, o produto mostra a mesma informação em texto, em tabelas e listas. Nada se perde. Para forçar o texto, diga `/minha-vaga ajustes` e peça "formato das telas: texto".

## Avisos importantes

**Termos de uso dos sites.** Ler vagas por meio de um programa pode contrariar os termos de uso de alguns sites, o LinkedIn em especial, e levar a restrições na sua conta. O minha-vaga reduz o risco (só lê, em ritmo de pessoa, um site por vez, com limite por busca, e usa a sua própria sessão do Chrome), mas não o elimina. **A decisão de usar é sua.** Se preferir, deixe o LinkedIn de fora e use só os outros sites.

**Privacidade.** O minha-vaga não envia os seus dados para ninguém além do que o Claude e os sites que você usa já recebem. Não há cadastro, servidor nem coleta de uso do produto. Tudo o que é seu (fatos, alvos, vagas, currículos, candidaturas) fica na pasta `dados`, no seu computador.

**Sobre a pasta `dados`.** Faça cópia de segurança dela como de qualquer documento seu, e não a envie nem a publique em lugar nenhum: tem dados pessoais. Não mexa nos outros arquivos da pasta do produto; o que você quiser mudar se faz pelo próprio Claude, com `/minha-vaga ajustes`.

## Atualizar

Digite `/minha-vaga atualizar`. O produto confere se há versão nova, mostra o que mudou, pergunta se você quer atualizar e, se precisar, converte os seus dados para o formato novo, guardando antes uma cópia. Seus dados nunca são apagados. Depois de atualizar, feche e abra o aplicativo de novo na pasta.

Se você baixou o produto como arquivo ZIP, ele não se atualiza sozinho: baixe o ZIP de novo, descompacte e **copie a pasta `dados` da versão antiga para dentro da nova**.

## Dúvidas comuns

| Sintoma | O que fazer |
|---|---|
| O Claude pede aprovação a cada passo | Você não aceitou a confiança na pasta. Feche, abra a pasta de novo no aplicativo e aceite |
| Um site aparece como "login necessário" ou "verificação pedida" | Abra o site no Chrome, entre na conta ou resolva a verificação, e peça "testar as fontes" de novo. O produto nunca faz isso por você |
| Um site aparece como "quebrada" | O site mudou por dentro. Digite `/minha-vaga atualizar`; se continuar, avise quem mantém o produto |
| O Claude diz que não alcança o Chrome | Confira se a extensão Claude in Chrome está instalada e conectada na sua conta. Se precisar, digite `/chrome` |
| "python" não é reconhecido | Digite `/minha-vaga ambiente`: o Claude confere e propõe instalar |
| Quero começar do zero | Feche o aplicativo, mova a pasta `dados` para outro lugar (como cópia de segurança) e digite `/minha-vaga` |

## Para quem quer saber como foi feito

O processo de construção, as decisões e a estrutura técnica estão em [DEVELOPERS.md](DEVELOPERS.md).

## Licença

MIT. Veja [LICENSE](LICENSE).
