# fuPDF · M33.3 Schermata iniziale

M33.2 è consolidata nel commit locale `46cc888` del branch `codex/m31-1-multimodal-localization`. Il collaudo manuale delle nuove icone, confermato dall’utente, è registrato nella [roadmap](ROADMAP.md), in AT-M33.2-01 e nel [report M33.2](M33_2_REPORT.md).

## Implementato

- La schermata compare nello spazio sotto la barra superiore quando mancano schede. Mostra il logo ufficiale dall’ICO distribuito, «Apri un PDF», l’indicazione per il trascinamento, il pulsante blu con icona a cartella, Ctrl+O e la versione nel piè di pagina. La superficie usa il fondo uniforme `#1F232A`.
- Il pulsante richiama la stessa azione Qt del menu File e di Ctrl+O. Il trascinamento inoltra i percorsi dei PDF locali a `open_paths` con azione di copia. Il normale gestore documenti decide validità, deduplicazione, apertura concorrente ed errori. [Drag and drop in Qt](https://doc.qt.io/qtforpython-6/overviews/qtgui-dnd.html)
- Il primo documento aperto nasconde la schermata. La chiusura dell’ultima scheda la ripristina. In caso di annullamento o errore senza altre schede, il pulsante resta accessibile e l’eventuale errore compare nella barra di stato.
- La versione deriva da `pyproject.toml` in sorgente e nella configurazione del pacchetto Windows. Per l’installazione Python, la versione è disponibile anche nei metadati della distribuzione. [Metadati della distribuzione Python](https://docs.python.org/3.14/library/importlib.metadata.html)

## File modificati

- [`welcome_panel.py`](src/pdf_annotator/app/welcome_panel.py), [`main_window.py`](src/pdf_annotator/app/main_window.py) e [`ui_chrome.py`](src/pdf_annotator/app/ui_chrome.py) aggiungono la schermata vuota, la visibilità e il comando di apertura.
- [`branding.py`](src/pdf_annotator/app/branding.py) e [`fupdf.spec`](packaging/windows/fupdf.spec) collegano la versione alla configurazione già usata per il pacchetto.
- [`test_welcome_panel_m33_3.py`](tests/test_welcome_panel_m33_3.py), [`test_document_chrome_m17a2.py`](tests/test_document_chrome_m17a2.py) e [`test_packaging_resources.py`](tests/test_packaging_resources.py) coprono i percorsi di apertura, il ridimensionamento, la superficie e la provenienza della versione.

## Screenshot

Catture Qt con backend Windows. La configurazione Windows era al 125%. I fattori Qt 0,8, 1 e 1,2 hanno prodotto rispettivamente DPR 1, 1,25 e 1,5. Le dimensioni in tabella sono logiche.

| Scala | 530 × 350 | 760 × 460 | 1040 × 690 |
| --- | --- | --- | --- |
| 100% | [PNG](M33_3_screenshots/100-530x350.png) | [PNG](M33_3_screenshots/100-760x460.png) | [PNG](M33_3_screenshots/100-1040x690.png) |
| 125% | [PNG](M33_3_screenshots/125-530x350.png) | [PNG](M33_3_screenshots/125-760x460.png) | [PNG](M33_3_screenshots/125-1040x690.png) |
| 150% | [PNG](M33_3_screenshots/150-530x350.png) | [PNG](M33_3_screenshots/150-760x460.png) | [PNG](M33_3_screenshots/150-1040x690.png) |

Con un PDF sintetico aperto a 1040 × 690 px logici e DPR 1,25, la cattura dell’intera finestra coincide pixel per pixel con quella ottenuta prima delle modifiche M33.3.

## Test e accettazione

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
foreach ($scale in '1','1.25','1.5') {
    $env:QT_SCALE_FACTOR = $scale
    .venv/Scripts/python.exe -m pytest -q tests/test_welcome_panel_m33_3.py tests/test_document_chrome_m17a2.py tests/test_packaging_resources.py::test_windows_bundle_includes_the_registered_review_prompt_and_wordmark tests/test_packaging_resources.py::test_welcome_version_comes_from_source_and_portable_project
}
$env:QT_QPA_PLATFORM = 'windows'
$env:QT_SCALE_FACTOR = '1'
.venv/Scripts/python.exe -m pytest -q tests/test_welcome_panel_m33_3.py::test_welcome_stays_centered_when_window_resizes tests/test_welcome_panel_m33_3.py::test_welcome_drop_uses_same_concurrent_open_flow_after_invalid_pdf
```

I test mirati verificano AT-DOC-01 e AT-DOC-03 per i nuovi ingressi, oltre alla ricomparsa della schermata dopo l’ultima chiusura. Includono pulsante, Ctrl+O, selettore annullato, drop con più file e duplicati, PDF corrotto e rifiuto di URL remoti.

**29 test passati per scala** al 100%, 125% e 150% con Qt offscreen. **2 test passati** sul backend Qt Windows per ridimensionamento e drop. `git diff --check` passato.

Il trascinamento è stato esercitato con eventi Qt sintetici, anche sul backend Windows. La prova da Esplora file con puntatore fisico e la verifica del pacchetto Windows compilato restano **NOT RUN**.

L’utente ha confermato il collaudo manuale Windows della schermata iniziale.
M34.2 consolida queste modifiche prima del passaggio alla versione `0.20.0`.
