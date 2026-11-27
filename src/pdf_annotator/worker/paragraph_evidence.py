"""Map transient native-layout evidence onto existing plain-text newlines."""

from statistics import median
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..domain.normalization_ledger import NativeLineOrigin

from ..domain.paragraph_breaks import LineEvidence, classify_breaks, reliable


def text_break_offsets(textpage, native_text: str, *, binding: "list[NativeLineOrigin] | None" = None
                       ) -> tuple[frozenset[int], frozenset[int]]:
    """Return paragraph LF and boundaries unsafe for ordinary space joining."""
    words = {(word[5], word[6]): word for word in textpage.extractWORDS() if word[7] == 0}
    evidence = []
    parts = []
    cursor = 0
    if binding:
        raise ValueError("Native line binding must initially be empty")
    for block_index, block in enumerate(textpage.extractDICT(sort=False)["blocks"]):
        if block.get("type") != 0:
            continue
        for line_index, line in enumerate(block["lines"]):
            text = "".join(span["text"] for span in line["spans"])
            end = cursor + len(text)
            if binding is not None:
                from ..domain.normalization_ledger import NativeLineOrigin
                binding.append(NativeLineOrigin(block.get("number",block_index),line_index,cursor,end))
            parts.append(text + "\n")
            sizes = [span["size"] for span in line["spans"] if span["text"].strip()]
            size = median(sizes) if sizes else 0
            word = words.get((block.get("number", block_index), line_index))
            first = word[2] - word[0] if word and text.lstrip().startswith(word[4]) else None
            direction = line.get("dir", (1, 0))
            x0, y0, x1, y1 = line["bbox"]
            evidence.append(LineEvidence(end, block_index, x0, x1, y0, y1, size, text, first,
                                         direction[0] > .99 and abs(direction[1]) < .05 and not line.get("wmode")))
            cursor = end + 1
    # A mismatch cannot safely locate the line breaks: keep native text intact
    # and fall back to the previous M24 flattening, never search/reorder it.
    if "".join(parts) != native_text:
        if binding is not None:
            binding.clear()
        # No exact geometry binding: retain the previous flattening everywhere.
        return frozenset(), frozenset(i for i, char in enumerate(native_text) if char == "\n")
    # Empty layout rows guard their own neighbours, not otherwise ordinary
    # prose in the same native block (e.g. blank rows around a heading).
    protected_blocks = {line.block for line in evidence if line.text.strip() and not reliable(line)}
    protected = set()
    for index, current in enumerate(evidence):
        following = evidence[index + 1] if index + 1 < len(evidence) else None
        if (current.block in protected_blocks or not reliable(current)
                or following is not None and (
                    following.block in protected_blocks or not reliable(following)
                    or following.top - current.top <= .5 * max(current.size, following.size))):
            protected.add(current.end)
    return classify_breaks(evidence), frozenset(protected)


def paragraph_offsets(textpage, native_text: str) -> frozenset[int]:
    return text_break_offsets(textpage, native_text)[0]
