# fuPDF — M26.6a, revisione testuale simulata

## Consolidamento e perimetro

M26.5 è consolidata in `028623b` sul branch `codex/m25-2b1-note-projection`, con parent `089c940`. Il commit include i dieci percorsi della consegna M26.5. M26.6a è consegnata nel working tree, con indice vuoto. Le fixture e le copie diagnostiche sono locali sotto `tmp/m26_6a/`.

Il punto di ingresso interno `ReviewApplicationBridge.start_textual` avvia la revisione simulata sul documento scelto. Riutilizza `ReviewScheduler`, `ReviewWorker`, il client del worker PDF e il passaggio Qt al servizio delle mutazioni. La revisione multimodale e le altre modalità continuano a usare i propri punti di ingresso.

## Sessione, snapshot e applicazione

1. Il worker proprietario cattura lo snapshot con `ReviewSnapshotStore`. In una singola preparazione esegue M26.1–M26.4b, dalla scansione selettiva alla proiezione delle note, ricostruzione, classificazione, normalizzazione e packing. La preparazione lascia nel worker ledger, binding e cache di geometria limitata.
2. `TextualBatches` offre al simulatore un batch su richiesta. La risposta contiene solo le proposte M26.5 e l'identità locale del batch. Il worker verifica che il batch sia stato consegnato e che la risposta ne riporti l'hash. Ogni richiesta apre quando serve una sola istanza PDF di sola lettura sul thread proprietario e la chiude prima di rispondere. Il worker risolve le proposte con il ledger esistente e recupera quad e Caret a richiesta.
3. Il worker completa la pianificazione prima della prima mutazione. Un duplicato effettivo, anche per una nota copiata tra batch, si applica una volta. Sono trattenute tutte le correzioni incompatibili, comprese sovrapposizioni Delete/Replace e inserimenti concorrenti. Un commento editoriale compatibile può essere applicato sullo stesso testo.
4. La conferma verifica l'identità del file, lo stamp dello snapshot, documento, generazione, numero e ordine degli xref delle pagine. Per il target confronta coordinate di pagina, stream del contenuto e risorse effettive, confrontate con dizionari ordinati e stream decodificati. La stessa prova è ripetuta al consumo del permesso. Gli oggetti annotazione sono esterni al confronto, perciò ogni annotazione accettata lascia eleggibili le successive. Una modifica del contenuto interessato, dell'ordine delle pagine o dell'identità blocca l'applicazione.
5. I range e il Caret verificati diventano `TextRangeTarget` o `TextInsertionTarget` tramite `WorkerTextService`. I commenti usano l'ancoraggio M20 e il fallback solo su pagina unica. I comandi hanno sorgente IA, autore `Revisione IA` e sono inviati dal normale servizio Qt allo stesso dispatcher di annotazioni. M19 gestisce motivo, gruppi nativi, cronologia, eliminazione coordinata e rollback. `Save As` resta un'operazione esplicita.
6. La chiusura o l'annullamento arresta l'ammissione di nuove mutazioni. Le richieste già ammesse esauriscono il proprio scambio IPC. Il rilascio dello snapshot elimina lo stato della sessione e la cache. La cronologia delle mutazioni confermate resta disponibile.

Il report di sessione registra esiti, pagine e tempi. Le geometrie e il ledger restano locali fino alla costruzione del normale DTO di mutazione. Le sole due localizzazioni multipagina rimangono diagnostiche. Citazione ambigua o assente, batch o ID errato, artefatto Unicode e geometria insufficiente non producono oggetti PDF. I tetti interni del replay sono 64 proposte per risposta e 512 per sessione.

## Risultati end-to-end

Nove sessioni su sette sorgenti. Le due sessioni supplementari sono `historical-context` per la citazione ripetuta che si sovrappone ad `historical` e `prova-missing` con un quad rimosso nel provider di test. Il primo caso conserva la ground truth originale e viene affiancato da test di conflitto espliciti. Il secondo verifica il rifiuto per geometria insufficiente nel percorso applicativo.

| Sorgente e sessione | Applicate | Multipagina | Rifiutate |
| --- | ---: | ---: | ---: |
| development | 4 | 1 | 1 |
| essays | 1 | 0 | 1 |
| historical | 3 | 1 | 1 |
| historical-context | 1 | 0 | 0 |
| holdout-schede | 1 | 0 | 0 |
| holdout-stemalive | 1 | 0 | 0 |
| prova | 2 | 0 | 2 |
| prova-missing | 0 | 0 | 1 |
| technical | 1 | 0 | 0 |
| **Totale** | **14** | **2** | **6** |

