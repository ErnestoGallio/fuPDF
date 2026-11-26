# M25.2a.1 — Integrità, delimitazione e continuità delle note

Data: 26 novembre 2026. Branch: `codex/m25-2a-note-detection`.

## Implementato e risultato

Estesa la ricostruzione del contenuto senza riscrivere il riconoscimento degli
inizi e senza duplicare l'estrazione PDF. Il dominio distingue ora etichette
editoriali e numerazioni interne, rappresenta segmenti multipagina e dichiara
l'integrità del contenuto separatamente da identificazione e link.

Sul riferimento reale già sigillato: **20/20 note complete**, contro 17/20;
**zero falsi inizi**, contro due. Le note 53, 56 e 74 sono recuperate integralmente;
anche i confini dei paragrafi delle note 56, 57 e 74 coincidono con il riferimento.
Nessun nuovo collegamento: restano 7 riconoscibili, 10 ambigui e 3 irrisolti.

Il riconoscitore resta una diagnostica: il miglioramento del contenuto non
risolve automaticamente gli altri limiti di identificazione e collegamento.
**M25.2a.2 e M25.2b non sono avviate. Branch non consolidato.**

## Preparazione e preservazione

Working tree iniziale con le modifiche M25.2a e i due report precedenti non
consolidati; preservati. Nessun cambio di branch, commit, merge o push.

Baseline conservata prima degli interventi in:
`tmp/m25_2a/real/a1/baseline_detection.json`.
La diagnostica originale `tmp/m25_2a/real/full_detection.json` non è sovrascritta.
Il nuovo risultato è `tmp/m25_2a/real/a1/full_detection.json`.

`tmp/m25_2a/real/ground_truth.json` è invariato:

```text
SHA-256 fe18faf85d571934980256cfdda6ecee36fe534f73012919e8cdb8b553999e95
```

PDF originale, prima/dopo, invariato:

```text
SHA-256 10b47a6192d141eae0f8b3c6f2e1aa093b4e0131f143357b49ff0ec71ea8d407
```

Verificate anche le impronte dei sorgenti M24, DocumentIR e dell'adattatore
di estrazione PDF: nessuna modifica. Nessuna correzione di U+FFFD.

## Interventi algoritmici

### Delimitazione entro la pagina

`domain.note_content` viene usato dall'attuale ciclo di raggruppamento, prima
del filtro dei richiami e della costruzione dei link. Restano le evidenze
native e l'ordine `sort=False`; non viene costruito un ordine geometrico.

Un marcatore editoriale rialzato/ridotto, oppure un richiamo indipendente nel
corpo, prevale sull'ipotesi di contenuto interno: una nuova nota autentica non
viene assorbita soltanto perché la citazione precedente è ancora aperta.

Sono invece trattati come continuazioni quando vi sono indizi convergenti:

- Iniziale maiuscola di autore, senza tipografia da marcatore, dopo una riga
  bibliografica che termina con virgola/punto e virgola, dentro una nota il cui
  marcatore iniziale ha tipografia editoriale distinta.
- Punti numerati con tipografia del contenuto dentro una citazione aperta,
  dopo un'introduzione con due punti o in continuità di un elenco già aperto,
  con profilo diverso da quello dell'etichetta della nota.
- Numero a capo dopo abbreviazioni come `n.`, `no.`, `nn.`, `art.` o `articolo`,
  senza tipografia da nuovo marcatore e all'interno di una nota con marcatore
  distinto. Non esistono eccezioni per numeri o pagine del corpus.

Quest'ultimo caso è emerso nel nuovo controllo reale: il numero del decreto
428 nella nota 149 e il numero dell'articolo 2 nella nota 81 erano falsi inizi
già presenti nella baseline. Il fixture usa un altro numero, 731, e include una
nota autentica successiva da mantenere distinta.

### Paragrafi ed elenchi

Oltre al gap verticale, un confine può essere supportato da una riga precedente
chiusa e significativamente più corta della successiva riga allineata. I punti
di elenco interni e i bullet aprono paragrafi candidati senza aprire note nuove.
Un cambio di pagina da solo non apre un paragrafo. Cambi di blocco PDF non
interrompono una prosecuzione altrimenti compatibile.

