"""Generate synthetic source glyphs for M27 in a PDF-owning process."""

from io import BytesIO
from pathlib import Path
import re
import sys

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
import pymupdf


ORDER = (".notdef", "f", "i", "l", "s", "t", "triple", "collision", "lonely", "contextual", "flagged")


def font_bytes(*, alternate=False):
    font = FontBuilder(1000, isTTF=True)
    font.setupGlyphOrder(ORDER)
    font.setupCharacterMap({ord(ch): ch for ch in "filst"})
    outlines = {}
    for gid, name in enumerate(ORDER):
        pen = TTGlyphPen(None)
        pen.moveTo((0, 0))
        pen.lineTo((80 + 10*gid, 0))
        pen.lineTo((80 + 10*gid, 500))
        pen.lineTo((0, 500))
        pen.closePath()
        outlines[name] = pen.glyph()
    font.setupGlyf(outlines)
    font.setupHorizontalMetrics({name: (500, 0) for name in ORDER})
    font.setupHorizontalHeader(ascent=800, descent=-200)
    # Both resources deliberately have the same font names but different programs.
    font.setupNameTable({"familyName": "M27Fixture", "styleName": "Regular", "uniqueFontIdentifier": "M27Fixture",
                         "psName": "M27Fixture-Regular", "fullName": "M27Fixture Regular"})
    font.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    font.setupPost(keepGlyphNames=False)
    triple = "sub f l by triple;" if alternate else "sub f f i by triple;"
    addOpenTypeFeaturesFromString(font.font, """
        languagesystem DFLT dflt;
        lookup Extended useExtension { """ + triple + """ } Extended;
        lookup SingleForm { sub f by contextual; } SingleForm;
        lookup Flagged { lookupflag IgnoreMarks; sub f t by flagged; } Flagged;
        feature liga {
          lookup Extended;
          lookup Flagged;
          sub f l by collision;
          sub s t by collision;
          sub f' lookup SingleForm i;
        } liga;
    """)
    output = BytesIO()
    font.save(output)
    return output.getvalue()


def _attach_font(doc, page, name, alternate=False):
    xref = page.insert_font(fontname=name, fontbuffer=font_bytes(alternate=alternate))
    [child] = map(int, re.findall(r"(\d+)\s+0\s+R", doc.xref_get_key(xref, "DescendantFonts")[1]))
    glyph_map = doc.get_new_xref()
    doc.update_object(glyph_map, "<<>>")
    table = bytearray(2*0x308)
    for code, gid in ((0x300, 6), (0x301, 7), (0x302, 8), (0x303, 9), (0x304, 2),
                      (0x305, 3), (0x306, 10), (0x307, 5)):
        table[2*code:2*code+2] = gid.to_bytes(2, "big")
    doc.update_stream(glyph_map, table)
    doc.xref_set_key(child, "CIDToGIDMap", f"{glyph_map} 0 R")
    _, ref = doc.xref_get_key(xref, "ToUnicode")
    doc.update_stream(int(ref.split()[0]), b"""
/CIDInit /ProcSet findresource begin 12 dict begin begincmap
/CMapName /Probe def /CMapType 2 def
1 begincodespacerange <0000> <FFFF> endcodespacerange
3 beginbfchar <0304> <0069> <0305> <006C> <0307> <F0B7> endbfchar
endcmap CMapName currentdict /CMap defineresource pop end end
""")


def make_pdf(path: Path) -> None:
    with pymupdf.open() as doc:
        page = doc.new_page()
        _attach_font(doc, page, "FixtureA")
        _attach_font(doc, page, "FixtureB", alternate=True)
        content = doc.get_new_xref()
        doc.update_object(content, "<<>>")
        doc.update_stream(content, b"""
BT /FixtureA 20 Tf 1 0 0 1 70 710 Tm [<0300> -50 <0301030203030304>] TJ
0 -32 Td <0303030503060307> Tj /FixtureB 20 Tf 0 -32 Td <0300> Tj ET
""")
        page.set_contents(content)
        doc.save(path)


if __name__ == "__main__":
    make_pdf(Path(sys.argv[1]))
