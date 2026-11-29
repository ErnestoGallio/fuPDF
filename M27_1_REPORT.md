# fuPDF — M27.1, audit del recupero Unicode e delle legature

## Consolidamento M26.6b

Il branch era `codex/m25-2b1-note-projection`, HEAD `ac5f850` e indice
vuoto. I 19 file modificati e i 6 nuovi corrispondevano alla consegna M26.6b.
Il commit locale **`014762b`** contiene questi 25 file e il riscontro delle
due revisioni reali. I 113 test già registrati sono stati conservati come
evidenza della consegna. [Report M26.6b](M26_6B_REPORT.md)

| Revisione Testoa, pp. 1–2 | Proposte | Applicate | Unicode irrisolto | Conflitti |
| --- | ---: | ---: | ---: | ---: |
| 29/11/2026, 10:40 | 41 | 27 | 13 | 1 |
| 29/11/2026, 10:49 | 40 | 25 | 14 | 1 |

I due archivi locali riportano `gpt-6.1-terra`, stato `completed`, un batch
riuscito ciascuno e nessun altro rifiuto di localizzazione o geometria.
Il successo del percorso provider è verificato. AT-TEXTPROD-04 resta aperto
per la validazione manuale completa. AT-ACROBAT-06–09 e AT-INDESIGN-01–04
sulla rotta di produzione sono **NOT RUN**.

## Censimento

Lettura nativa con i flag M26.1, incluso `TEXT_PRESERVE_LIGATURES` e
senza il fallback CID per Unicode ignoto. Le colonne font contano oggetti
PDF distinti per documento. La colonna tabelle conta le risorse che
presentano ciascuna tabella, nell’ordine indicato. I font inventariati sono
tutti incorporati. Per il CFF grezzo, le tabelle sfnt non sono applicabili.
[Inventario per xref, risorse e hash dei font](tmp/m27_1/corpus.json)

| PDF | Pagine | U+FFFD / pagine | PUA | Legature Unicode | Font incorporati | Subset con prefisso | ToUnicode | cmap / GSUB / post |
| --- | ---: | ---: | ---: | --- | --- | ---: | ---: | --- |
| Development | 264 | 1.141 / 218 | 6 | 0 | 11 Type0 / TrueType | 0 | 11 | 11 / 10 / 11 |
| Historical | 272 | 0 | 0 | 0 | 2 Type1 / CFF | 2 | 2 | 0 / 0 / 0 |
| Essays | 252 | 0 | 0 | 0 | 3 Type1 / CFF | 3 | 3 | 0 / 0 / 0 |
| Technical | 176 | 0 | 0 | 0 | 3 Type0 / TrueType | 3 | 3 | 0 / 0 / 3 |
| Prova | 12 | 0 | 0 | 0 | 2 Type0 / TrueType | 0 | 2 | 2 / 0 / 2 |
| Schede novità | 26 | 0 | 0 | 0 | 7 Type1 / CFF | 7 | 7 | 0 / 0 / 0 |
| UDA Stemalive | 96 | 0 | 0 | 18 ﬁ, 1 ﬀ, 1 ﬂ | 201 Type1 / CFF, 14 TrueType, 2 Type0 / TrueType | 217 | 100 | 15 / 4 / 15 |
| Testoa | 2 | 15 / 2 | 0 | 2 ﬁ | 7 Type0 / TrueType | 0 | 7 | 7 / 7 / 7 |

L’assenza del prefisso non prova che il font sia completo. I tre Cambria
interessati in Development sono subset sparsi. Le coppie slot con contorno
presente / slot dichiarati sono 301/7.614 per Regular, 239/3.584 per Bold e
289/3.592 per Italic. Il Calibri interessato in Testoa conserva le tabelle
di layout e 293 contorni in 7.048 slot, contro 7.045 contorni negli stessi
7.048 slot del Calibri 6.27 locale. Anche questo è un subset senza prefisso.
Il censimento registra i contorni presenti e l’evidenza di subsetting per
oggetto. Dove manca un confronto con il font
completo, l’integrità del repertorio resta indeterminata. I PDF annotati
`testoa-IA.pdf`, `testoa-IA-2.pdf` e `development-annotated.pdf`, e la copia
desktop di Development, hanno gli stessi stream di pagina dei rispettivi
campioni. Non aggiungono corrispondenze distinte. Una fixture sintetica
fornisce invece controlli positivi e negativi su un altro font e una
`CIDToGIDMap` esplicita. [Parità degli stream](tmp/m27_1/verification.json) ·
[Fixture sintetica](tmp/m27_1/fixtures/synthetic-unicode.pdf)