Il replay controlla le pagine fisiche e gli hash dei batch consegnati rispetto alla baseline. Confronta l'intero manifest M26.4b a identità di sessione ed estrazione escluse e i quad/riferimenti Caret con le geometrie archiviate in M26.5. Ogni sessione applicabile esercita undo, redo e `Save As`. Dopo riapertura separata il verificatore controlla subtype, `/IT`, quad, Caret, autore, payload, motivo, `/IRT`, `/RT`, popup, integrità dei gruppi e assenza di oggetti orfani. Il contenuto delle pagine, CropBox e rotazione coincidono con il PDF sorgente. Lo SHA-256 di ogni sorgente è identico prima e dopo il replay.

I test mirati verificano anche stato modificato e aggiornamento dell'inventario, cancellazione coordinata con undo/redo, rollback durante la scrittura della motivazione, continuazione sulle proposte valide, annullamento e chiusura, separazione delle schede e rifiuto a fronte di una modifica reale al contenuto di pagina nel worker di test.

## Copie diagnostiche

I numeri indicano pagine fisiche del PDF. I percorsi sono relativi alla repository.

| PDF generato con `Save As` | Campione |
| --- | --- |
| [historical-annotated.pdf](tmp/m26_6a/historical-annotated.pdf) | p. 64 Replace su due righe e Delete. P. 217 Replace su residuo conservato. |
| [development-annotated.pdf](tmp/m26_6a/development-annotated.pdf) | p. 101 Replace in nota e nel titolo. P. 103 Replace nello stesso paragrafo che contiene U+FFFD altrove e caso NFC. |
| [essays-annotated.pdf](tmp/m26_6a/essays-annotated.pdf) | p. 37 Replace di «Firenze 1972» nella nota. |
| [prova-annotated.pdf](tmp/m26_6a/prova-annotated.pdf) | p. 1 Insert al Caret e Delete della sola occorrenza selezionata. |
| [holdout-schede-annotated.pdf](tmp/m26_6a/holdout-schede-annotated.pdf) | p. 1 Comment con fallback su pagina unica. |
| [holdout-stemalive-annotated.pdf](tmp/m26_6a/holdout-stemalive-annotated.pdf) | p. 1 Delete nell'elemento corretto. |
| [technical-annotated.pdf](tmp/m26_6a/technical-annotated.pdf) | p. 86 Replace da frammento di packing. |
| [historical-context-annotated.pdf](tmp/m26_6a/historical-context-annotated.pdf) | p. 64 Delete disambiguato dal contesto. |

I PNG Poppler a 96 dpi, le proposte `replay-fixtures.json`, gli esiti `*-result.json`, i DTO `*-models.json` e gli inventari dopo riapertura `*-persisted.json` sono nella stessa cartella. `source-and-copies.json` registra percorsi e hash dei PDF sorgenti e delle copie. Il controllo visivo sulle dieci pagine include righe bersaglio, Caret e icone delle note. I render delle copie finali sono identici a quelli ispezionati. Le pagine storica 64 e sviluppo 101 mostrano la barratura che segue due righe. Le annotazioni già presenti nella sorgente di `essays` risultano ancora presenti.

## Verifica Adobe

Acrobat Reader Desktop 64 bit `26.3.22110.0` mostra a p. 1 di `prova-annotated.pdf` il testo barrato, l'inserimento «lentamente» e le relative motivazioni come risposte sotto `Revisione IA`. Nel campione storico mostra una sola proposta «posizione di neutralità». La selezione dal pannello Commenti porta alla p. 64 ed evidenzia entrambe le righe, con la motivazione nella stessa conversazione.

