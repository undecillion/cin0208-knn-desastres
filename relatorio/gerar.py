"""Gera relatorio/gerado/: os números, as tabelas e as figuras do relatório e dos slides.

  numeros.tex     todo número citado no texto, usado como \\val{chave}; chave desconhecida para a compilação
  premissas.txt   afirmações do texto conferidas contra os resultados (FALHOU = reescrever o texto)
  t_*.tex         tabelas (só o tabular; quem inclui escolhe o tamanho da fonte)
  f_res_*.pdf     figuras do relatório;  s_res_*.pdf  as mesmas, no tamanho dos slides
  *_eda_*         copiados de resultados/eda/ (escritos por src/eda.py), com as chaves eda.* de numeros.json

Lê dados/, resultados/experimentos/ e resultados/extras/. Partes cujos arquivos ainda não existem são puladas
com um aviso. Uso: uv run python relatorio/gerar.py   (sai com código 1 se alguma premissa falhar)
"""
import json
import shutil
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
from matplotlib import ticker   # noqa: E402
from matplotlib.colors import LinearSegmentedColormap   # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from comum import BASE, DADOS, EDA, EXPERIMENTOS, RESULTADOS   # noqa: E402
from experimentos import FATORES   # noqa: E402

DEST = RAIZ / "relatorio" / "gerado"
EXTRAS = RESULTADOS / "extras"
GERADOS = ("numeros.tex", "premissas.txt", "t_res_*.tex", "t_amb*.tex", "f_res_*.pdf", "s_res_*.pdf",
           "t_eda_*.tex", "f_eda_*.pdf", "s_eda_*.pdf", "f_eda_*.png", "s_eda_*.png")

VALS: dict[str, str] = {}
PREMISSAS: list[tuple[bool, str, str]] = []

# ------------------------------------------------------------------ cores (paleta de referência, modo claro)
AZUL, LARANJA, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
TEXTO, TEXTO2, GRADE = "#0b0b0b", "#52514e", "#e4e3df"
SEQ = LinearSegmentedColormap.from_list("azul", ["#cde2fb", "#86b6ef", "#3987e5", "#256abf", "#184f95", "#0d366b"])

# ------------------------------------------------------------------ rótulos
ROTULO = {"zero": "zero", "mediana": "mediana", "onehot": "one-hot", "ordinal": "ordinal",
          "nenhuma": "nenhuma", "minmax": "Min-Max", "zscore": "Z-score", "log_zscore": "log + Z-score",
          "todos": "todos", "mi50": "IM 50%", "mi25": "IM 25%", "correlacao": "correlação", "arvores": "árvores",
          "nenhum": "sem PCA", "pca90": "PCA 90%", "pca95": "PCA 95%", "pca99": "PCA 99%"}
NOME_FATOR = {"ausentes": "Ausentes", "codificacao": "Codificação", "escala": "Escala", "selecao": "Seleção",
              "pca": "PCA"}
ABLACAO = {"completa": "todos os atributos", "sem_ibge": "sem IBGE", "sem_geografia": "sem UF e região",
           "sem_ibge_sem_geografia": "sem IBGE, UF e região", "sem_danos": "sem danos e prejuízos",
           "so_tipo_e_lugar": "só tipo, lugar e data", "so_danos": "só danos e prejuízos"}