Development espone inoltre sei U+F0B7, codice PDF `0078`, CID/GID 120,
SymbolMT xref 410. `ToUnicode` mappa esplicitamente U+F0B7. Il PDF mostra
un punto elenco, e l’audit conserva il codice PUA. Le omissioni nelle mappe
dei sei gruppi U+FFFD sono accertate. Una mappatura formalmente valida può
comunque essere semanticamente incompleta. Il censimento misura PUA,
omissioni osservabili e legature esplicite. Non certifica tutte le mappature
che producono un normale carattere Unicode.

## Identità nativa

1. Sulle sole pagine segnalate, il prototipo usa `pypdf.ContentStream` per
   leggere gli operandi testuali e il `Tf` attivo. Conserva l’offset in
   byte nella stringa, la posizione dell’operatore, la risorsa e il
   riferimento a oggetto e generazione. Tiene conto dei cambi di risorsa
   da pagina a pagina e del salvataggio/ripristino dello stato grafico.
2. Per Type0 / CIDFontType2 con Encoding `Identity-H`, il codice di due
   byte dà il CID. `CIDToGIDMap` è una seconda risoluzione, identità oppure
   stream. Nei campioni reali interessati entrambe sono identità. Nella
   fixture, `0300` è il codice e il CID 768, mentre il GID risolto è 6.
   `ToUnicode` usa il codice PDF e può emettere più code point.
3. `get_texttrace()` corrobora l’ordine di disegno e il GID. Il prototipo
   richiede corrispondenza dell’intera sequenza di glifi della pagina,
   controllando anche i nomi e le voci Unicode esplicite a un carattere.
   I nomi sono un controllo aggiuntivo. La risorsa effettiva proviene da
   `Tf`. Le tuple con GID negativo sono parti aggiunte a una mappatura
   multicarattere e non consumano un altro glifo PDF.
4. Associa a ogni U+FFFD di RAWDICT un’origine univoca della traccia, con
   posizione, indice di riga nativa e confronto dei conteggi TEXT/RAWDICT.
   Un’origine duplicata, una sequenza discordante o una struttura
   non supportata mantiene l’anomalia irrisolta. Il JSON registra anche
   le pagine interessate e un esempio di posizione per corrispondenza.

