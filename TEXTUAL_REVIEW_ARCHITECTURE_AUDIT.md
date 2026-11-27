# fuPDF · Audit della revisione IA testuale

## 1. Decisione proposta

**Adottare come prima alternativa da validare M24 con riconoscimento M25.2a aggiornato a 4a, acquisizione selettiva dei quads e separazione conservativa prima della normalizzazione.** Conservare le regole di proprietà di B1, i confini di B2b e una provenienza locale interrogabile. L’adapter B3 e i suoi JSON possono restare strumenti di confronto offline. Il percorso testuale deve poter rifiutare una correzione per cui manca un target preciso.

Il confronto pertinente per scegliere le evidenze è **C contro D**. Entrambi eseguono lo stesso riconoscitore fino a note, richiami, sezioni e continuazioni. A produce prosa suddivisa in batch, B produce anche un modello editoriale validato. Il §4 quantifica separatamente queste responsabilità. I miglioramenti sulle note 20 e 27 dipendono da regole di delimitazione in M25.2a. Il modello B3 ne eredita l’esito. Anche le fusioni editoriali che rimangono arrivano a B3 già decise.

Sul PDF di sviluppo da 264 pagine il riconoscimento passa da **24,36 a 2,90 secondi** e da **407,4 a 104,7 MiB** di picco. Estendendo D con i componenti B1/B2b esistenti, i costi osservati per ottenere anche i paragrafi e il ledger sommano a **9,44 s**. B completo, che costruisce e serializza anche l’IR editoriale, impiega **42,70–43,09 s**. Sul corpus intero D conserva le diagnostiche e richiede quads per il 6,8% degli offset di riga. Con i soli span si perdono link su due volumi.

**Decisione da rinviare:** sostituire il ledger. Il ledger esistente è già un mapping per intervalli. Prima conviene misurare il beneficio dell’estrazione selettiva mantenendolo come riferimento. Un indice finale più piccolo può diventare sufficiente se conserva anche lacune, trasformazioni, proprietà e lati dei confini. Il benchmark non certifica una nuova localizzazione Delete/Replace/Insert.

Nel seguito **verificato** indica codice o confronto sperimentale riproducibile, **misurato** un risultato su questa macchina, **evidenza precedente** un giudizio manuale o un risultato dei report M24–M25, **proposta** un comportamento da validare. Le verifiche usano i riferimenti AT-TEXT, AT-IR, AT-NOTE, AT-NCONT, AT-NLINK, AT-NPROJ, AT-NLEDGER, AT-NSEP, AT-NIR e AT-NBOUND. Non costituiscono una nuova accettazione di milestone.

## 2. Flusso effettivo

```mermaid
flowchart TD
    PDF["PDF aperto, worker proprietario"] --> EX["Su richiesta, una pagina per volta"]
    EX --> M["TextPage content-only · TEXT, DICT, WORDS"]
    M --> N["Confini M24.1d → normalizzazione → PageText"]
    N --> J["Export applicativo JSON pages/page/text"]
    J --> P["M24.2 offline · paragrafi, porzioni, batch"]
    P --> IR["Adapter M25.1 · DocumentIR ordinario"]
    F["Stesso PDF aperto in sola lettura nello strumento offline"] --> E["TextPage TEXT + RAWDICT · quads di tutti i caratteri"]
    F --> V["Seconda TextPage con vettori → separatori orizzontali"]
    E --> R["M25.2a con 4a · candidati, segmenti e link"]
    V --> R
    R --> PR["B1 NoteProjection · proprietà / residuo / conflitti"]
    F --> CT["Altro passaggio M24 · testo nativo, righe, confini"]
    CT --> REC["B2b selezione prima di M24 · confini e ricostruzione"]
    PR --> REC
    REC <--> L["B2a ledger · operazioni, replay, origini"]
    REC --> BI["Binding all’estrazione e fingerprint"]
    BI --> B3["B3 EditorialDocumentIR · adapter e validazione"]
    B3 --> DJ["JSON diagnostico editoriale"]
```

**Verificato.** L’apertura crea una sessione e un worker persistente per PDF. L’estrazione M24 parte su richiesta. Il gestore applicativo invia richieste per pagina e il servizio controlla identità, generazione, revisione, percorso del temporaneo, dimensione e hash prima di assemblare l’export. Le pagine vuote conservano il numero fisico. La geometria resta nel worker. Il benchmark A entra in `extract_page` e completa M24.2 offline. Non misura il click, l’IPC o la scrittura atomica del file. I primi report M24.1 e M24.1a descrivono schemi storici superati dal contratto pages-only. [Export applicativo](src/pdf_annotator/services/structured_text_export.py) · [Worker M24](src/pdf_annotator/worker/structured_text.py) · [Contratto consolidato](M24_1B_REPORT.md)

B è il percorso esplicito di `experiments/m25_editorial_ir.py`. Un processo standalone legge il PDF sul thread principale. `read_evidence(..., contexts=...)` estrae tutte le pagine M25 e percorre nuovamente il documento per M24. Il testo normalizzato della seconda scansione non alimenta direttamente B2b. B2b usa il contesto nativo e normalizza il **residuo selezionato**. Le diagnostiche per riga di 4a, i confronti prima/dopo, i rendering e il JSON integrale dei candidati sono strumenti distinti e opzionali. Il percorso multimodale segue l’esplicito avvio di revisione con gli estratti PDF e la propria localizzazione. [Ingresso B](experiments/m25_editorial_ir.py) · [Acquisizione offline](experiments/m25_note_detection.py) · [Diagnostico 4a](experiments/m25_note_boundaries.py)

## 3. Componenti, dipendenze e granularità

