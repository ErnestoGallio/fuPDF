# M25.2a — Validazione sul documento editoriale reale

Data: 26 novembre 2026. Branch mantenuto: `codex/m25-2a-note-detection`.

## Esito e maturità

La validazione è completata. **M25.2a è utile come diagnostica di candidati,
ma i risultati non giustificano ancora la separazione automatica delle note
dal corpo testuale.** Sul campione annotato trova l'inizio di tutte le 20 note,
con due falsi positivi, ma ricostruisce integralmente soltanto 17 note e rende
riconoscibili soltanto 7 dei 20 collegamenti. Sono 6 le note che soddisfano
insieme contenuto completo, identificazione `recognizable` e link `recognizable`.

Nessun affinamento al riconoscitore è stato effettuato in questa validazione.
Le diagnostiche iniziale e finale sono identiche byte per byte. I problemi
sono registrati senza adattare le soglie al solo volume esaminato. Il supporto
generale delle continuazioni multipagina richiede un incarico successivo.
**M25.2b non è avviata e M25.2a non è consolidata.**

## Documento, scansione completa e integrità

Input: `tmp/m25_2a/real/prova con note.pdf`, 5.393.682 byte, **264 pagine fisiche**.
Il documento è stato aperto in processi offline di sola lettura, sul thread
principale, senza salvataggi o modifiche alle annotazioni.

SHA-256 prima della prima scansione e dopo l'elaborazione:

```text
10b47a6192d141eae0f8b3c6f2e1aa093b4e0131f143357b49ff0ec71ea8d407
```

I due hash coincidono. La prima scansione è stata conservata prima di qualsiasi
valutazione o ipotetico affinamento in `baseline_detection.json`.

| Scansione completa | Risultato |
| --- | ---: |
| Pagine elaborate | 264 / 264 |
| Note candidate | 176 |
| Note `recognizable` / `ambiguous` / `unresolved` | 100 / 76 / 0 |
| Richiami candidati | 157 |
| Richiami `recognizable` / `ambiguous` / `unresolved` | 120 / 37 / 0 |
| Link `recognizable` / `ambiguous` / `unresolved` | 78 / 60 / 19 |
| Sezioni candidate di note finali | 0 |
| Pagine con almeno una nota candidata | 93 |
| Errori che hanno interrotto l'estrazione | 0 |
| Pagine con mismatch testo nativo/layout | 0 |

Distribuzione del numero di candidati nota per pagina:

| Candidati sulla pagina | Numero di pagine |
| ---: | ---: |
| 0 | 171 |
| 1 | 45 |
| 2 | 27 |
| 3 | 15 |
| 4 | 3 |
| 6 | 1 |
| 7 | 2 |

L'elenco di tutte le 264 pagine, con conteggi delle note, stati, richiami,
link e anomalie, è in `tmp/m25_2a/real/full_summary.json`, campo `distribution`.
**Questi conteggi non misurano l'accuratezza sull'intero volume.** Non è stata
costruita una ground truth completa delle 264 pagine.

## Pagine controllate e costruzione della ground truth

Controllate visivamente, mediante rendering Poppler dell'originale a 1900 pixel
sul lato lungo, tutte le seguenti **18 pagine fisiche numerate da 1**:

- Richieste: **6, 8, 9, 10, 25, 26, 27, 30, 31, 37, 101, 102**.
- Campione indipendente: **52, 79, 128, 167, 210, 246**. Queste sei pagine sono
  state fissate prima di leggere le predizioni, distribuendole nel resto del
  volume; non sono state scelte cercando gli errori del riconoscitore.

La ground truth contiene **20 note logiche, 22 segmenti fisici e 20 richiami**.
Tutte le pagine del campione sono annotate integralmente per note e richiami,
incluse le pagine negative. Il campione indipendente contiene la nota 88 a
pagina 128; le altre cinque pagine indipendenti non contengono note o richiami.
Anche pagina 26 è un controllo negativo al cambio di capitolo.

