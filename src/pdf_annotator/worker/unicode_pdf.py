"""Bounded PDF evidence for the Unicode resolver, on the PDF owner's thread."""

from dataclasses import dataclass
import re
from zlib import decompressobj

from pypdf.generic import ByteStringObject, ContentStream, TextStringObject

from .save_validation import Ref, _parse

MAX_FONT = 8 * 1024 * 1024
MAX_CONTENT = 2 * 1024 * 1024
MAX_CMAP = 512 * 1024
MAX_PAGE_GLYPHS = 50_000
MAX_FONT_OBJECTS = 128
REF = re.compile(r"(\d+) (\d+) R")
HEX = rb"<([\da-fA-F]+)>"
CMAP_BLOCK = re.compile(rb"(\d+)\s+begin(bfchar|bfrange)\b(.*?)end\2\b", re.S)
CMAP_ENTRY = {
    b"bfchar": re.compile(HEX + rb"\s*" + HEX + rb"\s*"),
    b"bfrange": re.compile(HEX + rb"\s*" + HEX + rb"\s*(?:" + HEX +
                           rb"|\[\s*((?:<[\da-fA-F]+>\s*)*)\])\s*"),
}


class UnsupportedUnicodeEvidence(ValueError):
    pass


def bounded_stream(doc, xref: int, limit: int) -> bytes:
    declared_type, declared = doc.xref_get_key(xref, "Length")
    if declared_type != "int" or not 0 <= int(declared) <= limit:
        raise UnsupportedUnicodeEvidence("stream_size")
    kind, filter_name = doc.xref_get_key(xref, "Filter")
    if kind != "null" and (filter_name != "/FlateDecode" or doc.xref_get_key(xref, "DecodeParms")[0] != "null"):
        raise UnsupportedUnicodeEvidence("stream_filter")
    raw = doc.xref_stream_raw(xref)
    if raw is None or len(raw) != int(declared):
        raise UnsupportedUnicodeEvidence("stream_length_mismatch")
    if kind == "null":
        return raw
    decoder = decompressobj()
    data = decoder.decompress(raw, limit + 1)
    if len(data) > limit or not decoder.eof or decoder.unused_data:
        raise UnsupportedUnicodeEvidence("decoded_stream_limit")
    return data


def unicode_map(data: bytes) -> dict[int, frozenset[str]]:
    stripped = re.sub(rb"%[^\r\n]*", b"", data)
    blocks = list(CMAP_BLOCK.finditer(stripped))
    if (b"usecmap" in stripped or stripped.count(b"beginbfchar") + stripped.count(b"beginbfrange") != len(blocks)):
        raise UnsupportedUnicodeEvidence("unsupported_to_unicode")
    result: dict[int, set[str]] = {}
    total = 0
    for block in blocks:
        count, kind, body = block.groups()
        pattern = CMAP_ENTRY[kind]
        rows = list(pattern.finditer(body))
        if len(rows) != int(count) or pattern.sub(b"", body).strip():
            raise UnsupportedUnicodeEvidence("invalid_to_unicode")
        for row in rows:
            first = int(row[1], 16)
            if len(row[1]) != 4 or kind == b"bfrange" and len(row[2]) != 4:
                raise UnsupportedUnicodeEvidence("to_unicode_code_width")
            if kind == b"bfchar":
                destinations = [row[2]]
            else:
                count = int(row[2], 16) - first + 1
                if not 0 < count <= 65536 - total:
                    raise UnsupportedUnicodeEvidence("to_unicode_entry_limit")
                if row[3]:
                    value, width = int(row[3], 16), len(row[3])
                    if width > 64 or value + count > 1 << (width * 4):
                        raise UnsupportedUnicodeEvidence("to_unicode_destination")
                    destinations = [f"{value+i:0{width}x}".encode() for i in range(count)]
                else:
                    destinations = re.findall(HEX, row[4])
                    if len(destinations) != count:
                        raise UnsupportedUnicodeEvidence("to_unicode_range")
            total += len(destinations)
            if total > 65536:
                raise UnsupportedUnicodeEvidence("to_unicode_entry_limit")
            for i, dest in enumerate(destinations):
                if len(dest) > 64:
                    raise UnsupportedUnicodeEvidence("to_unicode_destination")
                reading = bytes.fromhex(dest.decode("ascii")).decode("utf-16-be")
                result.setdefault(first+i, set()).add(reading)
    return {k: frozenset(v) for k, v in result.items()}