| Componente | Input → output e dipendenze effettive | Costo e conseguenza della scelta | Destinazione proposta |
|---|---|---|---|
| Estrazione nativa | Contenuti pagina, flag fissi, derotazione, `sort=False` → testo, ordine, identificatori locali. DICT e WORDS legano le righe agli LF M24. Una TextPage distinta con vettori individua separatori | La raccolta vettori interpreta nuovamente i contenuti. Togliere separatori fa perdere un’evidenza indipendente, specie in zone senza chiara differenza di corpo. Eliminare WORDS cambia una caratteristica M24 | Riusare il dispositivo content-only e i controlli. Condividere i fatti di pagina solo dopo prova d’identità |
| M24.1c/d | Testo nativo e LF confermati/protetti → testo per pagina. Profili di allineamento, rientri, larghezza della prima parola, fine delle righe e direzione. Ripiego conservativo se le righe non ricompongono il testo | Costo per pagina, testo/righe transitori. Senza i confini geometrici si perdono capoversi. La sola uscita normalizzata non consente di invertire i tagli | Riusare classificatore e unico normalizzatore |
| M24.2 | Pagine consecutive → paragrafi ordinati, porzioni delle **pagine normalizzate**, spazi interpagina sintetici, bianchi omessi, batch | Scansione del testo. LF termina il paragrafo, possibile attraversamento di pagine vuote. Packing di default 12.000 caratteri, nessuna divisione di un paragrafo. Unione e conteggio non garantiscono ordine editoriale | Riusare ricostruzione e packing, includere note e limite effettivo del modello nella futura politica di batch |
| DocumentIR M25.1 | Pagine e Reconstruction → pagine fisiche, blocchi e reading order. `from_m24` verifica la mappa, riusa gli oggetti Paragraph. Lo schema ammette semantica più ricca | Wrapper e validazione delle porzioni. L’adapter ordinario crea paragrafi, senza un classificatore generale di titoli/didascalie né un’inversa nativa completa. I batch si costruiscono direttamente sui Paragraph | Conservare adapter per interoperabilità locale e confronto, opzionale nel percorso ordinario |
| PageEvidence | TEXT + RAWDICT + vettori → testo pagina, righe, span, start, geometria per code point o assente | Python trattiene il testo anche per riga, font, tuple di quattro punti e coordinate. Recupero/validazione per glifo anche in romanzi senza note. Il costo cresce con i caratteri. Passare a sole stringhe perde allineamento, corsie ed elevazione | Alleggerire l’acquisizione mantenendo le evidenze selettive del §4 |
| Detector 2a/4a | PageEvidence in ordine → candidati, segmenti, integrità, scope, sezioni e riferimenti con evidenze. `note_content` raggruppa righe e valuta le code. `note_links` raffina status e link. Nessuna dipendenza da B1, ledger o IR | Scansione globale per sezioni, testo ripetuto e scope, confronti fra candidati/richiami e righe locali. Alcuni confronti crescono con il prodotto dei candidati. Trattare ogni pagina isolatamente rompe note multipagina, sezioni finali e numerazioni ripetute | Riusare le decisioni, incluse le evidenze negative, prima di decidere cosa sottrarre |
| NoteProjection B1 | Diagnostica + sorgenti esatte → decisioni motivate, intervalli esclusivi ordinati, residuo, riferimenti e conflitti | Mantiene riferimenti agli originali, confronta rivendicazioni anche dei candidati esclusi. Il contratto confronta Placement con quello ricostruito dalla riga. Rimuovere i controlli di proprietà può sottrarre prosa autentica. La serializzazione di tutte le evidenze è separabile | Mantenere regole di ammissione, contabilità e veto sui conflitti. Ridurre il grafo trattenuto a decisione conclusa |
| NormalizationLedger B2a | Eventi del normalizzatore/ricostruttore → unità, intervalli, DAG di operazioni, sorgenti e composizione delle origini | Granularità di intervallo, radici con testo, intermedi con lunghezza/hash. Traccia, replay e query sono costi distinti. Senza mappa si perde il target dopo sillabazione, spazi e selezione. L’intero DAG non è un prerequisito del detector | Riusare prima come fonte e oracolo. Valutare la composizione finale al §6 |
| ProjectedReconstruction B2b | Proiezione + contesti M24 esattamente concordanti → selezione nativa, confini, pagine normalizzate, paragrafi, batch, ledger e richiami rimappati | Rimuove solo le righe ammesse, gestisce LF residuali, separatori e zone interne. Il carry al bordo richiede indizi positivi. Il validatore ricalcola anche B1 e riproduce il ledger. Tagliare note dopo M24 confonde domini e paragrafi già fusi | Riusare politica dei confini e composizione delle posizioni. Separare il costo del controllo completo dal percorso interattivo solo con prove equivalenti |
| Binding, EditorialDocumentIR B3 | B2b + identità di estrazione + hash PDF dichiarato → fingerprint dei fatti, adapter DocumentIR, oggetti nota, porzioni, link/backlink, esclusi | Condivide Paragraph e parti di B2b, materializza anche trasformazioni e blocchi nota. Binding/adapter/serializer invocano validazioni e fingerprint ripetuti. Rimuovere il wrapper perde il suo grafo navigabile, conservabile offline. Rimuovere l’identità renderebbe riutilizzabili locator scaduti | Conservare bind forte locale. B3 completo e validazione di parità come diagnostica |
| Serializzatori | M24 → pagine/batch. B1/B2b/B3 → schemi diagnostici distinti. B3 valida, costruisce dict, converte anche il JSON ordinario e serializza in Unicode | Oggetti intermedi e stringa finale alzano il picco. La dimensione del dump non misura il minimo necessario al modello | Produrre solo batch con blocchi e note pertinenti. JSON di audit su richiesta |

Il ledger non fa riconoscimento. DocumentIR non crea da solo un ordine di lettura attendibile. La dipendenza dal *significato* delle operazioni di normalizzazione è indispensabile per localizzare. La dipendenza dall’istanza Python del ledger, dall’identità dell’oggetto B2b e dal formato diagnostico è una scelta attuale dei contratti. [M24.2](src/pdf_annotator/domain/text_batching.py) · [Bridge M25.1](src/pdf_annotator/domain/document_ir_m24.py) · [B1](src/pdf_annotator/domain/note_projection.py) · [B2a](src/pdf_annotator/domain/normalization_ledger.py) · [B2b](src/pdf_annotator/domain/projected_reconstruction.py) · [Binding](src/pdf_annotator/domain/document_ir_projected_identity.py) · [Adapter](src/pdf_annotator/domain/document_ir_projected.py) · [Serializer](src/pdf_annotator/domain/document_ir_projected_json.py)

### Quali geometrie servono davvero

