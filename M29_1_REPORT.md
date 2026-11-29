# fuPDF — M29.1, regressioni in feature freeze

## Consolidamento M28.2

Il branch `codex/m25-2b1-note-projection` partiva da `0ee31eb` (M28.1),
con le modifiche di M28.2 nel working tree e l'indice vuoto. Il commit
locale dedicato è `1204e64` (`fix: consolidate M28.2 annotation interactions`).
L'utente ha confermato in Windows il funzionamento delle maniglie di
ridimensionamento e della sincronizzazione ed espansione delle schede
(AT-UI-POLISH-04 e AT-SIDE-05, PASS manuale). [Report M28.2](M28_2_REPORT.md)

## Isolamento di PyMuPDF

| Causa | Casi del precedente run | Esito mirato |
| --- | ---: | --- |
| PyMuPDF importato nel processo pytest | 13 | 13 passati con il gruppo isolato. |
| M24, censimento scolastico legato alla regex privata rimossa | 1 | Passato con il censimento per righe e font, 55 ricomposizioni e tre localizzazioni. |
| M24, uguaglianza del JSON con il flattening anteriore a M24.1d | 1 | Passato con controlli sull'export reale di tutte le 44 pagine. |
| Finestra di revisione, riferimento alla frase rimossa in M28.1 | 1 | Passato fino a salvataggio e verifica nativa del PDF con provider simulato. |

Il censimento degli import distingue tre percorsi che contaminavano pytest.

- **Raccolta diretta.** `test_editorial_unicode.py` importava `pymupdf`
  a livello di modulo, anche attraverso `m27_unicode_fixture.py` e gli
  adapter `editorial_geometry` e `textual_review`.
- **Raccolta indiretta.** `test_textual_application_conflicts.py` importava
  funzioni da `worker.review_application` e `worker.textual_review`, entrambi
  con un import di PyMuPDF a livello di modulo.
- **Esecuzione diretta.** `test_pdf_owner_rotation_and_selective_page_cache`,
  in `test_editorial_localization.py`, importava PyMuPDF nel corpo del test.

Raccogliere ciascuno dei due moduli contaminanti con il controllo
`test_m15_ui_collection_does_not_import_pymupdf`, selezionando solo
quest'ultimo con `-k`, riproduce il fallimento senza eseguire test del motore.
Eseguire la prova di geometria originale seguita dallo stesso controllo
riproduce la contaminazione in fase di esecuzione (1 PASS e 1 FAIL atteso).
Il controllo da solo nel gruppo ordinario passa.

Gli altri import individuati nel primo censimento appartenevano ai subprocess di fixture,
agli snippet eseguiti con `python -c`, alle utility offline oppure ai
worker. Tra gli import differiti figurano `_slow_candidate_worker` in M16
e `_invalidating_worker` nella prova di applicazione testuale. In entrambi
i casi la funzione è il bersaglio del processo figlio. `m26_note_geometry_cases.py`
importa il motore a livello di modulo quando lanciato come programma
separato da `test_selective_note_evidence.py`.

### Verifica indipendente della GUI applicativa

Una prova offscreen ha avviato il vero `pdf_annotator.main.main`, aperto
un PDF sintetico attraverso la normale apertura da riga di comando,
atteso la sessione READY e verificato l'avvio di un solo worker. Ha poi
aperto e chiuso la finestra di revisione e chiuso l'applicazione. Un
osservatore degli import nel processo GUI ha registrato zero richieste per
`pymupdf`/`fitz`, entrambi assenti da `sys.modules` a fine prova.
I test separati di integrazione hanno esercitato la pipeline M26–M27 con
risposte simulate, localizzazione, annotazioni e salvataggio, oltre
all'interazione M28.2 e alla finestra di revisione. Tutti gli assert
originari sull'isolamento sono conservati. M29.1 non richiede modifiche
al codice produttivo.

## M24 — Contratto e confronto completo