@dataclass(frozen=True, slots=True)
class PdfFont:
    xref: int
    generation: int
    base: str
    program_xref: int
    gid_map: bytes | None
    unicode: dict[int, frozenset[str]]

    def gid(self, cid: int) -> int:
        if self.gid_map is None:
            return cid
        index = 2 * cid
        return int.from_bytes(self.gid_map[index:index+2], "big") if index+2 <= len(self.gid_map) else 0


def _object(doc, obj):
    if not isinstance(obj, Ref):
        return obj
    definition = doc.xref_object(obj.number)
    if len(definition) > 128 * 1024:
        raise UnsupportedUnicodeEvidence("font_dictionary_limit")
    return _parse(definition)


def pdf_font(doc, xref: int, generation: int, base: str) -> PdfFont:
    if (doc.xref_get_key(xref, "Subtype")[1] != "/Type0" or doc.xref_get_key(xref, "Encoding")[1] != "/Identity-H"
            or doc.xref_get_key(xref, "DescendantFonts")[0] != "array"):
        raise UnsupportedUnicodeEvidence("font_encoding")
    descendants = _parse(doc.xref_get_key(xref, "DescendantFonts")[1])
    if len(descendants) != 1:
        raise UnsupportedUnicodeEvidence("font_descendant_count")
    descendant = _object(doc, descendants[0])
    if not isinstance(descendant, dict) or descendant.get("/Subtype") != "/CIDFontType2":
        raise UnsupportedUnicodeEvidence("font_descendant_type")
    mapping = descendant.get("/CIDToGIDMap", "/Identity")
    gid_map = None
    if mapping != "/Identity":
        if not isinstance(mapping, Ref):
            raise UnsupportedUnicodeEvidence("invalid_cid_to_gid")
        gid_map = bounded_stream(doc, mapping.number, 131072)
        if len(gid_map) % 2:
            raise UnsupportedUnicodeEvidence("invalid_cid_to_gid")
    descriptor = _object(doc, descendant.get("/FontDescriptor"))
    program = descriptor.get("/FontFile2") if isinstance(descriptor, dict) else None
    kind, to_unicode = doc.xref_get_key(xref, "ToUnicode")
    if kind == "null":
        explicit = {}
    elif kind == "xref" and (match := REF.fullmatch(to_unicode)):
        if doc.xref_get_key(int(match[1]), "UseCMap")[0] != "null":
            raise UnsupportedUnicodeEvidence("inherited_to_unicode")
        explicit = unicode_map(bounded_stream(doc, int(match[1]), MAX_CMAP))
    else:
        raise UnsupportedUnicodeEvidence("invalid_to_unicode")
    return PdfFont(xref, generation, base, program.number if isinstance(program, Ref) else 0, gid_map, explicit)


@dataclass(frozen=True, slots=True)
class PaintedGlyph:
    font: PdfFont
    resource: str
    code: int
    gid: int
    operator: int
    byte_offset: int


def _resource_owner(page) -> int:
    doc = page.parent
    xref = page.xref
    for _ in range(32):
        if doc.xref_get_key(xref, "Resources")[0] != "null":
            return xref
        kind, parent = doc.xref_get_key(xref, "Parent")
        match = REF.fullmatch(parent) if kind == "xref" else None
        if match is None:
            break
        xref = int(match[1])
    raise UnsupportedUnicodeEvidence("unbound_resources")