| Informazione | Lettore e decisione osservata | Granularità minima da preservare |
|---|---|---|
| Testo e ordine nativo | Regex di inizio, contesto lessicale, veto bibliografia/matematica, successione delle sezioni, continuazioni e candidati concorrenti | Code point e ordine fisico. Confronto esatto fra righe concatenate con LF e testo pagina. Se fallisce, offset nativo non disponibile |
| Blocchi, righe, corsie | Identità `page/block/line`, appartenenza allo stesso blocco in alcune continuazioni bibliografiche, interlinea, allineamento, posizione relativa, compatibilità multipagina | ID di blocco, bbox/direzione della riga, pagina e separatori. I bbox dei Placement sono **della riga**, anche per un marcatore |
| Font, size, flag, baseline e range dello span | `_body_size` pesa gli span per lunghezza. `_start` richiede per una lettera/romano nudo uno span coincidente e rialzato o ridotto. `_references` trova anche cifre ordinarie attaccate a una parola mediante lo span, oltre ad apici Unicode e parentesi | Testo riga, offset relativi di span, dimensione, font, flag e origine verticale. Nel percorso originale la mediana della size di riga pesa i code point non bianchi. Una media non pesata cambia le soglie |
| Rialzo del richiamo e dell’etichetta | In `_references`, flag apice oppure size ≤ 0,85 del vicino e baseline rialzata di almeno 0,15 della sua size. In `note_links._raised`, apice Unicode o confronto con soglia verticale 0,12. `raised_label` cerca span iniziale flaggato o size ≤ 0,8 della riga. I casi 20/27 richiedono anche contesto bibliografico, profilo tipografico e assenza di un nuovo marcatore supportato | Offset e vicini di span. Conta il carattere letto e il suo intervallo. Il detector non ricava queste soglie da un bbox di ciascuna lettera |
| Quads del marcatore e carattere precedente | `refine_editorial_evidence` richiede `visible_label.geometry_exact` per alcune promozioni in contesti numerici/giuridici o prosa breve. `_references` registra il punto dal bordo del carattere precedente, in ripiego dal primo del marcatore | Recuperare realmente i caratteri selezionati e quello adiacente. Un rettangolo di span non prova un punto d’inserimento. Il punto diagnostico del richiamo da solo non è un target Insert confermato |
| Quads del contenuto e delle continuazioni | `placement` mantiene la fetta di quads e certifica copertura solo se tutti esistono. Il detector annota `partial_character_geometry` sulle righe del candidato. I DTO e i confronti di provenienza preservano queste informazioni anche per segmenti, intestazioni e ipotesi | D recupera **intere righe candidate**, incluse quelle escluse/incerte, per preservare diagnostica e decisioni. Questo limite superiore verificabile lascia aperta un’ulteriore selezione per span |
| Geometria per annotare il corpo | Un target richiede selezione confermata, quads ordinati o bordo tipografico con affinità, nel sistema canonico della pagina | Recupero puntuale sul PDF legato alla revisione, anche se la pagina era priva di note. Il valore dei quads per il detector e quello per una futura annotazione sono distinti |

**Esperimento D.** Prima passata DICT su tutte le pagine, inclusi separatori vettoriali, bbox di riga e span. Una vista vuota rappresenta geometria sconosciuta. Il detector genera ipotesi provvisorie. D raccoglie le righe di contenuto, richiami, intestazioni di sezione e continuazioni contese. Richiede RAWDICT soltanto sulle pagine interessate, verifica testo nativo e righe contro DICT, converte in quads soltanto le righe selezionate e riesegue il detector. RAWDICT materializza comunque i record di **tutta la pagina** per quella chiamata. I caratteri delle altre righe non diventano geometrie persistenti. Una prima passata che scartasse definitivamente i candidati senza quads sarebbe circolare. [Detector](src/pdf_annotator/domain/note_detection.py) · [Delimitazione](src/pdf_annotator/domain/note_content.py) · [Link](src/pdf_annotator/domain/note_links.py) · [Placement](src/pdf_annotator/domain/note_evidence.py) · [Worker](src/pdf_annotator/worker/note_evidence.py)

