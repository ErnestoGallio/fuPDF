# fuPDF — M32.2a · Verifica del collaudo manuale

## Causa del rifiuto

Lo stesso PDF editoriale di 26 pagine era presente sul Desktop e in Download.
Le copie avevano SHA-256 identico
`7e3ae4d39d475d673d2639ad34caa83f0265e9f41e2004f4f5336bbf1c2747ab`.
Prima della correzione, la divisione 1–4, 5–7, 8–9, 10–26 e una selezione
non consecutiva si fermavano alla prima generazione con `DERIVE_UNSUPPORTED`.
Non veniva pubblicato alcun file.

Il catalogo punta a un dizionario `/AcroForm` con `/Fields []`, `/DA` come
stringa e `/DR` con risorse `/Font` e `/Encoding`. Il PDF ha zero widget e
zero campi. Nel catalogo erano assenti `/StructTreeRoot` e firme. Il guard
M32.2 rifiutava la sola presenza di `/AcroForm`, anche per un dizionario
che conteneva soltanto i valori predefiniti. La specifica PDF identifica
`/Fields` come l’array delle radici dei campi.
[Adobe PDF Reference 1.7, §8.6 e tabella 8.67](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.7old.pdf)

## Soluzione nel motore

Il worker ammette il caso circoscritto di `/AcroForm` con array dei campi
vuoto, nessun widget e sole voci `/Fields`, `/DA` e `/DR`. Controlla i tipi
dei valori predefiniti, conserva il dizionario e le risorse nel PDF derivato
e li sottopone alla verifica del grafo del catalogo già in uso.
Campi effettivi, widget orfani, firme e voci estese come `/XFA` causano
ancora un rifiuto. I messaggi identificano le voci di catalogo o delle
strutture dei nomi non supportate quando determinate dal controllo.

Il caso rientra nella copia temporanea del documento e nelle verifiche
M32.1. La selezione agisce sulla copia e il worker valida tutti i candidati
prima della pubblicazione.

## Avvisi e scorrimento

Il worker trasmetteva il motivo già prima della correzione. Nella riproduzione
Qt a 100% e 150%, il ritorno alla configurazione lasciava il messaggio
in una riga di testo ordinario alta 13 pixel logici sotto la griglia,
senza un’intestazione di errore. Il dialogo mostra ora **Operazione non
riuscita** in un riquadro sopra la selezione, con motivo e percorsi di
recupero quando presenti. Mantiene modalità, pagine e ultima destinazione,
lasciando disponibili la ripetizione e la chiusura. L’annullamento mantiene
un esito distinto. Una risposta priva di file non entra nella schermata di
successo.

La griglia usava già lo scorrimento per pixel. Nella riproduzione a finestra
510 × 505, uno scatto muoveva la barra di **432 pixel logici**, con uno
`singleStep` di 239. In M32.2a uno scatto ordinario muove di **60 pixel
logici** a entrambi i fattori di scala. L’evento del touchpad mantiene il
proprio delta in pixel. Per gli eventi angolari parziali si conserva la
frazione fino al pixel successivo. La modifica è circoscritta alla griglia.
[Qt per Python — QWheelEvent](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QWheelEvent.html)

Avviso su un documento sintetico con struttura di accessibilità
([100%](tmp/m32_2a/screenshots/errore-100.png) ·
[150%](tmp/m32_2a/screenshots/errore-150.png)).

## Verifica sui PDF locali

Dal dialogo di produzione sono state generate, in `tmp/m32_2a/ui-pdfs`,
le quattro parti **1–4, 5–7, 8–9 e 10–26** e un estratto di controllo
delle pagine **1, 5, 11, 25 e 26**. La parte 10–26 e l’estratto contengono
tutte e cinque le annotazioni FreeText, presenti sulle pagine fisiche 11
e 25 del sorgente.

Per tutte le 31 pagine di output sono risultati equivalenti stream di
contenuto, testo con geometria dei glifi, box, rotazione, dizionari delle
annotazioni e appearance stream, pixel MuPDF con e senza annotazioni e
grafo del dizionario `/AcroForm`. Il confronto delle annotazioni usa i
dizionari PDF interpretati, indipendentemente dall’ordine di scrittura
delle chiavi. Le tre immagini Poppler della pagina fisica 25 a 90 DPI
(sorgente, parte, estratto) hanno lo stesso SHA-256. Il sorgente ha mantenuto
lo stesso hash e la sessione ha conservato percorso e stato. Sul PDF locale
`prova.pdf` anche la divisione **1 + 11** e l’estratto di **2 pagine** sono
riusciti.

