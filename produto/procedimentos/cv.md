# CV: base (fase 0) e ajuste por vaga (fase 4)

O CV é montado por script a partir de três coisas: os fatos aprovados, o CV base do alvo e, na vaga, um ajuste leve. A sua parte é o julgamento: escolher e ordenar o que já existe.

## Regra de ouro (S.3)

**O CV nunca recebe fato novo.** Nada que não esteja nos fatos aprovados: nem empresa, cargo, período, número, tecnologia, resultado ou competência. Reescrever, reordenar e enfatizar é permitido. Acrescentar não é. O script recusa destaque ou competência fora dos fatos, mas o primeiro filtro é você.

Na dúvida, deixe de fora e pergunte. Ao falar com a pessoa, não cite empresas de exemplo: use só as dela.

## Fase 0: CV base de cada alvo

Pré-requisito: fatos confirmados (`importar-fatos.md`) e o alvo gravado.

1. **Rascunho.** Monte o JSON do CV base (`produto/schemas/cv_base.json`) só com os fatos:
   - `titulo`: o cargo do alvo.
   - `resumo`: de 2 a 4 frases com o que os fatos sustentam, sem adjetivo vazio e sem número que não esteja neles.
   - `qualificacoes` (opcional): rótulo e texto curtos, sempre apoiados em fatos.
   - `experiencias`: cada uma por `experiencia_id`, com `destaques` escolhidos entre os `resultados` do fato, em palavras próximas às dele. Marque `compacta: true` nas mais antigas, para o CV caber em 2 páginas (o máximo aceito é 3).
   - `competencias_agrupadas`: agrupe só as `competencias` dos fatos.
   - Idioma: o de `config.idioma`.
2. Grave o rascunho em `dados/brutos/cv-base-<alvo>.json` e monte a prévia: `cv.py montar --fatos dados/fatos.json --base dados/brutos/cv-base-<alvo>.json --saida dados/brutos/modelo-<alvo>.json`, depois `cv.py pdf --dados dados/brutos/modelo-<alvo>.json --saida dados/brutos/previa-<alvo>.pdf`.
3. **Aprovação.** Mostre o texto do rascunho (título, resumo, destaques por experiência) e indique o PDF de prévia para a pessoa abrir. Se `cv.py pdf` trouxer `aviso` de páginas, mostre-o e ofereça compactar experiências antigas. Pergunta: **"Aprovar o CV base"**, **"Ajustar"** (campo livre, dentro dos fatos) ou **"Refazer"**.
4. Aprovado: `gravar.py cv-base --dados dados/brutos/cv-base-<alvo>.json` (que recusa o que não nasce de fatos confirmados) e, em seguida, o PDF final no lugar certo: `cv.py pdf --dados dados/brutos/modelo-<alvo>.json --saida <pdf indicado pelo gravar.py>`. O alvo passa a mostrar "CV base aprovado".
5. Um CV base por alvo. Repita para cada alvo e rode `armazem.py limpar-brutos` ao final.

## Fase 4: ajuste leve por vaga

Pré-requisito: vaga em `candidatar`, com alvo, e o CV base do alvo aprovado. Leia a descrição em `dados/vagas/<id>.md`.

1. **Ajuste.** Monte o JSON do ajuste (`produto/schemas/ajuste.json`):
   - `resumo` e `titulo`: só se uma reescrita dentro dos fatos aproximar o CV da vaga.
   - `palavras_chave`: termos que a vaga usa **e** que os fatos já sustentam.
   - `destaques`: por `experiencia_id`, reordenando ou escolhendo entre os resultados dos fatos.
   - `alteracoes`: **toda** mudança em relação ao CV base, no formato `campo`, `de`, `para`. É o que a ficha mostra. Sem mudança, a lista fica vazia e o CV sai igual ao base.
2. **Guardar o rascunho.** Escreva em `dados/brutos/ajuste-<id>.json` e rode `candidaturas.py ajuste --id ID --dados dados/brutos/ajuste-<id>.json`.
3. **Ficha.** `candidaturas.py ficha --id ID --formato <formato>`: só o que mudou, em "de, para", e a linha "Fatos novos: nenhum". Pergunta: **"Aprovar e gerar o PDF"**, **"Ajustar"** (campo livre, restrito aos fatos) ou **"Voltar"**. Sem pretensão nesta tela.
4. **Aprovado.** Nome do arquivo: `cv.py nome --nome "<nome da pessoa>" --empresa "<empresa>" --idioma <idioma>`. Monte o modelo: `cv.py montar --fatos dados/fatos.json --base dados/<cv_base do alvo> --ajuste dados/preparo/<id>/ajuste.json --saida dados/brutos/modelo-<id>.json`. Gere o PDF: `cv.py pdf --dados dados/brutos/modelo-<id>.json --saida dados/preparo/<id>/<arquivo>.pdf`. Guarde `paginas` do resultado.
5. Se `montar` recusar um destaque ou competência, o ajuste acrescentou algo que não está nos fatos: corrija o ajuste (volte ao passo 1), não force.
6. O passo seguinte é a pretensão (`pretensao.md`). O preparo só fecha com `candidaturas.py preparar`, com o PDF, as páginas e a decisão de pretensão.

## O que o CV não leva

Pretensão salarial, foto, dados que a pessoa não aprovou, carta de apresentação (fora do produto). O CV enviado é guardado como foi enviado e nunca mais muda.
