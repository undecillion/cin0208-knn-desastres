"""Caminhos e constantes compartilhados pelos scripts do projeto."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "dados"
BRUTOS = DADOS / "brutos"
BASE = DADOS / "base.parquet"
RESULTADOS = RAIZ / "resultados"
EXPERIMENTOS = RESULTADOS / "experimentos"
EDA = RESULTADOS / "eda"

ATLAS_URL = "https://atlasdigital.mdr.gov.br/arquivos/2026/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv"
ATLAS_CSV = BRUTOS / "BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv"

# API SIDRA do IBGE (sem login). Tabela 4714: Censo 2022 (população, área, densidade);
# tabela 5938: PIB dos municípios a preços correntes (mil R$).
SIDRA = "https://apisidra.ibge.gov.br/values"
IBGE_CENSO = BRUTOS / "ibge_censo2022_t4714.json"
IBGE_PIB = BRUTOS / "ibge_pib_municipios_t5938.json"
ANO_PIB = 2022   # mesmo ano-base dos valores corrigidos do Atlas (dez/2022)

ANOS = (2013, 2024)   # 2013: início do FIDE no S2iD; 2025 ainda tem decisões pendentes
SEMENTE = 42
N_FOLDS = 10