PyMuPDF distingue testo in ordine di creazione, DICT con span e RAWDICT con caratteri. L’ordine di creazione può divergere dalla lettura umana. Le misure qui usano il binding installato e il dispositivo content-only del progetto. [TextPage](https://pymupdf.readthedocs.io/en/latest/textpage.html) · [Dettagli ufficiali sull’estrazione](https://pymupdf.readthedocs.io/en/latest/app1.html)

## 4. Benchmark

**Misurato.** Nel corpus D recupera quads su 334 delle 976 pagine e su 152.513 dei 2.234.045 offset delle righe (6,8%). Le diagnostiche finali di B, C e D coincidono, geometrie comprese. Per il riconoscimento sul PDF di sviluppo, C impiega in media 24,36 s e D 2,90 s. Il picco passa da 407,4 a 104,7 MiB. Per ottenere anche i paragrafi con note separate rimane il costo di M24/B1/B2b, misurato più sotto.

**Metodo.** Windows x64, CPython 3.14.10, PyMuPDF 1.28.2. Cinque sorgenti controllate prima di ciascuna misura mediante SHA-256. Due ripetizioni per coppia documento/percorso, 40 processi Python distinti, eseguiti uno alla volta. Ordine dei percorsi invertito nella seconda ripetizione. L’interprete, gli import e l’hash preliminare sono esterni al cronometro. Apertura, lavoro sul PDF e chiusura sono inclusi. Si tratta di avvio a freddo **del processo e delle sue strutture**, con cache disco del sistema non svuotata e lettura preliminare per l’hash. Non è una prova di disco a freddo. Le verifiche GT, i pickle di misura e i digest dei risultati sono successivi alla lettura del picco. I tempi non includono trasporto UI/IPC, fsync, scrittura del dump o chiamate IA.

- **A** esegue l’estrazione M24 ordinaria, la ricostruzione, il packing e la serializzazione del JSON batch. Verifica il payload contro il baseline M24.
- **B** esegue le funzioni del percorso completo 4a fino a `editorial_json`, incluse le validazioni interne. Il driver trattiene anche la tupla delle pagine M24 ordinarie per il secondo passaggio, che la CLI di riferimento può scartare. La misura è del percorso computazionale, non del comando CLI con doppio hash e I/O su disco.
- **C** conclude subito dopo il detector completo su PageEvidence anticipata. **D** conclude dopo il detector finale su righe/span e quads selettivi. Entrambi conservano i DTO dei candidati. B1 viene chiamato in C/D solo nella verifica successiva, fuori dal tempo e dal picco dichiarati.
- Il picco è il **PeakWorkingSetSize** cumulativo Windows, nativo + Python, massimo fra le due prove, in MiB (2²⁰ byte). Ogni valore appartiene al figlio che possiede il PDF e fa l’elaborazione. Il driver seriale non apre documenti e il figlio non crea altri worker. Non si sommano picchi di processi indipendenti.

**Tempi totali delle due ripetizioni e picco di memoria.** Pagine fisiche, development 264, historical 272, essays 252, technical 176, prova 12.

| PDF | A · s₁ / s₂ · MiB | B · s₁ / s₂ · MiB | C · s₁ / s₂ · MiB | D · s₁ / s₂ · MiB |
| --- | --- | --- | --- | --- |
| development | 1,18 / 1,16 · 62,8 | 42,70 / 43,09 · 487,5 | 24,15 / 24,57 · 407,4 | 2,91 / 2,89 · 104,7 |
| historical | 0,89 / 0,90 · 63,8 | 51,99 / 46,57 · 576,1 | 30,84 / 31,02 · 487,5 | 5,69 / 5,49 · 118,6 |
| essays | 0,62 / 0,62 · 70,3 | 28,97 / 25,42 · 369,7 | 17,66 / 9,11 · 319,5 | 2,17 / 2,16 · 81,0 |
| technical | 0,88 / 0,89 · 59,3 | 28,90 / 27,61 · 375,2 | 17,80 / 17,92 · 327,4 | 1,33 / 1,33 · 72,2 |
| prova | 0,07 / 0,06 · 54,5 | 1,37 / 1,35 · 86,8 | 0,93 / 0,87 · 81,6 | 0,10 / 0,09 · 55,4 |

La variabilità è visibile soprattutto in C su essays (17,66 e 9,11 s). Due ripetizioni mostrano la scala del costo, non bastano per una distribuzione di latenza. Prova, privo di note, consente a D di evitare RAWDICT del tutto. Technical conserva comunque evidenze per ipotesi poi respinte.

**Tempi delle singole fasi, secondi.** Medie delle due prove salvo la colonna “Riuso D”, misurata una volta a DTO selettivi già residenti, senza riaprire o estrarre il PDF. I valori 0,000 sono arrotondamenti. Apertura, chiusura e piccoli costi del driver spiegano le differenze rispetto ai totali.

| PDF | A pagine | A paragrafi | A batch+JSON | C nativo | C detector | D DICT/vettori | D ipotesi | D RAW selettivo | D detector | Riuso D |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 1,158 | 0,004 | 0,004 | 23,792 | 0,562 | 0,948 | 0,219 | 1,305 | 0,423 | 0,529 |
| historical | 0,881 | 0,003 | 0,005 | 29,653 | 1,268 | 0,912 | 0,507 | 2,993 | 1,173 | 1,170 |
| essays | 0,605 | 0,003 | 0,003 | 12,129 | 1,240 | 0,601 | 0,685 | 0,195 | 0,673 | 0,671 |
| technical | 0,873 | 0,001 | 0,002 | 17,575 | 0,278 | 0,802 | 0,120 | 0,287 | 0,111 | 0,111 |
| prova | 0,060 | 0,001 | 0,000 | 0,885 | 0,012 | 0,073 | 0,013 | 0,000 | 0,008 | 0,008 |

| PDF | Nativo | Contesto M24 | Detector | B1 | B2b + ledger | Binding | Adapter | JSON diagnostico |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 23,815 | 2,901 | 0,546 | 0,204 | 3,430 | 2,715 | 5,700 | 3,566 |
| historical | 29,422 | 2,217 | 1,246 | 0,469 | 3,981 | 3,264 | 5,453 | 3,209 |
| essays | 14,084 | 1,353 | 1,718 | 0,039 | 2,217 | 1,754 | 3,771 | 2,238 |
| technical | 17,923 | 2,187 | 0,286 | 0,031 | 1,469 | 1,406 | 3,039 | 1,899 |
| prova | 0,902 | 0,057 | 0,012 | 0,001 | 0,066 | 0,073 | 0,149 | 0,092 |

**RAM per fase.** In B, seconda prova development, il working set corrente è 407,3 MiB a fine estrazione nativa, 409,1 MiB dopo B1, 440,4 MiB dopo B2b, 442,2 MiB dopo il binding, 446,7 MiB dopo l’adapter e 456,7 MiB dopo il JSON. Il picco raggiunge 487,5 MiB durante il JSON. In D lo stesso documento passa da 69,8 MiB dopo righe/span a 104,7 MiB di picco nel percorso selettivo. Gli oggetti condividono dati e l’allocatore conserva memoria. Queste differenze di processo non sono misure di heap proprietario di un DTO. I JSON grezzi contengono RSS corrente e picco per ogni fase, documento e ripetizione.

**Quanto serve recuperare.** “Solo span” è lo stato provvisorio privo di quads reali. “Link riconoscibili” conta le decisioni del detector prima del gate di ammissione B1. “Offset esaminati” conta i code point delle righe per cui è stato tentato il recupero, inclusi i quads mancanti. Le dimensioni delle evidenze sono somme di pickle protocollo 5 per pagina, fuori tempo. Ripetono eventuali oggetti condivisi fra pagine e non stimano direttamente la RAM.

| PDF | Pagine RAW di D | Righe con quads / tutte | Offset esaminati / tutti | Link riconoscibili · solo span → selettivo | Evidenze serializzate C / D, MiB |
| --- | --- | --- | --- | --- | --- |
| development | 97 | 672 / 9090 | 57451 / 587357 | 118 → 145 | 48,65 / 6,86 |
| historical | 176 | 1086 / 10717 | 77413 / 720977 | 305 → 314 | 59,76 / 8,96 |
| essays | 25 | 122 / 5961 | 7750 / 425583 | 56 → 56 | 35,20 / 2,20 |
| technical | 36 | 125 / 5952 | 9899 / 455698 | 0 → 0 | 37,81 / 2,52 |
| prova | 0 | 0 / 625 | 0 / 44430 | 0 → 0 | 3,68 / 0,16 |

Il prepass con soli span su development produce 169 candidati come il detector completo, ma perde 27 link riconoscibili. Su historical ne perde 9. La stessa quantità di note individuate nasconde quindi una regressione. La seconda passata di D ripristina gli stessi output dei percorsi completi su tutti e cinque i documenti. Il confronto SHA-256 serializza, per tipo e in ordine, singoli candidati con testo, segmenti, range, quads, stati, link, punti, evidenze, sezioni e continuazioni. La verifica separata confronta con 4a anche gli intervalli esclusivi ed esegue B2b sui DTO selettivi. I paragrafi risultano identici per ID, testo, pagine e ordine sui cinque documenti.

**Dimensioni intermedie e del possibile payload IA, byte.** Testi codificati in UTF-8, JSON compatto senza escape ASCII. Il ledger è un pickle dell’oggetto con le sue radici. Il JSON IA è costruito dai risultati B per misurare l’output potenziale: per ogni batch inserisce ID/pagine/testo del paragrafo, range dei richiami utilizzabili e una copia per nota richiamata nel batch. Non contiene tutti i candidati. Le somme comprendono ogni eventuale ripetizione di una nota in batch diversi.

| PDF | Pagine A (byte) | Batch A (byte) | Operazioni ledger | Ledger pickle (byte) | IR diagnostico (byte) | Payload IA complessivo (byte) | Batch IA massimo (byte) | Batch |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 607357 | 633636 | 41138 | 5603363 | 5563563 | 666693 | 18884 | 47 |
| historical | 742441 | 755931 | 43271 | 5951197 | 6494708 | 790945 | 17340 | 59 |
| essays | 440387 | 463432 | 27729 | 3934232 | 3775424 | 487969 | 14978 | 36 |
| technical | 475148 | 473110 | 18661 | 2795333 | 3434416 | 474745 | 41107 | 32 |
| prova | 45451 | 47181 | 2890 | 388755 | 339214 | 48482 | 12971 | 4 |

Sul development due artefatti simili in byte hanno funzioni distinte: il ledger serializzato occupa 5,60 MB decimali, l’IR diagnostico 5,56 MB, il contenuto dei 47 batch con le note 0,67 MB. La colonna “Batch IA massimo” misura i byte realmente codificati. In technical raggiunge 41.107 byte: il packing M24 non spezza un paragrafo lungo, e caratteri, byte e token sono unità diverse. Gli array di candidati serializzati separatamente, senza le pagine di evidenze, misurano circa 4,03 MiB su development e 4,80 MiB su historical (somma dei pickle per record, non JSON IA).

**Costo distinto del completamento fino ai paragrafi.** Dopo la seconda misura D, lo script riapre il PDF per ricavare il contesto M24 e passa i DTO selettivi ai B1/B2b esistenti con il ledger integrale. Ultima colonna = tempo D della seconda prova + tre fasi misurate separatamente in quello stesso processo. È una somma di costi osservati con cache calda, non un tempo end-to-end di una nuova applicazione. Non include binding B3, classificazione di titoli/didascalie, serializzazione IA o risoluzione delle annotazioni.

| PDF | Contesto M24 | B1 | B2b + ledger | D + questi tre costi, s |
| --- | --- | --- | --- | --- |
| development | 2,931 | 0,249 | 3,364 | 9,44 |
| historical | 2,172 | 0,491 | 3,963 | 12,12 |
| essays | 0,610 | 0,035 | 0,948 | 3,75 |
| technical | 0,979 | 0,032 | 1,443 | 3,78 |
| prova | 0,059 | 0,001 | 0,066 | 0,22 |

**Da dove viene il costo per carattere.** Microprofilo indipendente su sette pagine per PDF, scelte alle frazioni 1/8…7/8 del documento (35 pagine, 94507 record glifo per passata). Due passate, operazioni misurate sullo stesso TextPage o RAWDICT di pagina. In media, sull’intero campione, creare il dispositivo content-only richiede **70,3 ms**, estrarre TEXT **10,3 ms**, DICT **17,8 ms**, RAWDICT **56,8 ms**. Il dispositivo vettoriale e il suo DICT richiedono **47,3 + 18,6 ms**. Attraversare i record e predisporre gli argomenti richiede **13,7 ms**. Recuperare tutti i quads con il solo binding costa **932,2 ms**. La variante che recupera, converte in PdfPoint/PdfQuad e controlla i limiti costa **1.562,6 ms**. Convertire questi oggetti nelle tuple di coordinate memorizzate richiede altri **87,0 ms**. Le due varianti di recupero sono alternative e i rispettivi tempi non si sommano. RAWDICT include costruzione di dizionari Python e il binding crea già propri oggetti: questa prova non separa perfettamente C/C++ dall’interprete.

**Inferenza.** L’interpretazione della pagina e la restituzione di RAWDICT hanno un costo reale. Qui costa di più richiamare il recupero geometrico, costruire/controllare oggetti per carattere e trattenere milioni di coordinate. Le validazioni e la serializzazione B3 hanno poi un costo indipendente anche quando la preparazione è finita. Il ledger potrebbe essere compatto per una singola localizzazione e costoso da riprodurre integralmente molte volte. Nessuna misura giustifica l’eliminazione globale dei controlli di identità.

**Riscontro fisico sui locator.** Due aperture indipendenti di una pagina per documento (15, 24, 17, 49, 2 rispettivamente) hanno restituito gli stessi range e digest di geometria per dieci occorrenze, due della stessa parola per pagina. All’interno della coppia testo identico, range e quads diversi. Su development p15, ad esempio, le due occorrenze sono a [36,40) e [128,132). Inoltre sono state riacquisite tutte le cinque righe di 20 e 27. Sui 290 caratteri di 20, **289** hanno un quad individuale valido: a offset 2622 un accento grave combinante U+0300 della seconda riga ne è privo. Per 27 la copertura è **100/100**. Testo e delimitazione della nota 20 sono corretti anche dove il glifo non offre un bordo indipendente. Una correzione che taglia quel cluster richiede il controllo descritto al §6.

## 5. Qualità editoriale

**Metodo.** Abbiamo riutilizzato le sette GT M25.2a e i casi di sviluppo/controllo di 4a, verificandone i sigilli. Il confronto considera etichetta sulla pagina e range, successione esatta di tutte le righe in ogni segmento, intervalli estranei/mancanti, posizione del richiamo e destinazione. La tabella usa i giudizi visivi originari e il ricalcolo locale di questi confronti. I confronti fra implementazioni e la reversibilità sono controlli separati. Non assegnano un voto editoriale alle pagine senza GT.

| Campione visivo | Inizi riconoscibili | Contenuto identico alle righe attese | Richiami al range atteso | Target unico riconoscibile | Link utilizzabile dopo separazione |
|---|---:|---:|---:|---:|---:|
| Development, GT precedente | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 |
| Historical, GT precedenti | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| Essays, GT precedenti | 4/4 | 4/4 | 4/4 | 3/4 | 2/4 |
| Difetti noti development 20 e historical 27 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| Controlli riservati 4a, tre note per volume positivo | 9/9 | 8/9 | 9/9 | 9/9 | 8/9 |

* **Delimitazione.** Development 20, p15, mantiene le tre righe b32/l0–2 agli intervalli [2430,2546), [2547,2661), [2662,2722). Historical 27, p24, mantiene b3/l0–1 a [2709,2801), [2802,2810). Sono rispettivamente 290 e 100 code point di riga, esclusi gli LF fra righe. Il richiamo resta a [2368,2370) per 20. Il nuovo inizio vero della nota 28 rimane distinto. Development 53 conserva la delimitazione validata, 56/74/150 conservano ciascuna due segmenti, con righe della GT ordinate. La nota 90/p130 manca di una riga anche con un target univoco. Nessuna riga estranea nei nove controlli riservati.
* **Note autentiche nel residuo.** Essays 58/p37 ha testo completo nel campione ma marcatore e nota in corsie diverse. Il link rimane irrisolto. Anche 59 corrisponde alle righe annotate, ma le evidenze disponibili all’algoritmo non ne provano adeguatamente il confine. I nove ritiri verificati post hoc in 4a riguardano davvero code incomplete. Confondere identificazione, completezza e link eliminerebbe queste distinzioni.
* **Negativi.** Nelle quattro pagine riservate (essays 38 e 249, technical 49 e 138), nessun intervallo di nota separata. Nell’intero technical restano 17 candidati e 55 richiami irrisolti. In prova non emergono candidati. In development il falso `a` a p172 resta escluso. Il negativo tecnico contiene formule e apici autentici matematici. L’esito rilevante è la conservazione del testo e l’assenza di target editoriale indebito.
* **Ordine, paragrafi, titoli e didascalie.** I controlli visivi B3 includevano undici confini selezionati. In 4a la coda di 20 non confluisce più nel corpo a p16 e la coda di 27 non crea un paragrafo autonomo. Restano la continuità corretta di historical 11–12, la separazione probabilmente eccessiva di development 6–7 e 101–102, la fusione didascalia/prosa/didascalia di essays 12–13 e la fusione residui/didascalia/titolo a 37–38. Le regole locali per riconoscere intestazioni di note o impedire che una figura continui una nota non costituiscono un classificatore generale di titoli e didascalie. L’ordine nativo è tracciabile anche quando il titolo viene dopo il corpo nello stream. Nessuna delle alternative ha oggi una prova di copertura dei titoli, delle didascalie o delle testatine ripetute.

**Proposta.** Conservare tre stati indipendenti per ogni ipotesi. Se il contenuto o il link è incerto, un’applicazione futura potrebbe presentare la nota come segnalazione contestuale associata a ID/range già presenti, con stato esplicito e senza duplicare il testo correggibile. L’intervallo conteso mantiene un solo proprietario o resta non classificato. In assenza di link affidabile, nessun riferimento automatico e nessuna inclusione indiscriminata in tutti i batch. La classificazione preferenziale di un candidato escluso come nota applicabile richiede una nuova verifica editoriale. [Validazione originaria](M25_2A_REAL_VALIDATION_REPORT.md) · [GT e miglioramenti di link](M25_2A_2_REPORT.md) · [Campione di paragrafazione](M25_2B_3_REPORT.md) · [Delimitazioni 4a](M25_2B_4A_REPORT.md)
## 6. Provenienza locale e localizzazione

**Verificato nel codice.** M24.2 collega porzioni del paragrafo al testo di pagina già normalizzato. Un vecchio JSON M24 senza la storia di estrazione produce esplicitamente `normalized_json_has_no_native_ledger`. Nel ramo tracciato, il ledger registra le operazioni reali: copia, sostituzione, cancellazione, inserimento sintetico ed esclusione strutturale. Il resolver compone le copie per intersezione, attribuisce a una sostituzione opaca tutte le sue origini e a un inserimento sintetico solo il suo contesto. Un intervallo vuoto dà `boundary_not_a_character`. Il ledger attuale, preso da solo, non conferma un punto Insert. [Traccia](src/pdf_annotator/domain/normalization_trace.py) · [Resolver](src/pdf_annotator/domain/normalization_ledger.py)

La localizzazione applicativa esistente cerca per pagina in run nativi, prova corrispondenze esatte/normalizzate e verifica unicità e contesto. Può produrre un commento di pagina quando appropriato. Il suo range è locale al **run**, che può raggruppare/filtrare righe. I numeri di blocco, riga e offset della pagina M25 non sono intercambiabili con gli indici del run o di una selezione UI. Si possono riusare i controlli sui glifi, sui bordi e sui quads e la costruzione del target. Un’integrazione deve legare i due domini sul medesimo testo nativo prima di invocare il servizio di comandi. Il payload Unicode della correzione va conservato letteralmente. [Localizzazione per pagina](src/pdf_annotator/worker/review_localization.py) · [Geometria e cluster](src/pdf_annotator/worker/review_localization_text.py) · [Target nativi](src/pdf_annotator/domain/targets.py)

**Proposta di separazione.**

1. **Al modello:** ID dell’estrazione/batch e del blocco o nota, testo e pagine fisiche, ruoli e richiami supportati. La proposta identifica il blocco, l’operazione, l’intervallo normalizzato o il confine con lato, e il testo atteso. Le pagine e la citazione permettono controlli di coerenza. Le coordinate restano locali.
2. **Sul computer:** identità documento/generazione/revisione e snapshot immutabile, impronta PDF o identità forte equivalente, versione del motore, flag, contratto di estrazione/normalizzazione, hash del testo nativo e del blocco inviato. Conservare una tabella ordinata per blocco, con code point Unicode [inizio,fine), dominio di appartenenza e intervalli fisici per pagina/riga. Per la copia identica basta un inizio nativo e la lunghezza. Per trasformazioni non biunivoche servono tutti gli intervalli sorgente, il tipo, gli elementi soppressi, gli estremi ammessi e l’affinità possibile. Conservare barriere e proprietà nota/residuo. Anche una pagina vuota ha un’identità.
3. **Alla proposta:** verificare identità e testo atteso, risolvere i contributi e acquisire i soli RAWDICT di pagina necessari nel worker proprietario, con lo stesso contenuto, derotazione, CropBox, flag e ordine. Verificare hash di pagina, layout, intervalli, direzioni, effettiva copertura e corrispondenza di ogni glifo. Creare una selezione confermata con quads ordinati o bordo di inserimento. Preview e commit usano lo stesso target e il controllo di revisione del servizio A-06. Una differenza di snapshot, algoritmo, proprietà o mappatura invalida il risultato prima della mutazione.

| Caso da risolvere | Informazione locale necessaria e comportamento prudente |
|---|---|
| Testo ripetuto sulla stessa pagina | ID locale della stessa estrazione + paragrafo/nota + range normalizzato → intervalli sorgente precisi. La citazione controlla la slice individuata. Se il modello restituisce due occorrenze compatibili senza distinguerle, richiedere conferma o lasciare irrisolto |
| Paragrafo multipagina | Conservare ogni porzione fisica e ogni separatore sintetico. Una correzione interna a una pagina ha un target indipendente. Gli attuali TextRangeTarget hanno **una pagina**. Una Replace/Delete a cavallo non diventa automaticamente più comandi: servono semantica, conferma e atomicità definite, altrimenti resta non applicabile |
| Parola sillabata o spazio normalizzato | Conservare i frammenti ai due lati e il motivo del salto. Per un trattino visibile eliminato dalla lettura serve una politica verificata sull’estensione fisica della correzione. Un min/max che inglobasse tutto il vuoto potrebbe cancellare note o prosa. Uno spazio sintetico non possiede un quad. L’assenza di un bordo univoco blocca Insert |
| Unicode, legature, caratteri combinanti | M24 conserva il testo estratto, salvo le sue regole documentate. Il confronto può usare NFC o espansione di legature soltanto con mappa del cluster integrale. Vietare un estremo interno a un unico glifo indivisibile. U+FFFD, glifi senza quad affidabile, direzione verticale/BiDi non supportata o geometria fuori pagina possono rendere il target non applicabile |
| Righe multiple della stessa pagina | Ricostruire frammenti leggibili della stessa proprietà, aggregare quads secondo le righe in ordine nativo, distinguere separatori tipografici da testo da modificare. Pretendere la copertura esplicita di ogni tratto. Se il servizio non rappresenta la discontinuità, non allargare il target |
| Note separate e richiami | Ogni frammento nativo ammesso appartiene alla nota. Il richiamo visibile resta nel corpo. Le note hanno una propria vista di lettura, con LF fra righe spesso sintetici. Una proposta sulla nota usa il suo ID. La presenza della nota in più batch richiede lo stesso ID e deduplicazione locale delle proposte |
| Insert | Serve il lato before/after di un glifo reale verificato, con bordo alto/basso, contesto locale e snapshot. Un medesimo offset normalizzato può avere due lati fisici dopo un’elisione, presso la fine di riga o al cambio pagina. Senza lato verificato si restituisce irrisolto. Gli ID ordinali delle note possono cambiare a un nuovo algoritmo |

**Verifica di stabilità.** La prova di riapertura descritta al §4 riacquisisce le stesse pagine da due istanze successive del PDF e confronta offset, testo e quads anche su occorrenze duplicate. I digest completi B/C/D controllano anche i quads dei candidati e i punti diagnostici di inserimento. Queste prove riguardano PDF invariati e il binding installato. La rappresentazione compatta proposta deve ancora superare un confronto differenziale su tutti i range accettati e rifiutati, compresi quelli vuoti. Due errori particolarmente insidiosi sono scartare i glifi soppressi dalla normalizzazione e considerare una sezione di note come un semplice salto di offset.

### Esempi illustrativi, senza definire un contratto

Payload per un singolo batch. La nota compare una sola volta anche se richiamata più volte nello stesso batch. Un altro batch la riceve soltanto se pertinente. I casi senza collegamento certo possono avere un contesto locale dichiarato esplicitamente e separato dai link verificati.

```json
{
  "extraction": "e7", "batch": 3,
  "body": [
    {"id":"p42","role":"paragraph","pages":[15],
     "text":"La parola¹ ritorna.","refs":[{"range":[9,10],"note":"n1"}]}
  ],
  "notes": [
    {"id":"n1","pages":[15],"label":"1","text":"1 Prima occorrenza.",
     "identification":"recognizable","extent":"bounded","link":"unique"}
  ]
}
```

Estratto corrispondente dell’indice **locale**. I digest sono abbreviati e il PDF è immaginario. Sul PDF `La pa-` termina la prima riga, `rola¹ ritorna.` inizia la seconda. Il marcatore nativo è [111,112). La parola `ritorna`, range normalizzato [11,18), proviene soltanto da [113,120). L’offset normalizzato 5 ha due lati fisici perché la composizione ha rimosso un trattino e un LF.

```json
{
  "extraction":"e7","document":"docA","generation":2,"revision":7,
  "snapshot_sha256":"…","engine":"PyMuPDF 1.28.2",
  "native_contract":"content-only-text-sort-false-unicode-v1",
  "normalization":"versione-legata-a-e7","offset_unit":"unicode-code-point",
  "pages":{"15":{"native_sha256":"…","layout_sha256":"…"}},
  "blocks":{
    "p42":{"text_sha256":"…","owner":"body","runs":[
      {"out":[0,5],"op":"copy","src":[15,8,0,100,105]},
      {"out":[5,5],"op":"removed_hyphen_lf","native":[15,105,107],
       "sides":{"after_left":105,"before_right":107}},
      {"out":[5,19],"op":"copy","src":[15,8,1,107,121]}
    ]},
    "n1":{"text_sha256":"…","owner":"note","runs":[
      {"out":[0,19],"op":"copy","src":[15,12,0,350,369]}
    ]}
  }
}
```

`src` identifica pagina fisica (da 1), blocco, riga e intervallo del testo nativo **di pagina**. In questo esempio l’ancora sul lato specificato richiede comunque una verifica geometrica. La dimensione misurata nel §4 usa una codifica ancora più semplice delle sole note ammesse. Non comprende un protocollo di risposta del modello, prompt o descrizioni ripetute.

## 7. Alternative e percorso raccomandato

| Alternativa | Beneficio e costo | Limite o rischio | Intervento necessario |
|---|---|---|---|
| 1. M24 ordinario + detector 2a aggiornato, su binari indipendenti | Riuso immediato dei batch A e dei candidati C. A e C hanno tempi separati nel §4. In due passate il costo è approssimativamente la loro somma, con C dominante sui volumi | Lo stesso testo può apparire nel paragrafo e nella nota. Tagliare stringhe nel JSON M24 perde identità, trattini e confini già normalizzati. Mancano l’inversa nativa e ruoli editoriali generali | Utile per diagnostica o segnalazioni senza sottrazione. Per una vera revisione con note separate occorrono selezione prima di M24 e mappa locale |
| 2. Riuso selettivo M25.2b con evidenze D | Riduce acquisizione e memoria nel confronto a parità C/D. Mantiene veto 4a e conflitti B1, ricostruzione M24/B2b e geometria precisa quando serve. I tempi D e i costi addizionali del replay con B1/B2b sono riportati separatamente | D ripete il detector e rilegge alcune pagine. Un documento saturo di candidati può avvicinarsi al costo completo. Il payload testuale del prototipo non risolve automaticamente titoli, didascalie o correzioni difficili | Prima verifica con ledger attuale. Poi eventuale indice composto validato per differenza. Progettare ruoli incerti e risposta IA legata al blocco |
| 3. Catena strutturale completa B | Riferimento più ricco per audit delle decisioni, rilevazione di grafi incoerenti, confronto di varianti e in futuro eventuali altri export. Nel §4 sono misurati anche validazioni, fingerprint e serializzazione | Tempo e working set maggiori. La struttura materializza risultati dei classificatori esistenti, comprese le fusioni errate. Il dump diagnostico espone più del necessario al modello | Conservare il comando offline, i contratti e le prove. Un possibile DOCX futuro può riusare l’adapter in un percorso dedicato |

**Raccomandazione.** Nel percorso 2 mantenere una scansione nativa con righe/span e contesto di pagina, selezione conservativa delle zone e ricostruzione dei paragrafi sul testo residuo. Derivare i batch da paragrafi e note con un ID stabile nella singola estrazione. Un titolo o una didascalia riceve un ruolo solo con evidenze e confini sufficienti, altrimenti conservare il testo e il ruolo incerto. Il riconoscitore può mantenere informazioni globali leggere per sezioni, ripetizioni e pagine adiacenti. La firma del documento, i range e i controlli sulle trasformazioni restano locali. Il JSON pubblico M24 può continuare a essere letto, ma da solo non abilita correzioni native rigorose.

### Interventi futuri, subordinati ad approvazione

| Passo | Risultato da dimostrare prima del successivo |
|---|---|
| 1. Adapter di evidenze selettive, ancora offline | Parità con 4a di note, segmenti, stati, link, intervalli e punti geometrici su GT congelate e nuovi PDF ciechi. Misurare caso peggiore denso di ipotesi, pagina patologica, PDF senza testo, risorse e fallback. Valutare una sola estrazione condivisa solo dopo parità DICT/WORDS/M24 |
| 2. Vista testuale e qualità editoriale | Proiezione prima di M24 con gli stessi paragrafi e lo stesso ledger di riferimento. GT indipendente di titoli, didascalie, confini interpagina, corsie e testo incerto. Anchoring dei richiami nel paragrafo e politiche di pertinenza dei batch, conteggio di note e limite del modello. Cambi di comportamento editoriale da approvare separatamente |
| 3. Indice locale e resolver a richiesta | Confronto con ledger integrale e geometria anticipata, incluso rifiuto di estremi ambigui. Prove su sillabazione, spazi, cluster, ripetizioni, note, rotazione/CropBox, insert ai margini, revisioni obsolete. Misurare costo di riapertura e persistenza. Ridurre il ledger solo se tale confronto riesce |
| 4. Eventuale integrazione della modalità testuale | Verifica di snapshot, cancellazione, stale response e A-06, anteprima e target identici fino a Save. Test end-to-end e gate manuali Acrobat/InDesign quando pertinenti. Misurare latenza reale, UI e memoria del worker. La revisione multimodale conserva il proprio percorso |

Nessun passo è stato avviato come milestone. La decisione su M25.2b.4b resta distinta dall’audit.

## 8. Riproducibilità, limiti e integrità

I cinque file sorgente sono quelli identificati dagli SHA-256 del manifest 4a. I percorsi locali, le misure singole per processo, tempi e working set per fase, le verifiche di qualità e gli script sono nella [directory temporanea dell’audit](tmp/textual_review_audit/). Le GT originarie e i render esaminati nelle milestone si trovano nelle directory locali M25. La suite completa, build, release, modifiche alle applicazioni e invio di documenti a servizi IA sono fuori dall’esperimento.

Comandi dalla radice del repository, usando l’ambiente del progetto:

```powershell
.\.venv\Scripts\python.exe -B tmp/textual_review_audit/series.py ABCD
.\.venv\Scripts\python.exe -B tmp/textual_review_audit/quality.py
.\.venv\Scripts\python.exe -B tmp/textual_review_audit/probes.py
```

Il runner riprende le celle già completate. Per una singola nuova misura, per esempio, `bench.py D development 3` crea una registrazione separata. Il controllo di qualità verifica direttamente le GT contro i risultati 4a di riferimento. Il benchmark ricalcola le diagnosi dai PDF e verifica separatamente la parità di intervalli, stati e target con quegli stessi risultati. Un primo controllo dello script confrontava in sequenza i riferimenti del detector (ordine nativo) con quelli della proiezione serializzata (ordine per ID). Corretto il confronto per identità, la verifica dell’ordine proprio del detector rimane nel digest sequenziale B/C/D. La prova interrotta non contribuisce alle misure.

**Limiti.** Cinque PDF già noti e campioni visivi intenzionali. Nessuna stima di accuratezza generale, nessun giudizio umano su tutti i paragrafi delle 976 pagine. Il mantenimento di un vecchio errore non è un successo editoriale. Mancano una GT rappresentativa di titoli e didascalie, il confronto su lingue/direzioni e layout diversi, una prova di picco su documenti patologici e una prova end-to-end dell’indice compatto. I bytes di JSON sono una misura di trasporto, il numero di token e il costo di un modello dipendono dal modello e dai prompt. Non sono state provate nuove annotazioni, compatibilità Adobe, prestazioni con più tab o latenza di rete.

**Verifiche dell’audit.**

- `series.py ABCD` ha completato entrambe le ripetizioni di ciascuno dei quattro percorsi sui cinque file. `quality.py` ha confrontato gli intervalli con le GT sigillate. `probes.py` ha completato il microprofilo e le riaperture. `tables.py` rigenera le tabelle numeriche dai risultati e controlla i digest sequenziali e la parità dei paragrafi. Gli script sono tutti in `tmp/textual_review_audit/`.
- `.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_normalization_ledger.py tests/test_note_delimitation.py` → **92 passati in 3,54 s**. Sono regressioni mirate su provenienza e delimitazione. La qualità editoriale è valutata al §5.
- `.\.venv\Scripts\python.exe -B tmp/textual_review_audit/verify.py` verifica branch, HEAD, indice Git, stato e SHA-256 di ogni file già modificato o non tracciato, i cinque hash PDF, gli esempi JSON e i link locali del report. `git diff --check` è incluso. Risultato: **40/40 file preesistenti preservati byte per byte** (11 modifiche tracciate, 29 file non tracciati). Branch `codex/m25-2b1-note-projection`, HEAD `1518c9df87bbec850ccc2c59a9acddb72ca9aa29`, indice senza modifiche staged.
- L’unico nuovo percorso visibile in `git status --short --untracked-files=all` è questo report. Gli artefatti di analisi sono sotto `tmp/`, ignorata da Git. Nessuna modifica al codice di produzione, nessun commit, merge, push, build, release o avvio di M25.2b.4b. Full suite e nuovi gate manuali Adobe **non eseguiti**.
