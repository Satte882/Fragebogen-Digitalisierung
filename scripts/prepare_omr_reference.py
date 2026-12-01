"""Render the privately supplied blank PDF as the local OMR reference."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Path to the one-page, blank private form")
    args = parser.parse_args()
    try:
        import pymupdf
    except ImportError as exc:
        raise SystemExit("Für diesen einmaligen Schritt fehlt PyMuPDF: python -m pip install pymupdf") from exc
    output = Path("local-data/omr-original-reference.png")
    if output.exists():
        raise SystemExit("Referenz existiert bereits; vorhandene Datei vor einer Neuerstellung selbst prüfen.")
    document = pymupdf.open(str(args.pdf))
    if len(document) != 1:
        raise SystemExit("Die Vorlage muss genau eine Seite enthalten.")
    image = document[0].get_pixmap(matrix=pymupdf.Matrix(2, 2))
    if (image.width, image.height) != (1191, 1684):
        raise SystemExit("Die Vorlage hat nicht das erwartete Format; keine Referenz erstellt.")
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(str(output))
    print(f"Lokale Referenz gespeichert: {output}")


if __name__ == "__main__":
    main()
