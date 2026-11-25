"""Baixa os dados brutos: a base do Atlas Digital de Desastres e duas tabelas do IBGE (SIDRA).

Arquivos que já existem em dados/brutos/ não são baixados de novo.
Uso: uv run python src/baixar.py
"""
import json
import urllib.request

from comum import ANO_PIB, ATLAS_CSV, ATLAS_URL, BRUTOS, IBGE_CENSO, IBGE_PIB, SIDRA

AGENTE = {"User-Agent": "Mozilla/5.0 (projeto academico CIN0208)"}


def baixar(url: str, destino, timeout: int = 600) -> None:
    if destino.exists():
        print(f"já existe: {destino.name}")
        return
    print(f"baixando {url}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=timeout) as r:
        dados = r.read()
    destino.write_bytes(dados)
    print(f"  {len(dados):,} bytes -> {destino.name}")


def main() -> None:
    BRUTOS.mkdir(parents=True, exist_ok=True)
    baixar(ATLAS_URL, ATLAS_CSV)
    # n6/all = todos os municípios; v/93,6318,614 = população residente, área (km²), densidade
    baixar(f"{SIDRA}/t/4714/n6/all/v/93,6318,614/p/all", IBGE_CENSO)
    # v/37 = PIB a preços correntes (mil R$)
    baixar(f"{SIDRA}/t/5938/n6/all/v/37/p/{ANO_PIB}", IBGE_PIB)
    for arq in (IBGE_CENSO, IBGE_PIB):
        linhas = json.loads(arq.read_text(encoding="utf-8"))
        print(f"{arq.name}: {len(linhas) - 1:,} valores")


if __name__ == "__main__":
    main()
