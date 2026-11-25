"""Análises além da grade, sobre a melhor configuração da grade (maior AUC média):

  k.csv          o kNN fora do padrão: k de 1 a 101, pesos uniformes ou pela distância, euclidiana ou Manhattan
  ablacao.csv    a mesma configuração sem grupos de atributos (IBGE, geografia, danos...): o que o reconhecimento segue?
  robustez.csv   10 folds estratificados agrupados por município e por evento (UF, tipologia, ano e mês); validação
                 temporal (treino até 2020, teste 2021-2024); na melhor configuração e na melhor sem PCA
  roc.csv        curvas ROC (probabilidades fora do fold) da melhor, da mediana e da pior configuração
  oof.parquet    probabilidade fora do fold de cada desastre nessas três configurações
  vizinhos.csv   os 5 vizinhos de dois casos reais na melhor configuração: as chuvas de Recife (maio de 2022) e o
                 registro de maior dano material da base (Maceió, 2021)

Mesmas dobras e mesma semente da grade; um thread de BLAS por processo (ver experimentos.py).
Uso: uv run python src/extras.py [--so k ablacao robustez roc vizinhos]   (depois de experimentos.py)
"""
import argparse
import json
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier
from threadpoolctl import threadpool_limits

from comum import BASE, DADOS, EXPERIMENTOS, N_FOLDS, RESULTADOS, SEMENTE
from experimentos import FATORES, carregar, dobras, metricas, montar_pipeline

EXTRAS = RESULTADOS / "extras"
AVISO = "Clustering metrics expects discrete values"
PARTES = ("k", "ablacao", "robustez", "roc", "vizinhos")
CASO_RECIFE = "PE-F-2611606-13214-20220529"   # chuvas intensas de maio de 2022 na Região Metropolitana do Recife
KS = [1, 3, 5, 7, 9, 11, 15, 21, 31, 51, 75, 101]


def config_de(linha) -> dict:
    return {f: linha[f] for f in FATORES}


def representar(c, num, cat, categorias, Xtr, ytr, Xte):
    """Ajusta o pipeline sem o kNN no treino e devolve as duas matrizes já transformadas."""
    pipe = montar_pipeline(c, num, cat, categorias)
    pre = pipe[:-1].fit(Xtr, ytr)
    return pre.transform(Xtr), pre.transform(Xte), pre


def fold_k(c, treino, teste, X, y, num, cat, categorias):
    warnings.filterwarnings("ignore", message=AVISO)
    with threadpool_limits(1):
        A, B, _ = representar(c, num, cat, categorias, X.iloc[treino], y[treino], X.iloc[teste])
        linhas = []
        for metrica in ("euclidean", "manhattan"):
            for pesos in ("uniform", "distance"):
                for k in KS:
                    if metrica == "manhattan" and k != 5:
                        continue
                    knn = KNeighborsClassifier(n_neighbors=k, weights=pesos, metric=metrica).fit(A, y[treino])
                    proba = knn.predict_proba(B)[:, 1]
                    pred = knn.classes_[np.argmax(knn.predict_proba(B), axis=1)]
                    linhas.append({"k": k, "pesos": pesos, "metrica": metrica, **metricas(y[teste], pred, proba)})
        return linhas


