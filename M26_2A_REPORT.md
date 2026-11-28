# fuPDF — M26.2a Gestione editoriale delle note incerte

## Consolidamento e baseline

M26.1 è nel commit locale `ca8e789`, figlio di `d3e604b`, sul branch
`codex/m25-2b1-note-projection`. Il controllo iniziale ha trovato l’indice
vuoto e i soli 13 percorsi della consegna M26.1. Prima del commit sono passate
403 regressioni mirate. Il commit esclude `tmp/`, PDF e diagnostiche.
M26.2a resta nel working tree.

La politica M25.2b.4a richiedeva contemporaneamente identificazione
riconoscibile, delimitazione supportata e almeno un richiamo affidabile.
La mancanza di una sola di queste condizioni lasciava tutta la nota nel
residuo, anche quando il primo intervallo aveva un marcatore e un profilo
tipografico chiari. È il caso di essays 58 per il collegamento e delle nove
note 4a per le code. In essays 59 il detector riconosce il richiamo e il
contenuto, con evidenza insufficiente per dichiarare la nota completa.

Prima delle modifiche sono stati sigillati i sette risultati M26.1, dieci
ritagli Poppler e la ground truth manuale degli undici casi. Le annotazioni
legano intervalli nativi alle righe viste nel PDF, distinguendo il nucleo
riconosciuto, la coda visivamente pertinente e le righe estranee. Development
90, historical 1 ed essays 59 sono stati riservati alla verifica delle regole
generali. Restano disponibili anche i controlli M25 sigillati e i due PDF di
controllo M26.1. I PDF, gli script, i manifest e le immagini restano in
`tmp/m26_2a/`. Le ground truth precedenti sono rimaste intatte.

## Politica implementata

`project_notes(..., policy=EDITORIAL_POLICY)` usa la diagnostica 4a e
restituisce la partizione nativa esclusiva. La politica M25 rimane il valore
predefinito per i chiamanti esistenti.

| Esito editoriale | Condizione e risultato |
| --- | --- |
| Completa e collegata | Delimitazione e intervalli verificati, con collegamenti univoci, reciproci e sostenuti. B2b distingue un collegamento utilizzabile da una semplice posizione del marcatore nel corpo. |
| Completa senza collegamento affidabile | Stessi controlli su delimitazione, testo e conflitti, con un marcatore in apice o una sezione finale verificata. L’intervallo è separato, il collegamento resta irrisolto. |
| Incompleta riconoscibile | La prima riga di una nota a piè è sostenuta da apice, dimensione relativa, corsia e richiamo affidabile o separatore. Per una nota finale servono la sezione verificata e un apice o un richiamo affidabile. Le righe successive devono proseguire nello stesso blocco, con passo, font, dimensione e corsia compatibili. Un nuovo marcatore, un confine di paragrafo/lista o una rivendicazione concorrente chiude il prefisso. Il candidato mantiene il proprio stato diagnostico. |
| Testo di appartenenza incerta | Parti di candidati escluse, code compatibili indicate da 4a e continuazioni contese restano nel residuo. Il record locale contiene intervallo, identità candidate e motivi. |

`NoteProjection.intervals` stabilisce quali porzioni vengono separate.
`partial` conserva la lunghezza del solo prefisso attribuito.
`uncertain` contiene riferimenti ordinati al testo nativo residuo.
`NoteCandidate.original_text` resta un dato diagnostico e può includere
porzioni ancora presenti nel residuo. B2b verifica nuovamente la politica e
controlla che gli intervalli incerti siano copiati nella selezione prima della
normalizzazione. Il ledger registra le esclusioni e le origini con il
meccanismo M24 esistente. I serializzatori e l’IR diagnostico M25 richiedono
la politica storica.

La funzione di 4a che individua possibili code viene condivisa fra detector
e proiezione. I digest dei candidati, dei richiami, delle sezioni e delle
continuazioni riproducono quelli di M26.1 sui sette PDF. Le nuove posizioni
di incertezza sono intervalli nativi di righe, verificati contro il testo
sorgente. Non richiedono quads supplementari. L’acquisizione completa e il
fallback selettivo conservano il contratto M26.1.

## Confronto sui PDF

La colonna *complete collegate* include le note già separate da M26.1. Le
colonne successive mostrano le nuove separazioni. Le righe e i caratteri
aggiuntivi sono intervalli nativi sottratti al residuo, prima di M24.

