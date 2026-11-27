# fuPDF — M26.1 Acquisizione geometrica selettiva

## Consolidamento M25

Sul branch `codex/m25-2b1-note-projection`, il commit locale `d3e604b`
consolida M25.2b.1–M25.2b.4a e `TEXTUAL_REVIEW_ARCHITECTURE_AUDIT.md`.
Prima del commit, il verificatore dell’audit ha confermato HEAD
`1518c9df87bbec850ccc2c59a9acddb72ca9aa29`, indice vuoto, integrità byte per
byte dei 40 percorsi M25 preesistenti e identità dei cinque PDF. Lo staging è
stato limitato ai 40 percorsi del manifest e al report. Gli script sperimentali,
i PDF e le diagnostiche restano in `tmp/`. M26.1 resta nel working tree.

## Implementazione

`scan_note_geometry(document, mode="selective")` opera sul thread del
proprietario del PDF. Restituisce `PageEvidence`, `NoteDiagnostics`, modalità
effettiva, conteggi, tempi e l’eventuale motivo del fallback. La modalità
`"full"` richiama l’estrattore M25 per tutte le pagine e costituisce il
riferimento diagnostico. Il banco di misura da riga di comando apre una
sorgente validata, usa un solo PDF per esecuzione e lo chiude prima di B1/B2b.

1. L’acquisizione content-only in ordine nativo raccoglie TEXT, DICT e
   separatori vettoriali. La concatenazione delle righe con LF deve coincidere
   esattamente con il testo nativo.
2. Il detector 4a produce ipotesi di note, richiami, sezioni e continuazioni.
   La selezione usa tutte le loro righe, comprese quelle incerte, contese e con
   evidenze negative. L’assenza di quads nella prima passata lascia aperta la
   valutazione della certezza.
3. Sulle pagine richieste si confrontano testo nativo, inventario ordinato,
   identità e intervalli di riga, bbox, orientamento e fatti degli span fra
   DICT e RAWDICT. Si convertono in quads soltanto le righe richieste.
   `geometry_acquired=False` indica acquisizione omessa. Una riga acquisita
   conserva uno slot per offset e usa `None` per i quads mancanti o invalidi.
4. Il detector definitivo usa le righe idratate. Una discordanza di binding
   o una nuova posizione fuori dalla selezione fa scartare tutta la passata
   provvisoria e rieseguire l’estrazione completa. Il fallback sull’intero
   documento conserva un’unica base per decisioni che attraversano le pagine.
   Un singolo glifo con geometria invalida rimane evidenza negativa.
5. Gli stessi output alimentano `project_notes` e `reconstruct_projected`.
   B2b usa il contesto nativo M24, le regole di confine esistenti e
   `NormalizationLedger`. Il benchmark termina con il ledger, prima di
   eventuali costruzioni o serializzazioni di EditorialDocumentIR.

