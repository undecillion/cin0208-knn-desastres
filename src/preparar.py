"""Monta a base do projeto: Atlas Digital de Desastres (2013-2024, FIDE) + IBGE (Censo 2022, PIB 2022).

Saídas:
  dados/base.parquet     uma linha por desastre: identificadores, atributos e o alvo `reconhecido`
  dados/atributos.json   listas de atributos (categóricos, numéricos, grupos) lidas pelos experimentos
  dados/funil.json       quantas linhas cada filtro removeu
  dados/DICIONARIO.md    o contrato da base: cada coluna, sua origem, tipo e cobertura

Uso: uv run python src/preparar.py
"""
import json

import numpy as np
import pandas as pd

from comum import ANO_PIB, ANOS, ATLAS_CSV, BASE, DADOS, IBGE_CENSO, IBGE_PIB

# ---------------------------------------------------------------- colunas do Atlas -> nomes da base
DANOS_HUMANOS = {
    "DH_MORTOS": "dh_mortos", "DH_FERIDOS": "dh_feridos", "DH_ENFERMOS": "dh_enfermos",
    "DH_DESABRIGADOS": "dh_desabrigados", "DH_DESALOJADOS": "dh_desalojados",
    "DH_DESAPARECIDOS": "dh_desaparecidos", "DH_AFETADOS_SECA_ESTIAGEM": "dh_afetados_seca",
    "DH_OUTROS AFETADOS": "dh_outros_afetados", "DH_total_danos_humanos_diretos": "dh_total",
}
DANOS_MATERIAIS = {
    "DM_Uni Habita Danificadas": "dm_hab_danif", "DM_Uni Habita Destruidas": "dm_hab_destr",
    "DM_Uni Habita Valor": "dm_hab_valor",
    "DM_Inst Saúde Danificadas": "dm_saude_danif", "DM_Inst Saúde Destruidas": "dm_saude_destr",
    "DM_Inst Saúde Valor": "dm_saude_valor",
    "DM_Inst Ensino Danificadas": "dm_ensino_danif", "DM_Inst Ensino Destruidas": "dm_ensino_destr",
    "DM_Inst Ensino Valor": "dm_ensino_valor",
    "DM_Inst Serviços Danificadas": "dm_servicos_danif", "DM_Inst Serviços Destruidas": "dm_servicos_destr",
    "DM_Inst Serviços Valor": "dm_servicos_valor",
    "DM_Inst Comuni Danificadas": "dm_comuni_danif", "DM_Inst Comuni Destruidas": "dm_comuni_destr",
    "DM_Inst Comuni Valor": "dm_comuni_valor",
    "DM_Obras de Infra Danificadas": "dm_infra_danif", "DM_Obras de Infra Destruidas": "dm_infra_destr",
    "DM_Obras de Infra Valor": "dm_infra_valor",
    "DM_total_danos_materiais": "dm_total",
}
DANOS_AMBIENTAIS = {
    "DA_Polui/cont da água": "da_agua", "DA_Polui/cont do ar": "da_ar", "DA_Polui/cont do solo": "da_solo",
    "DA_Dimi/exauri hídrico": "da_hidrico", "DA_Incêndi parques/APA's/APP's": "da_incendio",
}
PREJUIZOS_PUBLICOS = {
    "PEPL_Assis_méd e emergên(R$)": "pepl_assist_medica", "PEPL_Abast de água pot(R$)": "pepl_agua",
    "PEPL_sist de esgotos sanit(R$)": "pepl_esgoto", "PEPL_Sis limp e rec lixo (R$)": "pepl_lixo",
    "PEPL_Sis cont pragas (R$)": "pepl_pragas", "PEPL_distrib energia (R$)": "pepl_energia",
    "PEPL_Telecomunicações (R$)": "pepl_telecom", "PEPL_Tran loc/reg/l_curso (R$)": "pepl_transportes",
    "PEPL_Distrib combustíveis(R$)": "pepl_combustiveis", "PEPL_Segurança pública (R$)": "pepl_seguranca",
    "PEPL_Ensino (R$)": "pepl_ensino", "PEPL_total_publico": "pepl_total",
}
PREJUIZOS_PRIVADOS = {
    "PEPR_Agricultura (R$)": "pepr_agricultura", "PEPR_Pecuária (R$)": "pepr_pecuaria",
    "PEPR_Indústria (R$)": "pepr_industria", "PEPR_Comércio (R$)": "pepr_comercio",
    "PEPR_Serviços (R$)": "pepr_servicos", "PEPR_total_privado": "pepr_total", "PE_PLePR": "pe_total",
}