| PDF | Complete collegate | Complete senza link | Parziali | Escluse prima → dopo | Intervalli incerti | Nuove righe / caratteri | Richiami utilizzabili prima → dopo | Paragrafi prima → dopo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 135 | 4 | 10 | 34 → 20 | 78 | 32 / 3.090 | 135 → 145 | 1.600 → 1.603 |
| historical | 287 | 4 | 27 | 41 → 10 | 25 | 68 / 5.937 | 287 → 314 | 924 → 922 |
| essays | 53 | 2 | 3 | 7 → 2 | 3 | 6 / 394 | 53 → 56 | 1.454 → 1.454 |
| technical | 0 | 0 | 0 | 17 → 17 | 82 | 0 / 0 | 0 → 0 | 62 → 62 |
| prova | 0 | 0 | 0 | 0 → 0 | 0 | 0 / 0 | 0 → 0 | 105 → 105 |
| Schede novità | 0 | 0 | 0 | 0 → 0 | 0 | 0 / 0 | 0 → 0 | 6 → 6 |
| UDA Stemalive | 0 | 0 | 0 | 53 → 53 | 106 | 0 / 0 | 0 → 0 | 239 → 239 |

Le due acquisizioni coincidono su proprietà, incertezza, riferimenti
utilizzabili, testo ricostruito, decisioni di confine e ledger in 7/7
documenti. Tutti gli intervalli e i collegamenti già utilizzabili sono stati
conservati, comprese le note 20/p15 e 27/p24 di 4a e le note multipagina già
ammesse. In technical, prova e nei due controlli aggiuntivi, nessun nuovo
intervallo è stato attribuito. Gli esiti negativi di essays p38/p249 e il
falso avvio di development p172 restano esclusi.

## Verifica dei casi problematici

Le righe in tabella corrispondono agli intervalli nativi nel manifest
manuale. “Residuo” indica righe visivamente pertinenti rimaste incerte per
la politica. Le righe estranee, come la didascalia di essays p37 e le note
successive nei blocchi adiacenti, sono verificate separatamente.

| PDF, nota / pagina | Righe separate / residue | Collegamento | Causa e risultato |
| --- | ---: | --- | --- |
| development 46 / 24 | 1 / 1 | Utilizzabile | Data a inizio riga. La coda precede il marcatore della 47. |
| development 90 / 130 | 1 / 1 | Utilizzabile | Abbreviazione normativa che sembra un nuovo avvio. |
| development 99 / 144 | 4 / 2 | Utilizzabile | La lista alfabetica dopo i due punti resta incerta. |
| development 119 / 181 | 6 / 1 | Utilizzabile | La quantità a inizio dell’ultima riga ne interrompe l’attribuzione. |
| development 135 / 206 | 1 / 1 | Utilizzabile | Riga con iniziale d’autore dopo il riferimento ai curatori. |
| historical 21 / 191 | 2 / 1 | Utilizzabile | Il numero dei volumi inizia la coda. Il marcatore della 22 resta distinto. |
| historical 1 / 217 | 3 / 2 | Utilizzabile | Il romano tra parentesi avvia le due righe di coda prima della nota 2. |
| historical 4 / 218 | 2 / 4 | Utilizzabile | L’interruzione scatta al numero di legge a inizio riga. Restano anche la coda percentuale e le righe intermedie. |
| historical 30 / 231 | 2 / 1 | Utilizzabile | Data a inizio della riga che chiude la citazione. |
| essays 58 / 37 | 1 / 0 | Irrisolto | Nota breve delimitata dal successivo apice. Separazione completa. |
| essays 59 / 37 | 1 / 0 | Utilizzabile | La citazione è visivamente completa. La politica conserva lo stato parziale perché la delimitazione formale resta non certificata. |

Il controllo visivo ha coperto **tutte le 106 righe aggiuntive** nei 50
ritagli, confrontate con i rispettivi intervalli nativi. Nessuna delle righe
separate è risultata appartenere al corpo, a una didascalia o a una nota
diversa. Essays 14/p15 conserva testo nativo di nota che nel PDF ha già
un’annotazione editoriale visibile. La verifica attesta l’appartenenza della
riga alla nota. L’interpretazione o applicazione delle annotazioni esistenti
resta fuori da questo percorso.