**PDF scolastico.** La regex privata `_LINE_HYPHEN` apparteneva alla prima
implementazione M24.1c. M24.1d (`ac52412`) l'ha sostituita con decisioni
sui confini nativi e M26.4b (`089c940`) ha estratto il predicato
`alphabetic_hyphenation`. La prova usa il predicato sui bordi di coppie
di righe DICT e ricava il font delle due lettere dagli span. Su 19 pagine
verifica ancora che le sole modifiche ai caratteri non bianchi siano la
rimozione di 55 trattini, che i composti interni restino presenti e che
tra i 900 span di font da codice l'unico caso coinvolto sia l'identificatore
in prosa a pagina 13. I tre casi di localizzazione sono applicabili,
univoci e conservano testo nativo e due quad ciascuno.

**Romanzo.** Sono stati confrontati su tutte le 44 pagine il flattening
nativo originario, la chiamata diretta del vecchio test, l'export M24
attuale con geometria e i due artefatti storici M24.1d
`tmp/novel_spacing_before.text.json` e `tmp/novel_spacing_after.text.json`.

| Confronto | Differenze |
| --- | --- |
| Flattening originario → chiamata diretta del vecchio test | 44 pagine cambiate, 1.862 spazi ASCII eliminati. Senza geometria cambiano anche sequenze espressive. |
| Flattening originario → export reale | 1.311 doppi spazi di fine riga diventano spazi singoli. Altri 20 intervalli di spaziatura diventano LF di paragrafo confermati. Delta complessivo di 1.667 caratteri. |
| Artefatto immediatamente precedente alla correzione degli spazi → export reale | 1.311 passaggi da due spazi a uno in 40 pagine. I 20 LF coincidono già. |
| Artefatto successivo alla correzione degli spazi → export reale | Testo identico pagina per pagina su tutte le 44 pagine. |

Il confronto completo dei token Unicode in ordine nativo, sensibile a
forma, frequenza e posizione delle occorrenze, coincide in ogni confronto.
Non ci sono ricomposizioni di parole, recuperi di legature, riordini,
perdite o duplicazioni di testo. Il recupero selettivo M27 appartiene alla
pipeline di revisione testuale. Le pagine espressive 22–24 e la sezione
espressiva di pagina 21 coincidono con il flattening nativo, e la sequenza
attesa a pagina 25 è presente. I cambiamenti corrispondono alle regole
documentate di M24.1d. [Collaudo storico della spaziatura](M24_1D_SPACING_REPORT.md)

`test_novel_json_preserves_words_order_and_expressive_spacing` legge il
JSON dall'export del worker e lo confronta con l'estrazione nativa, inclusi
schema, numerazione, token, confini degli spazi e spaziatura espressiva.
L'oracolo usa il testo nativo e le invarianti documentate, senza dipendere
dagli artefatti JSON locali.

## Finestra di revisione e test spostati

- `tests/test_textual_review_provider.py` verifica analisi di testo e note,
  invio del testo a OpenAI, permanenza locale del PDF, contesto da altre
  pagine e applicazione alle sole pagine selezionate. Le verifiche seguenti
  hanno raggiunto il trasporto simulato, il costo, le quattro annotazioni
  native e il salvataggio con lettura del risultato.
- `tests/pdf_engine/` contiene i due moduli di raccolta diretta/indiretta
  e la sola prova PDF estratta da `test_editorial_localization.py`. Le
  altre prove di localizzazione restano nel gruppo ordinario.
- `tests/run_suite.py` avvia i due processi e aggrega i risultati.
  `tests/pytest_no_pdf_engine.py` verifica l'isolamento dopo la raccolta
  e al termine di ogni prova ordinaria. La documentazione di accettazione,
  contribuzione e roadmap descrive la classificazione.

## Validazione mirata

Eseguita dalla radice con il Python della venv e Qt offscreen. `TEMP` e
`TMP` puntavano a `tmp/m29_1`. I run con worker sono stati completati
fuori dal sandbox dopo timeout nel sandbox.