# Faixas dos danos ambientais -> percentual no ponto médio da faixa. A coluna de incêndios mistura a
# escala de população (até 2016, aprox.) com uma escala de área ("ATÉ 40%", "MAIS DE 40%").
# Faixas abertas usam um valor representativo (30% e 50%).
FAIXAS = {
    "DE 0% A 5%": 2.5, "DE 5% A 10%": 7.5, "DE 10% A 20%": 15.0, "MAIS DE 20%": 30.0,
    "ATÉ 40% DE ÁREA AFETADA": 20.0, "MAIS DE 40% DE ÁREA AFETADA": 50.0,
}

CATEGORICOS = ["uf", "regiao", "tipologia", "grupo"]
TEMPO = ["ano", "mes", "dias_ate_registro"]
EXTENSAO = ["n_setores"]
IBGE = ["populacao", "area_km2", "densidade", "pib_per_capita"]
DERIVADOS = ["prejuizo_per_capita", "danos_materiais_per_capita", "afetados_por_mil", "prejuizo_sobre_pib"]


def faixa(valor):
    if pd.isna(valor):
        return np.nan
    texto = str(valor).replace(" DA POPULAÇÃO AFETADA", "").strip()
    return FAIXAS[texto]   # KeyError = faixa nova na fonte: parar e mapear


def ibge(caminho, variavel: str) -> pd.Series:
    linhas = json.loads(caminho.read_text(encoding="utf-8"))[1:]
    s = pd.Series({int(r["D1C"]): r["V"] for r in linhas if r["D2C"] == variavel})
    return pd.to_numeric(s, errors="coerce")   # "-", "..." viram NaN


