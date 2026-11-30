# fuPDF — M32.1 · Motore di divisione ed estrazione PDF

## Consolidamento M31.2

Il commit `ad25876` sul branch `codex/m31-1-multimodal-localization` consolida
la rimozione dell'esportazione di testo strutturato dal desktop. Il test del
menu File è passato. Le altre verifiche M31.2 sono in `M31_2_REPORT.md`.

## Scelta tecnica

La prova con `insert_pdf()`, copiando pagine in un nuovo documento, ha perso
popup, risposte e identificativi nativi. Quel percorso richiederebbe la
ricostruzione delle relazioni e di parte delle strutture a livello documento.
La selezione su una copia indipendente conserva gli oggetti delle pagine.
Nella versione in uso, `Document.select()` può eliminare chiavi del catalogo,
numerazione logica e interi rami di segnalibri. Il motore ripristina le chiavi
supportate, proietta le regole di numerazione e mantiene gli antenati utili
prima di selezionare le pagine. [API PyMuPDF Document](https://pymupdf.readthedocs.io/en/latest/document.html)

## Architettura e contratto

- `DERIVE_PDF` usa nel messaggio gli identificativi di documento, generazione
  e richiesta. Il payload contiene `mode` (`extract` o `split`), `indices`,
  `revision`, `targets` e `overwrite`. Ogni destinazione contiene il percorso
  canonico e l'identità attesa del file esistente, oppure null.
- `extract` ordina e deduplica la selezione. `split` accetta separatori
  distinti e termina ogni gruppo dopo la pagina indicata. L'ordinale mostrato
  all'utente si converte sottraendo uno. Le etichette di pagina sono indipendenti.
  Per esempio, in un PDF da 42 pagine `indices=[14, 29]` produce gruppi da
  15, 15 e 12 pagine.
- Il worker verifica identità e revisione e cattura uno snapshot del PDF
  corrente, comprese le modifiche confermate in memoria. Per ogni risultato
  apre una copia temporanea dello snapshot, seleziona le pagine, scrive il
  candidato, chiude la copia e riapre il candidato per validarlo. Il worker
  mantiene una sola sessione aperta per il PDF dell'utente e al massimo
  un'istanza temporanea alla volta.
- La validazione riusa il controllo strutturale di Save As e il suo
  controllo del testo nativo e della geometria. Confronta il grafo proiettato
  delle pagine e verifica le destinazioni dopo la riapertura. I PDF passano
  alla pubblicazione solo quando tutti i candidati sono stati validati.
- Il risultato riporta la revisione, il numero di pagine di ogni PDF,
  i tempi per fase ed eventuali percorsi di pulizia. L'annullamento è
  associato alla richiesta ed è effettivo fino all'inizio della pubblicazione.
  La pubblicazione usa una rinomina senza sovrascrittura su Windows e un
  hard link su POSIX. In caso di errore ripristina le destinazioni autorizzate
  dai temporanei fratelli. Se un altro processo impedisce il ripristino,
  conserva e segnala i percorsi di recupero.
- La futura interfaccia dovrà riservare le destinazioni rispetto alle schede
  aperte e alle scritture in corso, come per Save As.

## Conservazione e casi particolari

| Struttura | Comportamento |
| --- | --- |
| Pagine e risorse | Mantiene stream di testo, immagini, vettori, risorse e font, inclusi ToUnicode, box e rotazioni. |
| Annotazioni | Mantiene dizionari, geometria, appearance stream, identificativi, popup, risposte e gruppi nativi Replace/Delete/Insert. Una relazione fra annotazioni che attraversa il confine della selezione blocca l'operazione. |
| Link | Conserva i link interni diretti e con nome verso pagine incluse e rimuove quelli verso pagine escluse. Mantiene le azioni esterne URI, GoToR e Launch. Destinazioni irrisolte e azioni multiple o concatenate bloccano una selezione parziale. |
| Segnalibri e numerazione | Mantiene la gerarchia pertinente. Un antenato utile con destinazione esclusa resta come titolo privo di azione. Proietta la numerazione logica preservando stile, prefisso e valore, anche dopo un salto di pagine. |
| Metadati e livelli | Conserva i dati Info, i metadati XMP e le configurazioni dei livelli OCG. La fixture sintetica verifica metadati, configurazione OCG e resa grafica. |
| Allegati | Mantiene gli allegati di documento nell'estrazione integrale. La selezione parziale li rifiuta e conserva gli allegati delle pagine selezionate quando il loro grafo è verificabile. |
| Moduli, firme e protezione | Moduli interattivi, firme e permessi di certificazione bloccano la derivazione. I PDF protetti sono già rifiutati in apertura. |
| Altre strutture | La selezione parziale rifiuta strutture globali che richiederebbero una proiezione specifica, per esempio la struttura dei PDF con tag e le azioni di apertura. L'estrazione integrale richiede equivalenza del grafo del documento. |

La pubblicazione è atomica per singolo file. Un arresto del processo o
un'interferenza esterna durante la pubblicazione del gruppo può lasciare
risultati parziali o file di recupero. Il protocollo delimita questo punto
con un controllo di annullamento immediatamente prima della pubblicazione.

## Verifica del corpus locale

Il PDF originariamente indicato in `tmp/m31_1/final` era assente. Il sorgente
locale e tutte le risposte archiviate erano disponibili. Il replay con
trasporto simulato ha riprodotto **46/46** esiti e geometrie di localizzazione
del registro finale M31.1. La copia ricostruita è in `tmp/m32_1/reconstructed`.
SHA-256 della copia `5aae98aeea0bf2e06d353be5277a0b24f304cdf7c21819e06f73902d174cfcd4`.

| PDF locale in `tmp/m32_1/pdf` | Pagine fisiche sorgente | Interventi | Byte |
| --- | --- | ---: | ---: |
| `parte-01-06.pdf` | 1–6 | 16 | 618995 |
| `parte-07-13.pdf` | 7–13 | 10 | 241009 |
| `parte-14-19.pdf` | 14–19 | 20 | 777499 |
| `estratto-01-04-07-11-14-17.pdf` | 1, 4, 7, 11, 14, 17 | 20 | 1049697 |

La divisione contiene ciascuno dei 46 interventi una volta sola. L'estratto
contiene tutti i 20 interventi delle sei pagine. Per ciascuno è stato verificato
il contenuto della motivazione nel commento o nella risposta nativa collegata.
Sono risultati identici stream di pagina, testo nativo e geometria dei glifi,
box, rotazione, etichette, oggetti delle annotazioni e pixel MuPDF con e senza
annotazioni per tutte le 25 pagine di output. Le tre renderizzazioni Poppler
della pagina fisica 17 a 90 DPI hanno prodotto lo stesso PNG. Il confronto
visivo sintetico ha incluso il testo, l'immagine, il vettore e le note.
Il sorgente ricostruito ha mantenuto lo stesso hash.

In questo run locale Windows con PyMuPDF 1.28.2, il worker ha impiegato
**1,454 s** per la divisione, di cui 166 ms per lo snapshot e 1.255 ms
per scrittura e validazione dei candidati, e **0,772 s** per l'estratto,
di cui 162 ms per lo snapshot e 599 ms per il candidato. La verifica
indipendente dei quattro output ha richiesto **2,643 s**.

## Verifiche mirate

Comandi eseguiti dalla radice del repository in PowerShell.

```powershell
$env:QT_QPA_PLATFORM='offscreen'
& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m31_2/pytest_recheck tests/test_review_dialog.py::test_file_menu_has_document_actions_and_review

& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_1/pytest_final_ipc `
  tests/test_derived_documents.py `
  tests/test_save_m15.py::test_save_checkpoint_generation_and_undo_redo `
  tests/test_save_m15.py::test_save_as_source_unchanged_and_following_save `
  tests/test_review_snapshot.py::test_clean_capture_and_controlled_lifecycle `
  tests/test_review_snapshot.py::test_unsaved_create_delete_snapshot_immutability_and_undo_redo `
  tests/test_review_snapshot.py::test_extract_preserves_rotated_cropbox_popup_relation_and_exact_page_map `
  tests/test_document_lifecycle.py

& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m32_1/pytest_ipc_verified tests/test_derived_documents.py
& .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m32_1/pytest_engine_verified tests/pdf_engine/test_derived_transactions.py

$env:PYTHONPATH='src;.'
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_1/replay_corpus.py reconstructed
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_1/verify_corpus.py derive
& .venv/Scripts/python.exe -B -X utf8 tmp/m32_1/verify_corpus.py verify
git diff --check
git diff --cached --exit-code
```

- Menu File M31.2 → **1 passato**.
- Regressione locale IPC, Save As, snapshot e ciclo di vita → **35 passati**.
  Il sandbox Windows bloccava l'hard link usato dalla prova di regressione.
  Il test è passato con l'esecuzione locale autorizzata.
- IPC M32.1, inclusi revisione, generazione e documento obsoleti → **4 passati**.
- Transazioni e casi particolari nel processo di test del motore →
  **16 passati**. Incluse destinazioni create nel frattempo, rollback,
  annullamento, errori di scrittura e prefissi Unicode.
- Replay e confronto del corpus locale → **PASS**. Il replay ha richiesto il
  loopback di asyncio fuori dal sandbox. Il provider era simulato.
- `git diff --check` e controllo dell'indice Git → **PASS**.

## Accettazione

- **AT-DERIVE-01 PASS** — divisione ed estrazione, ordine, box, rotazioni,
  testo e risorse.
- **AT-DERIVE-02 PASS** — sette strumenti nativi, gerarchie, navigazione,
  metadati e modifica di una Text Box nel PDF derivato riaperto in fuPDF.
- **AT-DERIVE-03 PASS** — stato non salvato, identità, annullamento, pubblicazione
  e rollback. PyMuPDF è rimasto fuori dal processo Qt.
- **AT-DERIVE-04 PASS** — verifica sul corpus ricostruito dai dati M31.1.
- **Adobe Acrobat e InDesign — NOT RUN.**

Prima del consolidamento è stata ripetuta la verifica indipendente dei
quattro PDF. Il controllo ha confermato tutti i 46 interventi nelle tre parti
e tutti i 20 interventi nell’estratto, con le motivazioni, la geometria, i
metadati e i pixel attesi. Corpus, script locali
di verifica e PDF risultanti sono esclusi da Git.

## Chiusura M32

L’utente ha confermato il collaudo manuale Windows di divisione, estrazione
e scorrimento delle miniature. M32.3 è accorpata alle verifiche integrate
già effettuate. Il caso circoscritto del dizionario AcroForm vuoto è
documentato in [M32.2a](M32_2A_REPORT.md). Le verifiche Adobe Acrobat e
InDesign sui derivati restano **NOT RUN**.
