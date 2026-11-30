"""A reproducible, labelled and illustrated PDF for the desktop grid."""

from pathlib import Path
import sys

import pymupdf


def make(path: Path, count: int, feature: str = "") -> None:
    chapters = ("Carte e orientamento", "Paesaggi e territorio", "Leggere i dati")
    ink = (.13, .24, .35)
    colors = ((.08, .43, .48), (.24, .42, .29), (.24, .37, .62))
    with pymupdf.open() as doc:
        for index in range(count):
            chapter = index // 14 % len(chapters)
            accent = colors[chapter]
            width, height = (585, 490) if index % 7 == 2 else (485, 645)
            page = doc.new_page(width=width, height=height)
            page.draw_rect(pymupdf.Rect(26, 25, width - 26, 95), color=None, fill=accent)
            page.insert_text((42, 52), f"ATLANTE  /  UNITÀ {chapter + 1}", fontsize=11, color=(1, 1, 1))
            page.insert_text((42, 78), chapters[chapter], fontsize=20, color=(1, 1, 1))
            page.insert_text((42, 123), ("Coordinate e scala", "Le forme del rilievo", "Tabelle e confronti")[index % 3],
                             fontname="hebo", fontsize=17, color=ink)
            page.insert_textbox(pymupdf.Rect(42, 140, width - 40, 195),
                                "Osserva la carta e confronta gli elementi della legenda. "
                                "Individua le relazioni tra i dati e descrivi che cosa cambia.",
                                fontsize=12, color=ink)
            for line in range(3):
                top = 205 + line * 24
                page.draw_rect(pymupdf.Rect(42, top - 10, 50, top - 2), color=None, fill=accent)
                page.insert_text((60, top), ("Leggi il titolo e la scala", "Annota i dati principali",
                                             "Verifica le conclusioni")[line], fontsize=12, color=ink)
            page.draw_rect(pymupdf.Rect(42, 283, width - 42, 382), color=accent, fill=(.92, .96, .96))
            for bar in range(5):
                x = 66 + bar * 55
                h = 22 + (index * 13 + bar * 17) % 64
                page.draw_rect(pymupdf.Rect(x, 365 - h, x + 27, 365), color=None, fill=accent)
            page.insert_text((42, 410), "Esercizio di lettura e interpretazione", fontsize=11, color=ink)
            page.insert_text((width - 64, height - 28), str(index + 1), fontsize=11, color=ink)
            if index % 4 == 0:
                page.add_highlight_annot(page.search_for("elementi della legenda"))
        doc.set_page_labels([{"startpage": 0, "prefix": "A-", "style": "D", "firstpagenum": 101}])
        doc.set_metadata({"title": "Atlante · Esercizi di lettura del territorio"})
        if feature == "tagged":
            doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", "<< /Type /StructTreeRoot >>")
        doc.save(path)


if __name__ == "__main__":
    path, total, *extra = sys.argv[1:]
    make(Path(path), int(total), *extra)