## File modificati per M32.2a

- `src/pdf_annotator/worker/derived_structure.py` — riconoscimento e
  conservazione della forma vuota, diagnostica per le altre strutture.
- `src/pdf_annotator/app/derivation_dialog.py` — avviso persistente e
  destinazione ricordata per il tentativo successivo.
- `src/pdf_annotator/app/page_thumbnails.py` — trattamento locale della
  rotella e dei delta di precisione.
- `tests/pdf_engine/test_derived_transactions.py` e
  `tests/test_derivation_ui.py` — fixture riproducibili e verifiche del
  motore, del dialogo e dello scorrimento.
- `PROJECT_SPEC.md`, `ACCEPTANCE_TESTS.md` e `ROADMAP.md` — contratto e
  verifiche del seguito M32.2a.

## Test

Comandi PowerShell dalla radice del repository.

```powershell
$env:PYTHONPATH='src;.'
$env:QT_QPA_PLATFORM='offscreen'
$sample = $env:FUPDF_M32_EDITORIAL_PDF

# Riproduzione prima delle modifiche.
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_2a/diagnose_engine.py $sample tmp/m32_2a/baseline
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_2a/baseline_ui.py $sample tmp/m32_2a/baseline

& .venv/Scripts/python.exe -B -X utf8 tmp/m32_2a/editorial_check.py ui $sample tmp/m32_2a/ui-pdfs
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_2a/editorial_check.py verify $sample tmp/m32_2a/ui-pdfs

$env:FUPDF_M32_ERROR_SCREENSHOTS=(Resolve-Path tmp/m32_2a/screenshots).Path
$env:QT_SCALE_FACTOR='1'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_2a/pytest_final100 tests/test_derivation_ui.py tests/test_derived_documents.py tests/test_review_dialog.py::test_file_menu_has_document_actions_and_review tests/test_save_m15.py::test_save_as_reserves_target_against_other_saves_and_open

$env:QT_SCALE_FACTOR='1.5'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_2a/pytest_final150 tests/test_derivation_ui.py::test_historical_selection_and_unsupported_structure tests/test_derivation_ui.py::test_write_and_validation_failures_stay_visible tests/test_derivation_ui.py::test_thumbnail_wheel_uses_logical_pixels_and_native_touchpad_deltas tests/test_derivation_ui.py::test_progressive_grid_resize_scroll_and_cleanup

& .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m32_2a/pytest_engine tests/pdf_engine/test_derived_transactions.py

git diff --check
git diff --cached --exit-code
```

- **15 passati** per interfaccia al 100%, IPC, menu File e riserva Save As.
- **4 passati** per avvisi, rotella e caricamento progressivo al 150%.
- **21 passati** per transazioni e strutture PDF.
- **PASS** per la riproduzione, la verifica dei cinque output editoriali
  e il controllo su `prova.pdf`.
- **PASS** per `git diff --check` e indice Git vuoto.

## Accettazione e limiti residui

- **AT-DERIVE-09 PASS** — forma vuota conservata e rifiuto confermato per
  strutture estese e widget orfani.
- **AT-DERIVE-10 PASS** — avviso, conservazione della selezione e della
  destinazione, ripetizione, conflitto, scrittura, validazione e annullamento.
- **AT-DERIVE-11 PASS** — rotella, delta di precisione e caricamento
  progressivo ai due fattori di scala.

Le prove DPI automatizzate usano Qt offscreen ed eventi sintetici. Il motore
continua a rifiutare i moduli con campi o widget, le firme e, per le selezioni
parziali, le strutture globali che richiedono una proiezione non supportata.
Le verifiche Adobe Acrobat e InDesign sui PDF derivati sono **NOT RUN**.
Il corpus e gli artefatti delle prove restano locali.

## Collaudo manuale Windows e chiusura

**PASS, confermato dall’utente.** Il collaudo di M32.2 e M32.2a su Windows
ha confermato divisione, estrazione e scorrimento delle miniature. M32.3
è accorpata alle verifiche integrate già effettuate. Per riprodurre la
prova sul proprio campione locale, impostare `FUPDF_M32_EDITORIAL_PDF`
prima di eseguire gli script.
