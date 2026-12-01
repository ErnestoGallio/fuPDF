# fuPDF · M35.1 · Divisione ed estrazione PDF

## Base e perimetro

Il branch `codex/m35-1-permissive-derivation` parte da `9a91775`, verificato
contro `origin/main`. Il confronto usa il motore del tag `v0.20.0`
(`75c4211`). La richiesta M35.1 aggiorna le regole M32 per le strutture
accessorie in DERIVE-01. In DERIVE-02 cambia l’avvertenza del dialogo.
L’accettazione copre AT-DERIVE-12–14 e le regressioni AT-DERIVE-01–11.

## Audit delle condizioni di blocco

| Controllo in v0.20.0 | Effetto precedente | Trattamento M35.1 |
| --- | --- | --- |
| Catalogo fuori dagli insiemi statici e di navigazione | Qualsiasi chiave aggiuntiva bloccava le selezioni parziali, compresa `/FICL:Enfocus`. | Rimuove le radici documentali accessorie. Mantiene e valida gli oggetti condivisi richiesti dalle pagine. |
| `/StructTreeRoot`, alberi `/Names` diversi da `/Dests`, `/AF` e allegati incorporati | Blocco delle selezioni parziali anche con pagine, risorse e annotazioni integre. | Rimuove tag e allegati documentali dai sottoinsiemi. Mantiene i file allegati alle annotazioni compatibili, e gli allegati documentali nell’integrale quando la loro struttura è verificabile. |
| `/AcroForm`, `/Widget`, firma o certificazione | Rifiutava campi, widget, forme malformate o con chiavi oltre `/Fields`, `/DA`, `/DR`, e PDF con firme o `/Perms`. | Mantiene il dizionario vuoto compatibile. Può usare le appearance statiche dei widget con resa verificabile. Elimina campi firma invisibili, certificazione e relative strutture. |
| Azioni documentali, di pagina e di annotazione | Blocco per le azioni di pagina e per le azioni associate a un commento. Blocco per azioni non supportate, multiple o concatenate e destinazioni senza risoluzione. | Rimuove azioni accessorie. Mantiene la navigazione valida, tronca le catene compatibili e disattiva o rimuove i link irrisolti. Mantiene l’aspetto visibile dei link disattivati. |
| Segnalibri, destinazioni ed etichette | Il fallimento della proiezione o del confronto di una struttura di navigazione impediva la pubblicazione. | Proietta le strutture valide. Rimuove alberi di segnalibri ed etichette illeggibili e destinazioni con nome irrisolte quando individuate in proiezione. |
| Relazioni multipagina | Rifiutava ogni relazione `/IRT`, `/Parent` o `/Popup` che attraversava la selezione. | Conserva le relazioni interne. Una risposta ordinaria può restare come commento autonomo. Una separazione che altera una correzione, la motivazione o il popup blocca l’operazione. |
| Vincoli essenziali | Revisioni, identità, destinazioni, accesso al PDF, snapshot, risorse, contenuto, quads, Replace incompleti, riferimenti, cancellazione e pubblicazione. | Mantiene questi controlli. Esplicita la verifica degli oggetti esclusi e il motivo quando il candidato riaperto diverge. |

L’inventario ha letto 41 PDF nelle cartelle di corpus M32, nel corpus di
test e al primo livello di Desktop e Download. Ha rilevato tag e
segnalibri, livelli OCG, profili `/OutputIntents`, moduli vuoti con risorse,
destinazioni con nome e annotazioni native. La ricerca nelle sottocartelle
editoriali ha individuato altri 14 PDF Enfocus, da 104 a 514 pagine. Il
catalogo di tutti e 14 aveva `/FICL:Enfocus` come riferimento indiretto
insieme a `/Metadata` e a un dizionario `/AcroForm` senza campi. I due
campioni operativi riproducono il blocco M32. L’identità del file della
segnalazione iniziale non è confermata.

## Politica e verifica

- **Conserva** contenuto nativo, box, rotazione, font, immagini, vettori,
  profili di stampa, configurazioni dei livelli e annotazioni, compresi
  dizionari, geometrie, appearance, popup e motivazioni. La radice di
  catalogo di un produttore può sparire mentre gli oggetti richiesti dal
  grafo delle pagine restano accessibili.