`paragraph_starts` continua a indicizzare il contenuto piatto, ora anche
multipagina; `internal_list_items` registra gli inizi di riga dei punti interni.
Il numero 1 incorporato nella riga introduttiva della citazione della nota 74
rimane nel testo e nel primo paragrafo; i punti 2–5 hanno inizi espliciti.
Si tratta di ipotesi strutturali supportate, non di analisi semantica del PDF.

### Continuità multipagina e proprietà del testo

La fase successiva considera soltanto l'ultima coda nella relativa zona
orizzontale e richiede:

1. Un inizio editoriale supportato e una coda non conclusa.
2. Font, dimensione e zona orizzontale compatibili nella pagina fisica seguente.
3. Un gruppo di testo ridotto isolato dopo il corpo, oppure vicino a un
   separatore disponibile, senza saltare altro testo della stessa zona.
4. Un proprietario univoco e intervalli nativi disponibili.

La sequenza delle etichette non stabilisce la continuità. Un corpo a inizio
pagina, una nuova regione etichettata o un nuovo capitolo non vengono assorbiti
come continuazione. I gruppi ambigui restano `ContinuationHypothesis` irrisolte,
senza aggiungere il testo ad alcuna nota. La proprietà delle righe è esclusiva.
Sono coperti anche tre segmenti su tre pagine consecutive.

Durante il controllo completo una prima versione aveva esteso una citazione
del corpo tra le pagine 172–173. Il controllo delle differenze lo ha rilevato:
la versione finale richiede anche il supporto dell'inizio editoriale e respinge
nuove etichette nella regione non assegnata. Il caso è riprodotto dal fixture
`body_quote_not_continuation`. Il candidato iniziale spurio della baseline resta
diagnostico, ma non viene promosso a nota multipagina.

## Contratto, identità e integrità

Diagnostica **schema 2**, algoritmo `m25.2a.1-content-v1`, esplicitamente indicata
nel JSON e ora default della CLI. Per consumatori precedenti è disponibile:

```powershell
.venv\Scripts\python.exe -m experiments.m25_note_detection INPUT.pdf OUTPUT.json --schema-version 1
```

La versione 1 proietta la forma dei campi precedenti; usa comunque il nuovo
riconoscitore e il contenuto corretto. Versioni non supportate sono rifiutate.
Non è una modalità per riprodurre il vecchio algoritmo.

Nella versione 2:

- `logical_id` segue l'ordine nativo degli inizi di nota e non contiene numeri
  di pagina; tutti i segmenti mantengono la stessa identità logica.
- `id` resta il localizzatore storico, con pagina/blocco/riga, per compatibilità
  dei vecchi riferimenti diagnostici. Non va confuso con `logical_id`.
- `segments` partiziona `content` in segmenti fisici ordinati con pagina, righe,
  range nativi, geometrie, contratto di provenienza ed evidenze di prosecuzione.
  Gli oggetti Placement sono riusati nel dominio; non vi è un secondo archivio
  di testo. La serializzazione mantiene anche la vista piatta per compatibilità.
- `content_integrity` e `integrity_evidence` sono indipendenti da `status` e
  `link_status`.

| Integrità | Significato |
| --- | --- |
| `bounded` | Delimitazione supportata, per esempio dalla nota editoriale successiva o da coda breve chiusa e footer successivo |
| `potentially_partial` | Coda incompiuta, testo compatibile rimasto non assegnato o proprietà della prosecuzione irrisolta |
| `undetermined` | Evidenze insufficienti per stabilire la completezza, anche senza anomalie evidenti |

`bounded` **non è una prova assoluta di completezza né di corretta identificazione
della nota**. Gli ID ordinali sono stabili per la stessa estrazione immutabile
e per spostamenti dei numeri di pagina che mantengano gli inizi; non promettono
identità persistente dopo inserimento/eliminazione di note.

## Prima/dopo sul riferimento delle 18 pagine

Le definizioni di matching restano quelle del report di validazione reale:
pagina ed esatto range nativo dell'etichetta per gli inizi, e uguaglianza di
tutte le righe annotate per la completezza. **Percentuali limitate al campione**.