Le decisioni su appartenenza delle righe, etichette, richiami, paragrafi e
continuazioni derivano dal confronto visivo con il PDF, non dai candidati.
Un inventario nativo separato è servito soltanto a trascrivere esattamente
testo, coordinate e offset delle righe già individuate visivamente. Lo script
che costruisce la ground truth non importa il riconoscitore né legge le sue
diagnostiche. Il JSON è stato fissato e ne è stato salvato l'hash prima del
confronto con le predizioni:

```text
ground_truth.json SHA-256
fe18faf85d571934980256cfdda6ecee36fe534f73012919e8cdb8b553999e95
```

Ogni nota riporta ID distinto dall'etichetta, pagina iniziale, segmenti e righe
con testo integrale, coordinate e intervalli nativi, posizione del richiamo,
range dell'etichetta, paragrafi, eventuali prosecuzioni e numerazioni interne.
Gli offset sono Unicode `[start,end)` prima della normalizzazione M24.

Questo è un riferimento visuale costruito da Codex con un solo revisore; non
è una doppia annotazione editoriale indipendente. Non sono rimasti casi dubbi
di appartenenza nelle 18 pagine, ma tale limite del riferimento resta esplicito.
Il campione è prevalentemente mirato ai casi indicati dall'utente: le sue
percentuali non sono stime rappresentative dell'intero volume.

### Discrepanze rispetto alla descrizione iniziale

- Pagina 8, nota 4: è lunga **sette righe**, ma il PDF mostra un solo paragrafo,
  senza interruzione visibile. Il cambio di argomento dopo «compromessi» avviene
  all'interno della stessa riga. I casi multiparagrafo effettivi del campione
  sono invece le note 56, 57 e 74.
- Pagina 37: la nota 63 è esplicativa e non contiene URL; l'URL
  `https://www.formatemp.it/` appartiene alla nota 64.

## Definizioni e misure sul solo campione annotato

Una nota è **rilevata** se un candidato ha la stessa pagina iniziale, la stessa
etichetta e lo stesso intervallo nativo della sua etichetta visibile. Ogni
candidato può soddisfare una sola nota annotata. L'integrità del contenuto è
misurata separatamente: trovare l'inizio non significa ricostruire tutta la nota.

Per i richiami si richiedono pagina, etichetta e range nativo esatti. Un arco
richiamo-nota è corretto solo se entrambi gli estremi corrispondono alla coppia
annotata. Nella misura dei link candidati sono conteggiati anche gli archi
ambigui elencati dalla diagnostica. Nella misura stretta contano solo gli
esiti `recognizable`; gli altri diventano mancati riconoscimenti per il richiamo.

Precisione = TP / (TP + FP); richiamo = TP / (TP + FN).

| Oggetto valutato | TP | FP | FN | Precisione | Richiamo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inizio nota, qualsiasi stato | 20 | 2 | 0 | **90,91%** | **100%** |
| Inizio nota, solo `recognizable` | 10 | 0 | 10 | **100%** | **50%** |
| Richiamo, qualsiasi stato | 20 | 0 | 0 | **100%** | **100%** |
| Richiamo, solo `recognizable` | 16 | 0 | 4 | **100%** | **80%** |
| Arco candidato corretto, incluso ambiguo | 17 | 0 | 3 | **100%** | **85%** |
| Arco corretto, solo `recognizable` | 7 | 0 | 13 | **100%** | **35%** |

Le 20 note vere si dividono in **10 riconoscibili e 10 ambigue**. Dei 20 link
attesi, **7 sono riconoscibili, 10 ambigui e 3 irrisolti**. Non risultano
collegamenti verso la nota sbagliata nel campione; questo non valida gli altri
collegamenti del volume non annotati manualmente.

Il contenuto coincide integralmente con tutte le righe annotate, anche sulle
pagine successive, per **17 note su 20**. Le altre tre mancano complessivamente
di 23 righe nella rispettiva identità di nota. Le note 56, 57 e 74 sono
multiparagrafo nel riferimento: il riconoscitore non individua correttamente
tutti i loro confini interni, pur includendo integralmente il testo della 57.