def tex(s) -> str:
    s = str(s)
    for a, b in (("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("#", "\\#"), ("_", "\\_"), ("$", "\\$")):
        s = s.replace(a, b)
    return s


def num(x, casas: int = 0) -> str:
    """Número em pt-BR: milhar com ponto, decimal com vírgula ({,} para o LaTeX não espaçar)."""
    if round(float(x), casas) == 0:
        x = 0.0   # nada de "-0,000"
    sinal = "\\ensuremath{-}" if x < 0 else ""   # sinal de menos, não hífen
    s = f"{abs(x):,.{casas}f}"
    return sinal + s.replace(",", "X").replace(".", "{,}").replace("X", ".")


def pct(x, casas: int = 1) -> str:
    return num(100 * x, casas) + "\\%"


def val(chave: str, texto) -> None:
    assert chave not in VALS, f"chave repetida: {chave}"
    VALS[chave] = str(texto)


def premissa(ok, texto: str, onde: str) -> None:
    PREMISSAS.append((bool(ok), texto, onde))


def mdp(m, dp, casas: int = 3) -> str:
    return f"{num(m, casas)} $\\pm$ {num(dp, casas)}"


# ------------------------------------------------------------------ figuras
def estilo(modo: str) -> None:
    plt.rcdefaults()
    plt.rcParams.update({
        "font.size": 9 if modo == "f" else 10, "axes.titlesize": 9.5 if modo == "f" else 11,
        "axes.labelsize": 9 if modo == "f" else 10, "xtick.labelsize": 8 if modo == "f" else 9,
        "ytick.labelsize": 8 if modo == "f" else 9, "legend.fontsize": 8 if modo == "f" else 9,
        "axes.edgecolor": TEXTO2, "axes.labelcolor": TEXTO, "text.color": TEXTO, "xtick.color": TEXTO2,
        "ytick.color": TEXTO2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": GRADE, "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 1.6,
        "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,
    })


class Virgula(ticker.ScalarFormatter):
    """Números dos eixos com vírgula decimal, como no texto."""

    def __call__(self, x, pos=None):
        return super().__call__(x, pos).replace(".", ",")


def salvar(fig, nome: str, modo: str) -> None:
    for ax in fig.axes:   # eixos numéricos lineares (inclui barras de cor); log e rótulos fixos ficam como estão
        for eixo in (ax.xaxis, ax.yaxis):
            if type(eixo.get_major_formatter()) is ticker.ScalarFormatter:
                eixo.set_major_formatter(Virgula())
    fig.savefig(DEST / f"{modo}_res_{nome}.pdf")
    plt.close(fig)


def tamanho(modo: str, altura_f: float, altura_s: float | None = None):
    return (6.3, altura_f) if modo == "f" else (6.0, altura_s or 3.0)


# ------------------------------------------------------------------ tabelas
def escrever(nome: str, linhas: list[str]) -> None:
    (DEST / f"{nome}.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def linha_config(r, extra: list[str]) -> str:
    fatores = [tex(ROTULO[r[f]]) for f in FATORES]
    return " & ".join(fatores + extra) + " \\\\"


CABEC_FATORES = "Ausentes & Codif. & Escala & Seleção & PCA"


def tabela_ranking(df: pd.DataFrame, nome: str, inicio: int) -> None:
    linhas = ["\\setlength{\\tabcolsep}{4pt}", "\\begin{tabular}{@{}r lllll r ccc@{}}", "\\toprule",
              f"\\# & {CABEC_FATORES} & Dim. & AUC & F1 & Acurácia \\\\", "\\midrule"]
    for i, (_, r) in enumerate(df.iterrows()):
        linhas.append(f"{inicio + i} & " + linha_config(r, [
            num(r["dimensao_media"], 0), mdp(r["auc_media"], r["auc_dp"]), mdp(r["f1_media"], r["f1_dp"]),
            mdp(r["acuracia_media"], r["acuracia_dp"])]))
    linhas += ["\\bottomrule", "\\end{tabular}"]
    escrever(nome, linhas)


def tabela_todas(resumo: pd.DataFrame) -> None:
    """As 320, para o apêndice: média e desvio-padrão nos folds de cada métrica (o enunciado pede os dois)."""
    cab = "\\# & Ausentes & Codif. & Escala & Seleção & PCA & Dim. & AUC & F1 & Acurácia \\\\"
    linhas = ["\\setlength{\\tabcolsep}{3pt}", "\\begin{longtable}{@{}r lllll r ccc@{}}", "\\toprule", cab,
              "\\midrule", "\\endfirsthead", "\\toprule", cab, "\\midrule", "\\endhead", "\\bottomrule", "\\endfoot"]
    for i, (_, r) in enumerate(resumo.iterrows()):
        linhas.append(f"{i + 1} & " + linha_config(r, [
            num(r["dimensao_media"], 0), mdp(r["auc_media"], r["auc_dp"]), mdp(r["f1_media"], r["f1_dp"]),
            mdp(r["acuracia_media"], r["acuracia_dp"])]))
    linhas.append("\\end{longtable}")
    escrever("t_res_todas", linhas)


# ------------------------------------------------------------------ partes
def ambiente(info: dict) -> None:
    amb = info["ambiente"]
    for k in ("python", "numpy", "pandas", "scikit-learn", "scipy", "matplotlib", "seaborn", "pyarrow", "joblib"):
        val(f"amb.{k.replace('-', '')}", amb[k])
    val("amb.plataforma", tex(amb["plataforma"]))
    linhas = ["\\begin{tabular}{ll}", "\\toprule", "Componente & Versão \\\\", "\\midrule"]
    linhas += [f"{tex(k)} & {tex(v)} \\\\" for k, v in amb.items() if k not in ("plataforma", "processador")]
    linhas += [f"Sistema & {tex(amb['plataforma'])} \\\\", f"Processador & {tex(amb['processador'])} \\\\",
               f"Processos paralelos & {info['jobs']} \\\\", "\\bottomrule", "\\end{tabular}"]
    escrever("t_amb", linhas)


def dados() -> None:
    funil = json.loads((DADOS / "funil.json").read_text(encoding="utf-8"))
    for k, v in funil.items():
        val(f"funil.{k.replace('_', '.')}", num(v))
    base = pd.read_parquet(BASE)
    atributos = json.loads((DADOS / "atributos.json").read_text(encoding="utf-8"))
    val("dados.n.categoricos", len(atributos["categoricos"]))
    val("dados.n.numericos", len(atributos["numericos"]))
    val("dados.n.atributos", len(atributos["categoricos"]) + len(atributos["numericos"]))
    val("dados.pct.reconhecido", pct(base["reconhecido"].mean()))
    n_onehot = len(atributos["numericos"]) + sum(base[c].nunique() for c in atributos["categoricos"])
    val("dados.n.onehot", n_onehot)
    val("dados.n.dummies", n_onehot - len(atributos["numericos"]))
    val("dados.n.ordinal", len(atributos["numericos"]) + len(atributos["categoricos"]))
    for c in ("da_agua", "da_hidrico", "n_setores"):
        val(f"dados.ausente.{c.replace('_', '.')}", pct(base[c].isna().mean()))
    # registros "gêmeos": mesmo município, mesma tipologia e exatamente os mesmos danos e prejuízos (não nulos)
    g = atributos["grupos"]
    dano = g["danos_humanos"] + g["danos_materiais"] + g["prejuizos_publicos"] + g["prejuizos_privados"]
    repetidos = base.duplicated(["cod_ibge", "tipologia"] + dano, keep=False)
    gemeos = repetidos & (base[dano].sum(axis=1) > 0)
    val("dados.n.gemeos", num(gemeos.sum()))
    val("dados.pct.gemeos", pct(gemeos.mean()))
    premissa(gemeos.mean() < 0.02, "registros gêmeos (danos iguais e não nulos) são menos de 2% da base", "32_protocolo")
    zerados = repetidos & ~gemeos   # repetição de formulário vazio: mesmo município e tipologia, tudo zero
    val("dados.pct.repetidos.zerados", pct(zerados.mean()))
    premissa(zerados.mean() > gemeos.mean(), "repetições com tudo zerado são mais comuns que os gêmeos", "32_protocolo")
    # dias até o registro: em alguns anos a data de registro repete a do evento (o campo marca o período)
    zero = (base["dias_ate_registro"] == 0).groupby(base["ano"]).mean()
    anos = [int(a) for a in zero.index if zero[a] > 0.99]
    val("dados.dias.zero.anos", ", ".join(map(str, anos[:-1])) + f" e {anos[-1]}" if len(anos) > 1 else str(anos[0]))
    nos_anos = base["ano"].isin(anos)
    val("dados.dias.zero.pct", pct((base.loc[nos_anos, "dias_ate_registro"] == 0).mean()))
    val("dados.dias.zero.pct.outros", pct((base.loc[~nos_anos, "dias_ate_registro"] == 0).mean()))
    premissa(base["reconhecido"].mean() > 0.5, "a classe positiva (reconhecido) é a maioria, sem desbalanceamento forte",
             "32_protocolo")
    premissa(0.4 < base["reconhecido"].mean() < 0.65, "o balanceamento não é necessário (classes entre 40% e 65%)",
             "2_conceitos, 32_protocolo")


def grade(resumo: pd.DataFrame, por_fold: pd.DataFrame, info: dict) -> None:
    n = len(resumo)
    val("exp.n.config", num(n))
    val("exp.n.folds", info["n_folds"])
    val("exp.n.ajustes", num(n * info["n_folds"]))
    val("exp.semente", info["semente"])
    val("exp.duracao.min", num(info["duracao_s"] / 60, 0))
    val("exp.jobs", info["jobs"])
    premissa(n >= 150, "pelo menos 150 configurações distintas", "32_protocolo")
    niveis = {f: len(v) for f, v in FATORES.items()}
    val("exp.produto", " \\times ".join(str(niveis[f]) for f in FATORES))

    for papel, r in (("melhor", resumo.iloc[0]), ("mediana", resumo.iloc[n // 2]), ("pior", resumo.iloc[-1])):
        for f in FATORES:
            val(f"{papel}.{f}", tex(ROTULO[r[f]]))
        for m in ("auc", "f1", "acuracia"):
            val(f"{papel}.{m}", num(r[f"{m}_media"], 3))
            val(f"{papel}.{m}.dp", num(r[f"{m}_dp"], 3))
        val(f"{papel}.dim", num(r["dimensao_media"], 0))
        val(f"{papel}.tpred", num(r["t_knn_pred_media"], 2))
        tot = r[["tn_medio", "fp_medio", "fn_medio", "tp_medio"]].sum()
        for c in ("tn", "fp", "fn", "tp"):
            val(f"{papel}.{c}", num(r[f"{c}_medio"], 1))
        val(f"{papel}.sens", pct(r["tp_medio"] / (r["tp_medio"] + r["fn_medio"])))
        val(f"{papel}.espec", pct(r["tn_medio"] / (r["tn_medio"] + r["fp_medio"])))
        val(f"{papel}.n.teste", num(tot, 0))
    val("grade.amplitude.auc", num(resumo["auc_media"].max() - resumo["auc_media"].min(), 3))
    val("grade.dp.mediano", num(resumo["auc_dp"].median(), 3))
    for limiar in (0.90, 0.92):
        val(f"grade.n.acima.{int(limiar * 100)}", num((resumo["auc_media"] >= limiar).sum()))
    # ranking de cada fold: a melhor configuração é estável?
    rank = por_fold.pivot_table(index="config", columns="fold", values="auc").rank(ascending=False)
    melhor = resumo.iloc[0]["config"]
    val("melhor.rank.pior.fold", num(rank.loc[melhor].max()))
    val("melhor.vezes.primeiro", num((rank.loc[melhor] == 1).sum()))

    # a melhor sem PCA: atributos originais, mais fácil de interpretar
    sem_pca = resumo[resumo["pca"] == "nenhum"].iloc[0]
    for f in FATORES:
        val(f"melhor.sempca.{f}", tex(ROTULO[sem_pca[f]]))
    val("melhor.sempca.auc", num(sem_pca["auc_media"], 3))
    val("melhor.sempca.auc.dp", num(sem_pca["auc_dp"], 3))
    val("melhor.sempca.dim", num(sem_pca["dimensao_media"], 0))
    val("melhor.sempca.posicao", num(int(resumo.index[resumo["config"] == sem_pca["config"]][0]) + 1))
    val("melhor.sempca.tpred", num(sem_pca["t_knn_pred_media"], 2))
    # quantas colunas cada seleção mantém, por codificação (mediana nos folds e configurações)
    for (sel, cod), s in resumo.groupby(["selecao", "codificacao"])["n_selecionadas_media"]:
        val(f"sel.{sel}.{cod}.n", num(s.median(), 0))
    corr_log = resumo[(resumo["selecao"] == "correlacao") & (resumo["escala"] == "log_zscore")]
    for cod, s in corr_log.groupby("codificacao")["n_selecionadas_media"]:
        val(f"sel.correlacao.{cod}.n.log", num(s.median(), 0))
    # dimensão que a PCA mantém, por escala
    for (esc, p), s in resumo[resumo["pca"] != "nenhum"].groupby(["escala", "pca"])["dimensao_media"]:
        val(f"pcadim.{esc.replace('_', '')}.{p}", num(s.median(), 0))
    top10 = resumo.head(10)
    val("top10.log.n", num((top10["escala"] == "log_zscore").sum()))
    val("top10.arvores.n", num((top10["selecao"] == "arvores").sum()))
    plato = resumo["auc_media"] > resumo.iloc[0]["auc_media"] - resumo.iloc[0]["auc_dp"]
    val("grade.plato.n", num(plato.sum()))
    top = resumo.head(int((resumo["auc_media"] >= 0.92).sum()))
    val("grade.top.escala.log", pct((top["escala"] == "log_zscore").mean(), 0))
    val("grade.top.selecao.arvores", pct((top["selecao"] == "arvores").mean(), 0))

    m = resumo.groupby("escala")["auc_media"].mean()
    premissa(m.idxmax() == "log_zscore" and m.idxmin() == "nenhuma",
             "log + z-score tem a maior AUC média por escala; sem escala, a menor", "42_efeito")
    premissa((resumo.tail(5)["escala"] == "nenhuma").all(), "as 5 piores configurações não têm escala", "41_desempenho")
    premissa(((resumo.tail(5)["selecao"] == "mi25") & (resumo.tail(5)["pca"] != "nenhum")).all(),
             "as 5 piores selecionam IM 25% e passam pela PCA", "41_desempenho")
    com_escala = resumo[resumo["escala"] != "nenhuma"]
    premissa(com_escala["auc_media"].min() > resumo.loc[resumo["escala"] == "nenhuma", "auc_media"].max(),
             "toda configuração com escala supera todas as sem escala", "1_introducao, slides")
    logo_acima = com_escala.nsmallest(len(com_escala) // 5, "auc_media")   # o quinto mais baixo das com escala
    premissa((logo_acima["selecao"] == "mi25").mean() >= 0.8,
             "logo acima das sem escala, quase só IM 25% (80% ou mais do quinto mais baixo das com escala)", "slides")
    premissa(resumo.iloc[0]["escala"] == "log_zscore", "a melhor configuração usa log + z-score", "41, 5")
    premissa(resumo.iloc[0]["tp_medio"] / (resumo.iloc[0]["tp_medio"] + resumo.iloc[0]["fn_medio"])
             > resumo.iloc[0]["tn_medio"] / (resumo.iloc[0]["tn_medio"] + resumo.iloc[0]["fp_medio"]),
             "a melhor erra mais por reconhecer demais (sensibilidade > especificidade)", "41_desempenho")
    premissa(plato.sum() >= 10, f"o topo é um platô: {plato.sum()} configurações a menos de um desvio-padrão da melhor",
             "41_desempenho, 5")
    premissa((top10["escala"] == "log_zscore").all(), "todas as dez melhores usam log + Z-score", "41_desempenho")
    val("piores.dim", num(resumo.tail(5)["dimensao_media"].mean(), 0))
    premissa((resumo.tail(5)["dimensao_media"] < 3).all(), "as 5 piores chegam ao kNN com menos de 3 dimensões",
             "41_desempenho")
    r0, rm, rp = resumo.iloc[0], resumo.iloc[n // 2], resumo.iloc[-1]
    premissa(rm["fn_medio"] > r0["fn_medio"] + 50 and abs(rm["fp_medio"] - r0["fp_medio"]) < 50,
             "da melhor para a mediana, crescem os falsos negativos, e os falsos positivos quase não mudam", "41_desempenho")
    premissa(rp["fn_medio"] > rm["fn_medio"] and rp["fp_medio"] > rm["fp_medio"], "na pior, crescem os dois erros",
             "41_desempenho")
    premissa((resumo.iloc[0]["auc_media"] - sem_pca["auc_media"]) < 0.002,
             "a melhor sem PCA perde menos de 0,002 de AUC", "43_analise, 5")

    tabela_ranking(resumo.head(10), "t_res_top", 1)
    tabela_ranking(resumo.tail(5), "t_res_piores", n - 4)
    tabela_todas(resumo)
    efeitos(resumo)
    custo(resumo, por_fold)
    for modo in ("f", "s"):
        estilo(modo)
        fig_panorama(resumo, modo)
        fig_fatores(resumo, modo)
        fig_todas(resumo, modo)
        fig_confusao(resumo, modo)
        fig_custo(resumo, modo)


def efeitos(resumo: pd.DataFrame) -> None:
    """Efeito de cada fator: média marginal da AUC por nível e comparação pareada contra um nível de referência
    (as duas configurações só diferem nesse fator)."""
    contrastes = [("ausentes", "zero", "mediana"), ("codificacao", "onehot", "ordinal"),
                  ("escala", "nenhuma", "minmax"), ("escala", "nenhuma", "zscore"), ("escala", "nenhuma", "log_zscore"),
                  ("escala", "zscore", "log_zscore"), ("escala", "minmax", "zscore"),
                  ("selecao", "todos", "mi50"), ("selecao", "todos", "mi25"), ("selecao", "todos", "correlacao"),
                  ("selecao", "todos", "arvores"), ("selecao", "mi50", "arvores"),
                  ("pca", "nenhum", "pca90"), ("pca", "nenhum", "pca95"), ("pca", "nenhum", "pca99")]
    linhas = ["\\begin{tabular}{ll cc}", "\\toprule", "Fator & Comparação & $\\Delta$AUC média & Vence em \\\\",
              "\\midrule"]
    anterior = None
    for f, a, b in contrastes:
        outros = [g for g in FATORES if g != f]
        A = resumo[resumo[f] == a].set_index(outros)["auc_media"]
        B = resumo[resumo[f] == b].set_index(outros)["auc_media"]
        d = (B - A.reindex(B.index)).dropna()
        chave = f"efeito.{f}.{b}.vs.{a}".replace("_", "")
        val(f"{chave}.dif", num(d.mean(), 3))
        val(f"{chave}.vence", pct((d > 0).mean(), 0))
        val(f"{chave}.n", num(len(d)))
        val(f"{chave}.max", num(d.max(), 3))
        val(f"{chave}.min", num(d.min(), 3))
        empates = int((d == 0).sum())   # mesma AUC média: a etapa não mudou nenhuma predição
        val(f"{chave}.empates", num(empates))
        rotulo = NOME_FATOR[f] if f != anterior else ""
        anterior = f
        linhas.append(f"{rotulo} & {tex(ROTULO[b])} vs {tex(ROTULO[a])} & {num(d.mean(), 3)} & "
                      f"{pct((d > 0).mean(), 0)} de {len(d)}" + (f" ({empates} empates)" if empates else "") + " \\\\")
    linhas += ["\\bottomrule", "\\end{tabular}"]
    escrever("t_res_efeitos", linhas)

    linhas = ["\\begin{tabular}{ll ccc}", "\\toprule", "Fator & Nível & AUC média & Melhor AUC & Pior AUC \\\\",
              "\\midrule"]
    for f, niveis in FATORES.items():
        for i, nivel in enumerate(niveis):
            s = resumo.loc[resumo[f] == nivel, "auc_media"]
            val(f"fator.{f}.{nivel}.media".replace("_", ""), num(s.mean(), 3))
            val(f"fator.{f}.{nivel}.max".replace("_", ""), num(s.max(), 3))
            linhas.append(f"{NOME_FATOR[f] if i == 0 else ''} & {tex(ROTULO[nivel])} & {num(s.mean(), 3)} & "
                          f"{num(s.max(), 3)} & {num(s.min(), 3)} \\\\")
        linhas.append("\\addlinespace")
    linhas[-1:] = ["\\bottomrule", "\\end{tabular}"]
    escrever("t_res_fatores", linhas)
    # amplitude de cada fator entre as médias marginais: qual pesa mais
    amp = {f: resumo.groupby(f)["auc_media"].mean().pipe(lambda s: s.max() - s.min()) for f in FATORES}
    ordem = sorted(amp, key=amp.get, reverse=True)
    no_texto = {"ausentes": "ausentes", "codificacao": "codificação", "escala": "escala", "selecao": "seleção",
                "pca": "PCA"}
    for i, f in enumerate(ordem):
        val(f"fator.ordem.{i + 1}", no_texto[f])
        val(f"fator.{f}.amplitude", num(amp[f], 3))
    premissa(ordem[0] == "escala", "a escala é o fator de maior efeito", "42_efeito, 5")
    premissa(set(ordem[-2:]) == {"ausentes", "codificacao"}, "ausentes e codificação são os fatores de menor efeito",
             "42_efeito")

    def pares(f, a, b):
        outros = [g for g in FATORES if g != f]
        A = resumo[resumo[f] == a].set_index(outros)["auc_media"]
        B = resumo[resumo[f] == b].set_index(outros)["auc_media"]
        return (B - A.reindex(B.index)).dropna()
    premissa((pares("escala", "zscore", "log_zscore") > 0).all(), "log + Z-score vence o Z-score em todos os pares",
             "42_efeito")
    premissa((pares("selecao", "todos", "mi25") < 0).all(), "IM 25% perde para 'todos' em todos os pares", "42_efeito")
    premissa(all(pares("pca", "nenhum", p).mean() < 0 for p in ("pca90", "pca95", "pca99")),
             "em média, a PCA reduz a AUC", "42_efeito")
    premissa(abs(pares("codificacao", "onehot", "ordinal").mean()) < 0.001,
             "codificação não muda a AUC média em mais de 0,001", "42_efeito")
    premissa((pares("ausentes", "zero", "mediana") < 0).mean() > 0.5, "a imputação por zero vence na maioria dos pares",
             "42_efeito")


def custo(resumo: pd.DataFrame, por_fold: pd.DataFrame) -> None:
    t = resumo["t_knn_pred_media"]
    val("custo.tpred.min", num(t.min(), 2))
    val("custo.tpred.max", num(t.max(), 2))
    val("custo.dim.min", num(resumo["dimensao_media"].min(), 0))
    val("custo.dim.max", num(resumo["dimensao_media"].max(), 0))
    val("custo.corr.dim.tempo", num(np.corrcoef(resumo["dimensao_media"], t)[0, 1], 2))
    pre = por_fold.groupby(["fold", "ausentes", "codificacao", "escala"])[["t_pre", "t_mi", "t_arvores",
                                                                           "t_correlacao"]].first()
    for c, casas in (("t_pre", 2), ("t_mi", 0), ("t_arvores", 0), ("t_correlacao", 2)):   # "cerca de 11 s"
        val(f"custo.{c.replace('t_', '')}", num(pre[c].median(), casas))


def fig_panorama(resumo: pd.DataFrame, modo: str) -> None:
    fig, ax = plt.subplots(figsize=tamanho(modo, 2.6))
    x = np.arange(1, len(resumo) + 1)
    m, dp = resumo["auc_media"].to_numpy(), resumo["auc_dp"].to_numpy()
    ax.fill_between(x, m - dp, m + dp, color=AZUL, alpha=0.18, linewidth=0, label="± 1 desvio-padrão entre folds")
    ax.plot(x, m, color=AZUL, label="AUC média (10 folds)")
    for i, txt in ((0, "melhor"), (len(resumo) // 2, "mediana"), (len(resumo) - 1, "pior")):
        ax.plot(x[i], m[i], "o", color=AZUL, markersize=5, markeredgecolor="white", markeredgewidth=1)
        desloc = {0: (6, 6), len(resumo) // 2: (-10, -24), len(resumo) - 1: (-58, -12)}[i]   # fora da curva
        ax.annotate(f"{txt}: {m[i]:.3f}".replace(".", ","), (x[i], m[i]), textcoords="offset points",
                    xytext=desloc, fontsize=8, color=TEXTO2)
    ax.set_xlabel("configurações, da maior para a menor AUC média")
    ax.set_ylabel("AUC")
    ax.set_xlim(0, len(resumo) + 1)
    ax.legend(loc="lower left")
    salvar(fig, "panorama", modo)


def fig_fatores(resumo: pd.DataFrame, modo: str) -> None:
    # painéis de 2 níveis ganham largura mínima, para os títulos não colidirem
    fig, eixos = plt.subplots(1, len(FATORES), figsize=tamanho(modo, 2.8, 3.2), sharey=True,
                              gridspec_kw={"width_ratios": [max(len(v), 2.8) for v in FATORES.values()]})
    rng = np.random.default_rng(0)
    for ax, (f, niveis) in zip(eixos, FATORES.items()):
        dados_ = [resumo.loc[resumo[f] == n, "auc_media"].to_numpy() for n in niveis]
        for i, d in enumerate(dados_):
            ax.scatter(i + 1 + rng.uniform(-0.18, 0.18, len(d)), d, s=5, color=AZUL, alpha=0.45, linewidths=0)
        # a média marginal (losango) é o que o texto compara; a caixa dá a mediana e os quartis
        ax.boxplot(dados_, widths=0.55, showfliers=False, medianprops={"color": TEXTO, "linewidth": 1.2},
                   boxprops={"color": TEXTO2, "linewidth": 0.8}, whiskerprops={"color": TEXTO2, "linewidth": 0.8},
                   capprops={"color": TEXTO2, "linewidth": 0.8}, showmeans=True,
                   meanprops={"marker": "D", "markerfacecolor": LARANJA, "markeredgecolor": "white",
                              "markeredgewidth": 0.8, "markersize": 5 if modo == "f" else 6})
        ax.set_xticks(range(1, len(niveis) + 1), [ROTULO[n] for n in niveis], rotation=50, ha="right",
                      rotation_mode="anchor", fontsize=7.5 if modo == "f" else 8)
        ax.set_title(NOME_FATOR[f], fontsize=9 if modo == "f" else 10)
        ax.grid(axis="x", visible=False)
    eixos[0].set_ylabel("AUC média da configuração")
    fig.tight_layout(w_pad=0.6)
    salvar(fig, "fatores", modo)


def fig_todas(resumo: pd.DataFrame, modo: str) -> None:
    linhas = [(a, c, e) for a in FATORES["ausentes"] for c in FATORES["codificacao"] for e in FATORES["escala"]]
    colunas = [(s, p) for s in FATORES["selecao"] for p in FATORES["pca"]]
    idx = resumo.set_index(list(FATORES))["auc_media"]
    M = np.array([[idx[(a, c, e, s, p)] for s, p in colunas] for a, c, e in linhas])
    fig, ax = plt.subplots(figsize=tamanho(modo, 4.6, 3.3))
    im = ax.imshow(M, cmap=SEQ, aspect="auto")
    ax.set_yticks(range(len(linhas)), [f"{ROTULO[a]} · {ROTULO[c]} · {ROTULO[e]}" for a, c, e in linhas],
                  fontsize=6.5 if modo == "f" else 6)
    ax.set_xticks(range(len(colunas)), [f"{ROTULO[s]} · {ROTULO[p]}" for s, p in colunas], rotation=60,
                  ha="right", fontsize=6.5 if modo == "f" else 6)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for k in range(1, len(FATORES["selecao"])):
        ax.axvline(k * len(FATORES["pca"]) - 0.5, color="white", linewidth=1.5)
    for k in range(1, len(FATORES["ausentes"]) * len(FATORES["codificacao"])):
        ax.axhline(k * len(FATORES["escala"]) - 0.5, color="white", linewidth=1.5)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("AUC média")
    cb.outline.set_visible(False)
    salvar(fig, "todas", modo)


def fig_confusao(resumo: pd.DataFrame, modo: str) -> None:
    """Matriz de confusão média por fold. No relatório, a melhor, a mediana e a pior; nos slides, só a melhor."""
    n = len(resumo)
    papeis = [("melhor", resumo.iloc[0])]
    if modo == "f":
        papeis += [("mediana", resumo.iloc[n // 2]), ("pior", resumo.iloc[-1])]
    fig, eixos = plt.subplots(1, len(papeis), figsize=(6.3, 2.4) if modo == "f" else (3.4, 2.9), squeeze=False)
    for k, (ax, (papel, r)) in enumerate(zip(eixos[0], papeis)):
        M = np.array([[r["tn_medio"], r["fp_medio"]], [r["fn_medio"], r["tp_medio"]]])
        P = M / M.sum(axis=1, keepdims=True)
        ax.imshow(P, cmap=SEQ, vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{M[i, j]:.1f}".replace(".", ",") + f"\n({100 * P[i, j]:.1f}%)".replace(".", ","),
                        ha="center", va="center", color="white" if P[i, j] > 0.5 else TEXTO,
                        fontsize=8 if modo == "f" else 9)
        ax.set_xticks([0, 1], ["só registro", "reconhecido"])
        ax.set_yticks([0, 1], ["só registro", "reconhecido"] if k == 0 else ["", ""])
        ax.set_xlabel("predito")
        if k == 0:
            ax.set_ylabel("real")
        if modo == "f":
            ax.set_title(f"{papel} (AUC {r['auc_media']:.3f})".replace(".", ","), fontsize=9)
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
    if modo == "f":
        fig.tight_layout(w_pad=1.0)
    salvar(fig, "confusao", modo)


def fig_custo(resumo: pd.DataFrame, modo: str) -> None:
    fig, ax = plt.subplots(figsize=tamanho(modo, 2.6))
    ax.scatter(resumo["dimensao_media"], resumo["auc_media"], s=12, color=AZUL, alpha=0.6, linewidths=0)
    ax.set_xlabel("dimensão que chega ao kNN (média nos folds)")
    ax.set_ylabel("AUC média")
    salvar(fig, "custo", modo)


def extras(resumo: pd.DataFrame) -> None:
    if not (EXTRAS / "roc.csv").exists():
        print("aviso: resultados/extras/ incompleto; rode src/extras.py")
        return
    k = pd.read_csv(EXTRAS / "k.csv")
    g = k.groupby(["metrica", "pesos", "k"])["auc"].agg(["mean", "std"]).reset_index()
    uni = g[(g.metrica == "euclidean") & (g.pesos == "uniform")].set_index("k")
    dist = g[(g.metrica == "euclidean") & (g.pesos == "distance")].set_index("k")
    val("k.auc.k5", num(uni.loc[5, "mean"], 3))
    val("k.auc.k1", num(uni.loc[1, "mean"], 3))
    val("k.melhor.k", num(uni["mean"].idxmax()))
    val("k.melhor.auc", num(uni["mean"].max(), 3))
    val("k.dist.melhor.k", num(dist["mean"].idxmax()))
    val("k.dist.melhor.auc", num(dist["mean"].max(), 3))
    man = g[(g.metrica == "manhattan") & (g.pesos == "uniform") & (g.k == 5)]["mean"].iloc[0]
    val("k.manhattan.auc", num(man, 3))
    premissa(np.isclose(uni.loc[5, "mean"], resumo.iloc[0]["auc_media"]), "k = 5 uniforme reproduz a AUC da grade",
             "43_analise")

    ab = pd.read_csv(EXTRAS / "ablacao.csv").groupby("rotulo")[["auc", "f1", "acuracia", "n_atributos"]]
    ab = ab.agg(["mean", "std"])
    completa = ab.loc["completa", ("auc", "mean")]
    linhas = ["\\begin{tabular}{l r ccc}", "\\toprule", "Atributos & N.º & AUC & F1 & $\\Delta$AUC \\\\", "\\midrule"]
    for nome in ABLACAO:
        r = ab.loc[nome]
        val(f"abl.{nome.replace('_', '')}.auc", num(r[("auc", "mean")], 3))
        val(f"abl.{nome.replace('_', '')}.dif", num(r[("auc", "mean")] - completa, 3))
        val(f"abl.{nome.replace('_', '')}.n", num(r[("n_atributos", "mean")], 0))
        linhas.append(f"{tex(ABLACAO[nome])} & {num(r[('n_atributos', 'mean')], 0)} & "
                      f"{mdp(r[('auc', 'mean')], r[('auc', 'std')])} & {mdp(r[('f1', 'mean')], r[('f1', 'std')])} & "
                      f"{num(r[('auc', 'mean')] - completa, 3)} \\\\")
    linhas += ["\\bottomrule", "\\end{tabular}"]
    escrever("t_res_ablacao", linhas)
    premissa(np.isclose(completa, resumo.iloc[0]["auc_media"]), "a ablação 'completa' reproduz a melhor da grade",
             "43_analise")
    perdas = {n: completa - ab.loc[n, ("auc", "mean")] for n in ("sem_ibge", "sem_geografia", "sem_danos")}
    premissa(max(perdas, key=perdas.get) == "sem_danos", "retirar os danos é a maior perda entre as retiradas de um grupo",
             "43_analise, 5")
    premissa(max(ab.loc["so_danos", ("auc", "mean")], ab.loc["so_tipo_e_lugar", ("auc", "mean")]) < 0.88,
             "nem só os danos nem só tipo e lugar passam de 0,88", "43_analise, 5")
    premissa(perdas["sem_ibge"] < 0.01 and perdas["sem_geografia"] < 0.01,
             "IBGE e geografia, cada um, mudam a AUC em menos de 0,01", "43_analise, 5")
    premissa(uni["mean"].idxmax() > 5, "um k maior que 5 melhora a AUC", "43_analise")

    rob = pd.read_csv(EXTRAS / "robustez.csv")
    sem_pca = resumo[resumo["pca"] == "nenhum"].iloc[0]
    grade_de = {"melhor": resumo.iloc[0], "melhor_sem_pca": sem_pca}
    rr = {}
    for papel in grade_de:
        d = rob[rob.config == papel]
        rr[papel] = {"municipio": d[d.rotulo == "agrupado_municipio"], "evento": d[d.rotulo == "agrupado_evento"],
                     "temporal": d[d.rotulo == "temporal_2021_2024"].iloc[0]}
    grp, evt, tmp = rr["melhor"]["municipio"], rr["melhor"]["evento"], rr["melhor"]["temporal"]
    g0 = resumo.iloc[0]["auc_media"]
    val("rob.eventos.auc", num(evt["auc"].mean(), 3))
    val("rob.eventos.auc.dp", num(evt["auc"].std(), 3))
    val("rob.eventos.dif", num(evt["auc"].mean() - g0, 3))
    val("rob.eventos.n", num(evt["n_grupos"].iloc[0]))
    # registros "irmãos": do mesmo evento (a mesma aproximação do extras.py: UF, tipologia, ano e mês)
    base = pd.read_parquet(BASE)
    ev = base[["uf", "tipologia", "ano", "mes"]].astype(str).agg("|".join, axis=1)
    tam = ev.map(ev.value_counts())
    yb = base["reconhecido"]
    media_irmaos = (yb.groupby(ev).transform("sum") - yb) / (tam - 1)
    com_irmaos = tam > 1
    concorda = ((media_irmaos > 0.5) & (yb == 1)) | ((media_irmaos < 0.5) & (yb == 0))
    val("rob.eventos.pct.irmaos", pct(com_irmaos.mean()))
    val("rob.eventos.concordancia", pct(concorda[com_irmaos].mean()))
    premissa(evt["n_grupos"].iloc[0] == ev.nunique(), "gerar.py e extras.py contam os mesmos eventos", "43_analise")
    premissa(concorda[com_irmaos].mean() > 0.75, "a maioria dos registros tem a decisão da maioria dos seus irmãos",
             "43_analise")
    premissa(evt["auc"].mean() < grp["auc"].mean() - 0.02, "separar eventos custa mais de 0,02 além de separar municípios",
             "43_analise, 5")
    premissa(evt["auc"].mean() - tmp["auc"] < 0.5 * (g0 - tmp["auc"]),
             "a maior parte da queda temporal já aparece ao separar eventos", "43_analise, 5")
    s, g1 = rr["melhor_sem_pca"], sem_pca["auc_media"]
    val("rob.sempca.grupos.auc", num(s["municipio"]["auc"].mean(), 3))
    val("rob.sempca.eventos.auc", num(s["evento"]["auc"].mean(), 3))
    val("rob.sempca.temporal.auc", num(s["temporal"]["auc"], 3))
    premissa(abs(s["municipio"]["auc"].mean() - g1) < 0.01
             and abs(s["evento"]["auc"].mean() - evt["auc"].mean()) < 0.005
             and abs(s["temporal"]["auc"] - tmp["auc"]) < 0.005,
             "a recomendada (sem PCA) se comporta como a melhor nas três validações", "43_analise, 5, slides")
    val("rob.grupos.auc", num(grp["auc"].mean(), 3))
    val("rob.grupos.auc.dp", num(grp["auc"].std(), 3))
    val("rob.grupos.dif", num(grp["auc"].mean() - resumo.iloc[0]["auc_media"], 3))
    val("rob.temporal.auc", num(tmp["auc"], 3))
    val("rob.temporal.f1", num(tmp["f1"], 3))
    val("rob.temporal.n.treino", num(tmp["n_treino"]))
    val("rob.temporal.n.teste", num(tmp["n_teste"]))
    val("rob.temporal.pos.treino", pct(tmp["positivos_treino"]))
    val("rob.temporal.pos.teste", pct(tmp["positivos_teste"]))
    val("rob.temporal.dif", num(tmp["auc"] - resumo.iloc[0]["auc_media"], 3))
    premissa(abs(grp["auc"].mean() - resumo.iloc[0]["auc_media"]) < 0.01,
             "agrupar por município muda a AUC em menos de 0,01", "43_analise")
    premissa(tmp["auc"] < resumo.iloc[0]["auc_media"] - 0.02, "a validação temporal perde mais de 0,02 de AUC",
             "43_analise, 5")
    # dano ambiental: o formulário só passa a ter esses campos em 2022, então eles ficam vazios no treino temporal
    da = [c for c in base.columns if c.startswith("da_")]
    por_ano = base[da].notna().any(axis=1).groupby(base["ano"]).mean()
    val("dados.da.ano.inicio", str(int(por_ano[por_ano > 0.01].index.min())))
    vazias = [c for c in base.columns if base.loc[base["ano"] <= 2020, c].isna().all()]
    val("rob.temporal.n.vazias", num(len(vazias)))
    premissa(sorted(vazias) == sorted(da), "as colunas vazias no treino temporal são exatamente as de dano ambiental",
             "43_analise")
    linhas = ["\\begin{tabular}{l ccc}", "\\toprule", "Validação & AUC & F1 & Acurácia \\\\", "\\midrule"]
    titulos = {"melhor": f"A melhor ({tex(ROTULO[resumo.iloc[0]['pca']])})", "melhor_sem_pca": "A recomendada (sem PCA)"}
    for papel, g in grade_de.items():
        d = rr[papel]
        linhas.append(f"\\multicolumn{{4}}{{@{{}}l}}{{\\emph{{{titulos[papel]}}}}} \\\\")
        linhas.append(f"10 folds estratificados (grade) & {mdp(g['auc_media'], g['auc_dp'])} & "
                      f"{mdp(g['f1_media'], g['f1_dp'])} & {mdp(g['acuracia_media'], g['acuracia_dp'])} \\\\")
        for chave, rotulo in (("municipio", "10 folds agrupados por município"),
                              ("evento", "10 folds agrupados por evento")):
            x = d[chave]
            linhas.append(f"{rotulo} & {mdp(x['auc'].mean(), x['auc'].std())} & {mdp(x['f1'].mean(), x['f1'].std())}"
                          f" & {mdp(x['acuracia'].mean(), x['acuracia'].std())} \\\\")
        t = d["temporal"]
        linhas.append(f"treino 2013--2020, teste 2021--2024 & {num(t['auc'], 3)} & {num(t['f1'], 3)} & "
                      f"{num(t['acuracia'], 3)} \\\\")
        linhas.append("\\addlinespace")
    linhas[-1:] = ["\\bottomrule", "\\end{tabular}"]
    escrever("t_res_robustez", linhas)

    roc = pd.read_csv(EXTRAS / "roc.csv")
    tpr10 = {}
    for papel in ("melhor", "mediana", "pior"):
        d = roc[roc.papel == papel]
        val(f"roc.{papel}.agregada", num(d["auc_agregada"].iloc[0], 3))
        tpr10[papel] = float(np.interp(0.10, d["fpr"], d["tpr"]))   # sensibilidade com 10% de falsos positivos
        val(f"roc.{papel}.tpr10", pct(tpr10[papel]))
    premissa(tpr10["melhor"] - tpr10["mediana"] > 0.02,
             "com 10% de falsos positivos, a melhor detecta mais que a mediana (> 2 pontos)", "41_desempenho")
    formulario(resumo)
    conferir_oof(resumo)

    viz = EXTRAS / "vizinhos.csv"
    if viz.exists():
        todos = pd.read_csv(viz)
        for nome_caso, v in todos.groupby("caso", sort=False):
            chave = nome_caso.replace("_", "")
            caso, vizinhos = v.iloc[0], v.iloc[1:]
            val(f"caso.{chave}.protocolo", tex(caso["protocolo"]))
            val(f"caso.{chave}.municipio", tex(f"{caso['municipio']} ({caso['uf']})"))
            val(f"caso.{chave}.tipologia", tex(caso["tipologia"].lower()))
            val(f"caso.{chave}.ano", caso["ano"])
            val(f"caso.{chave}.proba", pct(caso["proba_reconhecido"], 0))
            val(f"caso.{chave}.real", "reconhecido" if caso["reconhecido"] == 1 else "só registro")
            val(f"caso.{chave}.mortos", num(caso["dh_mortos"]))
            val(f"caso.{chave}.desabrigados", num(caso["dh_desabrigados"] + caso["dh_desalojados"]))
            val(f"caso.{chave}.danos.mi", num(caso["dm_total"] / 1e6, 1))
            val(f"caso.{chave}.prejuizo.mi", num(caso["pe_total"] / 1e6, 1))
            val(f"caso.{chave}.vizinhos.reconhecidos", num(vizinhos["reconhecido"].sum()))
            mesmo = (vizinhos["tipologia"] == caso["tipologia"]) & (vizinhos["ano"] == caso["ano"])
            val(f"caso.{chave}.vizinhos.mesmo.tipo.ano", num(mesmo.sum()))
            val(f"caso.{chave}.vizinhos.mesmo.mes.uf", num((mesmo & (vizinhos["mes"] == caso["mes"])
                                                             & (vizinhos["uf"] == caso["uf"])).sum()))
            val(f"caso.{chave}.vizinhos.mesma.uf", num((vizinhos["uf"] == caso["uf"]).sum()))
            if nome_caso == "recife":
                premissa(mesmo.all() and (vizinhos["reconhecido"] == 1).all(),
                         "Recife: os cinco vizinhos são da mesma tipologia e do mesmo ano, todos reconhecidos", "43_analise")
            val(f"caso.{chave}.total.mi", num((caso["dm_total"] + caso["pe_total"]) / 1e6, 1))
            total_viz = (vizinhos["dm_total"] + vizinhos["pe_total"]) / 1e6
            val(f"caso.{chave}.vizinhos.total.min", num(total_viz.min(), 0))
            val(f"caso.{chave}.vizinhos.total.max", num(total_viz.max(), 0))
            premissa((caso["proba_reconhecido"] > 0.5) == (caso["reconhecido"] == 1),
                     f"o kNN acerta o caso {nome_caso}", "43_analise, slides")
            linhas = ["\\setlength{\\tabcolsep}{4pt}", "\\begin{tabular}{@{}l l l r r r r c@{}}", "\\toprule",
                      " & Município & Tipologia & Ano & Mortos & Desab. & R\\$ mi & Rec. \\\\", "\\midrule"]
            for i, (_, r) in enumerate(v.iterrows()):
                rotulo = "caso" if i == 0 else f"vizinho {i}"
                linhas.append(f"{rotulo} & {tex(r['municipio'])} ({r['uf']}) & {tex(r['tipologia'])} & {r['ano']} & "
                              f"{num(r['dh_mortos'])} & {num(r['dh_desabrigados'] + r['dh_desalojados'])} & "
                              f"{num((r['dm_total'] + r['pe_total']) / 1e6, 1)} & "
                              f"{'sim' if r['reconhecido'] == 1 else 'não'} \\\\")
                if i == 0:
                    linhas.append("\\midrule")
            linhas += ["\\bottomrule", "\\end{tabular}"]
            escrever(f"t_res_vizinhos_{chave}", linhas)

    for modo in ("f", "s"):
        estilo(modo)
        fig_k(uni, dist, man, modo)
        fig_ablacao(ab, modo)
        fig_roc(roc, modo)


def formulario(resumo: pd.DataFrame) -> None:
    """O formulário preenchido explica parte do acerto? AUC fora do fold da melhor configuração nos registros com
    algum dano ou prejuízo informado e nos registros com tudo zerado; e a regra trivial 'preenchido = reconhecido'."""
    from sklearn.metrics import roc_auc_score
    base = pd.read_parquet(BASE)
    oof = pd.read_parquet(EXTRAS / "oof.parquet")
    assert (oof["reconhecido"].to_numpy() == base["reconhecido"].to_numpy()).all()
    # mesma regra do eda.py: vazio = todos os campos de danos humanos, materiais e prejuízos iguais a zero
    grupos = json.loads((DADOS / "atributos.json").read_text(encoding="utf-8"))["grupos"]
    campos = [c for g in ("danos_humanos", "danos_materiais", "prejuizos_publicos", "prejuizos_privados")
              for c in grupos[g]]
    preenchido = (base[campos].fillna(0) != 0).any(axis=1).to_numpy()
    y, p = base["reconhecido"].to_numpy(), oof["melhor"].to_numpy()
    for nome, m in (("preenchido", preenchido), ("vazio", ~preenchido)):
        val(f"form.{nome}.n", num(m.sum()))
        val(f"form.{nome}.pct", pct(m.mean()))
        val(f"form.{nome}.taxa", pct(y[m].mean()))
        val(f"form.{nome}.auc", num(roc_auc_score(y[m], p[m]), 3))
    regra = roc_auc_score(y, preenchido.astype(float))
    val("form.regra.auc", num(regra, 3))
    premissa(roc_auc_score(y[preenchido], p[preenchido]) > regra,
             "o kNN separa as classes dentro dos formulários preenchidos melhor que a regra trivial no todo", "43_analise")
    # dentro dos vazios, a pista é o período: nos primeiros anos, a maioria dos formulários vazios foi reconhecida
    vazio, ano = ~preenchido, base["ano"].to_numpy()
    taxa_ano = pd.Series(y[vazio]).groupby(ano[vazio]).mean()
    fim = None
    for a in sorted(taxa_ano.index):   # o último ano da sequência inicial com mais da metade reconhecida
        if taxa_ano[a] <= 0.5:
            break
        fim = int(a)
    antes, depois = vazio & (ano <= fim), vazio & (ano > fim)
    val("form.vazio.ano.fim", str(fim))
    val("form.vazio.taxa.antes", pct(y[antes].mean()))
    val("form.vazio.taxa.depois", pct(y[depois].mean()))
    auc_ano = roc_auc_score(y[vazio], -ano[vazio])   # anos mais antigos, mais reconhecimento
    val("form.vazio.auc.ano", num(auc_ano, 3))
    premissa(y[antes].mean() > 0.5 and y[depois].mean() < 0.15,
             "formulários vazios: a maioria reconhecida até o ano de corte, poucos depois", "43_analise, 5")
    premissa(0.85 < auc_ano < roc_auc_score(y[vazio], p[vazio]),
             "dentro dos vazios, o ano sozinho já passa de 0,85 de AUC (e o kNN vai além)", "43_analise")


def conferir_oof(resumo: pd.DataFrame) -> None:
    """As probabilidades fora do fold de extras.py (Pipeline) reproduzem a AUC de cada fold da grade (laço)?"""
    from sklearn.metrics import roc_auc_score
    oof = pd.read_parquet(EXTRAS / "oof.parquet")
    dobras_ = pd.read_csv(EXPERIMENTOS / "dobras.csv")
    por_fold = pd.read_csv(EXPERIMENTOS / "por_fold.csv")
    y, n = oof["reconhecido"].to_numpy(), len(resumo)
    dif = {}
    for papel, r in (("melhor", resumo.iloc[0]), ("mediana", resumo.iloc[n // 2]), ("pior", resumo.iloc[-1])):
        grade_ = por_fold[por_fold["config"] == r["config"]].set_index("fold")["auc"]
        dif[papel] = max(abs(roc_auc_score(y[g["linha"]], oof[papel].to_numpy()[g["linha"]]) - grade_[f])
                         for f, g in dobras_.groupby("fold"))
    val("verif.pior.dif.max", num(dif["pior"], 3))
    premissa(dif["melhor"] < 1e-12 and dif["mediana"] < 1e-12,
             "Pipeline (extras.py) e laço (grade) dão a mesma AUC em cada fold na melhor e na mediana", "32_protocolo")
    premissa(dif["pior"] < 0.002, "na pior (sem escala), Pipeline e laço diferem menos de 0,002 por fold", "32_protocolo")


def fig_k(uni, dist, man, modo: str) -> None:
    fig, ax = plt.subplots(figsize=tamanho(modo, 2.6))
    ax.plot(uni.index, uni["mean"], "-o", color=AZUL, markersize=4, label="votos uniformes (padrão)")
    ax.plot(dist.index, dist["mean"], "-o", color=LARANJA, markersize=4, label="votos ponderados pela distância")
    ax.plot([5], [man], "D", color=AQUA, markersize=6, label="Manhattan, k = 5")
    ax.axvline(5, color=TEXTO2, linewidth=0.8, linestyle=":")
    ax.annotate("k = 5 (padrão)", (5, ax.get_ylim()[0]), xytext=(-4, 4), textcoords="offset points", fontsize=8,
                color=TEXTO2, ha="right")   # à esquerda da linha, longe da legenda
    ax.set_xscale("log")
    ax.set_xticks([1, 3, 5, 11, 21, 51, 101], ["1", "3", "5", "11", "21", "51", "101"])
    ax.set_xlabel("k (número de vizinhos, escala log)")
    ax.set_ylabel("AUC média")
    ax.legend(loc="lower right")
    salvar(fig, "k", modo)


def fig_ablacao(ab, modo: str) -> None:
    nomes = list(ABLACAO)[::-1]
    m = [ab.loc[n, ("auc", "mean")] for n in nomes]
    dp = [ab.loc[n, ("auc", "std")] for n in nomes]
    fig, ax = plt.subplots(figsize=tamanho(modo, 2.6))
    cores = [AZUL if n != "completa" else "#184f95" for n in nomes]
    ax.barh(range(len(nomes)), m, xerr=dp, color=cores, height=0.6, error_kw={"ecolor": TEXTO2, "elinewidth": 0.8})
    for i, (v, e) in enumerate(zip(m, dp)):
        ax.text(v + e + 0.006, i, f"{v:.3f}".replace(".", ","), va="center", fontsize=8, color=TEXTO)
    ax.set_yticks(range(len(nomes)), [ABLACAO[n] for n in nomes])
    ax.set_xlim(0.5, 1.0)
    ax.set_xlabel("AUC média (10 folds)")
    ax.grid(axis="y", visible=False)
    salvar(fig, "ablacao", modo)


def fig_roc(roc: pd.DataFrame, modo: str) -> None:
    fig, ax = plt.subplots(figsize=(3.4, 3.1) if modo == "f" else (3.6, 3.0))
    for papel, cor in (("melhor", AZUL), ("mediana", LARANJA), ("pior", AQUA)):
        d = roc[roc.papel == papel]
        ax.plot(d["fpr"], d["tpr"], color=cor, label=f"{papel}: AUC {d['auc_agregada'].iloc[0]:.3f}".replace(".", ","))
    ax.plot([0, 1], [0, 1], color=GRADE, linewidth=1, linestyle="--")
    ax.set_xlabel("taxa de falsos positivos")
    ax.set_ylabel("taxa de verdadeiros positivos")
    ax.set_aspect("equal")
    ax.legend(loc="lower right")
    salvar(fig, "roc", modo)


def eda() -> None:
    if not EDA.exists():
        return
    copiados = 0
    for padrao in ("t_eda_*.tex", "f_eda_*.pdf", "s_eda_*.pdf", "f_eda_*.png", "s_eda_*.png"):
        for arq in EDA.glob(padrao):
            shutil.copy2(arq, DEST / arq.name)
            copiados += 1
    numeros = EDA / "numeros.json"
    if numeros.exists():
        for k, v in json.loads(numeros.read_text(encoding="utf-8")).items():
            assert k.startswith("eda."), f"chave do eda.py fora do prefixo eda.: {k}"
            val(k, v)
    brutos = EDA / "numeros_brutos.json"
    if brutos.exists():
        b = json.loads(brutos.read_text(encoding="utf-8"))
        premissa(b["eda.corr.pearson.n"] < b["eda.corr.spearman.n"] and b["eda.corr.log.n"] > b["eda.corr.pearson.n"],
                 "menos pares passam de 0,9 em Pearson que em Spearman; com o log, mais pares de Pearson passam",
                 "42_efeito")
    print(f"eda: {copiados} arquivos copiados")


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    for padrao in GERADOS:   # só o que este script escreve
        for velho in DEST.glob(padrao):
            velho.unlink()
    dados()
    eda()
    if (EXPERIMENTOS / "resumo.csv").exists():
        resumo = pd.read_csv(EXPERIMENTOS / "resumo.csv")
        por_fold = pd.read_csv(EXPERIMENTOS / "por_fold.csv")
        info = json.loads((EXPERIMENTOS / "execucao.json").read_text(encoding="utf-8"))
        ambiente(info)
        grade(resumo, por_fold, info)
        extras(resumo)
    else:
        print("aviso: resultados/experimentos/ ainda não existe; rode src/experimentos.py")

    linhas = ["% gerado por relatorio/gerar.py; não editar.", "\\makeatletter", "\\providecommand{\\val}{}",
              "\\DeclareRobustCommand{\\val}[1]{\\@ifundefined{val@#1}{\\PackageError{numeros}{valor desconhecido: #1}"
              "{}\\textbf{[?#1?]}}{\\@nameuse{val@#1}}}"]
    linhas += [f"\\@namedef{{val@{k}}}{{{v}}}" for k, v in sorted(VALS.items())]
    linhas.append("\\makeatother")
    (DEST / "numeros.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    falhas = [p for p in PREMISSAS if not p[0]]
    texto = [f"{'ok    ' if ok else 'FALHOU'}  {t}  [{onde}]" for ok, t, onde in PREMISSAS]
    (DEST / "premissas.txt").write_text("\n".join(texto) + "\n", encoding="utf-8")
    print(f"{len(VALS)} números, {len(list(DEST.glob('t_*.tex')))} tabelas, {len(list(DEST.glob('*.pdf')))} figuras; "
          f"premissas: {len(PREMISSAS) - len(falhas)} ok, {len(falhas)} falharam")
    for _, t, onde in falhas:
        print(f"  FALHOU: {t} [{onde}]")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