| Misura sulle 20 note | Prima | Dopo |
| --- | ---: | ---: |
| Inizi veri individuati | 20 | 20 |
| Falsi inizi | 2 | 0 |
| Precisione degli inizi | 90,91% | 100% |
| Richiamo degli inizi | 100% | 100% |
| Note complete | 17/20 | **20/20** |
| Righe mancanti dalla rispettiva nota | 23 | **0** |
| Note `recognizable` | 10 | 10 |
| Link riconoscibili / ambigui / irrisolti | 7 / 10 / 3 | 7 / 10 / 3 |
| Link verso la nota errata | 0 | 0 |
| Note complete + riconoscibili + link riconoscibile | 6 | **7** |

Il confronto dei confini di paragrafo, compresa l'assenza di confini aggiuntivi,
coincide con il riferimento per tutte le 20 note. Tutte e 20 ricevono ora lo
stato di contenuto `bounded`; la completezza effettiva qui riportata deriva
comunque dal confronto con la ground truth, non da quel flag.

| Pagina iniziale | Etichetta | Righe prima → dopo | Completezza dopo |
| ---: | ---: | ---: | --- |
| 6 | 1 | 2 → 2 | completa |
| 6 | 2 | 2 → 2 | completa |
| 8 | 4 | 7 → 7 | completa |
| 9 | 5 | 1 → 1 | completa |
| 9 | 6 | 7 → 7 | completa |
| 10 | 7 | 1 → 1 | completa |
| 10 | 8 | 5 → 5 | completa |
| 25 | 51 | 1 → 1 | completa |
| 25 | 52 | 1 → 1 | completa |
| 25 | 53 | **1 → 2** | completa |
| 27 | 54 | 5 → 5 | completa |
| 30 | 55 | 8 → 8 | completa |
| 30 | 56 | **8 → 10** | completa su due pagine |
| 31 | 57 | 8 → 8 | completa |
| 37 | 63 | 3 → 3 | completa |
| 37 | 64 | 5 → 5 | completa |
| 101 | 73 | 4 → 4 | completa |
| 101 | 74 | **4 → 24** | completa su due pagine |
| 102 | 75 | 4 → 4 | completa |
| 128 | 88 | 1 → 1 | completa |

### Dettaglio 53, 56, 57 e 74

- **53:** recuperata la riga con l'iniziale dell'autrice. Nessun candidato `c`
  separato; due righe, un paragrafo, un segmento. Link riconoscibile invariato.
- **56:** otto righe a pagina 30 più due a pagina 31. Due paragrafi, agli indici
  `[0,5]`; il cambio pagina è interno al secondo paragrafo. Il segmento si ferma
  prima della nota 57; nessuna riga viene assegnata a entrambe. Link ambiguo invariato.
- **57:** otto righe, tre paragrafi `[0,1,5]`, con bullet agli indici 1 e 5.
  Non assorbe la prosecuzione della nota 56. Link ambiguo invariato.
- **74:** 22 righe a pagina 101 più due a pagina 102, cinque paragrafi
  `[0,4,8,13,20]`. I punti 2–5 sono contenuto interno; nessun candidato nota `2`
  residuo sotto altra identità. La prosecuzione termina prima della 75.
  Link ambiguo invariato.

## Scansione completa e controllo delle differenze

Rieseguita l'estrazione sulle **264 pagine**. Nessun mismatch testo/layout;
nessun errore che abbia saltato pagine. I 1.141 U+FFFD nativi restano invariati.

| Diagnostica completa | Prima | Dopo |
| --- | ---: | ---: |
| Note candidate | 176 | **171** |
| Note riconoscibili / ambigue | 100 / 76 | 99 / 72 |
| Richiami | 157 | **157, record identici** |
| Link riconoscibili / ambigui / irrisolti | 78 / 60 / 19 | **78 / 60 / 19** |
| Nuovi inizi candidati | — | **0** |
| Segmenti di continuazione confermati | — | **3** |
| Integrità bounded / potentially_partial / undetermined | — | 163 / 6 / 2 |
| Ipotesi di continuità irrisolte nel volume | — | 0 |

Le cinque eliminazioni sono state controllate sul PDF: `C.` a pagina 25,
il punto `2.` a pagina 101, il numero di articolo `2` a pagina 116, il numero
del decreto `428` a pagina 224 e `R.` dell'autore a pagina 248. Tutti i testi
rimangono assegnati alla rispettiva nota; nessuna nuova nota autentica è stata
fusa in questi casi. La classificazione di tutte le identità iniziali rimaste
è invariata. I falsi inizi corretti non riappaiono con altri ID.