## Confronto dettagliato

R = `recognizable`; A = `ambiguous`; U = `unresolved`.
Il contenuto «completo» indica uguaglianza dei range nativi di tutte le righe,
non una correzione dei difetti Unicode del testo estratto.

| Pagina iniziale | Nota | Stato nota | Stato link | Contenuto e osservazioni |
| ---: | ---: | :---: | :---: | --- |
| 6 | 1 | A | A | completo; conflitto bibliografico conservativo |
| 6 | 2 | A | A | completo; conflitto bibliografico conservativo |
| 8 | 4 | R | U | completo; richiamo presente ma trattato come possibile esponente dopo «1995» |
| 9 | 5 | R | R | completo |
| 9 | 6 | A | A | completo; bibliografia nella nota |
| 10 | 7 | R | U | completo; richiamo presente ma trattato come possibile esponente dopo «1995» |
| 10 | 8 | R | R | completo |
| 25 | 51 | R | R | completo |
| 25 | 52 | R | R | completo |
| 25 | 53 | R | R | incompleto: l'ultima riga diventa una falsa nota «C.» |
| 27 | 54 | R | A | completo; contesto breve della riga del richiamo |
| 30 | 55 | A | A | completo; citazione normativa scambiabile per bibliografia |
| 30 | 56 | A | A | manca la prosecuzione di due righe a pagina 31 |
| 31 | 57 | A | A | testo completo, ma paragrafi/elenco non ricostruiti correttamente |
| 37 | 63 | R | R | completo |
| 37 | 64 | A | A | completo, compresa la riga con URL |
| 101 | 73 | A | U | completo; richiamo presente ma trattato come esponente dopo «81/2015» |
| 101 | 74 | A | A | solo prime quattro righe; falso inizio «2.» e perdita del seguito |
| 102 | 75 | A | A | completo; separata correttamente dal residuo della 74 |
| 128 | 88 | R | R | completo; positivo del campione indipendente |

Il confronto riproducibile, con ID esatti, range mancanti, righe e candidati,
è in `tmp/m25_2a/real/sample_evaluation.json`.

### Falsi positivi e suddivisioni inattese entro una pagina

1. **Pagina 25, nota 53:** `note:p25:b32:l1`, etichetta proposta `c`, è in realtà
   l'iniziale dell'autrice «C. Villosio» nella riga conclusiva della nota 53.
   Il falso candidato è ambiguo e non riceve richiami. La nota 53 conserva però
   un link riconoscibile nonostante il contenuto incompleto: il link non attesta
   la completezza della nota.
2. **Pagina 101, nota 74:** `note:p101:b17:l4`, etichetta proposta `2`, è un punto
   dell'articolo normativo citato all'interno della nota. Il candidato ambiguo
   contiene quattro righe e non ha richiami. I successivi punti 3–5 non diventano
   nuove note candidate, ma rimangono fuori dal contenuto ricostruito della 74.

Questi sono errori di delimitazione **entro una pagina**, distinti dal limite
multipagina già dichiarato. Non vanno giustificati come semplice assenza del
supporto alle continuazioni.

### Caso 56: pagine 30–31

- La nota inizia a pagina 30; contiene un secondo paragrafo che inizia con
  «La Cgil» e termina sulla pagina 31 con due righe a partire da «Guglielmo Epifani».
- Il candidato della 56 conserva le otto righe di pagina 30, ma nessuna delle
  due righe di continuazione a pagina 31.
- Non viene inventata una nuova nota nella continuazione; la nota 57 resta
  un candidato distinto. La continuazione non viene assegnata al richiamo 57.
- Il link del richiamo 56 punta al candidato corretto, con stato ambiguo.
- **Esito:** identità iniziale e destinazione candidate corrette; contenuto
  multipagina incompleto, limite noto. Anche il confine del secondo paragrafo
  sulla stessa pagina non viene rilevato dalla sola soglia del gap.

### Caso 74: pagine 101–102