L’identità da usare per la cache include lo snapshot, l’ambito delle
risorse, l’oggetto font, il codice nativo e l’impronta del programma font
per i dati condivisi. In Testoa lo stesso xref è usato come `/F5` a p. 1
e `/F3` a p. 2. In Development, i GID 976 di Regular e Bold appartengono
a programmi distinti. Il binder sperimentale copre le pagine interessate
del corpus. Per CMap generiche, font semplici, Form XObject, scritture
verticali, layer ambigui o intervalli marcati con ActualText, il supporto
richiede ulteriori prove. La sola traccia PyMuPDF non espone codice
del content stream, CID e xref come tripla verificata.
[PyMuPDF, get_texttrace](https://pymupdf.readthedocs.io/en/latest/functions.html#Page.get_texttrace) ·
[ISO 32000, clausola 9](https://pdf-issues.pdfa.org/32000-2-2020/clause09.html)

## Verifica indipendente

| Documento e font | Xref font / ToUnicode | Codice | CID / GID | Occorrenze | Lettura e prova |
| --- | --- | --- | --- | ---: | --- |
| Testoa, Calibri | 43 / 42 | `019F` | 415 / 415 | 8 | `ti`, GSUB Ligature 30, GID [410, 349] |
| Testoa, Calibri | 43 / 42 | `01A9` | 425 / 425 | 7 | `tt`, GSUB Ligature 30, GID [410, 410] |
| Development, Cambria Regular | 19 / 18 | `03D0` | 976 / 976 | 1.042 | `f`, `liga` 38 → Single 56, GID sorgente 136 |
| Development, Cambria Regular | 19 / 18 | `01B1` | 433 / 433 | 45 | U+0300, `ccmp` 7 → Single 47, GID sorgente 432 |
| Development, Cambria Bold | 30 / 29 | `03D0` | 976 / 976 | 20 | `f`, `liga` 37 → Single 56, GID sorgente 136 |
| Development, Cambria Italic | 52 / 51 | `03D4` | 980 / 980 | 34 | `f`, `liga` 38 → Single 57, GID sorgente 136 |

Per questi codici mancano voci ToUnicode, anche se il relativo stream
esiste. I GID di destinazione non hanno un inverso utile in cmap.
Testoa conferma 15 occorrenze, tutte entro intervalli nativi delle note
M26. Ho verificato visivamente tutte le 15 sul PDF originale. La proiezione
dà, tra gli altri, `Gentile`, `sottovalutare`, `scrittura`, `creatività`
e `Cattedrale`. `quel �pi` diventa esattamente **`quel tipi`**, come
si legge già nell’originale.
[Testoa, ritagli Poppler](tmp/m27_1/visual/testoa.png) ·
[Testoa, prima e dopo](tmp/m27_1/visual/testoa-samples.json)

Development conferma la distribuzione preliminare. L’assenza di un inverso
cmap e di una regola Ligature diretta aveva lasciato aperto il caso.
Il font contiene invece regole Chaining Contextual Substitution, formato
3. La coverage di lookahead conferma la variante di `f` prima del glifo
successivo in tutte le 1.096 posizioni. La coverage di backtrack conferma
che il glifo 433 è la variante di un accento grave combinante in tutte le
45 posizioni. Il prototipo confronta i vicini nativi della stessa
risorsa sulla stessa baseline, entro 36 punti in orizzontale.
L’evidenza è il lookup con i GID dei glifi dipinti,
senza analisi delle parole. Il controllo visivo ha coperto due occorrenze
per ciascuno dei quattro gruppi e due del simbolo PUA. In `�in`,
`Bibliogra�ia` e `Ri�lessioni` il glifo ripristinato è sempre solo `f`.
In `E� a seguito` il carattere precedente è già `E`. La lettura
recuperata è `E\u0300`, visualmente «È».
[Development, ritagli Poppler](tmp/m27_1/visual/development.png) ·
[Development, prima e dopo](tmp/m27_1/visual/development-samples.json) ·
[Specifica OpenType GSUB](https://learn.microsoft.com/en-us/typography/opentype/spec/gsub)

## Strategie e risultati

Ogni riga considera isolatamente le 1.156 occorrenze U+FFFD e le sei
corrispondenze distinte. Le 22 legature già estratte appartengono a un
denominatore separato. Nessun recupero falso è stato osservato nei
controlli visivi effettuati. Le occorrenze Development rimanenti sono
state verificate strutturalmente, con campionamento visivo per gruppo.

| Strategia | Occorrenze recuperate | Glifi distinti recuperati | Ambigue | U+FFFD residui | Falsi osservati / costo |
| --- | ---: | ---: | --- | ---: | --- |
| A. ToUnicode ed evidenze PDF | 0 | 0 | 0 | 1.156 | — / <0,1 ms per documento dopo il binding |
| B. Espansione mirata delle legature standard | 0 U+FFFD + 22 legature note | 0 gruppi U+FFFD, 3 forme Unicode distinte | 0 | 1.156 | 0 divergenze con il flag PyMuPDF / <1 ms per documento per la trasformazione |
| C. Inverso cmap | 0 | 0 | 0 | 1.156 | — / incluso nel parsing del font |
| D. Nomi e Adobe Glyph List | 0 | 0 | 0 | 1.156 | — / incluso nel parsing del font |
| E1. GSUB Ligature, incluse Extension | 15 | 2 | 0 | 1.141 | 0 / <0,1 ms dopo il parsing, Testoa |
| E2. GSUB contestuale con Single verificato | 1.141 | 4 | 0 | 15 | 0 nel campione / 5,6 ms per C–E dopo il parsing, Development |
| F. Font locali | 0 aggiuntive | 0 | 1 glifo, 45 occorrenze per il solo contorno | 1.156 in isolamento | — / 5,69 s a freddo per i tre indici di contorno |
| G. Altro codice PDF con stesso GID e ToUnicode esplicito | 0 | 0 | 0 | 1.156 | — / misurato con A |
| E1 + E2, regole incorporate | **1.156** | **6** | **0** | **0** | 0 nei controlli visivi |

- **A.** ToUnicode per codice esatto è l’evidenza esplicita primaria.
  Il parser verifica `bfchar` e `bfrange` scalari e a lista, inclusi
  surrogati UTF-16 e valori in conflitto. Encoding e CMap forniscono la
  selezione del glifo. Nei font semplici Encoding/Differences possono
  aggiungere un nome da verificare. ActualText è testo sostitutivo di
  un intervallo di contenuto marcato, quindi richiede un legame verificato
  all’intero intervallo. Il binder rileva il caso e lo esclude. Nessuna
  mappatura nativa esplicita aggiuntiva per i sei gruppi.
- **B.** Espansione limitata a U+FB00–U+FB06. Riproduce esattamente
  l’estrazione con `TEXT_PRESERVE_LIGATURES` disattivato su tutti gli otto
  originali. Testoa aggiunge 2 code point e UDA Stemalive 20, dove le legature
  compaiono in span Myriad Pro Bold, Light, Regular e Semibold. La fixture
  copre anche una legatura interna di tre lettere. Si conservano gli altri
  caratteri compatibili, separatori, punteggiatura e accenti già presenti.
  [Unicode, forme di presentazione alfabetica](https://www.unicode.org/charts/PDF/UFB00.pdf)
- **C.** Invertire tutte le sottotabelle Unicode utilizzabili, escludendo
  .notdef, PUA e sostitutivi. Più code point candidati per uno stesso glifo
  conservano l’ambiguità. Le sottotabelle che dipendono da un selettore di
  variazione richiedono il contesto corrispondente.
  [Specifica OpenType cmap](https://learn.microsoft.com/en-us/typography/opentype/spec/cmap)
- **D.** `post` 3.0 dei font interessati omette i nomi. I nomi
  `glyph00433` e simili sono generati dal parser. Con `post` 1/2 o CFF
  con charset nominale, Adobe Glyph List è un’evidenza ausiliaria. Nomi
  sintetici, suffissi, CID e codici privati non bastano.
  [Specifica OpenType post](https://learn.microsoft.com/en-us/typography/opentype/spec/post) ·
  [Adobe Glyph List](https://github.com/adobe-type-tools/agl-specification)
- **E.** Il prototipo usa GSUB tipo 4 e tipo 7 che lo incapsula, con
  inversione ricorsiva limitata dei componenti. Supporta il caso osservato
  di tipo 6 formato 3 con un input, coverage dei vicini e una chiamata a
  tipo 1. Considera legature tipografiche del font senza una lista delle
  sequenze. La fixture produce `ffi` tramite Extension ed esibisce
  deliberatamente `fl` e `st` come inversi incompatibili dello stesso
  glifo, lasciato irrisolto con esito ambiguo. Lookup multipli, altri
  formati contestuali, flag che ignorano mark e segmenti visuali che non
  preservano l’ordine richiedono prove a parte. In un resolver generale
  le regole non interpretate che potrebbero produrre il glifo devono
  impedire l’uso di un inverso incompleto.
- **F.** La lettura dei font locali è facoltativa. Si confrontano una
  faccia PostScript specifica, la versione, UPM, contorno decomposto
  e avanzamento/side bearing normalizzati. Si verificano poi gli anchor
  indipendenti trovati tramite cmap e contorno, ammettendo GID rinumerati.
  Un contorno duplicato, versioni o variazioni incompatibili rimangono
  evidenza da approfondire senza selezione automatica. Vedere sotto.
- **G.** Un secondo codice con lo stesso GID e ToUnicode esplicito è
  corroborazione, con conflitto da conservare. GDEF, metriche e contorni
  possono distinguere mark e glifi con avanzamento, e provare identità
  di forma. Non assegnano da soli un valore Unicode.

## Font Cambria installati

Windows offre `cambria.ttc` (faccia Cambria Regular), `cambriab.ttf`,
`cambriai.ttf` e `cambriaz.ttf`. Il corpus problematico usa le prime
tre. Le versioni interne dei subset e delle facce corrispondono
(6.99 Regular, 6.98 Bold e Italic). I 19, 18 e 14 anchor osservati,
rispettivamente, hanno contorno e metriche esatti e mantengono il proprio
GID. Questa uguaglianza è un riscontro del confronto, non un criterio
di identificazione. I tre target `f` hanno ciascuno un solo contorno
compatibile e la tabella locale corrobora lo stesso predecessore
contestuale. Per il target 433, due GID locali, 433 e 4913, condividono
contorno e metriche. Gli inversi contestuali sono U+0300 e U+0340.
L’equivalenza canonica non autorizza a scegliere un codice nativo
dall’outline. Il subset effettivo, il suo lookup e i glifi adiacenti
forniscono l’evidenza specifica per U+0300. I font installati non
ampliano la copertura di questo corpus e non sono inclusi negli artefatti.
[Esiti per corrispondenza](tmp/m27_1/corpus.json)

## Prestazioni e dipendenze

Mediane di tre ripetizioni offline su Windows 11 x64, CPU AMD64 famiglia
25 modello 117, Python 3.14.10 e PyMuPDF 1.28.2. Tempi in millisecondi,
con cache disco non controllata. Sono esclusi inventario completo,
render, font locali, ledger e revisione. Il totale include apertura,
hash del file e piccole operazioni non strumentate. I candidati e il mapping
sono calcolati una volta per chiave o contesto distinto.
[Campioni e mediane](tmp/m27_1/benchmarks.json)

| Fase | Development | Testoa | Prova |
| --- | ---: | ---: | ---: |
| Lettura nativa | 499,59 | 16,50 | 36,67 |
| Rilevamento U+FFFD, PUA e legature standard | 13,35 | 0,13 | 0,80 |
| Content stream, risorse, CMap | 7.375,68 | 71,80 | 0 |
| Traccia + associazione ai caratteri RAWDICT | 2.821,89 | 26,57 | 0 |
| Estrazione/parsing dei font interessati e indici | 75,85 | 100,16 | 0 |
| Costruzione/verifica delle corrispondenze | 5,68 | 0,04 | 0 |
| Applicazione della proiezione | 10,61 | 0,11 | 0 |
| Replay di lookup già calcolati | 0,61 | 0,01 | 0 |
| **Tempo totale** | **10.873,11** | **218,46** | **39,21** |

Development ha U+FFFD in 218/264 pagine. Le tre pagine con PUA rientrano
in quelle 218. Il parsing completo delle operazioni PDF in Python domina. La cache
accorpa 1.147 occorrenze U+FFFD/PUA in cinque chiavi di corrispondenza e
quattro programmi, e Testoa accorpa 15 occorrenze in due chiavi dello
stesso programma. Il replay caldo misura la sola ricerca per occorrenza,
con parsing e binding esclusi. La traccia e RAWDICT sono stati eseguiti
solo sulle pagine segnalate. Non sono state create geometrie per i
caratteri di tutte le pagine. Prova non apre il parser PDF secondario
né analizza i font nel benchmark. Il driver offline importa fontTools
all’avvio. Una futura rotta dovrebbe importarlo alla prima anomalia
effettivamente risolvibile.

Il prototipo usa **fontTools 4.69.1**, **pypdf 7.2.0** per la lettura
indipendente degli operandi e Pillow 13.0.0 per i fogli di verifica
Poppler 26.11.0. Sono isolati in `tmp/m27_1/deps/`. TTFont in modalità
lazy legge TrueType/sfnt e OpenType, e TTCollection o `fontNumber` copre
Cambria TTC. I CFF grezzi si inventariano con cffLib e il dizionario PDF,
senza aspettarsi tabelle TrueType. In alcuni subset l’inventario ha
emesso avvisi su timestamp e byte residui `post`. Il test di font
malformato termina con esito irrisolto.
[Documentazione TTFont](https://fonttools.readthedocs.io/en/latest/ttLib/ttFont.html)

La wheel Windows x64 scaricata è circa 3 MB compressa. Il package
installato pesa 20,45 MB inclusi file compilati/cache; i soli sorgenti
Python circa 5,01 MB. L’import diagnostico di fontTools e dei moduli
ausiliari ha impiegato circa 141 ms nel censimento. La licenza MIT/Expat è
compatibile con la distribuzione AGPLv3 del progetto mantenendo copyright
e avvisi della dipendenza. Un eventuale packaging PyInstaller deve misurare
la sua impronta e verificare, dopo autorizzazione, i moduli di tabelle
acquisiti dinamicamente e le wheel del runtime scelto. Le estensioni
native e gli extra di compressione non sono stati valutati in una build.
Il prototipo limita la dimensione dei font dopo estrazione, la CMap, i
lookup e le espansioni. Un rilascio richiede ulteriori limiti su dati
compressi/decompressi, tabelle, conteggi, memoria e lavoro, elaborazione
cooperativa e fixture malformate. L’isolamento nel worker proprietario
riduce l’impatto di un errore sulla GUI. Un limite applicato dopo
decompressione non protegge da un input che esaurisce risorse durante
la decompressione.
[Licenza fontTools](https://fonttools.readthedocs.io/en/stable/) ·
[Compatibilità licenze GNU](https://www.gnu.org/licenses/license-compatibility.en.html) ·
[Hook PyInstaller](https://pyinstaller.org/en/stable/hooks.html)

## Architettura raccomandata

La prelettura M26.1 continua a produrre righe, span, offset e digest
nativi. Agganciare il rilevamento economico a quella prelettura.
Per le anomalie, acquisire l’evidenza nativa in batch nel medesimo worker
PDF e nello stesso snapshot. Valutare una via di binding più leggera di
pypdf per il percorso caldo. Il prototipo è un oracolo offline da
confrontare, con 10,9 s misurati su Development. Conservare inizialmente
solo `snapshot / pagina / blocco / riga / intervallo nativo` e la prova
fonte con xref, codice, CID, GID e regola. Usare una cache negativa e
positiva, limitata per snapshot, per i dump dei programmi indicizzati
per hash e le decisioni indicizzate per risorsa e codice. Le regole
contestuali includono i vicini verificati nella chiave. Rilasciarla
alla chiusura dello snapshot. La ricerca e l’estrazione ordinaria
mantengono il comportamento attuale.

Usare la lettura Unicode arricchita all’ingresso della ricostruzione
editoriale, prima di paragrafazione e normalizzazione del payload.
Le note e i richiami conservano l’ownership per intervalli nativi.
La pre-selezione delle righe da idratare e la reidentificazione RAWDICT
continuano a confrontare il testo e le coordinate nativi. Le euristiche
testuali di note, paragrafi e classificazione possono leggere la
proiezione dove il traducente di offset è disponibile. La geometria
deriva dalle righe native. Prima di attivare questa lettura per il
detector delle note, verificare parità di ownership e richiami e
giustificare eventuali differenze. Struttura, classificazione ed esiti
parziali vanno confrontati anche in modalità full e selective.

`NormalizationLedger` può contenere un’operazione `replace` da un range
nativo di una posizione a una lettura di più caratteri. Il test offline
verifica che, dopo `�pi` → `tipi`, tutta la parola risalga al glifo
originale di `ti` più i due caratteri nativi seguenti. Una query limitata a `i`
all’interno della stessa legatura può ricevere lo stesso range sorgente
dal resolver del ledger. M26.5 oggi rifiuta ogni contributo `replace`
e verifica uguaglianza col testo nativo. Una futura modifica deve
accettare la sola operazione Unicode dimostrata, con verifica dell’intero
intervallo di uscita, del testo inviato e dell’identità nativa. Un
estremo interno a una legatura non è un punto PDF verificabile. La
sostituzione dell’intera parola usa il quad nativo del glifo una volta.
Un Insert all’interno della legatura viene rifiutato.

Le API geometriche già usate da M26 producono un quad valido per tutti
i 15 glifi Testoa e i 1.096 glifi `f` di Development. I 45 accenti
combinanti recuperati non hanno un quad individuale valido. In tutte
le 45 posizioni il carattere precedente è una `E` con quad valido.
L’applicabilità di una
correzione sull’intero cluster richiede la verifica del quad del
carattere base e dell’appartenenza del mark a quel cluster secondo
la pipeline nativa. Una correzione al solo mark o un caret nel
cluster resta irrisolvibile geometricamente. La transcodifica non ha
applicato annotazioni. [Verifica geometrica](tmp/m27_1/verification.json)

## Diagnostica della revisione

Per ciascuno dei due job reali l’unico file di archivio è
`textual_report.json`. Contiene esiti, slot, identificativi, pagine,
hash del batch e dati dei tentativi. Il provider mantiene in memoria le
risposte accettate in `TextualProviderReview.replies` e le consegna al
worker. L’archivio testuale scrive il piano e gli esiti, senza
`original`, `replacement`, contesto o motivazione delle proposte scartate.
Gli artefatti delle revisioni già eseguite non consentono di ricostruirle.

Una futura modalità diagnostica locale, attivata esplicitamente per job,
potrebbe scrivere un file a parte con il contenuto già validato delle
proposte. La chiave di join unisce job, snapshot, estrazione, hash del
batch, slot e ID locale. Salvare soltanto i campi necessari per il
confronto, con i limiti esistenti, scrittura atomica, durata configurata
ed eliminazione esplicita. Tenere fuori chiavi, header, prompt,
riproduzioni del PDF e risposte HTTP non elaborate. Nessun invio
aggiuntivo. La UI di diagnostica e la persistenza restano da decidere.

## Proposta per M27.2

1. Usare i sei casi reali, il PDF sintetico con GID rinumerato e fixture
   per lookup discordanti, estrazione non supportata, font malformati
   e pagine pulite come oracolo. Mantenere il confronto a livello di
   codice e geometria, con il criterio conservativo per i conflitti.
2. Provare un binding più economico e misurare il costo aggiuntivo
   nella pipeline M26.1. Mantenere accesso ai font e alla geometria
   condizionato dall’anomalia. Se manca una prova univoca, conservare
   U+FFFD. Lasciare i font locali come diagnostica facoltativa finché
   il corpus non mostra copertura aggiuntiva verificabile.
3. Dimostrare in replay locale che note, righe, quads, offset e batching
   restano verificabili dopo la proiezione. Coprire parola intera,
   cluster senza quad singolo, selezione parziale, Insert interno,
   ricostruzione tra righe e vincoli di pagina. Usare `quel tipi` come
   controllo di fedeltà e PDF senza anomalie come controllo di parità.
4. Decidere le dipendenze solo con dati di costo, compatibilità e
   sicurezza sul runtime target. Qualsiasi integrazione nella rotta
   di produzione e nuovo gate Adobe richiedono il rispettivo task.

## Riproduzione e accettazione

Eseguire dalla radice. `pdftoppm` serve solo per `--visual`. I campioni
sono quelli registrati nel manifest locale M26. I ritagli contengono
piccole porzioni del documento, salvate soltanto su richiesta con
`--visual` sotto la directory di diagnostica ignorata da Git.

```powershell
$env:PYTHONPATH = 'src;tmp/m27_1/deps;tmp/m27_1'
.venv/Scripts/python.exe -B tmp/m27_1/audit.py --local-fonts C:/Windows/Fonts --visual tmp/m27_1/visual --output tmp/m27_1/corpus.json
.venv/Scripts/python.exe -B tmp/m27_1/verify_corpus.py tmp/m27_1/verification.json
.venv/Scripts/python.exe -B tmp/m27_1/benchmark.py tmp/m27_1/benchmarks.json
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tmp/m27_1/test_unicode_audit.py --basetemp tmp/m27_1/pytest-audit
git diff --check
git diff --cached --exit-code
```

- **AT-UNICODE-01 — PASS.** Otto PDF, 1.156/1.156 binding U+FFFD
  verificati, più le sei occorrenze PUA. Fixture non-Identity per
  `CIDToGIDMap`.
- **AT-UNICODE-02 — PASS per l’audit.** Sei corrispondenze verificate
  e confronto manuale delle forme. La fixture prova legatura estesa,
  lookup contestuale, mappa esplicita, ambiguità e dato mancante.
- **AT-UNICODE-03 — PASS per il modello offline.** Test ledger 1→2 e
  confronto geometria nativa. Localizzazione/annotazione produttiva
  su letture recuperate **NOT RUN**, fuori da M27.1.
- **AT-UNICODE-04 — PASS per la misurazione e l’isolamento.**
  Giudizio di costo produttivo rinviato al gate M27.2.

Cinque test mirati passati. Full suite, ulteriori chiamate IA, build,
merge, push e release non eseguiti. Il percorso applicativo M26 resta
quello del commit di consolidamento. M27.1 rimane nel working tree,
con indice vuoto.
