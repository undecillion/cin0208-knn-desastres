"""Grade de experimentos: kNN padrão (k = 5) sob 320 combinações de pré-processamento, validação cruzada
estratificada em 10 folds (as mesmas dobras para todas as configurações).

Fatores (2 x 2 x 4 x 5 x 4 = 320):
  ausentes     zero | mediana                      imputação dos campos vazios (danos ambientais, setores, datas)
  codificacao  onehot | ordinal                    UF, região, tipologia, grupo
  escala       nenhuma | minmax | zscore | log_zscore
  selecao      todos | mi50 | mi25 | correlacao | arvores
  pca          nenhum | pca90 | pca95 | pca99      fração da variância explicada

Ordem do pipeline, ajustado só no treino de cada fold: imputação -> codificação -> escala -> seleção -> PCA -> kNN.
`montar_pipeline(config)` devolve o Pipeline do scikit-learn de uma configuração. A grade usa um laço equivalente
que reaproveita o que as configurações compartilham dentro de um fold (o pré-processamento, os escores de
informação mútua e das árvores, um único PCA cortado em 90/95/99%); `--verificar` confere, em configurações
sorteadas, que o laço e o Pipeline dão as mesmas predições.

Uso:
  uv run python src/experimentos.py --piloto      um fold, uma combinação de pré-processamento, com tempos
  uv run python src/experimentos.py --verificar   laço == Pipeline em 6 configurações sorteadas
  uv run python src/experimentos.py               a grade completa -> resultados/experimentos/
"""
import argparse
import itertools
import json
import platform
import time
import warnings
from functools import partial

import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel, delayed
from sklearn.base import BaseEstimator
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.feature_selection import SelectFromModel, SelectorMixin, SelectPercentile, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, MinMaxScaler, OneHotEncoder, OrdinalEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from comum import BASE, DADOS, EXPERIMENTOS, N_FOLDS, SEMENTE

FATORES = {
    "ausentes": ["zero", "mediana"],
    "codificacao": ["onehot", "ordinal"],
    "escala": ["nenhuma", "minmax", "zscore", "log_zscore"],
    "selecao": ["todos", "mi50", "mi25", "correlacao", "arvores"],
    "pca": ["nenhum", "pca90", "pca95", "pca99"],
}
VARIANCIA = {"pca90": 0.90, "pca95": 0.95, "pca99": 0.99}
LIMIAR_CORRELACAO = 0.9


def configuracoes() -> list[dict]:
    return [dict(zip(FATORES, valores)) for valores in itertools.product(*FATORES.values())]


def id_config(c: dict) -> str:
    return "-".join(c[f] for f in FATORES)


# ---------------------------------------------------------------- dados
def carregar():
    base = pd.read_parquet(BASE)
    atributos = json.loads((DADOS / "atributos.json").read_text(encoding="utf-8"))
    cat, num = atributos["categoricos"], atributos["numericos"]
    X = base[num + cat]
    y = base[atributos["alvo"]].to_numpy()
    # As categorias vêm do esquema (todas as UFs, tipologias...), não de estatísticas: não vazam informação.
    categorias = [sorted(base[c].unique()) for c in cat]
    return X, y, num, cat, categorias


def dobras(y):
    skf = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEMENTE)
    return list(skf.split(np.zeros(len(y)), y))