- La nota contiene una citazione articolata nei punti **1–5**. Il punto 1 è
  all'interno della riga introduttiva; i punti 2–5 iniziano paragrafi separati.
- Il candidato 74 conserva solo quattro righe iniziali delle 22 di pagina 101.
  Il punto 2 produce una falsa nota; il resto della citazione non è ricostruito
  sotto l'identità 74.
- Le due righe finali di pagina 102 sono una prosecuzione della 74. Non vengono
  ricucite, ma non sono assegnate alla successiva nota 75 e non generano una
  nuova nota.
- Il richiamo 74 ha come candidato la nota iniziale corretta, con link ambiguo;
  il punto 2 interno non riceve richiami o associazioni arbitrarie.
- **Esito:** falliscono sia la delimitazione dell'elenco interno sulla pagina
  iniziale, errore inatteso, sia il completamento multipagina, limite noto.
  Le 20 righe mancanti dalla nota 74 comprendono 18 righe a pagina 101 e due
  a pagina 102.

## Estrazione e geometria

La corrispondenza tra le stringhe native e le righe del layout è esatta su tutte
le 264 pagine. Questo prova la coerenza del contratto di offset, non l'assenza
di difetti nella codifica Unicode del PDF.

- **95 placement di candidati** hanno geometria parziale, distribuiti su
  **46 pagine**. Vi sono **104 quads nulli**: 100 corrispondono a U+0300
  (accento grave combinante), tre a U+0301 (accento acuto combinante), uno a
  U+FFFD. Sul campione annotato i 17 quads nulli corrispondono a U+0300.
  I nulli sono espliciti, senza inventare rettangoli per quei caratteri.
- Il testo nativo contiene **1.141 U+FFFD su 218 pagine**, anche in parole che
  nel rendering sono leggibili. Non sono stati sostituiti con testo inventato,
  OCR o correzioni. La ground truth conserva la trascrizione nativa originale
  e dichiara questi difetti, mentre l'appartenenza delle righe è verificata a video.
- Non ci sono errori di estrazione che abbiano saltato pagine, né mismatch
  silenziosamente ignorati. Le geometrie mancanti sono perdite locali dichiarate.

I difetti Unicode/geometrici e il mapping esatto sono fatti distinti. Prima
di una conversione o di una separazione distruttiva servirebbe verificarne
l'impatto sui contenuti; questa validazione non modifica il contratto M24.

## Affinamenti e lavoro successivo

Nessuna correzione di codice durante questa validazione: effetto iniziale/finale
**invariato**. La verifica ha prodotto una baseline reale e identifica interventi
circoscritti da valutare separatamente, con casi sintetici che li riproducano e
con ulteriori pagine di controllo non usate per tarare le regole:

1. Distinguere etichette di note, iniziali di autori ed elenchi interni, usando
   tipografia del marcatore e contesto del contenuto già aperto. Priorità alta:
   evitare nuove identità spurie e troncamenti entro la pagina.
2. Riesaminare i richiami in apice adiacenti a date e numeri di legge, mantenendo
   prudenza per gli esponenti autentici. Non basta togliere il controllo matematico.
3. Evitare che una citazione bibliografica o normativa dentro una nota già ben
   supportata diventi automaticamente un veto alla classificazione riconoscibile.
4. Riconoscere confini di paragrafo e liste anche senza una maggiore interlinea.
5. Progettare esplicitamente continuità multipagina, identità della nota,
   proprietà dei segmenti e provenienza. Questo non viene simulato con eccezioni
   per le etichette 56/74 o per i numeri di pagina del presente PDF.

Il punto 5 può richiedere un ulteriore affinamento strutturale prima di M25.2b.
M25.2b dovrà comunque conservare gli offset con una traccia delle trasformazioni,
separare soltanto contenuti confermati e popolare DocumentIR senza duplicazioni
di testo o marcatori. La proposta generale resta nel report M25.2a precedente.
I risultati attuali non autorizzano ad assumere che tutti i candidati
`recognizable` abbiano un contenuto completo.

