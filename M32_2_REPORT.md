# fuPDF — M32.2 · Interfaccia di divisione ed estrazione PDF

## Consolidamento M32.1

Il commit locale `78a150a` è sul branch
`codex/m31-1-multimodal-localization`. La ripetizione del controllo indipendente
sui quattro PDF M32.1 ha confermato i **46 interventi nelle tre parti** e i
**20 nell’estratto**, incluse le motivazioni. Il confronto ha verificato anche
testo nativo, geometria e rendering. Il risultato è registrato in
`M32_1_REPORT.md`, nella roadmap e in AT-DERIVE-04.

## Interfaccia e flusso

La voce **File → Dividi ed estrai pagine…** apre un dialogo ridimensionabile
legato al PDF attivo. La griglia distingue i numeri fisici dalle etichette
logiche. Entrambe le modalità sincronizzano miniatura e campo numerico.

- **Dividi PDF** mostra «Dividi dopo questa pagina» su ciascuna pagina
  utilizzabile come separatore. Il numero del PDF compare sulle tessere per
  rendere leggibili i gruppi anche al cambio di riga. Il riepilogo mostra
  tutti gli intervalli. La scelta della cartella produce nomi come
  `Atlante_p001-015.pdf` con almeno tre cifre, estese per documenti più lunghi.
- **Estrai pagine** supporta clic, Ctrl, Shift, selezione completa, azzeramento
  e numeri o intervalli digitati. Il riepilogo conta le pagine in ordine
  sorgente. Il dialogo Salva con nome propone `Atlante_estratto.pdf`.
- Prima della creazione, il dialogo mostra l’elenco completo dei file
  riservati e indica quelli esistenti. La sovrascrittura richiede il
  pulsante esplicito **Sostituisci e crea PDF**. Il riepilogo finale mostra il
  numero dei PDF e offre **Apri cartella**.

Il layout Qt della griglia è a lotti. I selettori di percorso sono asincroni.
[Qt per Python — QListView](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QListView.html)
[Qt per Python — QFileDialog](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QFileDialog.html)

## Componenti e memoria

| Componente | Responsabilità |
| --- | --- |
| `app/derivation_dialog.py`, `app/derivation_selection.py` e `app/main_window.py` | Accesso dal menu, selezione fisica, riepilogo, nomi, conferma e avanzamento. |
| `app/page_thumbnails.py` e `worker/thumbnail.py` | Griglia virtualizzata, miniature delle pagine con annotazioni e lettura delle etichette PDF nel worker. |
| `app/derivation_coordinator.py`, `app/file_resolver.py` e `app/document_manager.py` | Risoluzione fuori dal thread Qt, riserva dei percorsi e degli identificativi dei file, invio di `DERIVE_PDF` e adozione della risposta. Open e Save As consultano la stessa riserva. |
| `app/document_session.py`, `app/save_coordinator.py`, `app/review_application.py` e `services/annotation_service.py` | Barriera a salvataggi, nuove modifiche e chiusura per la sessione sorgente durante la transazione. Le proposte della revisione attendono l’ammissione. |
| `worker/protocol.py`, `worker/client.py`, `worker/document_service.py` e `worker/render.py` | Richiesta mirata `THUMBNAIL`, annullamento, trasporto RGB condiviso e controllo di generazione e revisione. |
| `worker/derived_documents.py` e `worker/derived_structure.py` | Messaggi distinti per scrittura, cambiamenti del file e strutture di accessibilità escluse dalla selezione parziale. Stesso salvataggio transazionale M32.1. |

Le miniature mantengono le proporzioni entro 152 × 139 pixel logici. Il worker
rasterizza con le annotazioni correnti, compresi gli interventi non salvati.
La griglia richiede al massimo una miniatura pertinente alla volta, partendo
dalle pagine visibili. Il limite per singola miniatura è **512 KiB** e le
immagini condividono il budget residente da **128 MiB** e le riserve di
trasporto del viewer. La cache trattiene fino a 24 miniature fuori vista al
momento dell’adozione. Cambi di revisione, generazione e DPI invalidano i
risultati pertinenti. Alla chiusura, la coda scarta le richieste superate e
la griglia rilascia le proprie immagini. Nessuna importazione PyMuPDF nel
processo Qt.

## Screenshot

Catture dei widget Qt offscreen su una fixture sintetica di 42 pagine con
orientamenti misti, etichette e annotazioni native.

| Modalità | 100% | 150% |
| --- | --- | --- |
| Dividi PDF | [dividi-100.png](tmp/m32_2/screenshots/dividi-100.png) | [dividi-150.png](tmp/m32_2/screenshots/dividi-150.png) |
| Estrai pagine | [estrai-100.png](tmp/m32_2/screenshots/estrai-100.png) | [estrai-150.png](tmp/m32_2/screenshots/estrai-150.png) |

