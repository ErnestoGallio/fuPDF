# fuPDF — M27.3, conflitti applicativi della revisione testuale

## Consolidamento M27.2

Il commit locale **`8692b3f`** sul branch `codex/m25-2b1-note-projection`
consolida M27.2 e registra il terzo job reale di Testoa. GPT-6.1 Terra ha
inviato 31 proposte, con 29 applicate, zero rifiuti e due conflitti.
L'esito `1.27` conferma «quel tipi di scrittura» → «quel tipo di
scrittura». Le prime due revisioni avevano applicato 27/41 e 25/40
proposte, con 13 e 14 rifiuti Unicode e un conflitto ciascuna. Entrambi
i report più vecchi mostrano `1.16:review_conflict`. La posizione coincide
con il caso A, ma gli archivi più vecchi conservano solo gli esiti
e non consentono di identificare la proposta o il suo antagonista.
[Report M27.2](M27_2_REPORT.md)

## Riproduzione e causa

Il replay legge `textual_proposals.json` e `textual_report.json` del
job locale `5cf9e8b34f7d443bae951828e871cb64`. Usa il PDF originale
copiato per ogni prova, la risposta simulata nello stesso ordine,
l'hash di batch e l'impronta di estrazione verificati contro il job
reale. Sul codice di `8692b3f` riproduce esattamente 29 applicazioni e
i due rifiuti in applicazione. Ciascuna proposta isolata si applica.
[Esiti prima](tmp/m27_3/before/all/report.json) ·
[Traccia prima](tmp/m27_3/before/all/trace.jsonl)

| Caso | Target e posizione nativa, estremi semiaperti | Antagonista già applicata | Intersezione verticale |
| --- | --- | --- | ---: |
| A, `1.16`, b8 | `Decreto-legge5` → `Decreto-legge 5`, pagina 1, blocco 0 riga 32, [2678,2692) | `1.15`, `un lunga storia` → `una lunga storia`, riga 31, [2575,2590) | 1,104 pt |
| B, `1.21`, b9 | `-alla camera dei deputati-` → `– alla Camera dei deputati –`, pagina 2, blocco 0 riga 2, [168,194) | `1.20`, `Camera dei Deputati` → `Camera dei deputati`, riga 1, [92,111) | 1,103 pt |

Gli ID dei gruppi antagonisti nel job reale erano rispettivamente
`385f06c41e384194918e62d1f4cc9b73` e
`07ab4efe83a44c28916491677e922b20`. Le tracce del replay identificano
le stesse proposte tramite gli ID locali e generano propri ID di
annotazione. Gli indici blocco/riga sono base zero.

Le 31 proposte superano validazione e localizzazione. Il ledger lega
A al range [198,212) di `paragraph:6`, B a [188,214) di `paragraph:7`.
Il piano li dichiara applicabili perché gli intervalli nativi non si
intersecano. La conversione produce normali target Replace. In
`ReviewApplicationWorker.authorize`, a valle del piano, il controllo
M19–M20 confrontava le bounding box per ogni coppia di quad dei target
già applicati, indipendentemente dalla riga. I bordi delle due righe
si intersecano, senza raggiungere la mezzeria verticale del quad
opposto. I tempi di conversione/applicazione nel job reale confermano
che entrambe le proposte sono arrivate a questo livello. Il controllo
ha bloccato la scrittura nativa e non è entrato nel writer. Il PDF
originale ha zero annotazioni PDF. I due antagonisti sono radici Replace
create dallo stesso replay. Motivazioni e commenti liberi non partecipano
a questo controllo. [PyMuPDF, intersezione dei rettangoli](https://pymupdf.readthedocs.io/en/latest/rect.html#Rect.intersects)

## Correzione e diagnostica

Il permesso monouso testuale usa i range localizzati solo per due
correzioni di intervallo dello stesso piano, snapshot e generazione,
quando i quad della correzione viva coincidono con quelli confermati.
Gli intervalli nativi sovrapposti restano conflitti. Per intervalli
disgiunti si ammette il solo contatto verticale ai bordi di righe
distinte, con entrambe le mezzerie fuori dall'altro rettangolo. Il fallback
geometrico si applica a correzioni precedenti o prive di questa prova
e ai target Insert. Il piano conserva i propri controlli di
incompatibilità. I quad e la codifica annotazioni restano quelli nativi.

`review_conflict` identifica già l'autorizzazione nativa, mentre
`incompatible_session_proposals` identifica il piano. Il risultato
standard della mutazione trasporta il codice, senza l'ID dell'antagonista.
Estenderlo richiederebbe una modifica al contratto della mutazione o una
seconda richiesta al worker. Il replay conserva invece separatamente
stage, ID e geometria dell'antagonista nella traccia locale, senza
modifiche a IPC, archivio produttivo o interfaccia.

## Verifica

Dopo la correzione, **31/31 applicate**, incluse le 29 precedenti e i due
nuovi target. Il replay verifica Replace/Delete/Insert o Comment tramite
il percorso produttivo, verifica undo/redo, confronta gli stream delle
due pagine e riapre la copia con inventario nativo. Controlla le
identità delle radici, i testi sostitutivi e le motivazioni legate.
L'originale resta byte per byte identico.
[Esiti dopo](tmp/m27_3/after/all/report.json) ·
[PDF annotato](tmp/m27_3/testoa-replay.pdf) ·
[Ritaglio A](tmp/m27_3/conflitto-A.png) · [Ritaglio B](tmp/m27_3/conflitto-B.png)

## Test e limiti residui

I test GUI e PDF sono stati eseguiti in processi separati. Per i test
GUI Windows, `PYTHONPATH=src;.`, `TEMP` e `TMP` sotto
`tmp/m27_3` e `QT_QPA_PLATFORM=offscreen`.

| Comando dalla radice | Esito |
| --- | --- |
| `$env:FUPDF_M273_PHASE='before'; .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m27_3/pytest-before tmp/m27_3/test_replay.py` | 3 passati |
| `$env:FUPDF_M273_PHASE='after'; .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m27_3/pytest-after tmp/m27_3/test_replay.py tests/test_textual_review_application.py` | 10 passati |
| `.venv/Scripts/python.exe -B -m pytest -q --basetemp tmp/m27_3/pytest-core tests/test_textual_application_conflicts.py tests/test_editorial_localization.py` | 12 passati |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m27_3/pytest-prior-verified tests/test_textual_review_application.py::test_textual_conflict_with_correction_from_previous_snapshot` | 1 passato |

AT-TEXTAPP-05 **PASS** per il replay, l'identificazione dei conflitti
e i controlli nativi di fuPDF. Una prova con due snapshot verifica
che una cancellazione sovrapposta a una sostituzione preesistente
riceva `review_conflict` e conservi la correzione precedente.
AT-ACROBAT-06–09 e AT-INDESIGN-01–04 **NOT RUN**. Full suite,
build, provider reale, merge, push e release non eseguiti.
M27.3 rimane nel working tree con indice vuoto.