def main() -> None:
    funil = {}
    bruto = pd.read_csv(ATLAS_CSV, sep=";", encoding="latin-1", low_memory=False)
    funil["atlas_total"] = len(bruto)

    evento = pd.to_datetime(bruto["Data_Evento"], dayfirst=True, errors="raise")
    registro = pd.to_datetime(bruto["Data_Registro"], dayfirst=True, errors="raise")
    bruto = bruto.assign(_evento=evento, _registro=registro)

    df = bruto[evento.dt.year.between(*ANOS)]
    funil["anos_2013_2024"] = len(df)
    tipo_doc = df["Protocolo_S2iD"].str.split("-").str[1]
    df = df[tipo_doc.eq("F")]
    funil["somente_fide"] = len(df)
    df = df[df["descricao_tipologia"].ne("Doenças infecciosas")]
    funil["sem_doencas_infecciosas"] = len(df)

    # mesmo município, mesma data e mesmo Cobrade: fica o registro de maior dano + prejuízo (regra do Atlas)
    df = (df.assign(_peso=df["DM_total_danos_materiais"] + df["PE_PLePR"])
            .sort_values("_peso", ascending=False)
            .drop_duplicates(["Cod_IBGE_Mun", "Data_Evento", "Cod_Cobrade"])
            .sort_values("Protocolo_S2iD"))
    funil["sem_duplicatas"] = len(df)

    base = pd.DataFrame({
        "protocolo": df["Protocolo_S2iD"].to_numpy(),
        "municipio": df["Nome_Municipio"].to_numpy(),
        "cod_ibge": df["Cod_IBGE_Mun"].astype(int).to_numpy(),
        "cobrade": df["Cod_Cobrade"].astype(int).to_numpy(),
        "uf": df["Sigla_UF"].to_numpy(),
        "regiao": df["regiao"].to_numpy(),
        "tipologia": df["descricao_tipologia"].to_numpy(),
        "grupo": df["grupo_de_desastre"].to_numpy(),
        "ano": df["_evento"].dt.year.to_numpy(),
        "mes": df["_evento"].dt.month.to_numpy(),
        "dias_ate_registro": (df["_registro"] - df["_evento"]).dt.days.astype(float).to_numpy(),
    })
    negativos = int((base["dias_ate_registro"] < 0).sum())
    base.loc[base["dias_ate_registro"] < 0, "dias_ate_registro"] = np.nan   # registro antes do evento: erro
    setores = df["Setores Censitários"].astype("string")
    base["n_setores"] = (setores.str.count(",") + 1).astype(float).to_numpy()   # NaN = não informado

    for mapa in (DANOS_HUMANOS, DANOS_MATERIAIS, PREJUIZOS_PUBLICOS, PREJUIZOS_PRIVADOS):
        for origem, nome in mapa.items():
            base[nome] = df[origem].astype(float).to_numpy()
    for origem, nome in DANOS_AMBIENTAIS.items():
        base[nome] = df[origem].map(faixa).to_numpy()

    pop = ibge(IBGE_CENSO, "93")
    area = ibge(IBGE_CENSO, "6318")
    dens = ibge(IBGE_CENSO, "614")
    pib = ibge(IBGE_PIB, "37") * 1000.0   # mil R$ -> R$
    base["populacao"] = base["cod_ibge"].map(pop)
    base["area_km2"] = base["cod_ibge"].map(area)
    base["densidade"] = base["cod_ibge"].map(dens)
    base["pib_per_capita"] = base["cod_ibge"].map(pib / pop)

    base["prejuizo_per_capita"] = base["pe_total"] / base["populacao"]
    base["danos_materiais_per_capita"] = base["dm_total"] / base["populacao"]
    base["afetados_por_mil"] = (base["dh_total"] + base["dh_outros_afetados"]) / base["populacao"] * 1000
    base["prejuizo_sobre_pib"] = base["pe_total"] / (base["pib_per_capita"] * base["populacao"])

    base["reconhecido"] = df["Status"].eq("Reconhecido").astype(int).to_numpy()
    funil["base_final"] = len(base)
    funil["datas_registro_negativas"] = negativos
    funil["municipios"] = int(base["cod_ibge"].nunique())
    funil["sem_ibge"] = int(base["populacao"].isna().sum())

    grupos = {
        "categoricos": CATEGORICOS, "tempo": TEMPO, "extensao": EXTENSAO,
        "danos_humanos": list(DANOS_HUMANOS.values()), "danos_materiais": list(DANOS_MATERIAIS.values()),
        "danos_ambientais": list(DANOS_AMBIENTAIS.values()),
        "prejuizos_publicos": list(PREJUIZOS_PUBLICOS.values()),
        "prejuizos_privados": list(PREJUIZOS_PRIVADOS.values()),
        "ibge": IBGE, "derivados": DERIVADOS,
    }
    numericos = [c for g, cols in grupos.items() if g != "categoricos" for c in cols]
    atributos = {"alvo": "reconhecido", "identificadores": ["protocolo", "municipio", "cod_ibge", "cobrade"],
                 "categoricos": CATEGORICOS, "numericos": numericos, "grupos": grupos}
    assert set(base.columns) == {atributos["alvo"], *atributos["identificadores"], *CATEGORICOS, *numericos}

    DADOS.mkdir(parents=True, exist_ok=True)
    base.to_parquet(BASE, index=False)
    (DADOS / "atributos.json").write_text(json.dumps(atributos, ensure_ascii=False, indent=2), encoding="utf-8")
    (DADOS / "funil.json").write_text(json.dumps(funil, ensure_ascii=False, indent=2), encoding="utf-8")
    escrever_dicionario(base, atributos, funil)
    print(json.dumps(funil, ensure_ascii=False, indent=1))
    print(f"base: {base.shape}, {len(CATEGORICOS)} categóricos + {len(numericos)} numéricos; "
          f"reconhecido = {base['reconhecido'].mean():.3f}")


