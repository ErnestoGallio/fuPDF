"""M24 bridge and current body-paragraph review projection; no PDF imports."""

from .document_ir import Block, BlockKind, DocumentIR, Evidence, PhysicalPage
from .structured_text import PageText
from .text_batching import (
    DEFAULT_BATCH_CHARACTERS, Reconstruction, TextBatch, audit_reconstruction,
    build_batches, reconstruct_paragraphs,
)


def from_m24(document_id: str, pages: tuple[PageText, ...],
             reconstruction: Reconstruction | None = None) -> DocumentIR:
    result = reconstruction if reconstruction is not None else reconstruct_paragraphs(pages)
    anomalies = audit_reconstruction(pages, result)
    if anomalies:
        raise ValueError("Invalid M24 mapping: " + "; ".join(anomalies))
    blocks = tuple(Block(f"{document_id}:paragraph:{p.id}", BlockKind.PARAGRAPH,
                         p, classification=Evidence.DETERMINISTIC) for p in result.paragraphs)
    return DocumentIR(document_id, tuple(PhysicalPage(p.page, len(p.text)) for p in pages),
                      blocks, tuple(b.id for b in blocks), omitted_whitespace=result.omitted_whitespace)


def review_batches(document: DocumentIR,
                   threshold: int = DEFAULT_BATCH_CHARACTERS) -> tuple[TextBatch, ...]:
    """M25.1 projection: body paragraphs only; notes await M25.3.

    Refuse unsupported textual block kinds instead of silently losing them.
    Structural containers without text can be passed through the logical order.
    """
    blocks = {b.id: b for b in document.blocks}
    paragraphs = []
    for item in document.reading_order:
        block = blocks[item]
        if block.content is not None:
            if block.kind != BlockKind.PARAGRAPH:
                raise ValueError("Review projection currently supports only body paragraphs")
            paragraphs.append(block.content)
    return build_batches(tuple(paragraphs), threshold)
