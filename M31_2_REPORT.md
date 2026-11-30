# fuPDF M31.2 — Rimozione dell'esportazione del testo strutturato

## Consolidamento M31.1

Il commit `d6a409a` sul branch `codex/m31-1-multimodal-localization`
registra la verifica indipendente del PDF annotato. Tutti i 46 interventi
sono stati applicati correttamente e sono stati preservati la geometria
delle correzioni precedenti e il contenuto originale. La lieve
sovrapposizione delle icone delle motivazioni a p. 257 è documentata come
difetto estetico non bloccante. Il report M31.1, la roadmap e i criteri di
accettazione riportano entrambi gli esiti.

## Componenti rimossi

- `app/main_window.py` perde la voce **Esporta testo strutturato…**, il
  dialogo JSON, la gestione del suo stato e i messaggi di avanzamento, successo
  ed errore. La voce aveva un solo punto d'accesso e nessuna scorciatoia dedicata.
- `app/text_export.py` conteneva il controller Qt usato esclusivamente
  dalla voce rimossa, compresi il thread di orchestrazione, la coda dei risultati
  e il timer di polling.
- `tests/test_structured_text_ui.py` copriva l'orchestrazione del dialogo.
  Il nuovo test del menu File in `tests/test_review_dialog.py` controlla le
  azioni disponibili a finestra vuota e con un PDF, e apre il dialogo di revisione.

## Infrastrutture preservate

Il servizio diagnostico `services/structured_text_export.py` e il protocollo
worker `STRUCTURED_TEXT_PAGE` sono ancora usati dai test di estrazione, di
scrittura atomica JSON e di de-sillabazione. Conservano gli stessi controlli
su generazione, hash, dimensione e percorso del temporaneo.

Il motore mantiene l'estrazione nativa, i paragrafi e l'ordine di lettura,
il riconoscimento delle note, DocumentIR e le rappresentazioni intermedie,
la normalizzazione e il recupero Unicode, i batch testuali e i due localizzatori.
Restano disponibili le basi diagnostiche per un eventuale futuro PDF–DOCX.
I controlli di isolamento mantengono PyMuPDF nel processo PDF e fuori da Qt.

README, guida ai contributi e documenti normativi descrivono il JSON come
strumento diagnostico interno. La roadmap registra M32 per divisione ed
estrazione di pagine, M33 per la rifinitura estetica e M34 per il collaudo,
packaging e release v0.20.0.

## Verifiche mirate

Eseguite da PowerShell con `$env:QT_QPA_PLATFORM='offscreen'` e il runtime
della workspace. I provider di revisione hanno risposto in memoria, senza
chiamate API reali.

```powershell
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m31_2/pytest_startup tests/test_startup_pdf_paths.py -k 'empty or single'

& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m31_2/pytest_targeted `
  tests/test_review_dialog.py::test_file_menu_has_document_actions_and_review `
  tests/test_review_dialog.py::test_configuration_and_explicit_launch `
  tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths `
  tests/test_review_application.py::test_offline_pipeline_worker_undo_redo_then_user_save `
  tests/test_review_application.py::test_multimodal_reflow_ligature_and_graphic_boundaries `
  tests/test_textual_review_application.py::test_textual_simulation_native_undo_redo_delete_and_save `
  tests/test_textual_review_provider.py tests/test_structured_text.py `
  tests/test_m24_dehyphenation.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py
```

- Avvio da `main()`, con e senza PDF, e chiusura regolare → **2 passati**.
- Menu File, revisione multimodale e testuale con applicazione nativa e
  persistenza, ed estrazione diagnostica M24 → **100 passati, 5 saltati**.
  Le cinque prove facoltative richiedono `FUPDF_TEST_CORPUS`, assente nella
  configurazione della prova.
- **AT-EXPORT-01/02 PASS** per i casi automatici eseguiti. La ricerca nel
  sorgente dell'app non ha trovato riferimenti residui al controller,
  all'azione o al dialogo rimossi.
- Il primo tentativo del gruppo di regressione si è fermato alla preparazione
  delle fixture che richiedevano la cartella padre di `--basetemp`. La cartella
  è stata creata prima di ripetere il gruppo.
- `git diff --check` → PASS. M31.2 resta non committata con indice Git vuoto.

## Limiti residui

La sovrapposizione estetica già registrata per M31.1 resta aperta. Il collaudo
Qt del menu è automatizzato in modalità offscreen. La suite completa,
packaging e prove Adobe manuali sono fuori dal collaudo M31.2.