- **Adatta** segnalibri ed etichette agli indici di output. Conserva
  destinazioni valide ed elimina i collegamenti alle pagine scartate.
  Stacca le risposte prive di dipendenza editoriale. Converte i widget con
  appearance verificabile in contenuto statico con `bake(annots=False)`.
  Il confronto della conversione protegge gli stream originari, i
  dizionari delle annotazioni e la resa.
- **Rimuove** strutture proprietarie di catalogo, tag incompatibili con
  la selezione, azioni, dati di certificazione e accessori con riferimenti
  esclusi. Le categorie di log usano nomi strutturali noti e contatori,
  senza valori, testo, nomi arbitrari delle chiavi o percorsi del PDF.
- **Rifiuta** una trasformazione di cui non può dimostrare la conservazione.
  Vale per protezioni, rappresentazioni XFA attive, appearance mancanti o
  ambigue, differenze di visibilità tra schermo e stampa, firme con
  apparenza visibile o valore firmato visibile, relazioni editoriali
  interrotte, e dipendenze indispensabili che trattengono oggetti esclusi.

Il worker mantiene il confronto fra la revisione live e il suo snapshot.
Dopo la proiezione verifica le pagine nell’ordine richiesto, il testo
estraibile, i box, i quads, le correzioni raggruppate e gli stream
decodificati di risorse e appearance. Riapre il candidato, ricontrolla
grafo e navigazione, verifica che gli xref esclusi siano stati rimossi
e ripete il confronto visivo nei casi di conversione dei widget. La
rimozione di un riferimento privato nella fixture Enfocus elimina lo
stream escluso, mentre la risorsa OCG condivisa rimane integra. Le risorse
effettivamente condivise fra pagine restano disponibili. La verifica
opera sulle dipendenze PDF e sugli oggetti identificabili per pagina.