# ---------------------------------------------------------------- blocos do pipeline
def escalonador(nome: str):
    if nome == "nenhuma":
        return "passthrough"
    if nome == "minmax":
        return MinMaxScaler()
    if nome == "zscore":
        return StandardScaler()
    if nome == "log_zscore":   # caudas pesadas (prejuízos em R$): log(1 + x) antes de padronizar
        return Pipeline([("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                         ("zscore", StandardScaler())])
    raise ValueError(nome)


def preprocessador(ausentes: str, codificacao: str, escala: str, num, cat, categorias) -> ColumnTransformer:
    imputador = (SimpleImputer(strategy="constant", fill_value=0) if ausentes == "zero"
                 else SimpleImputer(strategy="median"))
    numerico = Pipeline([("imputacao", imputador), ("escala", escalonador(escala))])
    if codificacao == "onehot":   # colunas 0/1 não são escalonadas
        categorico = OneHotEncoder(categories=categorias, sparse_output=False)
    else:                        # códigos inteiros, escalonados como os numéricos
        categorico = Pipeline([("ordinal", OrdinalEncoder(categories=categorias)), ("escala", escalonador(escala))])
    partes = [("num", numerico, num)] + ([("cat", categorico, cat)] if cat else [])   # ablação "só danos": sem categóricos
    return ColumnTransformer(partes, verbose_feature_names_out=False)


class FiltroCorrelacao(SelectorMixin, BaseEstimator):
    """Remove um atributo de cada par com |correlação de Pearson| acima do limiar (guloso, na ordem das colunas)."""

    def __init__(self, limiar: float = LIMIAR_CORRELACAO):
        self.limiar = limiar

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        with np.errstate(invalid="ignore", divide="ignore"):
            r = np.abs(np.corrcoef(X, rowvar=False))
        r = np.nan_to_num(r, nan=0.0)   # coluna constante: correlação indefinida, tratada como 0
        manter = []
        for j in range(X.shape[1]):
            if all(r[j, k] <= self.limiar for k in manter):
                manter.append(j)
        self.mascara_ = np.zeros(X.shape[1], dtype=bool)
        self.mascara_[manter] = True
        self.n_features_in_ = X.shape[1]
        return self

    def _get_support_mask(self):
        return self.mascara_


def mascara_discreta(n_num: int, n_total: int) -> np.ndarray:
    """Colunas vindas da codificação categórica são discretas para a informação mútua."""
    m = np.zeros(n_total, dtype=bool)
    m[n_num:] = True
    return m


def seletor(nome: str, discretas: np.ndarray):
    mi = partial(mutual_info_classif, discrete_features=discretas, random_state=SEMENTE)
    if nome == "todos":
        return "passthrough"
    if nome == "mi50":
        return SelectPercentile(mi, percentile=50)
    if nome == "mi25":
        return SelectPercentile(mi, percentile=25)
    if nome == "correlacao":
        return FiltroCorrelacao()
    if nome == "arvores":   # importância de impureza; fica a metade mais importante
        return SelectFromModel(ExtraTreesClassifier(n_estimators=100, random_state=SEMENTE), threshold="median")
    raise ValueError(nome)


def n_colunas_codificadas(codificacao: str, num, cat, categorias) -> int:
    return len(num) + (sum(len(c) for c in categorias) if codificacao == "onehot" else len(cat))


def montar_pipeline(c: dict, num, cat, categorias, knn=None) -> Pipeline:
    n_total = n_colunas_codificadas(c["codificacao"], num, cat, categorias)
    return Pipeline([
        ("pre", preprocessador(c["ausentes"], c["codificacao"], c["escala"], num, cat, categorias)),
        ("selecao", seletor(c["selecao"], mascara_discreta(len(num), n_total))),
        ("pca", "passthrough" if c["pca"] == "nenhum" else PCA(n_components=VARIANCIA[c["pca"]], svd_solver="full")),
        ("knn", knn if knn is not None else KNeighborsClassifier()),
    ])


# ---------------------------------------------------------------- avaliação
def metricas(y_true, y_pred, proba) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {"auc": roc_auc_score(y_true, proba), "f1": f1_score(y_true, y_pred), "acuracia": accuracy_score(y_true, y_pred),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}


def tarefa(fold: int, ausentes: str, codificacao: str, escala: str, treino, teste, X, y, num, cat, categorias):
    """Todas as configurações de um fold que compartilham (ausentes, codificacao, escala): 5 x 4 = 20."""
    # códigos ordinais escalonados são discretos, mas o scikit-learn avisa por serem float
    warnings.filterwarnings("ignore", message="Clustering metrics expects discrete values")
    with threadpool_limits(1):
        Xtr, Xte, ytr, yte = X.iloc[treino], X.iloc[teste], y[treino], y[teste]
        t0 = time.perf_counter()
        pre = preprocessador(ausentes, codificacao, escala, num, cat, categorias).fit(Xtr)
        Ztr, Zte = pre.transform(Xtr), pre.transform(Xte)
        tempos = {"t_pre": time.perf_counter() - t0}
        discretas = mascara_discreta(len(num), Ztr.shape[1])

        suportes = {"todos": np.ones(Ztr.shape[1], dtype=bool)}
        t0 = time.perf_counter()
        escores_mi = mutual_info_classif(Ztr, ytr, discrete_features=discretas, random_state=SEMENTE)
        tempos["t_mi"] = time.perf_counter() - t0
        for nome, p in (("mi50", 50), ("mi25", 25)):   # mesma regra de corte (e de empates) do SelectPercentile
            suportes[nome] = SelectPercentile(lambda A, b, s=escores_mi: s, percentile=p).fit(Ztr, ytr).get_support()
        t0 = time.perf_counter()
        suportes["correlacao"] = FiltroCorrelacao().fit(Ztr).get_support()
        tempos["t_correlacao"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        suportes["arvores"] = seletor("arvores", discretas).fit(Ztr, ytr).get_support()
        tempos["t_arvores"] = time.perf_counter() - t0

        linhas = []
        for selecao in FATORES["selecao"]:
            Str, Ste = Ztr[:, suportes[selecao]], Zte[:, suportes[selecao]]
            t0 = time.perf_counter()
            pca = PCA(svd_solver="full").fit(Str)
            t_pca = time.perf_counter() - t0
            acumulada = np.cumsum(pca.explained_variance_ratio_)
            for nome_pca in FATORES["pca"]:
                if nome_pca == "nenhum":
                    A, B = Str, Ste
                else:   # mesma escolha de PCA(n_components=fração): o menor n com variância acumulada > fração
                    n = min(int(np.searchsorted(acumulada, VARIANCIA[nome_pca], side="right")) + 1, len(acumulada))
                    W = pca.components_[:n].T   # mesma conta do PCA.transform: X W - média W (empates do kNN
                    A = Str @ W - pca.mean_ @ W  # dependem do arredondamento; há muitos vetores repetidos)
                    B = Ste @ W - pca.mean_ @ W
                t0 = time.perf_counter()
                knn = KNeighborsClassifier().fit(A, ytr)
                t_fit = time.perf_counter() - t0
                t0 = time.perf_counter()
                proba = knn.predict_proba(B)[:, 1]
                pred = knn.classes_[np.argmax(knn.predict_proba(B), axis=1)]
                t_pred = time.perf_counter() - t0
                linha = {"fold": fold, "ausentes": ausentes, "codificacao": codificacao, "escala": escala,
                         "selecao": selecao, "pca": nome_pca, "n_codificadas": Ztr.shape[1],
                         "n_selecionadas": int(suportes[selecao].sum()), "dimensao": A.shape[1],
                         "t_knn_fit": t_fit, "t_knn_pred": t_pred, "t_pca": t_pca if nome_pca != "nenhum" else 0.0,
                         **metricas(yte, pred, proba), **tempos}
                linha["config"] = id_config(linha)
                linhas.append(linha)
        return linhas


def ambiente() -> dict:
    import joblib, matplotlib, pyarrow, scipy, seaborn
    return {"python": platform.python_version(), "plataforma": platform.platform(), "processador": platform.processor(),
            "numpy": np.__version__, "pandas": pd.__version__, "scikit-learn": sklearn.__version__,
            "scipy": scipy.__version__, "joblib": joblib.__version__, "matplotlib": matplotlib.__version__,
            "seaborn": seaborn.__version__, "pyarrow": pyarrow.__version__}


def resumir(por_fold: pd.DataFrame) -> pd.DataFrame:
    chaves = ["config", *FATORES]
    medidas = ["auc", "f1", "acuracia", "t_knn_fit", "t_knn_pred", "dimensao", "n_selecionadas"]
    r = por_fold.groupby(chaves, sort=False)[medidas].agg(["mean", "std"])
    r.columns = [f"{m}_{'media' if a == 'mean' else 'dp'}" for m, a in r.columns]
    cm = por_fold.groupby(chaves, sort=False)[["tn", "fp", "fn", "tp"]].mean().add_suffix("_medio")
    return r.join(cm).reset_index().sort_values("auc_media", ascending=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--piloto", action="store_true")
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()
    warnings.filterwarnings("ignore", message="Clustering metrics expects discrete values")

    X, y, num, cat, categorias = carregar()
    folds = dobras(y)
    print(f"base {X.shape}, positivos {y.mean():.3f}, {len(configuracoes())} configurações x {N_FOLDS} folds")

    if args.piloto:
        for combo in (("zero", "onehot", "zscore"), ("mediana", "ordinal", "log_zscore")):
            t0 = time.perf_counter()
            linhas = tarefa(0, *combo, *folds[0], X, y, num, cat, categorias)
            d = pd.DataFrame(linhas)
            print(f"{combo}: {time.perf_counter() - t0:.1f} s; pré {d.t_pre[0]:.1f}, MI {d.t_mi[0]:.1f}, "
                  f"árvores {d.t_arvores[0]:.1f}, corr {d.t_correlacao[0]:.2f}, kNN {d.t_knn_fit.sum() + d.t_knn_pred.sum():.1f}")
            print(d[["selecao", "pca", "dimensao", "auc", "f1", "acuracia", "t_knn_pred"]].round(3).to_string(index=False))
        return

    if args.verificar:
        rng = np.random.default_rng(SEMENTE)
        sorteadas = [configuracoes()[i] for i in rng.choice(len(configuracoes()), size=6, replace=False)]
        treino, teste = folds[0]
        for c in sorteadas:
            linhas = tarefa(0, c["ausentes"], c["codificacao"], c["escala"], treino, teste, X, y, num, cat, categorias)
            laco = next(l for l in linhas if l["config"] == id_config(c))
            # um thread de BLAS, como na grade: com vários, o arredondamento muda e, com muitos vetores
            # repetidos na base, muda o desempate dos vizinhos (diferenças da ordem de 1e-4 na AUC)
            with threadpool_limits(1):
                pipe = montar_pipeline(c, num, cat, categorias).fit(X.iloc[treino], y[treino])
                proba = pipe.predict_proba(X.iloc[teste])[:, 1]
                m = metricas(y[teste], pipe.predict(X.iloc[teste]), proba)
            iguais = all(np.isclose(m[k], laco[k]) for k in ("auc", "f1", "acuracia", "tp", "fp"))
            print(f"{'ok    ' if iguais else 'FALHOU'} {id_config(c)}: laço AUC {laco['auc']:.6f}, Pipeline AUC {m['auc']:.6f}")
            assert iguais
        return

    EXPERIMENTOS.mkdir(parents=True, exist_ok=True)
    combos = list(itertools.product(range(N_FOLDS), FATORES["ausentes"], FATORES["codificacao"], FATORES["escala"]))
    t0 = time.perf_counter()
    blocos = Parallel(n_jobs=args.jobs, verbose=5)(
        delayed(tarefa)(f, a, cod, e, *folds[f], X, y, num, cat, categorias) for f, a, cod, e in combos)
    duracao = time.perf_counter() - t0
    por_fold = pd.DataFrame([l for b in blocos for l in b])
    assert len(por_fold) == len(configuracoes()) * N_FOLDS and por_fold["config"].nunique() == len(configuracoes())
    por_fold.to_csv(EXPERIMENTOS / "por_fold.csv", index=False)
    resumir(por_fold).to_csv(EXPERIMENTOS / "resumo.csv", index=False)
    pd.DataFrame({"fold": np.concatenate([np.full(len(te), i) for i, (_, te) in enumerate(folds)]),
                  "linha": np.concatenate([te for _, te in folds])}).to_csv(EXPERIMENTOS / "dobras.csv", index=False)
    info = {"duracao_s": duracao, "jobs": args.jobs, "n_config": len(configuracoes()), "n_folds": N_FOLDS,
            "semente": SEMENTE, "ambiente": ambiente()}
    (EXPERIMENTOS / "execucao.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(por_fold)} linhas em {duracao / 60:.1f} min -> {EXPERIMENTOS}")


if __name__ == "__main__":
    main()
