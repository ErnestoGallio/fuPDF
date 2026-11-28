# fuPDF — M26.4b Normalizzazione testuale conclusiva

## Consolidamento e baseline

M26.4a è nel commit locale `4871515`, figlio di `6515460`, sul branch
`codex/m25-2b1-note-projection`. L'indice era vuoto e gli undici percorsi
modificati coincidevano con la consegna. I sette censimenti e gli hash di
tutti i batch M26.4a sono stati registrati prima delle modifiche. I payload,
i manifest e le diagnostiche di questa verifica sono sotto `tmp/m26_4b/`.

## Diagnosi e provenienza

| Caso | Causa e trattamento |
| --- | --- |
| Development p. 101–105, numerazione dei titoli | `1.  Introduzione` contiene uno spazio nativo al termine della numerazione e uno spazio di giunzione. Rimane `1. Introduzione`. La posizione visiva del titolo sul PDF resta quella originale. |
| Development pp. 101–102, prosa | Lo stesso cumulo produceva `lavoratori  somministrati` in un paragrafo multipagina. La contrazione conserva lo spazio nativo e le due pagine nel ledger. |
| Development note 73, 74 e 75 | La vista M26.4 copiava le righe native e inseriva comunque uno spazio fra porzioni. La differenza spiega le doppie spaziature anche fra le pagine 101 e 102 della nota 74. Le tre note ora non hanno spazi ASCII doppi nelle giunzioni o spazi finali. Il contenuto resta quello posseduto in M26.2a. |
| Historical pp. 64–65, `Vien- na` | Il PDF termina p. 64 con `Vien-` e inizia p. 65 con `na`. Il normalizzatore M24 applicava la regola del trattino ASCII entro una pagina. Qui lasciava le due porzioni ai confini di pagina. M26.4a le riuniva con uno spazio sintetico. La nuova lettura produce `Vienna` con gli intervalli di p. 64 e p. 65 conservati e una cancellazione esplicita di trattino e spazio. |
| Historical p. 64, composti autentici | `liberal-conservatrici`, `centro-settentrionale` e `Sassonia-Coburgo-Gotha` compaiono nel PDF e nel payload. Le lineette di punteggiatura e gli spazi non separabili vicini a `Vienna` sono conservati. |
| Historical p. 76, nota 11 | Il PDF spezza `rivolu-` / `zionari` su due righe della nota. La parola ricompare unita nel payload e i due intervalli rimangono distinti nel ledger. |
| Technical p. 57, controllo negativo | Le cifre delle trasmissioni sono allineate in colonne nel PDF. Gli spazi multipli all'interno delle righe restano nel payload. |

M24 aveva già affrontato la sillabazione ASCII sullo stesso foglio e la
spaziatura nativa a fine riga. I conteggi M24 includono il foglio originale
prima della separazione corpo/note. Le note della vista M26.4 provenivano da
intervalli nativi separati e non passavano per la stessa giunzione M24.
Anche gli spazi interni a un'unica riga possono essere deliberati. Le misure
grezze quantificano i candidati, senza classificare automaticamente ogni
occorrenza come errore.

### Politica applicata

- La preparazione del testo prima del packing rimuove gli spazi ASCII ai
  bordi e contrae gli accumuli attestati dagli spazi sintetici di riga o
  pagina. Quando esiste uno spazio nativo, gli dà precedenza. Gli spazi
  Unicode tipografici e le sequenze interne a una riga restano intatti.
- La ricomposizione con trattino riusa il criterio alfabetico M24 e richiede
  due estremi nativi verificati. Per `U+00AD` verificato elimina il
  discrezionale. Per `-` elimina anche il trattino solo quando la forma unita
  ricorre almeno due volte nel documento e la forma composta non è
  attestata. Negli altri casi conserva il segno ed elimina lo spazio
  artificiale, quando il confine è verificabile. Il caso ambiguo resta
  leggibile con la grafia conservativa.
- Il ledger locale registra copie e cancellazioni sul ramo delle letture
  M26. Ogni porzione normalizzata conserva i suoi intervalli e le pagine.
  I riferimenti usabili vengono traslati nel range risultante. Le porzioni
  incerte restano protette. Gli spazi sintetici rimasti hanno il loro
  contesto e non acquistano un'origine nativa.

### U+FFFD

