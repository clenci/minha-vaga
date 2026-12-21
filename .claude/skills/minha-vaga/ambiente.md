# Preparar o ambiente

Confere o que o produto precisa no computador da pessoa e instala o que o Claude Code pode instalar, **só depois da confirmação dela**. Quem usa é leigo: fale em português simples, sem sigla nem jargão, e diga o que cada passo faz antes de fazê-lo.

O produto precisa de: Python 3.10 ou mais novo, Google Chrome, a extensão Claude in Chrome (e uma conta do Claude em plano pago direto da Anthropic), e, para receber atualizações, o git. O Claude Code instala sozinho o Python, o Chrome e o git. A extensão e a conta só a pessoa pode instalar.

## Passo 1: o Python

Os scripts do produto são todos em Python, então comece por ele.

1. Rode `python --version`.
2. Se mostrar `Python 3.10` ou mais novo, siga para o passo 2.
3. Se o comando não existir, abrir a Microsoft Store ou mostrar uma versão anterior à 3.10, o Python falta. Nenhum script roda sem ele, então a tela do passo 2 ainda não existe: mostre a mesma tela de preparação do ambiente em texto, escrita à mão (tabela com Item, Situação e Detalhe), com o Python como "Falta instalar" e os demais itens como "Conferir depois". Explique em uma frase para que serve ("roda os cálculos e guarda os seus dados na sua máquina") e pergunte (`AskUserQuestion`) com o efeito nomeado: "Instalar o Python 3.12 oficial neste computador?". Opções: **Instalar o Python** e **Deixar para depois**.
4. Ao confirmar, rode o comando do sistema, sem mudá-lo:
   - Windows: `winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements`
   - macOS: `brew install python`
   Se o `winget` ou o `brew` não existir, não improvise: diga à pessoa para baixar o instalador em python.org e, no Windows, marcar "Add python.exe to PATH" na primeira tela dele.
5. Depois de instalar, o programa só vale em uma janela nova. Peça para fechar o aplicativo do Claude e abrir de novo na mesma pasta, e diga que, ao voltar, basta digitar `/minha-vaga ambiente`.

## Passo 2: o resto

1. Mostre a verificação (formato conforme `apresentar-telas.md`): `python produto/scripts/ambiente.py verificar --formato <formato>`.
2. Para decidir, leia o mesmo resultado em JSON: `python produto/scripts/ambiente.py verificar`. Cada item que falta traz `obrigatorio` e, quando o Claude Code pode instalar, o `comando`.
3. Para cada item com `comando` (Chrome, git), uma pergunta de cada vez, com o efeito nomeado: "Instalar o Google Chrome neste computador?". Opções: **Instalar** e **Deixar para depois**. Rode exatamente o `comando` do JSON. Nunca rode outro comando de instalação.
4. Se um item faltar e não trouxer `comando` (por exemplo, "Esta cópia não se atualiza sozinha"), explique o que a pessoa pode fazer, sem rodar nada.
5. Item `indisponivel` (o sistema não é suportado): diga em uma frase o que isso impede e que o produto não vai funcionar nesse ambiente. Não tente contornar.
6. Terminadas as instalações, repita a verificação para mostrar o resultado.

## Passo 3: a extensão e a conta

A extensão Claude in Chrome é do Chrome: sem o Chrome instalado não há onde instalá-la, e a verificação mostra "Depois do Chrome". Volte a este passo quando o Chrome estiver instalado e a verificação for repetida.

Com o Chrome presente, a verificação marca "Confirmar" para o Claude in Chrome, porque só a pessoa sabe. Pergunte (`AskUserQuestion`): "A extensão Claude in Chrome já está instalada e conectada no seu Chrome?". Opções: **Sim, já está**, **Ainda não** e **Não sei**.

- **Sim, já está:** vá ao passo 4.
- **Ainda não** ou **Não sei:** explique, em passos curtos, e não faça por ela:
  1. Abrir o Chrome e instalar a extensão "Claude in Chrome" pela loja de extensões do Chrome.
  2. Entrar nela com a mesma conta do Claude que usa neste aplicativo. A extensão exige um plano pago direto da Anthropic (Pro, Max, Team ou Enterprise), e não funciona com chave de API.
  3. Entrar, no Chrome, nos sites de vagas que quiser usar (LinkedIn, Gupy e outros). O produto nunca digita senha por ela.
  4. Voltar e digitar `/chrome` aqui, e seguir o que o Claude mostrar.
  Diga que essa parte pode ser feita depois, e que o resto do produto (alvos, fatos, CV) funciona sem ela.

## Passo 4: confirmar o acesso

Se a pessoa disse que a extensão está pronta, ofereça o teste que confirma de fato (pergunta com o efeito nomeado: "Testar o acesso às fontes de vagas agora? O Claude vai abrir uma aba do Chrome, só para ler, em cada fonte ativa."). Opções: **Testar agora** e **Deixar para depois**. Ao aceitar, leve à skill `minha-vaga-fontes` (diagnóstico). Se não, termine dizendo que a primeira busca fará essa confirmação.

## Fechamento

Termine com uma frase sobre o próximo passo: definir os alvos (`/minha-vaga`), se o ambiente estiver pronto. Se faltar algo obrigatório, diga o que falta e que `/minha-vaga ambiente` repete a verificação.

## O que nunca fazer aqui

- Instalar algo sem a confirmação da pessoa, ou um programa fora da lista acima.
- Baixar instalador de outro endereço que não seja o do gerenciador do sistema (`winget` ou `brew`) ou o site oficial que a própria pessoa abrir.
- Mexer na conta, na senha, nas extensões do Chrome ou nas configurações do Claude em nome dela.
