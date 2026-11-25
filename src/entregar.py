"""Monta entrega/: o ZIP único para o SIGAA, com o relatório e os slides em PDF.

O código e os dados ficam no repositório do GitHub, citado na primeira página do relatório.
Uso: uv run python src/entregar.py   (depois de compilar o relatório e os slides)
"""
import zipfile

from comum import RAIZ

ENTREGA = RAIZ / "entrega"
NOME = "CIN0208_Yano_Vasconcelos"
PDFS = {RAIZ / "relatorio" / "relatorio.pdf": f"Relatorio_{NOME}.pdf",
        RAIZ / "apresentacao" / "apresentacao.pdf": f"Apresentacao_{NOME}.pdf"}


def main() -> None:
    ENTREGA.mkdir(exist_ok=True)
    destino = ENTREGA / f"Entrega_{NOME}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for origem, nome in PDFS.items():
            assert origem.exists() and origem.stat().st_size > 50_000, f"compile antes (ou espere a compilação): {origem}"
            z.write(origem, nome)
            print(f"{nome} ({origem.stat().st_size / 1e6:.1f} MB)")
    print(f"-> {destino.relative_to(RAIZ)} ({destino.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
