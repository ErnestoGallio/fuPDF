# fuPDF · M34.1a Correzione della fixture di polling

## Suite completa comunicata dall’utente

| Esito | Risultato |
| --- | --- |
| Test superati | 1701 |
| Test falliti | 1 |
| Skip storico previsto | 1 |
| Durata | 1193,92 secondi |

Il fallimento riguardava `tests/test_document_lifecycle.py::test_active_session_ticked_first_with_bounded_background_fairness`. La riproduzione isolata ha restituito lo stesso `AttributeError` su `session.deriving` in [`document_manager.py`](src/pdf_annotator/app/document_manager.py#L557).

## Correzione

Il commit M32 `95f8df6` ha introdotto il controllo di `session.deriving` nel polling delle sessioni pronte. Il modello [`DocumentSession`](src/pdf_annotator/app/document_session.py#L83) inizializza il campo a `False`. La fixture di [`test_document_lifecycle.py`](tests/test_document_lifecycle.py#L81) usa sessioni simulate e ora imposta lo stesso valore.

Restano le asserzioni originali relative al limite di otto sessioni per ciclo, alla precedenza della sessione attiva e alla copertura di tutte le sessioni nei due cicli. Il censimento delle sostituzioni di sessione e dei test che invocano direttamente il polling ha individuato una sola fixture analoga interessata. La correzione è circoscritta al test.

## Validazione mirata

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.venv/Scripts/python.exe -m pytest -q tests/test_document_lifecycle.py::test_active_session_ticked_first_with_bounded_background_fairness
.venv/Scripts/python.exe -m pytest -q tests/test_document_lifecycle.py tests/test_derived_documents.py::test_stale_revision_targeted_delivery_and_cancellation tests/test_derivation_ui.py::test_split_and_extract_through_dialog_preserve_unsaved_ink
```

Il test isolato è passato dopo la correzione. La verifica copre la priorità della sessione attiva e l’equità del polling di AT-PERF-10. La prima esecuzione del gruppo mirato nel sandbox ha restituito 30 passati e 1 fallito. Il test di deduplicazione si è fermato su `os.link` con `WinError 5`, prima di esercitare l’apertura dei documenti.

Lo stesso gruppo, rieseguito fuori dal sandbox, ha restituito **31 test passati in 28,64 secondi**, incluso il test con hard link. `git diff --check` passato. Indice Git vuoto.

## Collaudo manuale M33.3

**PASS**, confermato dall’utente per la schermata iniziale. Vedere il [report M33.3](M33_3_REPORT.md) per le verifiche tecniche e le catture della milestone.