DESCRICOES = {
    "protocolo": "Protocolo S2iD (UF-F-IBGE-COBRADE-DATA). Identificador; fora dos atributos (a letra do tipo de documento vaza o alvo).",
    "municipio": "Nome do município. Identificador.",
    "cod_ibge": "Código IBGE do município (7 dígitos). Chave da junção com o IBGE; fora dos atributos.",
    "cobrade": "Código Cobrade (tipo detalhado). Fora dos atributos: aninhado em `tipologia` (60 códigos).",
    "uf": "Sigla da UF.", "regiao": "Grande região (determinada pela UF).",
    "tipologia": "Tipologia do desastre (descricao_tipologia do Atlas).",
    "grupo": "Grupo do desastre (determinado pela tipologia).",
    "ano": "Ano do evento.", "mes": "Mês do evento (1-12).",
    "dias_ate_registro": "Dias entre o evento e o registro do protocolo. Valores negativos (erro de digitação) viraram NaN.",
    "n_setores": "Número de setores censitários listados como afetados. NaN = campo vazio no FIDE.",
    "populacao": "População residente, Censo 2022 (SIDRA 4714, v. 93).",
    "area_km2": "Área do município em km², Censo 2022 (SIDRA 4714, v. 6318).",
    "densidade": "Densidade demográfica (hab/km²), Censo 2022 (SIDRA 4714, v. 614).",
    "pib_per_capita": f"PIB municipal {ANO_PIB} a preços correntes (SIDRA 5938, v. 37) / população do Censo 2022, em R$.",
    "prejuizo_per_capita": "pe_total / populacao (R$ por habitante).",
    "danos_materiais_per_capita": "dm_total / populacao (R$ por habitante).",
    "afetados_por_mil": "(dh_total + dh_outros_afetados) / populacao × 1000.",
    "prejuizo_sobre_pib": "pe_total / PIB municipal (fração do PIB).",
    "reconhecido": "ALVO: 1 = reconhecimento federal (SE ou ECP), 0 = só registro.",
}


def escrever_dicionario(base: pd.DataFrame, atributos: dict, funil: dict) -> None:
    origem = {}
    for mapa in (DANOS_HUMANOS, DANOS_MATERIAIS, DANOS_AMBIENTAIS, PREJUIZOS_PUBLICOS, PREJUIZOS_PRIVADOS):
        origem.update({v: k for k, v in mapa.items()})
    grupo_de = {c: g for g, cols in atributos["grupos"].items() for c in cols}
    linhas = [
        "# Dicionário da base (`dados/base.parquet`)", "",
        "Gerado por `src/preparar.py`; não editar. É o contrato da base: os experimentos leem `dados/atributos.json`.", "",
        "## Funil", "", "| etapa | linhas |", "|---|---:|",
        *[f"| {k} | {v:,} |" for k, v in funil.items()], "",
        "Valores monetários do Atlas: R$ corrigidos para dez/2022 (IGP-DI). Danos e prejuízos ausentes vêm como 0 na fonte;",
        "\"não informado\" e \"nenhum\" não se distinguem. Danos ambientais: faixa -> ponto médio em % (ver `FAIXAS`).", "",
        "## Colunas", "", "| coluna | grupo | tipo | % ausente | % > 0 | origem / descrição |", "|---|---|---|---:|---:|---|",
    ]
    for c in base.columns:
        s = base[c]
        tipo = "texto" if s.dtype == object or str(s.dtype).startswith("str") else str(s.dtype)
        positivos = f"{(s > 0).mean() * 100:.1f}" if tipo != "texto" else ""
        papel = ("alvo" if c == atributos["alvo"] else "identificador" if c in atributos["identificadores"]
                 else grupo_de.get(c, "?"))
        desc = DESCRICOES.get(c) or f"Atlas: `{origem[c]}`"
        linhas.append(f"| `{c}` | {papel} | {tipo} | {s.isna().mean() * 100:.1f} | {positivos} | {desc} |")
    (DADOS / "DICIONARIO.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