```powershell
$env:PYTHONPATH = 'src;.'
$env:QT_QPA_PLATFORM = 'offscreen'
$python = '.\.venv\Scripts\python.exe'
$targeted = @(
  'tests/test_document_lifecycle.py::test_metadata_only_open_and_canonical_geometry'
  'tests/test_external_edits_m151.py::test_no_pymupdf_in_pytest_process'
  'tests/test_ipc_raster.py::test_two_workers_interleaved_and_independent_close'
  'tests/test_review_application.py::test_offline_pipeline_worker_undo_redo_then_user_save'
  'tests/test_review_application.py::test_worker_rejects_changed_page_and_tampered_snapshot_evidence'
  'tests/test_save_m15.py::test_gui_never_imports_pymupdf'
  'tests/test_save_m15_ui.py::test_m15_ui_collection_does_not_import_pymupdf'
  'tests/test_structured_text.py::test_native_order_spaces_unicode_empty_and_annotations'
  'tests/test_textual_review_application.py::test_textual_simulation_native_undo_redo_delete_and_save'
  'tests/test_textual_review_provider.py::test_cancellation_after_provider_admission_with_document_switch'
  'tests/test_virtual_viewer.py::test_long_metadata_open_zero_rasters_until_viewer_activation'
  'tests/test_m24_dehyphenation.py::test_school_all_pages_code_and_localization'
  'tests/test_m24_dehyphenation.py::test_novel_json_preserves_words_order_and_expressive_spacing'
  'tests/test_textual_review_provider.py::test_textual_dialog_native_save_reopen_and_usage'
)
& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/targeted @targeted
```