- In Acrobat controllare anche la nota di `development` a p. 101 e il Comment di `holdout-schede` a p. 1. Verificare proposta, autore, motivazione collegata e selezione esatta. Salvare una copia distinta con Acrobat, riaprirla in fuPDF e ricontrollare gruppi e testo. [Guida Acrobat](https://helpx.adobe.com/ca/acrobat/desktop/share-and-review-documents/review-documents/replace-text.html)
- In InDesign partire dal documento sorgente rimasto invariato dopo l'esportazione. Importare il PDF annotato corrispondente tramite **File → Importa commenti PDF**. Controllare tipo importato, pagina, testo evidenziato e disponibilità di **Accetta** per Replace, Insert e Delete. Dopo ogni accettazione confrontare il testo esatto, inclusi accenti e spazi. Nel campione storico verificare «posizione di neutralità». In `prova` verificare `lentamente ` prima di «slacciarsi» e la cancellazione della sola seconda occorrenza di «La donna». In `development` verificare «missione svolta presso un’impresa» nella nota 74. Ripetere il percorso con le copie del round-trip Acrobat se disponibile. [Guida InDesign](https://helpx.adobe.com/indesign/desktop/collaborate-and-review/share-and-collaborate/import-pdf-comments.html)

`AT-ACROBAT-06..08` **PARZIALE**. Riconoscimento dei tre campioni verificato in lettura. Il salvataggio e la riapertura da Acrobat restano da eseguire. `AT-ACROBAT-09` e `AT-INDESIGN-01..04` **NOT RUN**. InDesign non risulta installato tra le applicazioni rilevate. Per la prova servono l'applicazione e la coppia editoriale sorgente/export effettiva per ciascun caso.

## Benchmark e regressioni

Tempi effettivi di un replay locale, con altri controlli in corso nella stessa macchina. La colonna applicazione include il transito Qt. Il totale arriva al rilascio della sessione, prima di scrittura del report, undo/redo, `Save As`, ispezione e rendering. Nella scansione iniziale le pagine RAW sono quelle selezionate da M26.1. La localizzazione ha aperto RAW supplementare su 0–2 pagine per sessione campione. Il processo Qt del replay verifica l'assenza di `pymupdf` prima e dopo ogni test.

| Sessione | Snapshot ms | Preparazione ms | Packing ms | Localizzazione ms | Target ms | Applicazione ms | Totale ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 62 | 12451 | 488 | 211 | 76 | 643 | 15049 |
| essays | 159 | 8235 | 335 | 153 | 10 | 1947 | 11612 |
| historical | 64 | 16845 | 493 | 234 | 14 | 435 | 19098 |
| historical-context | 64 | 15229 | 397 | 137 | 6 | 128 | 16781 |
| holdout-schede | 63 | 400 | 13 | 40 | 5 | 17 | 868 |
| holdout-stemalive | 95 | 3647 | 156 | 124 | 5 | 81 | 4678 |
| prova | 63 | 305 | 8 | 80 | 5 | 66 | 967 |
| prova-missing | 32 | 229 | 6 | 10 | 0 | 0 | 509 |
| technical | 63 | 5194 | 318 | 23 | 6 | 367 | 6470 |

| Comando | Risultato |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest tests/test_textual_review_application.py tests/test_review_application.py -q -k 'not worker_rejects_changed_page_and_tampered_snapshot_evidence' --basetemp tmp/m26_6a/gui-proof` | 20 passati, un test worker eseguito in un processo separato. |
| `.venv/Scripts/python.exe -m pytest tests/test_editorial_localization.py tests/test_editorial_batches.py tests/m26_note_geometry_cases.py tests/test_normalization_ledger.py -q --basetemp tmp/m26_6a/pdf-regression` | 95 passati. |
| `.venv/Scripts/python.exe -m pytest tests/test_review_application.py::test_worker_rejects_changed_page_and_tampered_snapshot_evidence -q --basetemp tmp/m26_6a/pdf-worker-guard` | 1 passato. |
| `.venv/Scripts/python.exe -m pytest tmp/m26_6a/test_corpus.py -q --basetemp tmp/m26_6a/corpus-final-proof` | 9 sessioni passate. |
| `git diff --check` e `git diff --cached --exit-code` | Controllo diff superato e indice vuoto. |

## Accettazione e M26.6b

`AT-TEXTAPP-01..03` coperti dai test mirati. `AT-TEXTAPP-04` coperto per rendering, ispezione visiva e riapertura tecnica. I gate manuali hanno gli esiti distinti sopra. La preparazione usa il worker unico e può ritardare altre richieste di quella scheda fino al termine della richiesta. I casi con sospetto stato incerto interrompono il job ed espongono gli esiti precedentemente confermati. L'attivazione utente, la scelta dei provider, il prompt editoriale e l'autorizzazione del percorso di produzione appartengono a M26.6b e richiedono un incarico separato.