Gli U+FFFD di *development* sono già presenti nelle estrazioni TEXT, DICT e
RAWDICT con gli stessi flag della pipeline. Disattivare la conservazione
delle legature lascia invariato il numero dei sostitutivi campionati. Con la
modalità CID, MuPDF restituisce invece i codici grezzi `0x03D0` e `0x01B1`,
da non interpretare come lettere greche o latine. Nelle pagine 101–105 i
glifi corrispondenti sono 976 e 433 di `CIDFont+F2`. Mancano sia le voci
`ToUnicode` per questi codici sia una corrispondenza inversa nel repertorio
Unicode del font incorporato. Si vedono forme leggibili sul PDF, comprese
«significa» ed «È fondamentale», ma la forma visiva non è sufficiente per
una sostituzione automatica affidabile. I caratteri risultanti già combinati
nell'estrazione, come `o` più accento grave, conservano la sequenza originale.
[Flag PyMuPDF](https://pymupdf.readthedocs.io/en/latest/vars.html) · [API dei font](https://pymupdf.readthedocs.io/en/latest/font.html)

Il campo `unresolved_unicode` del manifest locale associa agli ID inviati
gli offset Python dei sostitutivi. Il range del manifest permette di
risalire agli intervalli nativi anche dopo contrazioni o frammentazioni.
Il JSON destinato al modello conserva U+FFFD e non riceve nuovi campi.

## Censimento prima e dopo

Il censimento conta sequenze di almeno due spazi ASCII, elementi con spazi
ASCII o tab ai bordi, e possibili sillabazioni della forma lettera, trattino,
whitespace, lettera. Gli spazi tipografici sono i separatori Unicode `Zs`
diversi dallo spazio ASCII. Nessun payload dei sette PDF contiene accapo
residui o `U+00AD` visibile, prima o dopo. Anche M24 ha zero accapo residui
nei paragrafi ricostruiti di questo corpus.

| PDF M24 ordinario | Spazi multipli | Iniziali / finali | Sillabazioni candidate | U+FFFD | Spazi tipografici |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 668 | 0 / 1 | 0 | 1.141 | 0 |
| Historical | 17 | 0 / 1 | 0 | 0 | 552 |
| Essays | 1 | 0 / 1 | 0 | 0 | 4 |
| Technical | 253 | 0 / 1 | 0 | 0 | 0 |
| Prova | 1 | 1 / 0 | 0 | 0 | 0 |
| Schede novità | 38 | 0 / 1 | 0 | 0 | 33 |
| UDA Stemalive | 1.249 | 0 / 1 | 0 | 0 | 449 |

| PDF e contenuto | Spazi multipli prima → dopo | Iniziali / finali prima → dopo | Sillabazioni candidate prima → dopo | U+FFFD invariati | Spazi tipografici invariati |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development, corpo | 335 → 0 | 5 / 318 → 0 / 0 | 0 → 0 | 1.084 | 0 |
| Development, note | 311 → 0 | 0 / 149 → 0 / 0 | 1 → 0 | 57 | 0 |
| Historical, corpo | 17 → 1 | 0 / 87 → 0 / 0 | 24 → 0 | 0 | 543 |
| Historical, note | 369 → 0 | 0 / 8 → 0 / 0 | 47 → 0 | 0 | 9 |
| Essays, corpo | 1 → 1 | 0 / 61 → 0 / 0 | 1 → 0 | 0 | 4 |
| Essays, note | 3 → 0 | 0 / 1 → 0 / 0 | 0 → 0 | 0 | 0 |
| Technical, solo corpo | 253 → 248 | 1 / 192 → 0 / 2 | 0 → 0 | 0 | 0 |
| Prova, solo corpo | 0 → 0 | 0 / 0 → 0 / 0 | 0 → 0 | 0 | 0 |
| Schede novità, solo corpo | 38 → 0 | 0 / 137 → 0 / 0 | 0 → 0 | 0 | 33 |
| UDA Stemalive, solo corpo | 1.248 → 308 | 42 / 332 → 2 / 0 | 0 → 0 | 0 | 409 |

Dei 73 candidati alla sillabazione, 50 hanno perso il trattino dopo la
verifica della forma unita e 23 hanno conservato il segno con il solo spazio
eliminato. Gli spazi iniziali residui di UDA Stemalive appartengono a
intervalli protetti. I due spazi finali di Technical sono separatori interni
alle viste che restano al bordo dei frammenti per effetto del packing. Gli
spazi multipli rimanenti includono allineamenti interni di riga privi di
una giunzione accertata, come nel controllo di Technical p. 57.

## Verifica e prestazioni

**AT-NORMREAD-01–03 PASS**. I payload e i manifest coincidono byte per byte
fra acquisizione selettiva e completa. Il replay conferma la provenienza di
ogni porzione, gli stessi confini di ricostruzione e la stessa acquisizione
geometrica. Restano **525 note di cui 40 parziali**, **515 richiami tutti
risolti nel proprio batch** e **294 intervalli incerti**, con 18.957 caratteri
nativi ancora collegati al testo inviato. Coincidono i dodici sigilli
storici di ground truth. I **1.141 sostitutivi** sono tutti ancora presenti e
localmente tracciabili.

Il numero complessivo resta di 232 batch. Le colonne in millisecondi
misurano preparazione e serializzazione dopo la classificazione, senza I/O
o replay. Il confronto usa le misure selettive archiviate in M26.4a e quelle
selettive di questa consegna, come osservazioni puntuali.

| PDF | Batch | Caratteri prima → dopo | Byte UTF-8 prima → dopo | Max byte prima → dopo | Tempo ms prima → dopo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 51 | 584.429 → 583.213 | 722.559 → 721.343 | 16.005 → 15.908 | 102 → 346 |
| Historical | 66 | 720.105 → 719.470 | 802.783 → 802.116 | 20.815 → 20.811 | 42 → 411 |
| Essays | 37 | 424.752 → 424.613 | 526.890 → 526.679 | 15.479 → 15.479 | 89 → 204 |
| Technical | 45 | 461.305 → 461.105 | 500.610 → 500.410 | 13.497 → 13.487 | 137 → 245 |
| Prova | 4 | 44.183 → 44.183 | 50.709 → 50.709 | 13.634 → 13.634 | 2 → 7 |
| Schede novità | 3 | 30.963 → 30.782 | 39.164 → 38.983 | 15.221 → 15.134 | 6 → 14 |
| UDA Stemalive | 26 | 295.609 → 293.546 | 334.426 → 332.088 | 13.899 → 13.781 | 28 → 130 |
| Totale | 232 | 2.561.346 → 2.556.912 | 2.977.141 → 2.972.328 | 20.815 → 20.811 | |

## Esempi ed esecuzioni

- `tmp/m26_4b/development-selective-default/batch-0021.json` contiene i
  titoli numerati, la prosa multipagina e le note 73–75.
- `tmp/m26_4b/historical-selective-default/batch-0014.json` contiene il
  passaggio ricomposto su Vienna e i composti verificati sulle pagine
  originali.
- `tmp/m26_4b/development-selective-default.manifest.json` contiene gli
  offset locali dei caratteri sostitutivi. I file `*-diagnosis.json` e
  `development-font-check.json` documentano il confronto preliminare.

```powershell
.\.venv\Scripts\python.exe -B -m tmp.m26_4b.census
.\.venv\Scripts\python.exe -B -m tmp.m26_4b.font_check
.\.venv\Scripts\python.exe -B -m tmp.m26_4b.validate development selective
.\.venv\Scripts\python.exe -B -m tmp.m26_4b.validate development full
.\.venv\Scripts\python.exe -B -m tmp.m26_4b.compare
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_batches.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_4b/pytest tests/test_editorial_batches.py tests/test_editorial_classification.py tests/test_editorial_layout.py tests/test_editorial_note_projection.py tests/m26_note_geometry_cases.py tests/test_projected_reconstruction.py tests/test_normalization_ledger.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir_projected.py
git diff --check
```

**21 test del batching e 315 regressioni pertinenti superati**. I comandi
`validate` sono stati ripetuti per tutti i PDF in entrambe le modalità. Il
comando di regressione con hard link storici ha usato l'autorizzazione
NTFS. Suite completa e gate Adobe non eseguiti.

La normalizzazione è in `editorial_text.py`, con la preparazione delle
letture e il manifest in `editorial_batches.py`. Il predicato M24 è
riutilizzato senza cambiare il ramo storico. La riparazione di font con
codifica non risolvibile, le spaziature in-line ambigue e la localizzazione
delle correzioni restano fuori da questo intervento. M26.4b rimane nel
working tree con indice vuoto. M26.5 non è stata avviata.
