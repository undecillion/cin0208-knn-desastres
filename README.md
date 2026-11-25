# Projeto CIN0208 2026.2: kNN e o reconhecimento federal de desastres

Yano Rodrigues Vasconcelos · CIN0208 Ciência de Dados · Prof.ª Juscimara Avelino · CIn/UFPE · entrega em 02/12/2026, apresentação em 03/12/2026.

**Pergunta:** a partir do que o município informa no FIDE e do perfil do município (IBGE), um kNN consegue prever se um desastre terá reconhecimento federal (Situação de Emergência ou Estado de Calamidade Pública)? E o reconhecimento acompanha o dano, o porte do município ou a região?

**Relatório:** [`relatorio/relatorio.pdf`](relatorio/relatorio.pdf). **Slides:** [`apresentacao/apresentacao.pdf`](apresentacao/apresentacao.pdf).

## Resultados em uma linha

Entre 320 configurações de pré-processamento (ausentes × codificação × escala × seleção × PCA), o kNN padrão (k = 5) vai de AUC 0,813 a 0,926 em validação cruzada estratificada de 10 partes; a escala é a etapa que decide. Com eventos inteiros fora do treino, a melhor configuração tem AUC 0,891. Os números exatos estão no relatório, gerados pelos scripts abaixo.

## Dados

O repositório já traz os dados usados, em `dados/`:

| Arquivo | O que é |
|---|---|
| `dados/brutos/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv` | Atlas Digital de Desastres no Brasil, base consolidada 1991–2025, v1.1 (86 MB) |
| `dados/brutos/ibge_censo2022_t4714.json`, `dados/brutos/ibge_pib_municipios_t5938.json` | IBGE/SIDRA: Censo 2022 (população, área, densidade) e PIB dos municípios 2022 |
| `dados/base.parquet` | a base processada: 39.550 registros FIDE de 2013 a 2024, 68 atributos e o alvo |
| `dados/DICIONARIO.md`, `dados/atributos.json`, `dados/funil.json` | dicionário dos atributos, grupos de atributos e o funil de filtros |

`src/baixar.py` baixa os brutos de novo das fontes oficiais, se for preciso.

## Reproduzir

Requer [uv](https://docs.astral.sh/uv/) (que instala o Python ≥ 3.12 e as dependências de `pyproject.toml`/`uv.lock`) e, para os PDFs, uma distribuição LaTeX com `latexmk` e `biber`.

```
uv sync
uv run python src/baixar.py          # opcional: baixa de novo o Atlas (86 MB) e o IBGE/SIDRA -> dados/brutos/
uv run python src/preparar.py        # dados/base.parquet, DICIONARIO.md, atributos.json, funil.json
uv run python src/eda.py             # análise exploratória -> resultados/eda/
uv run python src/experimentos.py --verificar   # o laço da grade dá as mesmas métricas que o Pipeline (6 configurações sorteadas)
uv run python src/experimentos.py    # 320 configurações x 10 folds -> resultados/experimentos/ (cerca de 14 min com 8 processos)
uv run python src/extras.py          # k, ablação, robustez (município, evento, tempo), ROC, vizinhos -> resultados/extras/
uv run python relatorio/gerar.py     # números, tabelas e figuras -> relatorio/gerado/
latexmk -pdf -cd relatorio/relatorio.tex
latexmk -pdf -cd apresentacao/apresentacao.tex
```

Os resultados (`resultados/`) e os arquivos gerados para o LaTeX (`relatorio/gerado/`) também estão no repositório, então os PDFs compilam sem rodar a grade. A semente é fixa (42), e uma nova execução reproduz os mesmos resultados; só os tempos medidos mudam.

Nenhum número é digitado no relatório ou nos slides. Cada número é `\val{chave}`, definido em `relatorio/gerado/numeros.tex`, e uma chave desconhecida interrompe a compilação. Afirmações do texto que dependem dos resultados são conferidas em `relatorio/gerado/premissas.txt`.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `src/` | `comum.py` (caminhos, sementes), `baixar.py`, `preparar.py`, `eda.py`, `experimentos.py`, `extras.py`, `entregar.py` (monta o ZIP da entrega depois da compilação) |
| `dados/` | dados brutos (`brutos/`), a base processada e seu dicionário |
| `resultados/` | `eda/`, `experimentos/` (`por_fold.csv`, `resumo.csv`, `dobras.csv`, `execucao.json`), `extras/` |
| `relatorio/` | `relatorio.tex`, `secoes/`, `referencias.bib`, `gerar.py`, `gerado/`, `relatorio.pdf` |
| `apresentacao/` | `apresentacao.tex` (Beamer, metropolis, 16:9), `apresentacao.pdf` |

## Fontes

- Atlas Digital de Desastres no Brasil, base consolidada 1991–2025, v1.1 (06/08/2026): <https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml>. Manual: <https://atlasdigital.mdr.gov.br/arquivos/Atlas_Digital_Desastres_Manual_Aplicacao.pdf>.
- IBGE, SIDRA: tabela 4714 (Censo 2022: população, área, densidade) e tabela 5938 (PIB dos municípios, 2022): <https://apisidra.ibge.gov.br>.
