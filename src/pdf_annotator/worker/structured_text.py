"""Native page text extraction on the existing PDF owner's main thread."""

from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..domain.normalization_ledger import NormalizationLedger
    from ..domain.projected_boundaries import NativeM24Context

from ..domain.structured_text import (ExtractionIdentity, PageText, MAX_PAGE_JSON_BYTES,
                                      canonical_json, integer, normalize_page_text)
from .review_localization_text import EXTRACTION_FLAGS, base_textpage
from .review_snapshot import ReviewError
from .text_service import MAX_PATHOLOGICAL_PAGE_CHARACTERS, WorkerTextService
from .paragraph_evidence import text_break_offsets


def extract_page(document, page_index: int, *, ledger: "NormalizationLedger | None" = None,
                 capture: "list[NativeM24Context] | None" = None) -> PageText:
    integer(page_index)
    if page_index >= document.page_count:
        raise ValueError("Page outside document")
    page = document.load_page(page_index)
    textpage = base_textpage(page, EXTRACTION_FLAGS)
    # base_textpage is a content-only device result; bind it for Page.get_text.
    textpage.parent = page
    text = page.get_text("text", textpage=textpage, sort=False)
    if len(text) > MAX_PATHOLOGICAL_PAGE_CHARACTERS:
        raise ReviewError("TEXT_PAGE_TOO_LARGE", "Pagina troppo grande per l’esportazione testuale.")
    trace = None
    if ledger is None and capture is None:
        paragraphs, protected = text_break_offsets(textpage, text)
    else:
        from ..domain.normalization_ledger import NativeTextSource
        binding = []
        paragraphs, protected = text_break_offsets(textpage, text, binding=binding)
        # Explicitly verify the native source contract shared with M25.2b.1;
        # the same PDF engine alone is not evidence of equal offset domains.
        exact = text == textpage.extractText(sort=False)
        source = NativeTextSource(page_index+1,text,tuple(binding),
            layout_warning="native_line_binding_unavailable" if text and not binding else None) if exact else None
        if capture is not None:
            from ..domain.projected_boundaries import NativeM24Context
            if source is None or source.layout_warning:
                raise ValueError("Native M24 context cannot be bound exactly")
            capture.append(NativeM24Context(source,paragraphs,protected))
        if ledger is not None:
            trace = ledger.page_trace(page_index+1,text,native=source,unresolved="native_text_contract_mismatch")
    return PageText(page_index + 1, normalize_page_text(text, paragraph_breaks=paragraphs,
                                                     protected_breaks=protected,trace=trace))


def export_page(service: WorkerTextService, revision: int, payload: dict) -> dict:
    if set(payload) != {"workspace", "page_index", "revision"} or type(payload["revision"]) is not int:
        raise ReviewError("TEXT_INVALID_REQUEST", "Richiesta di estrazione non valida.")
    if payload["revision"] != revision:
        raise ReviewError("TEXT_STALE", "Documento modificato durante l’estrazione. Ripeti l’esportazione.")
    try:
        identity = ExtractionIdentity(service.document_id, service.generation, revision)
        page = extract_page(service.document, payload["page_index"])
        data = canonical_json(page.to_payload()).encode("utf-8")
        if len(data) > MAX_PAGE_JSON_BYTES:
            raise ReviewError("TEXT_PAGE_TOO_LARGE", "Pagina troppo grande per l’esportazione testuale.")
        path = Path(payload["workspace"]) / f"structured-page-{uuid4().hex}.json"
        path.write_bytes(data)
        return {"path": str(path), "size_bytes": len(data), "sha256": sha256(data).hexdigest(),
                "page_number": page.page, "identity": asdict(identity)}
    except (ValueError, OSError, RuntimeError) as exc:
        raise ReviewError("TEXT_EXTRACTION_FAILED", "Estrazione del testo non riuscita.") from exc