Sono cambiati i contenuti delle note 53, 56, 74, 81, 149, 150 e 157. Le tre
prosecuzioni fisiche confermate sono 56 (30–31), 74 (101–102) e 150 (224–225).
Le differenze sono state confrontate visivamente con le pagine originali;
nessuna estensione finale corrisponde a una fusione di note autentiche nei
casi modificati. Il tentativo 172–173 è escluso dal risultato finale.

Audit completo dei range: **zero righe assegnate a due note, zero errori di
slice, zero righe già assegnate nella baseline perse**. Ogni testo di nota è
esattamente la concatenazione delle sue righe native, con i loro LF; i segmenti
partizionano la vista piatta. Le altre parti delle pagine restano nel sorgente
nativo diagnostico: non si tratta di una separazione del corpo M24.

La geometria parziale è ancora esplicita: 99 placement, 108 quads nulli. La
differenza rispetto ai 95/104 della baseline dipende dalle righe recuperate;
non sono introdotti glifi o rettangoli sostitutivi.

## Ulteriori pagine indipendenti

Pagine fissate prima delle nuove predizioni: **45, 91, 115, 147, 182, 225**.
Aggiunta **224** come contesto adiacente per la continuazione osservata a 225.
Le pagine 45/91/115/147 sono negative e non acquisiscono note candidate.

Sono annotate separatamente sei note: 120, 148, 149, 150, 151 e 152.
**Completezza 4/6 → 6/6**; la 149 recupera il numero normativo a capo, la 150
recupera due righe a pagina 225 prima della 151. Nessuna modifica al riferimento
originale delle 18 pagine. Il controllo supplementare è in `holdout_evaluation.json`.

La scelta è indipendente dalle predizioni iniziali, ma il problema della 149
emerso in questo controllo è stato usato per un affinamento e per il relativo
fixture sintetico: questo gruppo non è presentato come test finale rimasto
completamente estraneo allo sviluppo. Le pagine 116 e 248 sono controlli delle
differenze, non parte del campione indipendente predefinito. Nessuna percentuale
del campione è estesa all'intero PDF.

## Fixture e test generalizzabili

**16 nuovi PDF sintetici, 24 pagine**, con JSON omonimi sotto
`tmp/m25_2a/real/a1/new_fixtures/`, generabili dal modulo dei fixture:

`author_initial`, `internal_numbering`, `consecutive_notes`,
`same_leading_paragraphs`, `continuation`, `continuation_before_new_note`,
`ambiguous_continuation`, `top_page_body`, `no_notes`, `chapter_restart`,
`uncertain_gap`, `three_page_continuation`, `unfinished_document`,
`unproved_complete`, `body_quote_not_continuation`, `numeric_citation`.

**19 nuovi test** verificano anche proprietà esclusiva delle righe, testi e
range esatti, provenienza dei segmenti, identità indipendente dalla pagina,
nessun nuovo paragrafo solo al cambio pagina, mapping nativo irrisolto,
due proprietari possibili e proiezione esplicita dello schema precedente.
I casi puri ambigui non richiedono né leggono il PDF reale.

I **29 fixture precedenti sono mantenuti** e rigenerati in `a1/legacy_fixtures/`.
Dopo aver proiettato i soli nuovi metadati/schema, **l'intero payload precedente
coincide**, inclusi testo, geometrie, paragrafi, classificazioni, richiami e link.
Non solo il conteggio: nessun aumento di falsi positivi o collegamenti errati.
Il vecchio fixture `multiple_paragraphs` conserva anche la prosecuzione fra
blocchi PDF distinti. I rendering di elenco interno e continuazione prima di
una nuova nota sono stati controllati visivamente.

## File modificati in questo incarico

- `src/pdf_annotator/domain/note_content.py`: nuovo dominio puro di contenuto.
- `src/pdf_annotator/domain/note_detection.py`: integrazione nel ciclo esistente.
- `src/pdf_annotator/domain/note_evidence.py`: segmenti, integrità, identità e
  serializzazione versionata con proiezione precedente.