Il prototipo D recuperava già intere righe candidate. M26.1 conserva questa
granularità e aggiunge il controllo dell’intero inventario sulle pagine
richieste, uno stato esplicito di acquisizione, la verifica delle posizioni
definitive e il fallback. RAWDICT materializza temporaneamente i record
carattere di tutta la pagina richiesta. L’estrattore conserva quads solo sulle
righe selezionate. [API TextPage di PyMuPDF](https://pymupdf.readthedocs.io/en/latest/textpage.html)

## Parità editoriale

Ogni PDF ha prodotto gli stessi risultati in due prove per modalità. Per i
cinque PDF dell’audit coincidono anche il digest delle diagnostiche 4a
registrato da C e D e i conteggi di selezione di D. I confronti hanno incluso
inventario e testo nativi, candidati e stati, note e segmenti, richiami,
collegamenti, intervalli sorgente, geometrie di tutte le righe richieste,
decisioni e conflitti B1, paragrafi con porzioni, batch, confini, provenienza
e operazioni del ledger.

| PDF | Note candidate | Richiami | Sezioni | Continuazioni contese | Ammesse / escluse | Note multipagina | Paragrafi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 169 | 157 | 0 | 0 | 135 / 34 | 3 | 1.600 |
| historical | 328 | 327 | 0 | 0 | 287 / 41 | 4 | 924 |
| essays | 60 | 59 | 0 | 0 | 53 / 7 | 0 | 1.454 |
| technical | 17 | 55 | 0 | 0 | 0 / 17 | 1 | 62 |
| prova | 0 | 0 | 0 | 0 | 0 / 0 | 0 | 105 |
| Schede novità | 0 | 0 | 9 | 0 | 0 / 0 | 0 | 6 |
| UDA Stemalive | 53 | 99 | 0 | 1 | 0 / 53 | 0 | 239 |

- La nota **20**, development p. 15, conserva le tre righe e il richiamo
  riconoscibile e resta ammessa. La nota **27**, historical p. 24, conserva
  le due righe e il richiamo riconoscibile e resta ammessa. Entrambe coincidono
  per riga e intervallo con le annotazioni manuali già disponibili.
- Le note multipagina 56, 74 e 150 in development, le quattro in historical
  e l’ipotesi multipagina esclusa in technical conservano identità e segmenti.
  Il falso avvio di development p. 172, le incertezze in essays e le pagine
  negative essays 38/249 e technical 49/138 riproducono gli esiti 4a.
- Le verifiche B1/B2b e i confronti con le precedenti uscite 4a sono passati
  su tutti e cinque i PDF. Sono rimasti invariati gli undici hash relativi
  alle ground truth e al piano di controllo sigillato.
- Schede novità e UDA Stemalive sono due controlli locali testuali assenti
  dal corpus e dai manifest di sviluppo consultati. Gli hash dei sorgenti
  coincidono prima e dopo le prove. Nessuna divergenza fra i due percorsi
  e nessuna regola adattata a questi documenti. La verifica sui due controlli
  misura parità con il riferimento, senza una nuova annotazione manuale.

## Prestazioni

Windows x64, CPython 3.14.10 e PyMuPDF 1.28.2. Due esecuzioni per modalità e
PDF, in processi distinti, con ordine di esecuzione invertito alla seconda
prova. Le tabelle mostrano la media dei tempi e il massimo dei due picchi
`PeakWorkingSetSize` in MiB. Il riconoscimento include apertura e detector.
La misura end-to-end usa un unico cronometro dall’apertura fino alla produzione
di paragrafi, batch e ledger. Include la lettura dei contesti M24, la chiusura
del PDF, B1 e B2b. L’hash iniziale, i digest di parità e i controlli aggiuntivi
sono fuori misura. La cache disco non è stata svuotata.

| PDF | Riconoscimento s completo / selettivo | Picco MiB completo / selettivo | RAWDICT pagine selettivo / completo | Offset richiesti / totali | End-to-end s completo / selettivo | Picco end-to-end MiB completo / selettivo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 15,371 / 2,912 | 410,2 / 107,1 | 97 / 264 | 57.451 / 587.357 (9,78%) | 19,168 / 6,823 | 441,8 / 137,4 |
| historical | 18,866 / 4,470 | 486,9 / 117,8 | 176 / 272 | 77.413 / 720.977 (10,74%) | 22,690 / 8,301 | 527,0 / 157,8 |
| essays | 11,056 / 2,260 | 322,0 / 82,0 | 25 / 252 | 7.750 / 425.583 (1,82%) | 13,162 / 4,362 | 338,4 / 96,5 |
| technical | 11,208 / 1,342 | 328,8 / 73,1 | 36 / 176 | 9.899 / 455.698 (2,17%) | 13,267 / 3,089 | 346,5 / 89,9 |
| prova | 0,941 / 0,093 | 81,0 / 54,8 | 0 / 12 | 0 / 44.430 (0%) | 1,080 / 0,233 | 82,5 / 56,6 |
| Schede novità | 0,731 / 0,180 | 74,6 / 56,6 | 9 / 26 | 36 / 31.585 (0,11%) | 0,955 / 0,379 | 77,3 / 58,9 |
| UDA Stemalive | 7,178 / 1,107 | 258,5 / 91,5 | 36 / 96 | 4.129 / 293.662 (1,41%) | 8,876 / 2,365 | 262,6 / 94,8 |

Tempi delle singole fasi in secondi. Le fasi condivise sono mostrate come
completo / selettivo.

| PDF | Acquisizione completa | Detector completo | DICT e vettori | Preselezione | RAWDICT selettivo | Detector finale | Contesto M24 | B1 | B2b con ledger |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 15,045 | 0,323 | 0,955 | 0,223 | 1,424 | 0,308 | 1,714 / 1,688 | 0,123 / 0,130 | 1,945 / 2,076 |
| historical | 18,137 | 0,726 | 0,958 | 0,506 | 2,348 | 0,656 | 1,226 / 1,218 | 0,287 / 0,304 | 2,295 / 2,292 |
| essays | 10,057 | 0,997 | 0,622 | 0,691 | 0,213 | 0,733 | 0,772 / 0,719 | 0,027 / 0,026 | 1,284 / 1,336 |
| technical | 11,043 | 0,160 | 0,803 | 0,118 | 0,304 | 0,113 | 1,213 / 0,957 | 0,021 / 0,015 | 0,810 / 0,761 |
| prova | 0,927 | 0,013 | 0,072 | 0,012 | 0,000 | 0,008 | 0,058 / 0,059 | 0,001 / 0,001 | 0,068 / 0,067 |
| Schede novità | 0,714 | 0,015 | 0,140 | 0,014 | 0,014 | 0,010 | 0,098 / 0,093 | 0,002 / 0,001 | 0,113 / 0,091 |
| UDA Stemalive | 6,962 | 0,211 | 0,601 | 0,139 | 0,231 | 0,132 | 0,635 / 0,458 | 0,025 / 0,037 | 1,019 / 0,745 |

Sui cinque PDF dell’audit la selezione coincide con D, con **334/976
pagine RAWDICT e 152.513/2.234.045 offset (6,83%)**. Il tempo selettivo
development è 2,91 s contro 2,90 s nell’audit, con 107,1 MiB contro 104,7.
Historical passa da 5,59 a 4,47 s, essays da 2,17 a 2,26 s, technical da
1,33 a 1,34 s e prova da circa 0,10 a 0,09 s. Il percorso completo è anch’esso
più rapido di C su gran parte del corpus, per esempio 15,37 s contro 24,36 s
su development, con memoria vicina alla misura precedente. Due repliche e la
variabilità già osservata in C non permettono di attribuire questi scostamenti
alla verifica d’identità o a una variazione specifica del codice. Il confronto
contemporaneo misura su development un calo del picco di riconoscimento del
74% e del tempo end-to-end del 64%. La precedente stima di 9,44 s per D con
B1/B2b sommava prove distinte. La misura diretta corrente è 6,82 s e parte da
una sola apertura. Il vecchio benchmark B includeva inoltre il wrapper IR e il
JSON diagnostico. [Audit di riferimento](TEXTUAL_REVIEW_ARCHITECTURE_AUDIT.md)

## File modificati

- `src/pdf_annotator/worker/selective_note_evidence.py` implementa la doppia
  acquisizione, il binding, le metriche e il fallback.
- `src/pdf_annotator/worker/note_evidence.py` condivide l’estrazione dei
  separatori con il percorso completo.
- `src/pdf_annotator/domain/note_evidence.py` e `note_detection.py` distinguono
  acquisizione omessa e geometria mancante e rendono possibile la passata
  provvisoria senza modificare le regole di selezione editoriale.
- `experiments/m25_note_detection.py` espone l’apertura offline validata.
  `experiments/m26_note_geometry.py` misura i due percorsi e calcola i digest
  di parità.
- `tests/test_selective_note_evidence.py` avvia i 17 casi di
  `tests/m26_note_geometry_cases.py` in un processo PDF proprietario.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md` e `ROADMAP.md`
  definiscono M26, i criteri M26.1 e la sequenza M26.2–M26.6.

## Verifiche e limiti

Comandi eseguiti dalla radice del repository.

```powershell
.\.venv\Scripts\python.exe -B tmp/textual_review_audit/verify.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m25_consolidation_tests tests/test_note_detection.py tests/test_note_content.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_note_delimitation.py
.\.venv\Scripts\python.exe -B -m pytest -q tests/m26_note_geometry_cases.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_1_final tests/test_selective_note_evidence.py tests/test_note_detection.py tests/test_note_content.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_note_delimitation.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py
.\.venv\Scripts\python.exe -B -m experiments.m26_note_geometry "$pdf" --mode full
.\.venv\Scripts\python.exe -B -m experiments.m26_note_geometry "$pdf" --mode selective
.\.venv\Scripts\python.exe -B -m tmp.m26_1.verify_corpus
git diff --check
```

- Preflight M25 **PASS**, 330 test. Il sandbox negava `os.link` ai test
  CLI. Le prove fuori dal sandbox hanno verificato anche la protezione da alias.
- Regressioni finali **PASS**, 403 test nel processo pytest principale,
  compreso il controllo che avvia i 17 casi PDF proprietari in un figlio.
- AT-SEL-01 e AT-SEL-02 **PASS**, 17 casi PDF proprietari, inclusi glifi mancanti,
  difformità anche in righe non richieste, fallback, richiami in apice, continuazioni
  contese e una pagina con 60 candidati in cui tutti gli offset sono richiesti.
- AT-SEL-03 **PASS**, 7/7 confronti, 28 esecuzioni misurate, 11 hash delle
  ground truth e del piano sigillato verificati. Il controllo indipendente ha convalidato intervalli,
  paragrafi e ledger contro il percorso precedente e i casi sigillati.
- AT-SEL-04 **PASS**, misure per fase ed end-to-end e `git diff --check`
  senza errori. Nessun fallback è stato necessario sui sette PDF reali.
- Full suite e gate manuali Acrobat/InDesign **NOT RUN**. M26.1 riguarda il
  percorso offline di lettura e ricostruzione.

In caso di fallback, la doppia acquisizione può costare più del percorso
completo diretto. Un documento denso può richiedere quads su tutte le righe.
B2b conserva il suo requisito di binding nativo esatto e può fermarsi su
estrazioni che non lo consentono. I limiti editoriali della paragrafazione e
delle note incerte restano materia di M26.2, che non è stata avviata.