def painted_glyphs(page, fonts: dict[tuple[int, int], PdfFont | None]) -> list[PaintedGlyph]:
    doc = page.parent
    owner = _resource_owner(page)
    streams = []
    remaining = MAX_CONTENT
    contents = page.get_contents()
    if len(contents) > 64:
        raise UnsupportedUnicodeEvidence("content_count_limit")
    for xref in contents:
        content = bounded_stream(doc, xref, remaining)
        streams.append(content)
        remaining -= len(content)
    # Reuse pypdf's operator tokenizer on bounded bytes. The owning MuPDF
    # document resolves all indirect references and effective resources.
    stream = ContentStream(None, None)
    stream.set_data(b"\n".join(streams))
    resources = {name: (xref, base) for xref, _, _, base, name, _, parent in page.get_fonts(full=True) if not parent}
    found: list[PaintedGlyph] = []
    state: tuple[str, PdfFont] | None = None
    stack = []
    bound_resources = {}
    for index, (args, operator) in enumerate(stream.operations):
        if operator == b"q":
            if len(stack) >= 64:
                raise UnsupportedUnicodeEvidence("graphics_state_limit")
            stack.append(state)
        elif operator == b"Q":
            state = stack.pop()
        elif operator == b"Tf":
            resource = str(args[0])
            if resource in bound_resources:
                state = (resource, bound_resources[resource])
                continue
            name = resource[1:]
            xref, base = resources[name]
            kind, ref = doc.xref_get_key(owner, f"Resources/Font/{name}")
            match = REF.fullmatch(ref) if kind == "xref" else None
            if match is None or xref != int(match[1]):
                raise UnsupportedUnicodeEvidence("unbound_font_resource")
            key = (xref, int(match[2]))
            if key not in fonts:
                if len(fonts) >= MAX_FONT_OBJECTS:
                    raise UnsupportedUnicodeEvidence("snapshot_font_limit")
                fonts[key] = None  # Cache unsupported fonts too.
                fonts[key] = pdf_font(doc, *key, base)
            font = fonts[key]
            if font is None:
                raise UnsupportedUnicodeEvidence("unsupported_font")
            bound_resources[resource] = font
            state = resource, font
        elif operator == b"Do":
            if doc.xref_get_key(owner, f"Resources/XObject/{str(args[0])[1:]}/Subtype")[1] != "/Image":
                raise UnsupportedUnicodeEvidence("unsupported_xobject")
        elif operator == b"gs":
            if doc.xref_get_key(owner, f"Resources/ExtGState/{str(args[0])[1:]}/Font")[0] != "null":
                raise UnsupportedUnicodeEvidence("unsupported_graphics_font")
        elif operator == b"BDC":
            props = args[1]
            if isinstance(props, dict):
                has_actual_text = "/ActualText" in props
            else:
                has_actual_text = doc.xref_get_key(owner, f"Resources/Properties/{str(props)[1:]}/ActualText")[0] != "null"
            if has_actual_text:
                raise UnsupportedUnicodeEvidence("unsupported_actual_text")
        elif operator in (b"Tj", b"TJ", b"'", b'"'):
            if state is None:
                raise UnsupportedUnicodeEvidence("missing_text_font")
            resource, font = state
            byte_offset = 0
            for value in args[0] if operator == b"TJ" else args[-1:]:
                if not isinstance(value, (TextStringObject, ByteStringObject)):
                    continue
                raw = value.original_bytes if isinstance(value, TextStringObject) else bytes(value)
                if len(raw) % 2 or len(found) + len(raw)//2 > MAX_PAGE_GLYPHS:
                    raise UnsupportedUnicodeEvidence("invalid_text_string")
                for i in range(0, len(raw), 2):
                    code = raw[i]*256 + raw[i+1]
                    found.append(PaintedGlyph(font, resource, code, font.gid(code), index, byte_offset+i))
                byte_offset += len(raw)
    if stack:
        raise UnsupportedUnicodeEvidence("unbalanced_graphics_state")
    return found
