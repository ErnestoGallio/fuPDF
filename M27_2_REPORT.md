# fuPDF — M27.2, resolver Unicode nella revisione testuale

## Consolidamento M27.1

Il branch `codex/m25-2b1-note-projection` partiva da `014762b` con
indice vuoto. Il commit locale **`be45c15`** consolida i cinque documenti
M27.1. Il prototipo, i PDF, le diagnostiche e le wheel dell’audit restano
sotto `tmp/`. La validazione riparte dall’oracolo di M27.1 senza
rieseguire i test della consegna precedente. [Report M27.1](M27_1_REPORT.md)

## Resolver e binding

Il worker PDF usa la rappresentazione nativa M26.1 per rilevare U+FFFD
e U+FB00–U+FB06. Per U+FFFD usa RAWDICT soltanto sulle pagine interessate,
riusando la stessa acquisizione se serve anche al riconoscimento delle
note. Su una pagina senza U+FFFD non importa i parser secondari. Una
legatura standard diventa una sequenza delimitata a partire dal suo
slot nativo, senza applicare NFKC. Le mappe ToUnicode, i font incorporati
e gli stream di pagina del PDF non vengono modificati.

Il binder combina risoluzione delle risorse nell’istanza PyMuPDF
proprietaria e lettura degli operatori con il tokenizer di pypdf.
L’operatore `Tf` conferma la risorsa e il riferimento a oggetto e
generazione. Il codice a due byte si risolve in CID mediante Identity-H.
CIDToGIDMap può essere identità oppure stream. Sequenza dei GID,
riscontro dei font e Unicode esplicito si confrontano con `get_texttrace()`.
Nelle righe RAWDICT l’origine deve individuare un solo glifo. I vicini
del lookup contestuale devono coincidere con i caratteri consecutivi
della stessa riga RAWDICT e della sequenza di disegno, sotto la stessa
risorsa font. Le posizioni sono un riscontro aggiuntivo.
[PyMuPDF, get_texttrace](https://pymupdf.readthedocs.io/en/latest/functions.html#Page.get_texttrace) ·
[ISO 32000, testo e font](https://pdf-issues.pdfa.org/32000-2-2020/clause09.html)

La sola traccia PyMuPDF non consente di provare il codice PDF e il
riferimento font. Per conservare quella prova si riusa il tokenizer di
pypdf, senza aprire un secondo documento con PdfReader. La lettura diretta
e limitata degli stream elimina il secondo accesso al file e il parsing
del suo albero delle pagine. Le risorse font si risolvono una volta per
pagina e i programmi una volta per impronta nell’operazione di
preparazione. Decisioni positive e negative sono nella stessa cache
limitata, con chiave comprensiva di risorsa, codice, GID, font e contesto.
I parser, i programmi e la cache si rilasciano prima di passare al packing.

## Strategie e condizioni

- **ToUnicode.** Una corrispondenza esplicita per lo stesso codice ha
  priorità. Supportati `bfchar` e `bfrange`, comprese sequenze UTF-16.
  Voci in conflitto e codici privati non sono riparati.
- **cmap e nomi.** Si invertono le sottotabelle Unicode compatibili.
  Più letture restano ambigue. Un nome esplicito traducibile con Adobe
  Glyph List corrobora una lettura. Nomi sintetici e nomi privi di una
  mappa indipendente non producono recuperi.
- **GSUB tipo 4 e 7.** Si invertono le componenti in ordine, con limiti
  sulla profondità e sul numero di alternative. Le legature del corpus
  non sono codificate nell’applicazione.
- **GSUB tipo 6 formato 3.** Si verifica la coverage di backtrack e
  lookahead, il lookup figlio Single, i flag e la sua disponibilità per
  i sistemi di lingua dello script dimostrato. Per un glifo che può
  risultare anche da Multiple Substitution si verifica la sequenza
  effettiva dei glifi adiacenti. Se coincide, l’eventuale sorgente alternativa
  deve essere una composizione canonicamente equivalente. Per Development
  questo riscontro distingue U+0300 dalla lettera base già estratta.
  Ambiguità, regole non verificabili e variazioni non supportate
  causano la conservazione di U+FFFD.
- **Legature standard.** U+FB00–U+FB06 sono le sole forme sottoposte a
  scomposizione di compatibilità. Font installati, inferenze linguistiche
  e contenuto remoto restano fuori dalla risoluzione.

[OpenType GSUB](https://learn.microsoft.com/en-us/typography/opentype/spec/gsub) ·
[OpenType cmap](https://learn.microsoft.com/en-us/typography/opentype/spec/cmap) ·
[Adobe Glyph List](https://github.com/adobe-type-tools/agl-specification)

## Limiti, dipendenze e packaging

La produzione usa **fontTools 4.69.1** (MIT) e **pypdf 7.2.0**
(BSD-3-Clause), fissati in `pyproject.toml`. Le wheel Windows di prova
misurano circa 3,0 MB e 428 kB rispettivamente. L’analisi font usa
`ttLib`, cmap, post, GSUB e Adobe Glyph List. Il file PyInstaller
dichiara i moduli di tabelle selezionati dinamicamente. Gli avvisi di
licenza sono inclusi nella configurazione portabile. La compatibilità
con AGPLv3 richiede conservazione degli avvisi permissivi. La copia
installata della wheel fontTools nell’audit precedente occupava 20,45 MB,
inclusi bytecode ed estensioni. L’impronta del bundle e i suoi import
congelati restano da verificare con una futura build. Pillow e Poppler
sono strumenti usati soltanto per i ritagli diagnostici.
[Documentazione TTFont](https://fonttools.readthedocs.io/en/latest/ttLib/ttFont.html) ·
[Hook PyInstaller](https://pyinstaller.org/en/stable/hooks.html) ·
[Compatibilità GNU](https://www.gnu.org/licenses/license-compatibility.en.html)

Per gli stream ammessi, il worker verifica `/Length` prima del prelievo
dei byte compressi e verifica la lunghezza effettiva dopo. La
decompressione Flate del resolver ha un tetto di uscita, di 2 MiB per
il contenuto pagina, 512 KiB per ToUnicode e 8 MiB per programma font.
Queste verifiche non limitano le decompressioni interne che MuPDF può
avere già eseguito nell’apertura o nell’estrazione ordinaria. Prima
del parsing font si verificano directory, numero, range e sovrapposizione
delle tabelle sfnt. Si limitano 128 riferimenti font, 24 programmi,
1.024 lookup, 50.000 glifi per pagina e 4.096 decisioni in cache.
Le inversioni hanno un limite di profondità, alternative e lavoro.
Gli errori recuperabili lasciano la lettura nativa. I limiti valgono per
la fase aggiuntiva del resolver. Il worker drena la richiesta sincrona
come per M26 prima di rilasciare lo snapshot quando la revisione si
interrompe.

Il binding riguarda Type0 / CIDFontType2 orizzontale con Identity-H,
font TrueType e i filtri supportati. Form XObject, ActualText, CMap
generiche, script e lookup non verificabili rimangono casi di fallback.
Il font non viene mai identificato dal solo nome. Il prototipo e le
fixture validano il caso con stesso nome e stesso GID in due risorse
con sequenze diverse e una mappa CIDToGID non identitaria.

## Provenienza e geometria

L’estrazione e la scansione recuperano le evidenze prima della
ricostruzione. Il riconoscimento di note e richiami, la classificazione,
la paragrafazione e l’ordine usano gli intervalli nativi di M26. Le
letture già assegnate al corpo e alle note ricevono quindi la
proiezione all’ingresso della normalizzazione editoriale. Questa scelta
mantiene gli ancoraggi e le regole strutturali nativi. Le coordinate
degli intervalli di pagina e dei richiami vengono traslate prima
del packing tramite gli stessi punti di proiezione.

Il ledger registra un `replace` tipizzato per ogni slot. Conserva
pagina, riga, offset, carattere sorgente, lettura, risorsa font, codice,
CID, GID, impronta e regola quando applicabile. Il manifest locale
collega l’impronta delle prove agli hash dei batch. Il JSON al provider
conserva il formato M26 e `unresolved_unicode` si riferisce alle
sole occorrenze U+FFFD ancora inviate.

M26.5 accetta il `replace` Unicode solo quando il contributo in uscita
è intero, il testo inviato coincide con la lettura e la prova corrisponde
all’identità nativa. Il packing evita gli estremi interni alla legatura.
I quad provengono dall’intervallo nativo e ciascun glifo è usato una
volta. Per U+0300 in Development il lookup e i glifi adiacenti provano
l’appartenenza del mark al carattere base. Le correzioni sulla `E`
seguita dal mark usano un solo quad della base quando il target copre
tutto il cluster. Match parziali, caret interni e operazioni sui
soli mark rimangono non applicabili.

## Archivio opzionale delle proposte

La casella **Conserva le proposte nell’archivio locale** compare nella
configurazione testuale. Si attiva per un solo job e parte deselezionata.
`textual_proposals.json` contiene i campi ammessi delle proposte, comprese
quelle scartate, con esito e diagnostica collegati tramite job, snapshot,
estrazione, hash del batch, slot e ID locale. Elementi malformati possono
produrre un record con campi mancanti o indicazione di tipo invalido.
Gli elementi oltre i limiti di ammissione del provider rimangono
documentati nel resoconto aggregato. Il file esclude il corpo HTTP,
campi ignoti e credenziali. Il testo con la chiave attiva o un token
riconoscibile viene escluso. Gli elementi annullati prima del piano
hanno un esito esplicito di mancata raccolta o pianificazione.

La scrittura atomica usa i limiti della sessione ed è separata
da `textual_report.json`. **Apri archivio** apre la cartella già esistente.
Non c’è scadenza automatica. Dopo il job l’utente può eliminare il solo
`textual_proposals.json` o l’intera cartella del job.
[Informativa locale](PRIVACY.md)

## Censimento e confronto con M26

| PDF | Pagine | U+FFFD nativi | Gruppi font recuperati | Legature standard espanse | PUA conservati |
| --- | ---: | ---: | ---: | ---: | ---: |
| Testoa | 2 | 15 | 2 | 2 | 0 |
| Development | 264 | 1.141 | 4 | 0 | 6 |
| Historical | 272 | 0 | 0 | 0 | 0 |
| Essays | 252 | 0 | 0 | 0 | 0 |
| Technical | 176 | 0 | 0 | 0 | 0 |
| Prova | 12 | 0 | 0 | 0 | 0 |
| Schede novità | 26 | 0 | 0 | 0 | 0 |
| UDA Stemalive | 96 | 0 | 0 | 20 | 0 |

La proiezione espande `quel �pi` in **`quel tipi`**. La sostituzione
con `quel tipo` è una proposta distinta, riprodotta nel PDF annotato.
Per Development e Testoa il report quantitativo confronta ogni gruppo
di xref, codice, GID, sequenza e occorrenze con l’oracolo M27.1.
Il confronto conta le unità condivise, evitando di ricontare una
nota riutilizzata in più batch. Conserva separatamente riconoscimento
delle note, riferimenti e hash dei payload.

La proiezione lascia **zero U+FFFD residui negli otto payload del
corpus**, conferma l’identità con l’oracolo per tutti e sei i gruppi
e conserva i sei U+F0B7. I batch full e selective sono byte per byte
uguali in tutti gli otto casi. I cinque PDF senza trasformazioni
restano byte per byte uguali a M26.6b. Testoa, Development e UDA
Stemalive cambiano i soli payload interessati. Il censimento non
mostra variazioni nell’inventario delle note o nei conteggi di letture
e riferimenti. Non sono emerse corrispondenze false nei controlli
strutturali contro l’oracolo e nei casi visivi verificati.
[Confronto completo](tmp/m27_2/confronto-quantitativo.json)

## Benchmark

Windows 11 x64, Python 3.14.10, PyMuPDF 1.28.2. Ogni caso M26.6b
e M27.2 selective è stato misurato in un processo nuovo sullo stesso
PDF e comprende scansione, ricostruzione, classificazione, packing e
inizializzazione del localizzatore. Il picco è il working set del
processo. È una misurazione per caso, con cache del disco non
controllata. Il prototipo M27.1 misurava un percorso offline, con
acquisizione separata e senza la preparazione editoriale completa.

| PDF | M26.6b completa, s | M27.2 completa, s | Detection, ms | Binding fonte, ms | Font, ms | Recupero, ms | Proiezione, ms | Picco M26.6b → M27.2, MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 7,234 | 15,382 | 5,43 | 7.056,88 | 121,71 | 17,46 | 32,08 | 148,4 → 173,2 |
| Testoa | 0,074 | 0,499 | 0,06 | 53,51 | 196,73 | 0,30 | 0,23 | 60,2 → 90,9 |
| UDA Stemalive | 2,790 | 2,689 | 1,42 | 0 | 0 | 0 | 2,16 | 115,4 → 120,8 |
| Historical | 8,952 | 9,032 | 4,72 | 0 | 0 | 0 | <0,01 | 159,1 → 165,8 |
| Prova | 0,229 | 0,215 | 0,17 | 0 | 0 | 0 | <0,01 | 58,2 → 63,6 |

Development sale di circa **8,15 s** nella preparazione completa.
Le 218 pagine da verificare richiedono circa 6,01 s di binding degli
operatori, 1,01 s di traccia e 0,60 s di RAWDICT aggiuntivo dove M26.1
non le aveva già acquisite. Lo stesso confronto nell’oracolo M27.1
separava 7,38 s di content stream e 2,82 s di traccia più RAWDICT.
La scansione normale delle note resta su 97 pagine in modalità selective.
I tre programmi interessati sono analizzati una volta. La cache delle
decisioni riusa 590 esiti su 1.141. Con la sola cache delle decisioni
disattivata il recupero misurato passa da 17,46 a 25,25 ms, mantenendo
la cache dei programmi. Il binding domina il costo.
[Misura senza cache delle decisioni](tmp/m27_2/uncached/development/metrics.json)

Per Testoa il prototipo offline impiegava circa 0,218 s nel proprio
percorso. I 0,499 s in tabella includono invece l’intera pipeline
editoriale, una sola importazione a freddo dei moduli richiesti e
la verifica del ledger. Il rilevamento sui documenti puliti è
misurabile in millisecondi e non apre il parser PDF aggiuntivo.

## Verifica delle annotazioni native

Il replay usa la rotta di produzione con trasporto Responses simulato
e i normali servizi M19–M20. In Testoa applica cinque proposte, fra cui
`tipi` → `tipo`, `Gentile` → `Gentili`, `sottovalutare` →
`sottostimare`, la cancellazione di `scrittura` e una correzione
senza anomalie in `Carver`. Le correzioni sulla sola metà di `ti`
e l’Insert al suo interno sono rifiutate. In Development applica
quattro proposte su Regular, Bold, Italic e sul cluster `E\u0300`.
L’operazione sul solo accento non individua un target. Un U+FFFD
irrisolto produce `extraction_artifact` nella fixture.

Undo/redo opera sull’intero intervento. Il normale **Salva con nome**
seguito da chiusura e riapertura mantiene gruppi Caret/StrikeOut,
testo sostitutivo e motivazione, con gli stream pagina invariati.
`tipi` ha tre quad distinti. `Gentile` ne ha sei, `sottovalutare`
ne ha dodici e il cluster di Development ne ha uno. I ritagli
Poppler confermano visivamente i punti di applicazione.
[Testoa, ritagli](tmp/m27_2/testoa-verifica.png) ·
[Development, ritagli](tmp/m27_2/development-verifica.png)

## Artefatti

| Consegna | Percorso |
| --- | --- |
| Payload Testoa, intero documento | [batch-001.json](tmp/m27_2/payloads/testoa/batch-001.json) |
| Payload Development con recuperi visibili | [batch-001.json](tmp/m27_2/payloads/development/batch-001.json) |
| PDF annotati con trasporto simulato | [Testoa](tmp/m27_2/testoa-annotato.pdf) · [Development](tmp/m27_2/development-annotato.pdf) |
| Esempio archivio diagnostico | [Proposte Testoa](tmp/m27_2/diagnostics/testoa/textual_proposals.json) · [Esiti Testoa](tmp/m27_2/diagnostics/testoa/textual_report.json) |
| Confronto quantitativo prima/dopo | [confronto-quantitativo.json](tmp/m27_2/confronto-quantitativo.json) |
| Fixture con CID non identitario e font omonimi | [unicode.pdf](tmp/m27_2/fixtures/unicode.pdf) |

## Test e accettazione

I comandi sono stati eseguiti dalla radice del repository, con
`PYTHONPATH=src;.`. I controlli GUI e PDF sono processi pytest
distinti. Su Windows i controlli che creano worker e hard link sono
stati eseguiti fuori dal sandbox con `TEMP` e `TMP` sotto
`tmp/m27_2`. Il trasporto era simulato.

```powershell
.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m27_2/gui-verified tmp/m27_2/test_corpus_application.py tests/test_textual_review_provider.py tests/test_textual_review_application.py tests/test_review_dialog.py
.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m27_2/gui-artifacts tmp/m27_2/test_corpus_application.py
.venv/Scripts/python.exe -B -m pytest -q --basetemp tmp/m27_2/pdf-verified tests/test_editorial_unicode.py tests/test_editorial_batches.py tests/test_editorial_localization.py tests/test_normalization_ledger.py tests/m26_note_geometry_cases.py tests/test_projected_reconstruction.py tests/test_packaging_resources.py
& ./tmp/m27_2/replay_corpus.ps1 -Mode baseline
& ./tmp/m27_2/replay_corpus.ps1 -Mode selective
& ./tmp/m27_2/replay_corpus.ps1 -Mode full
.venv/Scripts/python.exe -B tmp/m27_2/compare.py
git diff --check
git diff --cached --exit-code
```

I tre avvii pytest hanno dato rispettivamente **42**, **2** e
**168 passati**. Il replay finale dei due PDF ha verificato
anche gli otto quad distinti della cancellazione di `scrittura`.

| Accettazione | Esito |
| --- | --- |
| AT-UNICODE-05 | **PASS** sugli otto PDF, confronto con l’oracolo e parità full/selective |
| AT-UNICODE-06 | **PASS** nelle fixture, inclusi GID riutilizzati, mappa non identitaria, dati corrotti, ambiguità e fallback |
| AT-UNICODE-07 | **PASS** con trasporto simulato e verifiche native, salvataggio, riapertura, undo/redo e controllo visivo |
| AT-UNICODE-08 | **PASS** per misurazioni e isolamento del percorso selettivo |
| AT-UNICODE-09 | **PASS** per la modalità spenta di default, i rifiuti, la corrispondenza agli esiti e la filtratura |
| AT-ACROBAT-06–09, AT-INDESIGN-01–04 | **NOT RUN** |

Nessuna full suite, chiamata reale al provider, build, release, push
o merge. M27.2 resta nel working tree con indice vuoto.

## Nuova revisione reale di Testoa

La terza revisione reale, con GPT-6.1 Terra, è terminata con 31 proposte,
29 annotazioni applicate, zero rifiuti e due conflitti `review_conflict`.
Entrambe le revisioni M26.6b avevano riportato rifiuti per Unicode
irrisolto (13 e 14). L’archivio locale del terzo job
`5cf9e8b34f7d443bae951828e871cb64` conferma l’applicazione di
«quel tipi di scrittura» → «quel tipo di scrittura». I due conflitti
sono oggetto di M27.3. I gate Acrobat e InDesign restano aperti.

1. Aprire il PDF originale `testoa.pdf` e scegliere **File → Revisione con IA**.
2. Impostare **Revisione testuale**, **GPT-6.1 Terra** e **Intero documento**.
   Attivare la casella dell’archivio se si desidera esaminare le proposte
   rifiutate. Il file conserva estratti di testo sul dispositivo.
3. Avviare la revisione. A conclusione, confrontare gli esiti con le
   due esecuzioni M26.6b e aprire l’archivio tramite **Apri archivio**.
   Per la correzione «quel tipi», distinguere la lettura del PDF dalla
   proposta del modello.
4. Salvare una copia distinta per il confronto nativo. I controlli
   di Acrobat e InDesign restano manuali e separati dall’esito fuPDF.