## Prestazioni

Due repliche per politica in processi distinti con modalità selettiva,
inversione dell’ordine alla seconda prova, stessa versione di Python/PyMuPDF
di M26.1. End-to-end include apertura, scansione, contesto M24, chiusura,
B1, B2b, paragrafi e ledger. Hash e controlli di parità sono fuori misura.
I valori di memoria sono i massimi di `PeakWorkingSetSize` nelle due repliche.

| PDF | M26.1 s, prove 1 / 2 | M26.2a s, prove 1 / 2 | Picco MiB M26.1 / M26.2a |
| --- | ---: | ---: | ---: |
| development | 6,228 / 6,860 | 6,744 / 6,572 | 136,1 / 136,5 |
| historical | 8,164 / 8,276 | 8,380 / 8,226 | 156,6 / 156,0 |
| essays | 4,684 / 4,099 | 4,185 / 4,116 | 94,0 / 94,8 |
| technical | 3,198 / 2,997 | 3,001 / 2,993 | 88,8 / 88,8 |

Le medie di development e historical crescono di circa 0,11 s e 0,08 s.
Gli altri due documenti restano nella variabilità osservata. La memoria
rimane entro 0,8 MiB dal riferimento. I risultati non motivano ulteriori
ottimizzazioni per questa milestone.

## File modificati e verifiche

- `note_projection.py` introduce la politica M26, la proprietà parziale, i
  puntatori di incertezza e i controlli di collegamento. `note_content.py`
  condivide i criteri 4a sulle code e verifica le righe di prosecuzione.
- `projected_reconstruction.py` e `projected_boundaries.py` propagano la
  politica e verificano le porzioni incerte nel ledger. I due serializzatori
  diagnostici M25 e `document_ir_projected_identity.py` preservano i
  contratti storici.
- `experiments/m26_note_geometry.py` supporta la scelta di politica e
  acquisizione. I test di dominio e i casi PDF proprietari coprono i due
  percorsi. I quattro documenti normativi distinguono M26.2a da M26.2b.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_1_consolidation tests/test_selective_note_evidence.py tests/test_note_detection.py tests/test_note_content.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_note_delimitation.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_2a_final tests/test_editorial_note_projection.py tests/test_selective_note_evidence.py tests/test_note_detection.py tests/test_note_content.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_note_delimitation.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py
.\.venv\Scripts\python.exe -B -m pytest -q tests/m26_note_geometry_cases.py tests/test_editorial_note_projection.py
.\.venv\Scripts\python.exe -B -m tmp.m26_2a.corpus $nome $modo $replica
.\.venv\Scripts\python.exe -B -m tmp.m26_2a.verify --render
.\.venv\Scripts\python.exe -B -m tmp.m26_2a.verify --parity
.\.venv\Scripts\python.exe -B -m experiments.m26_note_geometry "$pdf" --mode selective --policy m26
git diff --check
```

- Consolidamento M26.1 **PASS**, 403 regressioni mirate.
- AT-UNC-01/02 **PASS**, 36 casi mirati di dominio e di acquisizione, inclusi
  testi fra candidati concorrenti, incertezza contestata e link irrisolti.
- AT-UNC-03 **PASS**, 7 PDF, 11 casi annotati e 106 intervalli nuovi
  verificati visivamente. Riproduzione delle diagnostiche M26.1 e parità
  fra acquisizione completa e selettiva con M26.2a.
- AT-UNC-04 **PASS**, 420 regressioni pertinenti con l’isolamento PyMuPDF
  nel processo proprietario per i test PDF, quattro confronti end-to-end
  e `git diff --check` passato. Full suite e gate Adobe **NOT RUN**.

## Limiti residui

L’attribuzione parziale si ferma al primo confine non verificato. Può trattenere
nel residuo righe tipograficamente pertinenti, per esempio la seconda parte
della nota historical 4. Una continuazione invisibile al detector può
lasciare una nota marcata incompleta senza una coda localizzata. Un collegamento
utilizzabile rimane subordinato a un richiamo identificabile e a una
mappatura esatta. La revisione della paragrafazione generale e dell’ordine
di lettura spetta a M26.2b. Questa fase mantiene le regole di ricostruzione
esistenti e cambia soltanto le regioni di nota ammesse e l’evidenza residua.