## Esecuzioni dal dialogo

Il test ha aperto entrambe le operazioni dal menu File e ha confermato i
selettori di percorso e la schermata dei nomi. Gli esempi risultanti sono
in `tmp/m32_2/ui-pdfs`. La divisione ha prodotto gruppi da **3, 3 e 2 pagine**.
L’estrazione contiene le pagine fisiche **1, 3 e 7**. Entrambe hanno conservato
il tratto Pen non salvato sulla prima pagina. I byte del sorgente, il percorso
e lo stato della cronologia sono rimasti identici.

## Verifiche

Comandi PowerShell dalla radice del repository. `tmp/m32_2/screenshots` deve
esistere per salvare le catture.

```powershell
$env:PYTHONPATH='src;.'
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_1/verify_corpus.py verify

$env:QT_QPA_PLATFORM='offscreen'
$env:FUPDF_M32_SCREENSHOTS=(Resolve-Path tmp/m32_2/screenshots).Path
$env:QT_SCALE_FACTOR='1'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_2/pytest_ui100 tests/test_derivation_ui.py tests/test_review_dialog.py::test_file_menu_has_document_actions_and_review tests/test_derived_documents.py

$env:QT_SCALE_FACTOR='1.5'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_2/pytest_ui150 tests/test_derivation_ui.py::test_screenshots_and_dpi tests/test_derivation_ui.py::test_graphical_and_numeric_selections tests/test_derivation_ui.py::test_split_and_extract_through_dialog_preserve_unsaved_ink

& .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m32_2/pytest_engine tests/pdf_engine/test_derived_transactions.py

# Processo separato con Qt offscreen e fattore DPI predefinito.
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_2/pytest_regression tests/test_save_m15_ui.py tests/test_save_m15.py::test_save_as_reserves_target_against_other_saves_and_open tests/test_document_lifecycle.py::test_file_resolution_never_runs_on_gui_thread_and_cancels_on_app_close tests/test_document_lifecycle.py::test_concurrent_duplicates_case_dotdot_and_hardlink tests/test_review_application.py::test_offline_pipeline_worker_undo_redo_then_user_save

git diff --check
git diff --cached --exit-code
```

| Gruppo | Esito |
| --- | --- |
| Verifica indipendente dei quattro artefatti M32.1 | **PASS** |
| Interfaccia al 100%, menu File e IPC M32.1 | **12 passati** |
| Interfaccia al 150%, selezioni ed esecuzione effettiva | **3 passati** |
| Transazioni e strutture PDF | **16 passati** |
| Save As, ciclo di vita, alias e revisione simulata | **15 passati** |
| Controllo del diff e dell’indice Git | **PASS** |

L’ultimo gruppo è stato eseguito fuori dal sandbox per consentire la
creazione di hardlink e il loopback locale di asyncio. Il provider di
revisione era simulato.

- **AT-DERIVE-05 PASS** — miniature progressive, scorrimento su 340 pagine,
  cache, chiusura e controllo visivo ai due fattori di scala.
- **AT-DERIVE-06 PASS** — selezione grafica e numerica, intervalli, errori
  d’inserimento e nomi.
- **AT-DERIVE-07 PASS** — divisione ed estrazione dal dialogo, modifiche non
  salvate, rifiuto di una revisione superata e isolamento Qt/PyMuPDF.
- **AT-DERIVE-08 PASS** — sorgente e schede aperte protetti, riserva tra
  operazioni, conferma, annullamento e conflitto dopo la conferma. Verificato
  anche il messaggio per la struttura di accessibilità in selezione parziale.

## Limiti residui

L’avanzamento è indeterminato. L’annullamento è cooperativo e segue il
confine di pubblicazione M32.1. Un annullamento arrivato dopo quel confine
può concludersi con file pubblicati e con il riepilogo di successo. I
fattori DPI indicati sopra si riferiscono alle prove Qt offscreen. Restano
applicabili i [limiti di conservazione del motore](M32_1_REPORT.md) e
l’[eccezione circoscritta per AcroForm vuoto](M32_2A_REPORT.md).
Le verifiche Adobe Acrobat e InDesign sui derivati sono **NOT RUN**.

## Collaudo manuale Windows e chiusura

**PASS, confermato dall’utente.** Il collaudo di M32.2 e M32.2a su Windows
ha confermato divisione, estrazione e scorrimento delle miniature. M32.3
è accorpata alle verifiche integrate già documentate in questo report,
in M32.2a e in `ACCEPTANCE_TESTS.md`.