## Artefatti e riproducibilità

Tutti i seguenti file, oltre all'originale e ai rendering, sono sotto
`tmp/m25_2a/real/`, esclusa da Git:

| File | Scopo |
| --- | --- |
| `full_detection.json` | diagnostica completa richiesta, 28.948.323 byte |
| `baseline_detection.json` | prima diagnostica immutata, prima di affinamenti |
| `full_summary.json` | hash, anomalie e distribuzione delle 264 pagine |
| `sample_plan.json` | selezione preventiva delle 18 pagine |
| `native_sample_inventory.json` | evidenze del PDF indipendenti dalle predizioni |
| `ground_truth.json`, `ground_truth.sha256` | annotazione visuale e sigillo del riferimento |
| `sample_evaluation.json` | definizioni, metriche e confronto per ogni nota |
| `page-NNN.png` | originali renderizzati delle 18 pagine ispezionate |
| `baseline_source_hashes.json` | impronte del riconoscitore e dei componenti M24/IR controllati |
| `synthetic_regression/comparison.json` | confronto dei 29 fixture precedenti |
| `prepare_validation.py` | inventario e rendering del campione prefissato |
| `build_ground_truth.py` | codifica delle decisioni visuali esplicite |
| `evaluate_validation.py` | valutazione contro la ground truth sigillata |

Il solo nuovo file fuori da `tmp/` di questo incarico è il presente report.
Le modifiche M25.2a preesistenti sono preservate. Non sono stati cambiati codice
del riconoscitore, M24, DocumentIR o pipeline multimodale.

## Test, controlli e acceptance status

Comandi principali eseguiti, dalla radice del progetto:

```powershell
Get-FileHash -LiteralPath 'tmp/m25_2a/real/prova con note.pdf' -Algorithm SHA256
.venv\Scripts\python.exe -m experiments.m25_note_detection 'tmp/m25_2a/real/prova con note.pdf' tmp/m25_2a/real/full_detection.json
.venv\Scripts\python.exe tmp/m25_2a/real/prepare_validation.py
.venv\Scripts\python.exe tmp/m25_2a/real/build_ground_truth.py
.venv\Scripts\python.exe tmp/m25_2a/real/evaluate_validation.py
.venv\Scripts\python.exe -m pytest tests/test_note_detection.py -q
.venv\Scripts\python.exe -m tests.m25_note_fixtures tmp/m25_2a/real/synthetic_regression --diagnostics
git diff --check
```

- Scansione delle 264 pagine e hash invariato: **PASS**.
- Verifica visiva richiesta e campione indipendente: **COMPLETATA**, con i
  fallimenti funzionali distinti sopra. È una verifica di Codex, non un secondo
  collaudo manuale dell'utente.
- Test mirati M25.2a: **30 passed in 5.34s**. Eseguiti fuori dal sandbox Windows
  per permettere anche il controllo di sicurezza sugli alias hard-link.
- Rigenerazione dei 29 fixture: **29/29 diagnostiche identiche byte per byte**
  ai JSON precedenti, confronto verificato con script locale e salvato nel
  `comparison.json`. Nessun aumento di falsi positivi o link rispetto alla baseline.
- Impronte dei sorgenti controllati M25.2a/M24/IR: identiche all'inizio.
  Non sono state rieseguite regressioni M24 aggiuntive, poiché questo incarico
  non modifica alcun codice e i fixture verificano già la preservazione M24.
- AT-NOTE-01..04: regressioni sintetiche **PASS**. AT-NOTE-05: controllo reale
  **ESEGUITO**, con precisione/richiamo limitati al campione e limiti riportati;
  non è una promozione automatica della maturità del riconoscitore.
- `git diff --check`: **PASS**, incluso controllo separato dei file nuovi.
- PDF reale e diagnostiche: confermati esclusi da Git tramite `.gitignore`.
- Full suite, build, release, chiamate IA, OCR, DOCX, commit, merge e push:
  **NON ESEGUITI**. Nessun consolidamento automatico.
