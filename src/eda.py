"""Análise exploratória da base: figuras, tabelas e números da Seção 3.1 e dos slides.

Lê dados/base.parquet, dados/atributos.json e dados/funil.json (escritos por src/preparar.py) e, para medir o vazamento da letra
do protocolo, três colunas do CSV bruto do Atlas.

Saídas em resultados/eda/ (relatorio/gerar.py copia tudo para relatorio/gerado/):
  f_eda_*.pdf           figuras do relatório
  s_eda_*.pdf           as mesmas figuras no formato dos slides
  t_eda_*.tex           tabelas (só o tabular; a legenda e o rótulo ficam no .tex que as inclui)
  numeros.json          chave eda.* -> valor já formatado em LaTeX (pt-BR), para \\val{}
  numeros_brutos.json   os mesmos valores sem formatação, para conferência

Uso: uv run python src/eda.py
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from comum import ANOS, ATLAS_CSV, BASE, DADOS, EDA

# ---------------------------------------------------------------- estilo (o mesmo do iris_p)
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
# classes: slots 1 e 2 da paleta de referência (validador do dataviz: todas as verificações passam no claro)
COR_REC, COR_REG = "#2a78d6", "#eb6834"
BARRA = COR_REC   # barras de uma única série (taxa de reconhecimento)
COR_SEMSECA = "#1baf7a"   # slot 3; contraste < 3:1 no claro, por isso toda barra leva o valor escrito
SEQ = ["#ffffff", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]  # rampa azul


def estilo() -> None:
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "pdf.fonttype": 42,
        "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
        "font.size": 9, "axes.titlesize": 9.5, "axes.titleweight": "semibold", "axes.titlelocation": "left",
        "axes.labelsize": 9, "axes.labelcolor": INK2, "text.color": INK, "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.solid_capstyle": "round",
        "legend.frameon": False, "legend.fontsize": 8,
    })


def salvar(fig, nome: str) -> None:
    fig.savefig(EDA / nome)
    plt.close(fig)


# ---------------------------------------------------------------- formatação pt-BR
def dec(x, nd=1) -> str:
    """Vírgula decimal segura no texto e no modo matemático."""
    return f"{x:.{nd}f}".replace(".", "{,}")


def pct(x, nd=1) -> str:
    return dec(100 * x, nd) + r"\%"


def inteiro(x) -> str:
    return f"{int(round(x)):,}".replace(",", ".")


def reais(x) -> str:
    if x == 0:
        return r"R\$~0"
    for escala, nome in ((1e9, "bilhões"), (1e6, "milhões"), (1e3, "mil")):
        if x >= escala:
            v = x / escala
            return r"R\$~" + dec(v, 1 if v >= 100 else 2) + " " + nome
    return r"R\$~" + dec(x, 2)


def rotulo_pct(x) -> str:   # rótulos dentro dos gráficos (texto do matplotlib)
    return f"{100 * x:.0f}%"


VIRGULA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
PORCENTO = FuncFormatter(lambda v, _: f"{100 * v:.0f}%")
POTENCIA = {0: "1", 1: "10", 2: "100", 3: "1 mil", 4: "10 mil", 5: "100 mil", 6: "1 mi", 7: "10 mi",
            8: "100 mi", 9: "1 bi", 10: "10 bi"}
LOG10 = FuncFormatter(lambda v, _: POTENCIA.get(int(round(v)), "") if abs(v - round(v)) < 1e-9 else "")

NUM, BRUTO = {}, {}


def put(chave: str, texto: str, valor=None) -> None:
    assert chave.startswith("eda."), chave
    NUM[chave] = texto
    BRUTO[chave] = texto if valor is None else valor


# ---------------------------------------------------------------- dados
def carregar():
    base = pd.read_parquet(BASE)
    atributos = json.loads((DADOS / "atributos.json").read_text(encoding="utf-8"))
    funil = json.loads((DADOS / "funil.json").read_text(encoding="utf-8"))
    return base, atributos, funil


ROTULO_GRUPO = {
    "categoricos": "Categóricos", "tempo": "Tempo", "extensao": "Extensão", "danos_humanos": "Danos humanos",
    "danos_materiais": "Danos materiais", "danos_ambientais": "Danos ambientais",
    "prejuizos_publicos": "Prejuízos públicos", "prejuizos_privados": "Prejuízos privados",
    "ibge": "IBGE (município)", "derivados": "Derivados",
}
DESCRICAO_GRUPO = {
    "categoricos": "UF, grande região, tipologia, grupo do desastre",
    "tempo": "ano e mês do evento, dias até o registro",
    "extensao": "número de setores censitários afetados",
    "danos_humanos": "mortos, feridos, enfermos, desabrigados, desalojados, desaparecidos, afetados por seca, outros afetados, total",
    "danos_materiais": "habitações, saúde, ensino, serviços, uso comunitário, infraestrutura: danificadas, destruídas e valor (R\\$); total",
    "danos_ambientais": "contaminação da água, do ar e do solo, exaurimento hídrico, incêndio em áreas protegidas (\\% da população ou da área)",
    "prejuizos_publicos": "assistência médica, água, esgoto, lixo, pragas, energia, telecomunicações, transportes, combustíveis, segurança, ensino; total (R\\$)",
    "prejuizos_privados": "agricultura, pecuária, indústria, comércio, serviços; total privado e total geral (R\\$)",
    "ibge": "população, área, densidade, PIB per capita (Censo e PIB 2022)",
    "derivados": "prejuízo per capita, danos materiais per capita, afetados por mil habitantes, prejuízo sobre o PIB",
}
DANOS = ("dh_", "dm_", "pepl_", "pepr_", "pe_")


def colunas_dano(numericos):
    return [c for c in numericos if c.startswith(DANOS)]


# ---------------------------------------------------------------- números gerais e funil
def numeros_gerais(base, atributos, funil) -> None:
    num, cat = atributos["numericos"], atributos["categoricos"]
    y = base[atributos["alvo"]]
    n = len(base)
    put("eda.n.atlas", inteiro(funil["atlas_total"]), funil["atlas_total"])
    put("eda.n.anos", inteiro(funil["anos_2013_2024"]), funil["anos_2013_2024"])
    put("eda.n.fide", inteiro(funil["somente_fide"]), funil["somente_fide"])
    put("eda.n.semdoencas", inteiro(funil["sem_doencas_infecciosas"]), funil["sem_doencas_infecciosas"])
    dup = funil["sem_doencas_infecciosas"] - funil["sem_duplicatas"]
    put("eda.n.duplicatas", inteiro(dup), dup)
    put("eda.n.base", inteiro(n), n)
    put("eda.n.municipios", inteiro(base["cod_ibge"].nunique()), int(base["cod_ibge"].nunique()))
    put("eda.ano.ini", str(ANOS[0]), ANOS[0])
    put("eda.ano.fim", str(ANOS[1]), ANOS[1])
    put("eda.n.atributos", inteiro(len(num) + len(cat)), len(num) + len(cat))
    put("eda.n.numericos", inteiro(len(num)), len(num))
    put("eda.n.categoricos", inteiro(len(cat)), len(cat))
    n_onehot = len(num) + sum(base[c].nunique() for c in cat)
    put("eda.n.onehot", inteiro(n_onehot), int(n_onehot))
    for c, chave in (("uf", "uf"), ("regiao", "regioes"), ("tipologia", "tipologias"), ("grupo", "grupos"),
                     ("cobrade", "cobrade")):
        put(f"eda.n.{chave}", inteiro(base[c].nunique()), int(base[c].nunique()))
    put("eda.n.reconhecido", inteiro(y.sum()), int(y.sum()))
    put("eda.n.registro", inteiro(n - y.sum()), int(n - y.sum()))
    put("eda.pct.reconhecido", pct(y.mean()), float(y.mean()))
    ir = max(y.mean(), 1 - y.mean()) / min(y.mean(), 1 - y.mean())
    put("eda.ir", dec(ir, 2), float(ir))
    total = float((base["dm_total"] + base["pe_total"]).sum())
    put("eda.prejuizo.total", reais(total), total)
    # junção com o IBGE
    cobertura = float(base[atributos["grupos"]["ibge"]].notna().all(axis=1).mean())
    put("eda.ibge.cobertura", pct(cobertura), cobertura)


def tabela_funil(funil) -> None:
    etapas = [
        ("atlas_total", "Atlas consolidado, 1991--2025"),
        ("anos_2013_2024", "Eventos de 2013 a 2024"),
        ("somente_fide", "Só protocolos FIDE"),
        ("sem_doencas_infecciosas", "Sem doenças infecciosas"),
        ("sem_duplicatas", "Sem duplicatas (município, data e Cobrade)"),
    ]
    linhas = [r"\begin{tabular}{lrr}", r"\toprule", r"Etapa & Registros & Removidos \\", r"\midrule"]
    anterior = None
    for chave, nome in etapas:
        v = funil[chave]
        rem = "" if anterior is None else inteiro(anterior - v)
        linhas.append(f"{nome} & {inteiro(v)} & {rem} \\\\")
        anterior = v
    linhas += [r"\bottomrule", r"\end{tabular}"]
    (EDA / "t_eda_funil.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def tabela_atributos(base, atributos) -> None:
    """Resumo por grupo de atributos: quantos, ausentes e fração de valores positivos."""
    linhas = [r"\begin{tabular}{lrrr}", r"\toprule",
              r"Grupo & Atributos & \% ausente & \% $> 0$ \\", r"\midrule"]
    for g, cols in atributos["grupos"].items():
        if g == "categoricos":
            aus, pos = "0", "--"
        else:
            na = base[cols].isna().mean()
            p = (base[cols] > 0).mean()
            aus = dec(100 * na.min(), 0) if na.max() - na.min() < 0.005 else f"{dec(100 * na.min(), 0)}--{dec(100 * na.max(), 0)}"
            pos = dec(100 * p.min(), 0) if p.max() - p.min() < 0.005 else f"{dec(100 * p.min(), 0)}--{dec(100 * p.max(), 0)}"
        linhas.append(f"{ROTULO_GRUPO[g]} & {len(cols)} & {aus} & {pos} \\\\")
    linhas += [r"\midrule", f"Total & {len(atributos['numericos']) + len(atributos['categoricos'])} & & \\\\",
               r"\bottomrule", r"\end{tabular}"]
    (EDA / "t_eda_atributos.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    # versão descritiva, para o slide de apoio
    linhas = [r"\begin{tabular}{@{}l r p{0.68\linewidth}@{}}", r"\toprule",
              r"Grupo & N & Atributos \\", r"\midrule"]
    for g, cols in atributos["grupos"].items():
        linhas.append(f"{ROTULO_GRUPO[g]} & {len(cols)} & {DESCRICAO_GRUPO[g]} \\\\")
    linhas += [r"\midrule", r"\multicolumn{3}{@{}l}{Alvo: \texttt{reconhecido} (1 = reconhecimento federal, 0 = só registro)} \\",
               r"\bottomrule", r"\end{tabular}"]
    (EDA / "t_eda_dicionario.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    # dicionário com o tipo de cada grupo, para o Apêndice B do relatório
    linhas = [r"\begin{tabular}{@{}l r >{\raggedright\arraybackslash}p{0.25\linewidth} >{\raggedright\arraybackslash}p{0.47\linewidth}@{}}",
              r"\toprule", r"Grupo & N & Tipo & Atributos \\", r"\midrule"]
    for g, cols in atributos["grupos"].items():
        linhas.append(f"{ROTULO_GRUPO[g]} & {len(cols)} & {tipo_grupo(base, g, cols)} & {DESCRICAO_GRUPO[g]} \\\\")
    linhas += [r"\midrule", r"Alvo & 1 & binário & \texttt{reconhecido}: 1 = reconhecimento federal, 0 = só registro \\",
               r"\bottomrule", r"\end{tabular}"]
    (EDA / "t_eda_tipos.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def tipo_grupo(base, g, cols) -> str:
    """Tipo das variáveis de um grupo, conferido nos dados (inteiras, faixas, valores contínuos)."""
    def inteira(c):
        return bool(np.allclose(base[c].dropna() % 1, 0))
    if g == "categoricos":
        assert all(base[c].dtype == object or str(base[c].dtype) in ("str", "string", "category") for c in cols)
        k = [str(base[c].nunique()) for c in cols]
        return f"nominal ({', '.join(k[:-1])} e {k[-1]} categorias)"
    if g == "tempo":
        assert all(inteira(c) for c in cols)
        return "discreto: ano, mês (1 a 12) e contagem de dias"
    if g in ("extensao", "danos_humanos"):
        assert all(inteira(c) for c in cols)
        return "contagem" if g == "extensao" else "contagem de pessoas"
    if g == "danos_materiais":
        cont = [c for c in cols if inteira(c)]
        assert all(c.endswith(("_danif", "_destr")) for c in cont)
        return f"contagem de edificações ({len(cont)}) e valor em R\\$, contínuo ({len(cols) - len(cont)})"
    if g == "danos_ambientais":
        k = base[cols].nunique()
        return f"discreto: faixa de \\% atingido ({k.min()} a {k.max()} valores)"
    if g in ("prejuizos_publicos", "prejuizos_privados"):
        return "contínuo, em R\\$"
    if g == "ibge":
        assert inteira("populacao")
        return "contagem (população) e contínuo"
    if g == "derivados":
        return "contínuo (razão)"
    raise ValueError(g)


# ---------------------------------------------------------------- ausentes e zeros
def ausentes_e_zeros(base, atributos) -> None:
    num = atributos["numericos"]
    incompletas = float(base[num].isna().any(axis=1).mean())
    put("eda.pct.incompletas", pct(incompletas), incompletas)
    amb = base[atributos["grupos"]["danos_ambientais"]].isna().mean()
    put("eda.na.da.min", pct(amb.min()), float(amb.min()))
    put("eda.na.da.max", pct(amb.max()), float(amb.max()))
    put("eda.na.setores", pct(base["n_setores"].isna().mean()), float(base["n_setores"].isna().mean()))
    n_datas = int(base["dias_ate_registro"].isna().sum())
    put("eda.n.datas.na", inteiro(n_datas), n_datas)
    put("eda.dias.mediana", inteiro(base["dias_ate_registro"].median()), float(base["dias_ate_registro"].median()))
    put("eda.dias.p90", inteiro(base["dias_ate_registro"].quantile(0.9)), float(base["dias_ate_registro"].quantile(0.9)))

    dano = colunas_dano(num)
    zerado = (base[dano].fillna(0) == 0).all(axis=1)
    y = base["reconhecido"]
    put("eda.pct.zeros", pct(zerado.mean()), float(zerado.mean()))
    put("eda.n.zeros", inteiro(zerado.sum()), int(zerado.sum()))
    put("eda.pct.zeros.reconhecido", pct(y[zerado].mean()), float(y[zerado].mean()))
    put("eda.pct.naozeros.reconhecido", pct(y[~zerado].mean()), float(y[~zerado].mean()))
    return zerado


def figura_zeros(base, zerado) -> None:
    """Taxa de reconhecimento por tipologia: registros com todos os danos zerados x com algum dano."""
    d = base.assign(zerado=zerado)
    t = (d.groupby(["tipologia", "zerado"])["reconhecido"].agg(["mean", "size"]).unstack("zerado"))
    t = t[(t[("size", True)] >= 30) & (t[("size", False)] >= 30)]   # taxas com ao menos 30 registros
    t = t.sort_values(("mean", False))
    for figsize, nome in (((6.6, 3.3), "f_eda_zeros.pdf"), ((6.2, 3.0), "s_eda_zeros.pdf")):
        fig, ax = plt.subplots(figsize=figsize)
        yy = np.arange(len(t))
        ax.hlines(yy, t[("mean", True)], t[("mean", False)], color=AXIS, linewidth=2, zorder=1)
        ax.scatter(t[("mean", False)], yy, s=36, color=INK, zorder=3, label="algum dano informado")
        ax.scatter(t[("mean", True)], yy, s=36, facecolor="white", edgecolor=INK, linewidth=1.4, zorder=3,
                   label="todos os danos zerados")
        for i, (_, linha) in enumerate(t.iterrows()):
            ax.text(1.02, i, f"{inteiro(linha[('size', True)])} zerados", transform=ax.get_yaxis_transform(),
                    va="center", fontsize=7, color=MUTED)
        ax.set_yticks(yy, t.index)
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(PORCENTO)
        ax.set_xlabel("registros reconhecidos")
        ax.grid(axis="y", visible=False)
        ax.legend(loc="lower right", ncol=1, handletextpad=0.3)
        salvar(fig, nome)


# ---------------------------------------------------------------- taxa de reconhecimento
def taxas(base) -> None:
    y = base["reconhecido"]
    tip = base.groupby("tipologia")["reconhecido"].agg(["mean", "size"]).sort_values("mean")
    reg = base.groupby("regiao")["reconhecido"].agg(["mean", "size"]).sort_values("mean")
    ano = base.groupby("ano")["reconhecido"].agg(["mean", "size"])
    put("eda.taxa.estiagem", pct(tip.loc["Estiagem e Seca", "mean"]), float(tip.loc["Estiagem e Seca", "mean"]))
    put("eda.n.estiagem", inteiro(tip.loc["Estiagem e Seca", "size"]), int(tip.loc["Estiagem e Seca", "size"]))
    put("eda.pct.estiagem", pct(tip.loc["Estiagem e Seca", "size"] / len(base)), float(tip.loc["Estiagem e Seca", "size"] / len(base)))
    put("eda.taxa.alagamento", pct(tip.loc["Alagamentos", "mean"]), float(tip.loc["Alagamentos", "mean"]))
    put("eda.taxa.chuvas", pct(tip.loc["Chuvas Intensas", "mean"]), float(tip.loc["Chuvas Intensas", "mean"]))
    put("eda.tipo.min", tip.index[0], tip.index[0])
    put("eda.taxa.tipo.min", pct(tip["mean"].iloc[0]), float(tip["mean"].iloc[0]))
    put("eda.n.tipo.min", inteiro(tip["size"].iloc[0]), int(tip["size"].iloc[0]))
    # as três tipologias menos reconhecidas, citadas pelo nome na Seção 3.1 e nos slides
    assert list(tip.index[:3]) == ["Onda de Calor e Baixa Umidade", "Onda de Frio", "Movimento de Massa"], list(tip.index[:3])
    put("eda.taxa.frio", pct(tip.loc["Onda de Frio", "mean"]), float(tip.loc["Onda de Frio", "mean"]))
    put("eda.taxa.massa", pct(tip.loc["Movimento de Massa", "mean"]), float(tip.loc["Movimento de Massa", "mean"]))
    for nome, chave in (("Nordeste", "ne"), ("Centro-oeste", "co"), ("Sul", "s"), ("Sudeste", "se"), ("Norte", "n")):
        put(f"eda.taxa.{chave}", pct(reg.loc[nome, "mean"]), float(reg.loc[nome, "mean"]))
    # região e tipo se confundem: quanto da base de cada região é estiagem e seca
    seca = base["tipologia"].eq("Estiagem e Seca")
    for nome, chave in (("Nordeste", "ne"), ("Centro-oeste", "co")):
        f = float(seca[base["regiao"] == nome].mean())
        put(f"eda.pct.seca.{chave}", pct(f), f)
    f = float((base.loc[seca, "regiao"] == "Nordeste").mean())
    put("eda.pct.ne.da.seca", pct(f), f)
    sem_seca = base[~seca].groupby("regiao")["reconhecido"].mean()
    for nome, chave in (("Nordeste", "ne"), ("Centro-oeste", "co"), ("Sul", "s")):
        put(f"eda.taxa.semseca.{chave}", pct(sem_seca[nome]), float(sem_seca[nome]))
    pe = base[base["uf"] == "PE"]
    put("eda.taxa.pe", pct(pe["reconhecido"].mean()), float(pe["reconhecido"].mean()))
    put("eda.n.pe", inteiro(len(pe)), len(pe))
    put("eda.taxa.ano.ini", pct(ano["mean"].iloc[0]), float(ano["mean"].iloc[0]))
    put("eda.taxa.ano.fim", pct(ano["mean"].iloc[-1]), float(ano["mean"].iloc[-1]))
    put("eda.n.ano.min", inteiro(ano["size"].min()), int(ano["size"].min()))
    put("eda.n.ano.max", inteiro(ano["size"].max()), int(ano["size"].max()))

    media = float(y.mean())
    reg_sem = base[~seca].groupby("regiao")["reconhecido"].mean().reindex(reg.index)

    def painel_tipologia(a1, fs):
        yy = np.arange(len(tip))
        a1.barh(yy, tip["mean"], height=0.7, color=BARRA)
        for i, (v, n) in enumerate(zip(tip["mean"], tip["size"])):
            a1.text(v + 0.015, i, f"{rotulo_pct(v)}  (n = {n:,})".replace(",", "."), va="center", fontsize=fs,
                    color=INK2, bbox=dict(facecolor="white", edgecolor="none", pad=0.3), zorder=4)
        a1.set_yticks(yy, tip.index)
        a1.set_xlim(0, 1.3)
        a1.set_xticks([0, 0.25, 0.5, 0.75, 1])
        a1.xaxis.set_major_formatter(PORCENTO)
        a1.axvline(media, color=INK2, linewidth=1, linestyle="--")
        a1.text(media, len(tip) - 0.4, f" média {rotulo_pct(media)}", fontsize=fs, color=INK2, va="bottom")
        a1.grid(axis="y", visible=False)
        a1.set_title("Por tipologia")

    def painel_regiao(a2, fs):
        xx = np.arange(len(reg))
        w = 0.38
        a2.bar(xx - w / 2 - 0.01, reg["mean"], width=w, color=BARRA, label="todas as tipologias")
        a2.bar(xx + w / 2 + 0.01, reg_sem, width=w, color=COR_SEMSECA, label="sem estiagem e seca")
        for i, (v, s) in enumerate(zip(reg["mean"], reg_sem)):   # valores em %, sem o símbolo (o eixo diz)
            for x, val in ((i - w / 2 - 0.01, v), (i + w / 2 + 0.01, s)):
                a2.text(x, val + 0.02, f"{100 * val:.0f}", ha="center", fontsize=fs - 0.5, color=INK2,
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.2), zorder=4)
        a2.set_xticks(xx, [r.replace("Centro-oeste", "Centro-\nOeste") for r in reg.index], fontsize=fs + 0.5)
        a2.set_ylim(0, 1.12)
        a2.set_yticks([0, 0.25, 0.5, 0.75, 1])
        a2.yaxis.set_major_formatter(PORCENTO)
        a2.axhline(media, color=INK2, linewidth=1, linestyle="--")
        a2.grid(axis="x", visible=False)
        a2.legend(loc="upper left", fontsize=fs, ncol=2, handlelength=1, columnspacing=0.8, borderaxespad=0)
        a2.set_title("Por região", pad=14)

    # relatório: tipologia à esquerda; região e ano à direita
    fig = plt.figure(figsize=(7.2, 3.9))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.3, 1], height_ratios=[1.15, 1], wspace=0.1, hspace=0.8)
    a1, a2, a3 = fig.add_subplot(gs[:, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 1])
    painel_tipologia(a1, 7)
    painel_regiao(a2, 6.5)
    a3.plot(ano.index, ano["mean"], color=BARRA, linewidth=2, marker="o", markersize=4)
    a3.set_ylim(0, 1)
    a3.yaxis.set_major_formatter(PORCENTO)
    a3.set_xticks([2013, 2016, 2019, 2022, 2024])
    a3.axhline(media, color=INK2, linewidth=1, linestyle="--")
    a3.set_title("Por ano do evento")
    fig.supxlabel("registros reconhecidos", fontsize=8, color=INK2, y=-0.02)
    salvar(fig, "f_eda_taxa_tipo_regiao.pdf")

    # slide: só tipologia e região, largura inteira do quadro
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.6, 2.75), gridspec_kw={"width_ratios": [1.25, 1], "wspace": 0.12})
    painel_tipologia(a1, 6.5)
    painel_regiao(a2, 6.5)
    salvar(fig, "s_eda_taxa_tipo_regiao.pdf")


# ---------------------------------------------------------------- caudas longas e outliers
CAUDAS = [("pe_total", "Prejuízos totais (R$)"), ("dm_total", "Danos materiais (R$)"),
          ("dh_total", "Danos humanos (pessoas)"), ("populacao", "População do município")]


def caudas(base) -> None:
    y = base["reconhecido"].astype(bool)
    iqr_bruto = {}
    for c, chave in (("pe_total", "pe"), ("dm_total", "dm"), ("dh_total", "dh"), ("populacao", "pop")):
        x = base[c]
        put(f"eda.{chave}.zeros", pct((x == 0).mean()), float((x == 0).mean()))
        put(f"eda.{chave}.zeros.rec", pct((x[y] == 0).mean()), float((x[y] == 0).mean()))
        put(f"eda.{chave}.zeros.reg", pct((x[~y] == 0).mean()), float((x[~y] == 0).mean()))
        fmt = reais if c in ("pe_total", "dm_total") else inteiro
        put(f"eda.{chave}.mediana", fmt(x.median()), float(x.median()))
        put(f"eda.{chave}.p99", fmt(x.quantile(0.99)), float(x.quantile(0.99)))
        put(f"eda.{chave}.max", fmt(x.max()), float(x.max()))
        put(f"eda.{chave}.assimetria", dec(x.skew(), 0), float(x.skew()))
        q1, q3 = x.quantile([0.25, 0.75])
        fora = float(((x < q1 - 1.5 * (q3 - q1)) | (x > q3 + 1.5 * (q3 - q1))).mean())
        lx = np.log1p(x)
        l1, l3 = lx.quantile([0.25, 0.75])
        fora_log = float(((lx < l1 - 1.5 * (l3 - l1)) | (lx > l3 + 1.5 * (l3 - l1))).mean())
        put(f"eda.{chave}.iqr.bruto", pct(fora), fora)
        put(f"eda.{chave}.iqr.log", pct(fora_log), fora_log)
        iqr_bruto[chave] = fora
    put("eda.iqr.bruto.min", pct(min(iqr_bruto[k] for k in ("pe", "dm", "dh"))), min(iqr_bruto[k] for k in ("pe", "dm", "dh")))
    put("eda.iqr.bruto.max", pct(max(iqr_bruto[k] for k in ("pe", "dm", "dh"))), max(iqr_bruto[k] for k in ("pe", "dm", "dh")))
    i = base["dm_total"].idxmax()
    put("eda.dano.max", reais(base.loc[i, "dm_total"]), float(base.loc[i, "dm_total"]))
    put("eda.dano.max.mun", f"{base.loc[i, 'municipio']} ({base.loc[i, 'uf']})", f"{base.loc[i, 'municipio']} ({base.loc[i, 'uf']})")
    put("eda.dano.max.ano", str(int(base.loc[i, "ano"])), int(base.loc[i, "ano"]))
    put("eda.dano.max.tipo", str(base.loc[i, "tipologia"]).lower(), str(base.loc[i, "tipologia"]))
    put("eda.dano.max.status", "Reconhecido" if base.loc[i, "reconhecido"] == 1 else "Registro",
        int(base.loc[i, "reconhecido"]))

    for figsize, nome, forma, quais, slide in (((7.2, 4.0), "f_eda_caudas.pdf", (2, 2), CAUDAS, False),
                                               ((6.6, 2.3), "s_eda_caudas.pdf", (1, 3), CAUDAS[:3], True)):
        fig, axes = plt.subplots(*forma, figsize=figsize)
        axes = np.atleast_2d(axes)
        for ax, (c, titulo) in zip(axes.flat, quais):
            x = base[c]
            pos = x > 0
            lx = np.log10(x[pos])
            bins = np.linspace(np.floor(lx.min()), np.ceil(lx.max()), 40)
            for mask, cor, rot in ((y, COR_REC, "Reconhecido"), (~y, COR_REG, "Registro")):
                ax.hist(lx[mask[pos]], bins=bins, histtype="step", linewidth=1.6, color=cor, label=rot)
            ax.xaxis.set_major_formatter(LOG10)
            passo = 3 if slide else (2 if lx.max() - lx.min() >= 7 else 1)
            inicio = passo * np.floor(np.floor(lx.min()) / passo) if slide else np.floor(lx.min())
            ax.set_xticks(np.arange(inicio, np.ceil(lx.max()) + 1, passo))
            if slide:
                ax.tick_params(axis="x", labelsize=7)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
            ax.set_title(titulo, fontsize=8.5)
            zeros = (x == 0).mean()
            if zeros > 0:
                z_rec, z_reg = (x[y] == 0).mean(), (x[~y] == 0).mean()
                if slide:   # no slide, a fração de zeros vai no texto do quadro (eda.*.zeros.rec/reg)
                    ax.grid(axis="x", visible=False)
                    continue
                ax.text(0.02, 0.97, f"zeros: {rotulo_pct(zeros)} da base\n{rotulo_pct(z_rec)} dos reconhecidos,\n"
                        f"{rotulo_pct(z_reg)} dos não reconhecidos", transform=ax.transAxes, ha="left", va="top",
                        fontsize=6.5, color=INK2)
            ax.grid(axis="x", visible=False)
        if slide:
            alcas, rotulos = axes.flat[0].get_legend_handles_labels()
            fig.supylabel("contagem", fontsize=8, color=INK2)
            fig.tight_layout(rect=(0, 0.1, 1, 1))
            fig.legend(alcas, rotulos, loc="lower center", ncol=2, fontsize=7.5, handlelength=1.2,
                       bbox_to_anchor=(0.5, 0.0))
            fig.text(0.99, 0.01, "escala logarítmica; só valores positivos", ha="right", fontsize=7, color=MUTED)
        else:
            axes.flat[-1].legend(loc="upper right", fontsize=7, handlelength=1.2)
            fig.supxlabel("valor (escala logarítmica; só valores positivos)", fontsize=8, color=INK2)
            fig.supylabel("contagem", fontsize=8, color=INK2)
            fig.tight_layout()
        salvar(fig, nome)


# ---------------------------------------------------------------- redundância
PARTES = {
    "dh": ("dh_total", ["dh_mortos", "dh_feridos", "dh_enfermos", "dh_desabrigados", "dh_desalojados",
                        "dh_desaparecidos", "dh_afetados_seca"]),
    "dm": ("dm_total", ["dm_hab_valor", "dm_saude_valor", "dm_ensino_valor", "dm_servicos_valor",
                        "dm_comuni_valor", "dm_infra_valor"]),
    "pepl": ("pepl_total", ["pepl_assist_medica", "pepl_agua", "pepl_esgoto", "pepl_lixo", "pepl_pragas",
                            "pepl_energia", "pepl_telecom", "pepl_transportes", "pepl_combustiveis",
                            "pepl_seguranca", "pepl_ensino"]),
    "pepr": ("pepr_total", ["pepr_agricultura", "pepr_pecuaria", "pepr_industria", "pepr_comercio", "pepr_servicos"]),
    "pe": ("pe_total", ["pepl_total", "pepr_total"]),
}
MAPA = [  # atributos do mapa de correlação, na ordem dos grupos
    ("dh_afetados_seca", "afetados por seca"), ("dh_desalojados", "desalojados"), ("dh_desabrigados", "desabrigados"),
    ("dh_total", "danos humanos (total)"), ("dh_outros_afetados", "outros afetados"),
    ("dm_hab_valor", "habitações (R$)"), ("dm_infra_valor", "infraestrutura (R$)"), ("dm_total", "danos materiais (total)"),
    ("pepl_agua", "abastecimento de água (R$)"), ("pepl_total", "prejuízos públicos (total)"),
    ("pepr_agricultura", "agricultura (R$)"), ("pepr_pecuaria", "pecuária (R$)"), ("pepr_total", "prejuízos privados (total)"),
    ("pe_total", "prejuízos (total geral)"),
    ("n_setores", "setores afetados"), ("dias_ate_registro", "dias até o registro"),
    ("populacao", "população"), ("densidade", "densidade"), ("pib_per_capita", "PIB per capita"),
    ("prejuizo_per_capita", "prejuízo per capita"), ("afetados_por_mil", "afetados por mil hab."),
    ("prejuizo_sobre_pib", "prejuízo / PIB"),
]


def redundancia(base, atributos) -> None:
    for chave, (total, partes) in PARTES.items():
        s = base[partes].sum(axis=1)
        rel = (base[total] - s).abs() / np.maximum(1.0, base[total].abs())
        put(f"eda.soma.{chave}", pct(float((rel < 1e-6).mean())), float((rel < 1e-6).mean()))
        put(f"eda.soma1.{chave}", pct(float((rel < 0.01).mean())), float((rel < 0.01).mean()))
    m = min(BRUTO[f"eda.soma1.{k}"] for k in PARTES)
    put("eda.soma1.min", r"100\%" if m == 1 else pct(np.floor(m * 10000) / 10000, 2), m)
    # tipologia, grupo e Cobrade
    put("eda.cobrade.por.tipo", "1" if base.groupby("cobrade")["tipologia"].nunique().max() == 1 else "não",
        int(base.groupby("cobrade")["tipologia"].nunique().max()))
    multi = base.groupby("tipologia")["grupo"].nunique()
    multi = multi[multi > 1]
    put("eda.n.tipo.multigrupo", inteiro(len(multi)), len(multi))
    put("eda.tipo.multigrupo", " e ".join(r"\emph{" + t + "}" for t in sorted(multi.index)), list(multi.index))
    grupo_por_cobrade = int(base.groupby("cobrade")["grupo"].nunique().max())
    put("eda.grupo.por.cobrade", str(grupo_por_cobrade), grupo_por_cobrade)

    num = base[atributos["numericos"]]
    for metodo, chave in (("pearson", "pearson"), ("spearman", "spearman")):
        r = num.corr(method=metodo).abs().to_numpy()
        iu = np.triu_indices_from(r, 1)
        n_pares = int(np.nansum(r[iu] > 0.9))
        put(f"eda.corr.{chave}.n", inteiro(n_pares), n_pares)
    lr = np.log1p(num.clip(lower=0)).corr().abs().to_numpy()
    iu = np.triu_indices_from(lr, 1)
    put("eda.corr.log.n", inteiro(int(np.nansum(lr[iu] > 0.9))), int(np.nansum(lr[iu] > 0.9)))

    cols = [c for c, _ in MAPA]
    rot = [r for _, r in MAPA]
    rho = base[cols].corr(method="spearman").abs().to_numpy()
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("azul", SEQ)
    # desenhadas perto do tamanho em que são impressas (o relatório inclui sem escala; o slide, com altura 6,2 cm),
    # para que as fontes saiam no tamanho nominal. No slide, 22 linhas não comportam os valores nas células.
    for figsize, nome, fs, fs_valor in (((5.2, 4.55), "f_eda_redundancia.pdf", 7, 5.5),
                                        ((3.55, 3.0), "s_eda_redundancia.pdf", 5.5, None)):
        fig, ax = plt.subplots(figsize=figsize)
        im = ax.imshow(rho, cmap=cmap, vmin=0, vmax=1)
        ax.set_xticks(range(len(cols)), rot, rotation=60, ha="right", rotation_mode="anchor", fontsize=fs)
        ax.set_yticks(range(len(cols)), rot, fontsize=fs)
        ax.tick_params(length=2, pad=1.5)
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        for i in range(len(cols)):
            for j in range(len(cols)):
                if fs_valor and i != j and rho[i, j] >= 0.8:
                    ax.text(j, i, f"{rho[i, j]:.2f}".replace(".", ",")[1:] if rho[i, j] < 1 else "1",
                            ha="center", va="center", fontsize=fs_valor, color="white")
        for corte in (5, 8, 10, 14, 16, 19):   # separadores entre grupos
            ax.axhline(corte - 0.5, color="white", linewidth=1.5)
            ax.axvline(corte - 0.5, color="white", linewidth=1.5)
        cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
        cb.ax.tick_params(labelsize=fs)
        cb.ax.yaxis.set_major_formatter(VIRGULA)
        cb.set_label("|correlação de Spearman|", fontsize=fs, color=INK2)
        cb.outline.set_visible(False)
        salvar(fig, nome)


# ---------------------------------------------------------------- vazamento: a letra do protocolo
def protocolo() -> None:
    bruto = pd.read_csv(ATLAS_CSV, sep=";", encoding="latin-1", low_memory=False,
                        usecols=["Protocolo_S2iD", "Status", "Data_Evento"])
    ano = pd.to_datetime(bruto["Data_Evento"], dayfirst=True).dt.year
    d = bruto[ano.between(*ANOS)].assign(letra=lambda f: f["Protocolo_S2iD"].str.split("-").str[1],
                                          rec=lambda f: f["Status"].eq("Reconhecido"))
    t = d.groupby("letra")["rec"].agg(["size", "mean"]).sort_values("size", ascending=False)
    nao_f = d[d["letra"] != "F"]
    put("eda.n.naof", inteiro(len(nao_f)), len(nao_f))
    put("eda.n.naof.reconhecido", inteiro(nao_f["rec"].sum()), int(nao_f["rec"].sum()))
    put("eda.pct.naof.reconhecido", pct(nao_f["rec"].mean()), float(nao_f["rec"].mean()))
    put("eda.pct.f.reconhecido", pct(t.loc["F", "mean"]), float(t.loc["F", "mean"]))
    put("eda.letras.naof", ", ".join(sorted(nao_f["letra"].unique())), sorted(nao_f["letra"].unique()))
    linhas = [r"\begin{tabular}{lrr}", r"\toprule", r"Letra do protocolo & Registros & Reconhecidos \\", r"\midrule"]
    for letra, linha in t.iterrows():
        nome = "F (FIDE)" if letra == "F" else letra
        linhas.append(f"{nome} & {inteiro(linha['size'])} & {pct(linha['mean'])} \\\\")
    linhas += [r"\bottomrule", r"\end{tabular}"]
    (EDA / "t_eda_protocolo.tex").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main() -> None:
    EDA.mkdir(parents=True, exist_ok=True)
    estilo()
    base, atributos, funil = carregar()
    numeros_gerais(base, atributos, funil)
    tabela_funil(funil)
    tabela_atributos(base, atributos)
    zerado = ausentes_e_zeros(base, atributos)
    figura_zeros(base, zerado)
    taxas(base)
    caudas(base)
    redundancia(base, atributos)
    protocolo()
    (EDA / "numeros.json").write_text(json.dumps(dict(sorted(NUM.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    (EDA / "numeros_brutos.json").write_text(json.dumps(dict(sorted(BRUTO.items())), ensure_ascii=False, indent=1,
                                                        default=float), encoding="utf-8")
    print(f"{len(NUM)} números, arquivos em {EDA}")


if __name__ == "__main__":
    main()