Il confronto dei pixel usa raster temporanei per la verifica. I PDF
risultanti conservano stream e risorse native. Il worker persistente
mantiene la sola sessione PDF scrivibile e apre al più un’istanza
temporanea alla volta. Restano applicati il confine di annullamento,
il controllo d’identità, la preparazione di tutti i candidati prima
della pubblicazione, il ripristino e l’installazione atomica di ogni
file. Non occorre un’approvazione architetturale ulteriore.
[PyMuPDF Document, selezione, bake e salvataggio](https://pymupdf.readthedocs.io/en/latest/document.html)

## Matrice prima e dopo

| Caso | v0.20.0 | M35.1 |
| --- | --- | --- |
| Due Enfocus reali con preflight indiretto e forma vuota | Rifiuto in selezione parziale | Divisione ed estratto non consecutivo validati |
| Tag, tag con livelli e tag con segnalibri | Rifiuto in selezione parziale | Derivati validati con testo, pixel e navigazione pertinente |
| Profilo di stampa, OCG, navigazione sana e AcroForm vuoto | Conservati | Conservati |
| Chiavi vendor arbitrarie, anche con nome PDF escaped | Rifiuto parziale e conservazione nell’integrale | Rimosse senza perdita di risorse condivise |
| Fixture combinata con allegato, azioni, tag, campo e certificazione | Rifiuto | Campo statico, nota e livelli conservati, certificazione e accessori esclusi |
| Allegato a livello documento | Rifiuto parziale e conservazione integrale | Rimozione parziale e conservazione integrale |
| Azioni concatenate, link irrisolti e link visibili verso una pagina esclusa | Rifiuto di alcuni casi e rimozione dei link esclusi | Azione principale valida conservata, link irrisolto rimosso o disattivato, bordo visibile conservato |
| Risposta ordinaria separata | Rifiuto | Commento autonomo con testo e popup |
| Gruppo o motivazione editoriale separati | Rifiuto | Rifiuto specifico |
| XFA attivo, firma visibile, campo con resa dipendente dalla vista, dipendenza essenziale esclusa | Rifiuto dei casi rilevati dall’audit | Rifiuto motivato e destinazione intatta |
| Sette strumenti, incluse correzioni native con motivazioni ancora in memoria | Conservati | Conservati su split, estratto e riapertura modificabile in fuPDF |

## Corpus e artefatti

Il confronto indipendente ha coperto 12 sorgenti reali. Per ciascun
derivato ha verificato numero e ordine delle pagine, stream di pagina,
testo nativo, box e rotazione, annotazioni selezionate, rendering
MuPDF con e senza annotazioni e riferimenti a profili di stampa e livelli.
Gli hash dei sorgenti sono rimasti identici.

| Sorgente | Divisione | Estrazione |
| --- | --- | --- |
| Enfocus, 104 pagine | 52 + 52 | 1, 35, 104 |
| Enfocus, 226 pagine | 113 + 113, nove annotazioni native incluse | 1, 76, 226 |
| PDF con tag e livelli, 2 pagine | 1 + 1 | 1, 2 |
| PDF con tag e segnalibri, 6 pagine | 3 + 3 | 1, 3, 6 |
| Profilo di stampa, 3 pagine | 1 + 2 | 1, 3 |
| Livelli, destinazioni, modulo vuoto e tre campioni del corpus | PASS su tutti | PASS con selezioni non consecutive |
| Prova editoriale ricostruita M32, 19 pagine | 6 + 7 + 6, 46 interventi | 1, 4, 7, 11, 14, 17, 20 interventi |

La verifica editoriale M32 ha anche confrontato le motivazioni, le geometrie
dei caratteri, le etichette e ogni dizionario nativo. Poppler 26.11.0
ha prodotto PNG identici a 90 DPI per Enfocus 104 pagina 35, il profilo
di stampa pagina 1, la prova editoriale pagina 17 e il modulo sintetico
pagina 1 rispetto alle rispettive pagine negli estratti. Poppler ha
segnalato gli stessi font di fallback per il modulo sorgente e derivato.

Nella copia di lavoro del collaudo, `output/pdf/m35_1/` contiene
`enfocus-104-extract-1.pdf`, `profilo-stampa-extract-1.pdf` e
`modulo-statico.pdf`. La sottocartella `verifica-editoriale/` contiene
l’estratto con motivazioni e le tre parti della prova editoriale. Gli
esempi e gli script di verifica rimangono in directory locali ignorate
da Git.

## File modificati

- `worker/derived_structure.py`, `derived_objects.py` e `derived_forms.py`
  nel pacchetto applicativo gestiscono la proiezione, i nomi PDF e i moduli.
- `worker/derived_documents.py` e `document_service.py` riportano gli esiti
  al dialogo e registrano i dettagli diagnostici nel worker.
- `app/derivation_dialog.py` mostra l’avvertenza richiesta.
- `tests/pdf_engine/test_derived_transactions.py`,
  `tests/pdf_engine/test_permissive_derivation.py` e
  `tests/test_derivation_ui.py` aggiornano le aspettative M32 e coprono
  la nuova politica.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md` e
  `ROADMAP.md` recepiscono il contratto M35.1.

## Prestazioni

Misure del worker su Windows con PyMuPDF 1.28.2, includendo preflight,
snapshot, candidati, validazione e pubblicazione. Le mediane dei casi
confrontabili derivano da cinque misure alternate per versione, dopo una
coppia di riscaldamento. La validazione visiva indipendente è fuori dal
tempo del worker.

| Caso | v0.20.0 | M35.1 | Variazione |
| --- | ---: | ---: | ---: |
| Prova M32, divisione 6 + 7 + 6 | 1.972 ms | 2.334 ms | +18,4% |
| Prova M32, estratto di sei pagine | 1.091 ms | 1.213 ms | +11,2% |
| Modulo vuoto, divisione 4 + 3 + 2 + 17 | 1.282 ms | 1.186 ms | -7,5% |
| Modulo vuoto, estratto di cinque pagine | 484 ms | 524 ms | +8,3% |

Sui due campioni Enfocus, v0.20.0 terminava con un rifiuto. M35.1 ha
registrato mediane di 22,59 s e 40,50 s per la divisione di 104 e
226 pagine, e 8,84 s e 15,74 s per gli estratti di tre pagine.
Per questi tempi la baseline disponibile è un esito di rifiuto.

## Test e accettazione

Comandi PowerShell dalla radice del repository.

```powershell
& .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m35_1/pytest_engine_policy tests/pdf_engine/test_derived_transactions.py tests/pdf_engine/test_permissive_derivation.py

$env:QT_QPA_PLATFORM='offscreen'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_1/pytest_ui_final tests/test_derivation_ui.py tests/test_derived_documents.py tests/test_review_dialog.py::test_file_menu_has_document_actions_and_review tests/test_save_m15.py::test_save_as_reserves_target_against_other_saves_and_open

$env:QT_SCALE_FACTOR='1.5'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_1/pytest_ui150 tests/test_derivation_ui.py::test_historical_selection_and_tagged_pdf tests/test_derivation_ui.py::test_thumbnail_wheel_uses_logical_pixels_and_native_touchpad_deltas tests/test_derivation_ui.py::test_screenshots_and_dpi tests/test_derivation_ui.py::test_write_and_validation_failures_stay_visible
Remove-Item Env:QT_SCALE_FACTOR

& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_1/pytest_regressions tests/test_save_m15.py::test_save_checkpoint_generation_and_undo_redo tests/test_save_m15.py::test_save_as_source_unchanged_and_following_save tests/test_review_snapshot.py::test_clean_capture_and_controlled_lifecycle tests/test_review_snapshot.py::test_unsaved_create_delete_snapshot_immutability_and_undo_redo tests/test_review_snapshot.py::test_extract_preserves_rotated_cropbox_popup_relation_and_exact_page_map tests/test_document_lifecycle.py::test_file_resolution_never_runs_on_gui_thread_and_cancels_on_app_close
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_1/pytest_protected tests/test_document_lifecycle.py::test_open_error_has_no_ghost_session_or_worker

$env:PYTHONPATH='src;.'
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/audit.py
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/audit_enfocus.py
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/corpus.py
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/run_enfocus.py
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/verify_editoriale.py derive
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/verify_editoriale.py verify
& .venv/Scripts/python.exe -B -X utf8 tmp/m35_1/benchmark.py
git diff --check
git diff --cached --exit-code
```

| Gruppo | Esito |
| --- | --- |
| Motore e transazioni M32/M35.1 | 29 passati |
| Qt offscreen al 100%, IPC, menu e riserve | 15 passati |
| Qt offscreen al 150% | 4 passati |
| Save, Save As, snapshot e ciclo di vita | 6 passati |
| Apertura non valida, cifrata e con password proprietario | 7 passati |
| Corpus reale, compresa la verifica indipendente delle motivazioni | PASS |
| Controllo del diff e indice Git | PASS |

- **AT-DERIVE-01–11 PASS** nelle regressioni mirate e nella prova
  editoriale, con AT-DERIVE-09 aggiornato alla politica dei widget.
- **AT-DERIVE-12 PASS** sul corpus Enfocus e con tag, e sulla fixture
  con più strutture accessorie.
- **AT-DERIVE-13 PASS** per appearance dei campi, firme invisibili,
  correzioni native e rifiuti verificati senza pubblicazione.
- **AT-DERIVE-14 PASS** in Qt offscreen con il worker di produzione.
- **Collaudo manuale M35.1 PASS**, confermato dall’utente in M35.2.
- **Adobe Acrobat e Adobe InDesign NOT RUN** per i PDF derivati.
  La suite completa resta da eseguire separatamente.

## Limiti

Restano esclusi i moduli dinamici la cui resa dipende da XFA o dalla
rigenerazione delle appearance, i campi con comportamento grafico diverso
tra stampa e schermo e le firme visibili. Il worker rifiuta questi casi
quando la trasformazione cambierebbe la resa o suggerirebbe che la firma
vale per il derivato. Restano bloccati anche i gruppi editoriali o popup
che attraversano il confine senza un adattamento sicuro, e i grafi
indispensabili con riferimenti esclusi, ambigui o non validi.