| Comando | Esito |
| --- | --- |
| Selezione dei 16 casi sopra | **16 PASS** in 21,59 s. |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/regressions tests/test_m24_dehyphenation.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_annotation_interaction_m28_2.py tests/test_selective_note_evidence.py tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths tests/test_textual_review_provider.py::test_selected_pages_with_linked_note_on_another_page` | **76 PASS** in 16,74 s. |
| `& $python -B -m pytest -q --tb=short --basetemp tmp/m29_1/engine tests/pdf_engine` | **7 PASS** in 0,81 s. |
| `& $python -m pytest -q --tb=short -p tests.pytest_no_pdf_engine tests/test_custom_callout_ap_spike.py tests/test_save_m15_ui.py::test_m15_ui_collection_does_not_import_pymupdf` | **1 PASS, 1 SKIP**. Lo skip è quello del prototipo Callout abbandonato. |
| `& $python -B -m tests.m24_text_fixtures tmp/m29_1/gui-probe.pdf` e `& $python -B tmp/m29_1/gui_probe.py tmp/m29_1/gui-probe.pdf` | **PASS**, avvio GUI e chiusura con zero import del motore. |
| `& $python -B tmp/m29_1/check_runner.py` | Piccoli gruppi sintetici con pass, skip, assert fallito, errore di raccolta, import vietati in raccolta e a runtime, e fallimento con errore di teardown nello stesso caso. Controllati totali e codici di uscita. |

### Copertura del runner prima del collaudo utente

`& $python -m pytest -q --collect-only` ha raccolto 1.680 ID.
`& $python -m tests.run_suite --collect-only` ha raccolto 1.673 ID nel
gruppo ordinario e 7 nel gruppo PDF. Il confronto per ID con molteplicità
ha trovato **0 omissioni, 0 ID aggiunti e 0 duplicati**. Il totale rimane
pari a quello della suite storica riportata dall'utente. Lo skip Callout
è incluso nella raccolta. Il runner usa l'interprete invocato e imposta
`PYTHONPATH` per repository e sorgenti. Ignora `PYTEST_ADDOPTS` per evitare
che un selettore ereditato restringa la suite ufficiale.

## Comando completo per l'utente

```powershell
& .\.venv\Scripts\python.exe -m tests.run_suite
```

## Accettazione e limiti

- AT-TEXT-07/08, AT-UI-POLISH-01, AT-TEXTPROD-01/02 e AT-UI-POLISH-04 /
  AT-SIDE-05 — **PASS** per le regressioni mirate indicate.
- Suite completa dopo la correzione residua — **PASS**. L'utente ha
  eseguito `tests.run_suite` e ha confermato che tutti i test sono passati
  salvo lo skip storico previsto del prototipo Callout.
- Acrobat, InDesign e revisione IA reale — **NOT RUN**. I gate Adobe restano aperti.
- `git diff --check` e `git diff --cached --exit-code` — **PASS** nella
  validazione precedente al consolidamento.

## Correzione dopo il collaudo della suite completa

Il gruppo GUI del collaudo utente ha riportato **1.663 passati, 9 falliti,
652 errori e 1 saltato**. I nove fallimenti erano controlli di isolamento.
I 652 errori comprendevano teardown che ripetevano la stessa verifica
dopo che il processo era già contaminato, anche per test passati.

### Primo import effettivo

Il caso `test_existing_63_pdf_fixtures_are_reversible_without_source_or_detector_mutation`
è stato riprodotto singolarmente nella posizione originale, con il vecchio
controllo: **1 passato e 1 errore di teardown**. Lo stack ottenuto con il
nuovo controllo ha identificato la catena:

1. Il test chiamava `read_evidence(path)` nello stesso processo di pytest.
2. `experiments/m25_note_detection.py:40` importava
   `pdf_annotator.worker.note_evidence` all'ingresso nella funzione.
3. `src/pdf_annotator/worker/note_evidence.py:7` eseguiva il primo
   `import pymupdf`. L'import locale in `open_note_source()` era successivo.

La fixture `old_fixtures` genera invece i PDF in tre processi figli.
Si è spostato il solo test che apre direttamente le 63 fixture in
`tests/pdf_engine/test_note_projection_pdf.py`, mantenendo i confronti
su reversibilità, immutabilità del sorgente e diagnostica. Il CLI
offline e i test di proiezione pura restano nel gruppo ordinario.

### Censimento esteso

Il censimento AST ha esaminato 145 moduli sotto `tests/`, 24 sotto
`experiments/`, 154 sotto `src/pdf_annotator/` e 6 sotto
`packaging/windows/`. Le occorrenze esplicite di `pymupdf` o `fitz`
sono rispettivamente 77, 11, 52 e 0, inclusi import condizionali e
destinati a sottoprocessi. Sono stati seguiti i riferimenti ai moduli
locali, alle utility e alle funzioni con import differito, distinguendo
chiamate nel processo corrente, comandi `-m`/`-c` e bersagli dei worker.

| Percorso esaminato | Esito della classificazione |
| --- | --- |
| Import in raccolta dagli adapter editoriali, dalla fixture Unicode M27 e dalle funzioni di conflitto | Restano nel gruppo PDF. La raccolta ordinaria passa con la guardia attiva. |
| Chiamate in esecuzione a `read_evidence` e `open_note_source` | Il test delle 63 fixture è l'unico ulteriore chiamante diretto in pytest. I CLI M25 e le prove geometriche M26 eseguono l'estrazione nei rispettivi subprocess. |
| Fixture PDF e ispezione di annotazioni, testo e salvataggi | Gli helper M1, M6–M15, M19, M21 e M23–M25 eseguono l'accesso nativo nei subprocess o nei worker. Le fixture sintetiche del dominio e i wrapper che avviano i subprocess restano nel gruppo ordinario. |
| Import differiti nei callback di worker | `_slow_candidate_worker`, `_invalidating_worker` e gli helper dei worker con iniezione di errori sono eseguiti nei processi figli. |
| Caricamenti dinamici | I nove punti `runpy.run_path` delle prove di packaging e il richiamo annidato nello spec caricano launcher e helper di build. Il `__import__("pymupdf")` dello spike annotazioni M0 è eseguito dal worker. Un test sintetico ha verificato anche `importlib.import_module("fitz")` in fase di setup. |

Nessun altro caso da riclassificare è emerso dal censimento o dalle
prove mirate. M29.1 modifica soltanto test, infrastruttura di test e
documentazione.

### Diagnostica e verifica finale

La guardia osserva le risoluzioni di `pymupdf` e `fitz` prima del
caricamento delle conftest. Verifica che il motore sia effettivamente
presente nel processo prima di segnalare la contaminazione. Mostra
nome, fase o ID del test e stack del primo import. In esecuzione lascia
concludere il teardown dell'item corrente e chiude il gruppo prima
dell'item successivo. Gli assert esistenti sono mantenuti e
`sys.modules` viene soltanto letto. Il runner avvia comunque il secondo
gruppo e restituisce un codice non nullo.

| Verifica | Esito |
| --- | --- |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/guard-probes tests/test_pytest_no_pdf_engine.py` | **5 passati**. Raccolta, setup con alias dinamico, chiamata indiretta, teardown, discovery e import in subprocess. |
| `& $python -B -m pytest -q --tb=short --basetemp tmp/m29_1/engine-residual tests/pdf_engine` | **8 passati**, incluso il test delle 63 fixture. |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/residual-final-stack tests/pdf_engine/test_note_projection_pdf.py tests/test_save_m15_ui.py::test_m15_ui_collection_does_not_import_pymupdf` | **Interruzione attesa** con codice 1 e un solo stack. Il test successivo non parte. |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/residual-targeted tests/test_note_projection.py tests/test_note_detection.py tests/test_note_content.py tests/test_note_delimitation.py tests/test_selective_note_evidence.py tests/test_document_ir.py::test_cli_determinism_input_safety_and_no_engine_imports tests/test_document_ir_projected.py::test_offline_command_and_input_alias_protection tests/test_projected_reconstruction.py::test_offline_command_and_alias_protection tests/test_packaging_bootstrap.py tests/test_packaging_environment.py tests/test_packaging_resources.py tests/test_windows_source_archives.py tests/test_pymupdf_ap_child_text_xobject_spike.py tests/test_document_search.py::test_dense_page_search_is_chunked_and_reply_bounded tests/test_review_snapshot.py::test_extract_preserves_rotated_cropbox_popup_relation_and_exact_page_map` | **198 passati**. |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/residual-isolation`, con i 13 casi d'isolamento della selezione iniziale più `tests/test_note_projection.py::test_offline_cli_reuses_extraction_and_protects_source` e `tests/test_custom_callout_ap_spike.py` | **14 passati, 1 skip** intenzionale. |
| `& $python -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m29_1/residual-worker-calls tests/test_annotations_save.py::test_native_freetext_and_callout_roundtrip tests/test_m16_stress.py::test_close_during_pending_regional_and_annotation_appearance_work tests/test_textual_review_application.py::test_textual_rejects_changed_page_before_issuing_command` | **4 passati**. Verificati lo spike M0 con import dinamico e due callback con import differiti nel worker. |
| Runner con due gruppi sintetici | Il motore importato nel primo gruppo produce una sola diagnosi. Il secondo gruppo passa e il runner restituisce 1. |

La raccolta ordinaria (`& $python -m pytest -q --collect-only`) e quella
del runner (`& $python -m tests.run_suite --collect-only`) coincidono per
ID e molteplicità. **1.685 ID univoci**, di cui **1.677** nel gruppo
ordinario e **8** nel gruppo PDF. Rispetto ai 1.680 ID precedenti c'è
un caso ricollocato e ci sono cinque nuove prove della guardia.
Zero omissioni e zero duplicati. L'esecuzione completa successiva alla
correzione è stata confermata dall'utente con il solo skip storico previsto.
