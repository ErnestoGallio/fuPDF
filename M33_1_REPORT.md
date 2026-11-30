# fuPDF · M33.1 Tipografia e cornice

## Implementato

- Su Windows 11 26H2, build 26300, Qt 6.11.2 risolve **Segoe UI Variable**. Il testo ordinario usa Regular a 13 px logici e la barra di stato usa 12 px. La barra dei menu richiede Medium. Su questa macchina Qt risolve quel peso su Regular. Il font generale di Windows può aumentare la misura di base. Il fallback prova Segoe UI e poi restituisce il font generale di Qt. [Risoluzione del font in Qt](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QFontInfo.html)
- Il wordmark deriva dalla scritta del [logo ufficiale](src/pdf_annotator/assets/branding/fupdf.png). La maschera alfa ricavata dai pixel delle lettere conserva profilo, spaziatura e bordi antialias. Il [PNG](src/pdf_annotator/assets/branding/wordmark.png) da 329 × 144 px usa l’arancio del brand e occupa 52 × 23 px logici in barra. Anche il nome accessibile resta «fuPDF».
- La barra superiore mantiene un’unica riga di 34 px logici. Le schede hanno un indicatore blu per il documento attivo, una chiusura più leggera e un tooltip con il nome completo. I nomi lunghi si accorciano dal centro. I menu conservano l’allineamento nativo delle scorciatoie e la barra di stato usa un divisore sottile.
- I controlli della finestra usano tracciati vettoriali QPainter, aree cliccabili da 40 × 34 px logici, tooltip e focus da tastiera. I glifi di ingrandimento e ripristino sono distinti.
- Windows 11 riceve `DWMWCP_ROUND` alla creazione dell’handle della finestra principale. DWM sceglie il raggio e gestisce gli stati di finestra. La cornice Qt resta opaca e usa i margini esistenti per la delega al sistema. La finestra massimizzata usa margini Qt pari a zero. I dialoghi con cornice nativa seguono il criterio di Windows. Sulle piattaforme prive dell’attributo rimane la cornice opaca con gli angoli di sistema. [Arrotondamento DWM](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-rounded-corners) · [Ridimensionamento Qt](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QWindow.html#PySide6.QtGui.QWindow.startSystemResize)

## Palette della cornice

| Ruolo | Colore |
| --- | --- |
| Finestra e barra di stato | `#1F232A` |
| Barra superiore | `#232831` |
| Scheda attiva e menu a tendina | `#2A303A` |
| Bordi e divisori | `#3A414D`, `#343B46` |
| Testo principale, secondario e disabilitato | `#F3F5F7`, `#C4CAD3`, `#8D95A3` |
| Accento blu normale, hover e pressione | `#4C8DFF`, `#69A0FF`, `#3C79E6` |
| Hover controlli finestra e hover chiusura | `#313845`, `#C94B4B` |
| Wordmark | `#FF7A59` |

## File modificati

- [`typography.py`](src/pdf_annotator/app/typography.py) e [`main_window.py`](src/pdf_annotator/app/main_window.py) definiscono e applicano font, allineamento, wordmark, menu, schede e barra di stato.
- [`ui_chrome.py`](src/pdf_annotator/app/ui_chrome.py) e [`window_chrome.py`](src/pdf_annotator/app/window_chrome.py) gestiscono palette, glifi, focus e preferenza DWM.
- [`branding.py`](src/pdf_annotator/app/branding.py), [`wordmark.png`](src/pdf_annotator/assets/branding/wordmark.png) e [`fupdf.spec`](packaging/windows/fupdf.spec) dichiarano l’asset e la sua inclusione nel bundle.
- [`test_document_chrome_m17a2.py`](tests/test_document_chrome_m17a2.py) e [`test_packaging_resources.py`](tests/test_packaging_resources.py) verificano fallback, wordmark, focus, schede e risorse. Il test del trascinamento sceglie un punto libero anche quando il desktop offscreen massimizzato è più stretto e il punto centrale cade sul menu.

## Screenshot comparabili

Stessi PDF sintetici e stesse dimensioni per ciascuna coppia. Le immagini Qt sono state acquisite al 125% con il backend Windows. Per il menu File, il popup è sovrapposto nella posizione restituita da Qt.

| Stato | Dimensioni logiche | Prima | Dopo |
| --- | --- | --- | --- |
| Avvio senza documenti | 1040 × 690 | [PNG](M33_1_screenshots/prima/01-avvio.png) | [PNG](M33_1_screenshots/dopo/01-avvio.png) |
| PDF aperto | 1040 × 690 | [PNG](M33_1_screenshots/prima/02-pdf.png) | [PNG](M33_1_screenshots/dopo/02-pdf.png) |
| Menu File | 1040 × 690 | [PNG](M33_1_screenshots/prima/03-menu-file.png) | [PNG](M33_1_screenshots/dopo/03-menu-file.png) |
| Due schede | 1040 × 690 | [PNG](M33_1_screenshots/prima/04-schede.png) | [PNG](M33_1_screenshots/dopo/04-schede.png) |
| Finestra massimizzata | 1536 × 912 | [PNG](M33_1_screenshots/prima/05-massimizzata.png) | [PNG](M33_1_screenshots/dopo/05-massimizzata.png) |
| Dialogo Dividi ed estrai pagine | 620 × 560 | [PNG](M33_1_screenshots/prima/06-dialogo.png) | [PNG](M33_1_screenshots/dopo/06-dialogo.png) |
| Finestra catturata dal desktop Windows | 1040 × 690 | [JPG](M33_1_screenshots/desktop-windows-prima.jpg) | [JPG](M33_1_screenshots/desktop-windows.jpg) |

## Test Qt offscreen

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
foreach ($scale in '1','1.25','1.5') {
    $env:QT_SCALE_FACTOR = $scale
    .venv/Scripts/python.exe -m pytest -q tests/test_document_chrome_m17a2.py tests/test_visual_polish_m17a2.py tests/test_annotation_interaction_m28_2.py tests/test_sticky_note_reader.py::test_cursor_is_local_to_frame_note_reader_and_active_tool tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths tests/test_derivation_ui.py::test_graphical_and_numeric_selections tests/test_packaging_resources.py
}
$env:QT_SCALE_FACTOR = '1'
.venv/Scripts/python.exe -m pytest -q tests/test_freetext_viewer_m8.py
```

Il gruppo mirato ha totalizzato **164 test passati per scala** al 100%, 125% e 150%. La verifica aggiuntiva dell’editor FreeText al 100% ha totalizzato **7 test passati**. `git diff --check` e `git diff --cached --exit-code` sono passati.

## Verifiche sul desktop Windows

- Avvio sorgente con `.venv/Scripts/python.exe -m pdf_annotator.main`, senza argomenti e con due PDF sintetici. Verificati selezione delle schede, menu File, dialogo Dividi ed estrai pagine, apertura del selettore nativo tramite Ctrl+O, uscita dal selettore con Esc e chiusura dal pulsante della cornice.
- DWM restituisce il valore `2` per `DWMWA_WINDOW_CORNER_PREFERENCE`. Le catture desktop mostrano gli angoli arrotondati della finestra principale in stato normale. La cattura è delimitata alla finestra e lascia fuori l’area dell’ombra esterna.
- Minimizzazione e ripristino dalla barra applicazioni, massimizzazione dal pulsante e ripristino dal doppio clic in barra. Spostamento della toolbar flottante verificato con trascinamento sintetico.
- Le catture Qt con backend Windows sono state ripetute con `QT_SCALE_FACTOR` pari a `0.8`, `1` e `1.2` su Windows al 125%. DPR effettivi 1.0, 1.25 e 1.5, senza cambiare la configurazione del monitor.
- Il trascinamento sintetico della barra e del lato destro ha restituito la stessa geometria sia su `95f8df6` sia su M33.1. La prova con puntatore fisico su quattro bordi e quattro angoli, l’aggancio e il passaggio tra monitor restano **NOT RUN**.

## Accettazione

| Controllo | Esito |
| --- | --- |
| AT-UI-POLISH-01, descrizioni e layout della revisione | **PASS** Qt offscreen |
| AT-UI-POLISH-02, cursori locali e hit test di tutti gli otto punti di resize | **PASS** Qt offscreen. Trascinamento nativo con puntatore fisico **NOT RUN** |
| AT-UI-POLISH-03, separatore e larghezza del dock | **PASS** Qt offscreen. Trascinamento fisico del dock **NOT RUN** |
| AT-UI-POLISH-04 e AT-SIDE-05, maniglie e selezione sincronizzata | **PASS** Qt offscreen |
| Angoli e comandi finestra | **PASS** su Windows per angoli normali, cambio di stato e dialogo nativo. Ombra esterna e multimonitor **NOT RUN** |

M33.1 resta nel working tree del branch `codex/m31-1-multimodal-localization` a partire da `95f8df6`, con indice vuoto e versione `0.19.0`.

## Addendum · Rifinitura finale

- L’icona nella barra superiore passa da un riquadro di 24 × 24 a uno di 31 × 24 px logici. Il PNG originale ha margini trasparenti. La larghezza aggiuntiva ingrandisce la sagoma visibile e lascia l’icona centrata accanto al wordmark, a 3 px di distanza. I due asset restano identici.
- Il riquadro delle schede usa lo stesso fondo della finestra. Le linee sopra il riquadro e sopra la barra di stato sono trasparenti e mantengono i rispettivi ingombri. Il test verifica una colonna di pixel uniforme al centro della finestra all’avvio e dopo la chiusura dell’ultimo PDF. Con il PDF aperto, un confronto delle catture ha dato pixel identici nell’area interna del viewer, compresa la toolbar flottante.
- Catture Qt con backend Windows al 125%, entrambe a 1040 × 690 px logici. [Senza documenti](M33_1_screenshots/rifinitura/01-avvio.png) · [Con PDF aperto](M33_1_screenshots/rifinitura/02-pdf.png)

Verifica mirata di AT-UI-POLISH-02 e delle regressioni locali di barra superiore, menu, schede e barra di stato. **9 test passati al 100% e 9 al 150%**, con Qt offscreen.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
foreach ($scale in '1','1.5') {
    $env:QT_SCALE_FACTOR = $scale
    .venv/Scripts/python.exe -m pytest -q tests/test_document_chrome_m17a2.py -k 'one_menu or view_menu or compact_chrome or repeated_menu or center_caption or tabs_and_close or open_menus or padded_unclipped'
}
```

`git diff --check` passato. Indice Git vuoto.

## Addendum · Allineamento ottico e conferme italiane

- I margini alfa superiori e inferiori dei due PNG sono quasi simmetrici. La distribuzione dei pixel visibili del wordmark, con la discendente della «p», concentra però il peso più in alto. L’icona sale di 2 px logici conservando il suo riquadro da 31 × 24 px, quello del wordmark da 52 × 23 px e gli asset originali.
- Catture Qt su Windows a DPR 1, 1,25 e 1,5. La distanza verticale tra i centroidi dei pixel visibili dell’icona e del wordmark è rispettivamente 0,19, 0,22 e 0,36 px logici.
- La conferma di chiusura usa **Salva**, **Non salvare**, **Annulla**. La traduzione cambia il testo dei pulsanti standard di Qt. Invio seleziona Salva, Esc seleziona Annulla e Non salvare conserva il ruolo distruttivo. [Pulsanti standard QMessageBox](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QMessageBox.html)
- Il censimento ha individuato due altre conferme Qt con etichette standard. «Sovrascrivi PDF» ora usa **Sì** e **Annulla**, «Revisione in corso» usa **Chiudi** e **Annulla**. I controlli di divisione, estrazione e revisione erano già in italiano. L’errore di avvio usa **OK**. I selettori nativi di apertura, salvataggio e cartella seguono la lingua del sistema.
- Le etichette sono centralizzate in [`message_dialog.py`](src/pdf_annotator/app/message_dialog.py), importato direttamente da `main_window.py`. L’analisi degli import nel file di configurazione PyInstaller include il modulo come normale codice Python e la soluzione è indipendente dalla disponibilità di cataloghi Qt nel pacchetto.

**AT-DOC-04 PASS** per etichette, Invio, Esc e scelta esplicita di scarto. Le verifiche mirate coprono anche la chiusura dopo salvataggio, le opzioni dei selettori e la barra superiore.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.venv/Scripts/python.exe -m pytest -q tests/test_document_lifecycle.py::test_dirty_dialog_offers_save_discard_and_cancel tests/test_document_lifecycle.py::test_dirty_tab_cancel_then_explicit_discard_keeps_source_byte_identical tests/test_save_m15_ui.py::test_save_as_updates_tab_and_saves_close_before_worker_shutdown tests/test_save_m15_ui.py::test_open_picker_native_options_async_selection_and_cancel tests/test_save_m15_ui.py::test_native_save_as_cancel_has_no_state_changes tests/test_document_chrome_m17a2.py::test_document_chrome_uses_one_menu_and_tab_row_without_legacy_toolbar
$env:QT_QPA_PLATFORM = 'windows'
.venv/Scripts/python.exe -m pytest -q tests/test_document_lifecycle.py::test_dirty_dialog_offers_save_discard_and_cancel
```

**8 test passati** con Qt offscreen e **3 passati** con backend Qt Windows. `git diff --check` passato. Indice Git vuoto.

## Consolidamento

L’utente ha confermato l’esito positivo del collaudo manuale della nuova
interfaccia Windows. Roadmap e criteri di accettazione registrano l’esito
in AT-M33.1-01–02.