- `experiments/m25_note_detection.py`: scelta esplicita dello schema diagnostico.
- `tests/m25_note_content_fixtures.py`: 16 nuovi campioni riproducibili.
- `tests/test_note_content.py`: 19 nuovi test.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`:
  perimetro autorizzato M25.2a.1 e AT-NCONT-01..05.
- `M25_2A_1_REPORT.md`: questo report.

L'adattatore PDF, i test M25.2a precedenti e i precedenti report non sono
modificati da questo incarico. Tutte le modifiche preesistenti restano presenti.

Artefatti principali sotto `tmp/m25_2a/real/a1/`, esclusi da Git:
`full_detection.json`, `baseline_detection.json`, `full_summary.json`,
`sample_evaluation.json`, `paragraph_audit.json`, `holdout_plan.json`,
`holdout_evaluation.json`, `audit.json`, i fixture, i rendering e gli script
`evaluate_after.py`, `audit_after.py`, `holdout_check.py`.

## Comandi, risultati e acceptance status

```powershell
.venv\Scripts\python.exe -m tests.m25_note_content_fixtures tmp/m25_2a/real/a1/new_fixtures
.venv\Scripts\python.exe -m tests.m25_note_fixtures tmp/m25_2a/real/a1/legacy_fixtures --diagnostics
.venv\Scripts\python.exe -m experiments.m25_note_detection 'tmp/m25_2a/real/prova con note.pdf' tmp/m25_2a/real/a1/full_detection.json
.venv\Scripts\python.exe tmp/m25_2a/real/a1/evaluate_after.py
.venv\Scripts\python.exe tmp/m25_2a/real/a1/audit_after.py
.venv\Scripts\python.exe tmp/m25_2a/real/a1/holdout_check.py
.venv\Scripts\python.exe -m pytest tests/test_note_content.py tests/test_note_detection.py tests/test_document_ir.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py -q
git diff --check
```

- Test mirati e regressioni locali: **148 passed in 9.73s**.
- 29 fixture precedenti, 16 nuovi fixture, audit reale e preservazione di hash:
  **PASS**. Nessuna perdita/duplicazione di righe assegnate.
- AT-NCONT-01..05: **PASS nel perimetro verificato**, con i limiti dichiarati.
  AT-NOTE-01..05: regressioni locali e confronto reale eseguiti.
- `git diff --check`: **PASS**, verificati anche i file nuovi non ancora tracciati.
- Full suite, build, release, IA, OCR, DOCX, commit, merge e push:
  **NON ESEGUITI**. Nessuna modifica funzionale a M24, DocumentIR o multimodale.

## Limiti residui e proposta M25.2a.2 — non avviata

Le 20 note del riferimento e i fixture non dimostrano correttezza universale.
La continuità resta prudente: una nota che passa pagina dopo un punto fermo,
ricomincia con numerazione interna, cambia zona/font senza supporto, o non ha
un inizio editoriale sufficientemente supportato può restare parziale/indecidibile.
Le citazioni in corpo ridotto già candidate erroneamente non sono tutte eliminate;
la protezione aggiunta evita che diventino automaticamente note multipagina.
Note che terminano senza un contesto di chiusura sufficiente possono essere
complete nel PDF e restare `undetermined` nella diagnostica.

L'identificazione degli inizi e i link mantengono i limiti già documentati:
richiami adiacenti a numeri/date trattati come possibili esponenti, conflitti
bibliografici e contesti brevi. Perciò soltanto **7/20** note del campione sono
insieme complete, riconoscibili e collegate con stato riconoscibile.

Proposta M25.2a.2: ampliare il corpus indipendente e i casi negativi per gli
inizi, rafforzare le evidenze dei richiami senza indebolire il rifiuto degli
esponenti, distinguere citazione interna e sezione bibliografica, e verificare
la calibrazione dell'integrità su altri layout. Valutare confini di elenco
anche interni alla riga e continuazioni oggi prudentemente escluse. Le nuove
regole dovranno mantenere separate identificazione, link e integrità, con
precisione misurata su dati non usati per tarare le regole.

Non si propone di usare `bounded` come autorizzazione automatica a rimuovere
testo dal corpo. La separazione M24 e il popolamento DocumentIR rimangono nel
perimetro futuro M25.2b, con la necessaria conservazione degli offset.