def fold_simples(c, treino, teste, X, y, num, cat, categorias, rotulo):
    warnings.filterwarnings("ignore", message=AVISO)
    with threadpool_limits(1):
        pipe = montar_pipeline(c, num, cat, categorias).fit(X.iloc[treino], y[treino])
        proba = pipe.predict_proba(X.iloc[teste])[:, 1]
        pred = pipe.predict(X.iloc[teste])
        return {"rotulo": rotulo, "n_atributos": len(num) + len(cat), **metricas(y[teste], pred, proba)}, proba


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", nargs="+", choices=PARTES, default=list(PARTES))
    quer = set(ap.parse_args().so)
    warnings.filterwarnings("ignore", message=AVISO)
    EXTRAS.mkdir(parents=True, exist_ok=True)
    X, y, num, cat, categorias = carregar()
    base = pd.read_parquet(BASE)
    grupos = json.loads((DADOS / "atributos.json").read_text(encoding="utf-8"))["grupos"]
    folds = dobras(y)
    resumo = pd.read_csv(EXPERIMENTOS / "resumo.csv")   # ordenado por AUC média, decrescente
    melhor = config_de(resumo.iloc[0])
    papeis = {"melhor": resumo.iloc[0], "mediana": resumo.iloc[len(resumo) // 2], "pior": resumo.iloc[-1]}
    print("melhor configuração:", melhor)
    par = Parallel(n_jobs=8)

    # ---- k, pesos e métrica
    if "k" in quer:
        blocos = par(delayed(fold_k)(melhor, tr, te, X, y, num, cat, categorias) for tr, te in folds)
        k = pd.DataFrame([dict(l, fold=i) for i, b in enumerate(blocos) for l in b])
        k.to_csv(EXTRAS / "k.csv", index=False)

    # ---- ablação: quais grupos de atributos sustentam o desempenho
    if "ablacao" in quer:
        geografia = ["uf", "regiao"]
        ibge = grupos["ibge"] + grupos["derivados"]
        danos = [c for g in ("danos_humanos", "danos_materiais", "danos_ambientais", "prejuizos_publicos",
                             "prejuizos_privados", "extensao") for c in grupos[g]]
        derivados = grupos["derivados"]   # per capita e sobre o PIB: carregam o dano, saem junto com ele
        variantes = {
            "completa": (num, cat),
            "sem_ibge": ([c for c in num if c not in ibge], cat),
            "sem_geografia": (num, [c for c in cat if c not in geografia]),
            "sem_ibge_sem_geografia": ([c for c in num if c not in ibge], [c for c in cat if c not in geografia]),
            "sem_danos": ([c for c in num if c not in danos + derivados], cat),
            "so_tipo_e_lugar": (grupos["tempo"], cat),
            "so_danos": (danos, []),
        }
        linhas = []
        for nome, (n_, c_) in variantes.items():
            cats_ = [categorias[cat.index(c)] for c in c_]
            X_ = X[n_ + c_]
            res = par(delayed(fold_simples)(melhor, tr, te, X_, y, n_, c_, cats_, nome) for tr, te in folds)
            linhas += [dict(r, fold=i) for i, (r, _) in enumerate(res)]
            print(nome, round(np.mean([r["auc"] for r, _ in res]), 4))
        pd.DataFrame(linhas).to_csv(EXTRAS / "ablacao.csv", index=False)

    # ---- robustez: municípios inteiros fora do treino; eventos inteiros fora do treino; e o tempo.
    # Na melhor configuração e na recomendada pelo relatório (a melhor sem PCA).
    if "robustez" in quer:
        sem_pca = config_de(resumo[resumo["pca"] == "nenhum"].iloc[0])
        sgkf = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEMENTE)
        # Um desastre costuma gerar registros em vários municípios ao mesmo tempo, e eles tendem a ter a mesma
        # decisão. Na grade, esses registros "irmãos" caem dos dois lados da divisão. O evento é aproximado por
        # UF, tipologia, ano e mês.
        evento = base[["uf", "tipologia", "ano", "mes"]].astype(str).agg("|".join, axis=1)
        divisoes = {
            "agrupado_municipio": (list(sgkf.split(np.zeros(len(y)), y, groups=base["cod_ibge"])),
                                   base["cod_ibge"].nunique()),
            "agrupado_evento": (list(sgkf.split(np.zeros(len(y)), y, groups=evento)), evento.nunique()),
        }
        treino_t = np.where(base["ano"] <= 2020)[0]
        teste_t = np.where(base["ano"] >= 2021)[0]
        rob = []
        for papel, c in (("melhor", melhor), ("melhor_sem_pca", sem_pca)):
            for rotulo, (folds_g, n_grupos) in divisoes.items():
                res = par(delayed(fold_simples)(c, tr, te, X, y, num, cat, categorias, rotulo) for tr, te in folds_g)
                rob += [dict(r, fold=i, config=papel, n_grupos=n_grupos) for i, (r, _) in enumerate(res)]
                print(papel, rotulo, round(np.mean([r["auc"] for r, _ in res]), 4))
            # Os campos de dano ambiental (da_*) só existem no formulário a partir de 2022: no treino até 2020 estão
            # vazios, e o SimpleImputer os descarta (avisando a cada chamada). O modelo temporal fica sem eles.
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Skipping features without any observed values")
                r, _ = fold_simples(c, treino_t, teste_t, X, y, num, cat, categorias, "temporal_2021_2024")
            rob.append(dict(r, fold=0, config=papel, n_treino=len(treino_t), n_teste=len(teste_t),
                            positivos_treino=float(y[treino_t].mean()), positivos_teste=float(y[teste_t].mean())))
            print(papel, "temporal", round(r["auc"], 4))
        pd.DataFrame(rob).to_csv(EXTRAS / "robustez.csv", index=False)

    # ---- ROC fora do fold: melhor, mediana e pior
    if "roc" in quer:
        oof = pd.DataFrame({"linha": np.arange(len(y)), "reconhecido": y})
        curvas = []
        for papel, linha in papeis.items():
            c = config_de(linha)
            res = par(delayed(fold_simples)(c, tr, te, X, y, num, cat, categorias, papel) for tr, te in folds)
            proba = np.empty(len(y))
            for (tr, te), (_, p) in zip(folds, res):
                proba[te] = p
            oof[papel] = proba
            fpr, tpr, limiares = roc_curve(y, proba)
            curvas += [{"papel": papel, "config": linha["config"], "fpr": a, "tpr": b, "limiar": t,
                        "auc_agregada": roc_auc_score(y, proba), "auc_media_folds": linha["auc_media"]}
                       for a, b, t in zip(fpr, tpr, limiares)]
        pd.DataFrame(curvas).to_csv(EXTRAS / "roc.csv", index=False)
        oof.to_parquet(EXTRAS / "oof.parquet", index=False)

    # ---- dois casos reais e seus vizinhos, cada um previsto pelo modelo do fold em que está no teste
    if "vizinhos" in quer:
        casos = {"recife": CASO_RECIFE, "maior_dano": base.loc[base["dm_total"].idxmax(), "protocolo"]}
        cols = ["protocolo", "municipio", "uf", "tipologia", "ano", "mes", "dh_mortos", "dh_desabrigados",
                "dh_desalojados", "dm_total", "pe_total", "populacao", "reconhecido"]
        tabelas = []
        for nome, protocolo in casos.items():
            i = int(base.index[base["protocolo"] == protocolo][0])
            tr, te = next((tr, te) for tr, te in folds if i in set(te))
            with threadpool_limits(1):
                A, B, _ = representar(melhor, num, cat, categorias, X.iloc[tr], y[tr], X.iloc[[i]])
                knn = KNeighborsClassifier().fit(A, y[tr])
                dist, idx = knn.kneighbors(B)
                proba = float(knn.predict_proba(B)[0, 1])
            viz = base.iloc[tr[idx[0]]][cols].assign(distancia=dist[0], papel="vizinho", caso=nome)
            alvo = base.iloc[[i]][cols].assign(distancia=0.0, papel="caso", caso=nome, proba_reconhecido=proba)
            tabelas += [alvo, viz]
            print(f"caso {nome}: {protocolo}, real {int(y[i])}, proba {proba:.1f}")
        pd.concat(tabelas).to_csv(EXTRAS / "vizinhos.csv", index=False)
    print("extras ->", EXTRAS)


if __name__ == "__main__":
    main()
