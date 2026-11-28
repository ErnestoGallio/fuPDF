# fuPDF — M26.4 JSON minimale e batch testuali

## Consolidamento M26.3

Il branch `codex/m25-2b1-note-projection` partiva da `eccaa35` con indice
vuoto e i 12 percorsi della consegna M26.3. Il commit locale `d73ceca`
consolida quella consegna e la correzione del comando PowerShell nel report
M26.2b. La verifica preliminare ha usato i risultati già validati di M26.3.
PDF, immagini, ground truth e diagnostiche temporanee sono rimasti fuori
dal commit.

## Contratto e politica di invio

Il comando offline estende `experiments.m26_note_geometry` dopo la
classificazione. Produce un file JSON per batch, compatto e in UTF-8. Il
modello riceve `blocks` con `id`, `type`, `pages`, `text` ed eventuale `refs`,
più `notes` quando presenti. Ogni nota ha `id`, `pages`, `text` ed eventuale
`partial: true`. Le pagine fisiche partono da 1 e seguono la provenienza della
porzione, con una voce per pagina. Gli ID brevi si ripetono deterministicamente
per la stessa estrazione e politica. La prima porzione usa l'ID base, le
successive il suffisso `.2`, `.3` e così via.

Si inviano paragrafi, titoli, didascalie ed elementi `unknown` nel loro ordine
editoriale. L'esclusione di folii e testatine è limitata alle rispettive viste
e lascia eleggibili quelle sovrapposte a residuo incerto. `--include-accessories`
riattiva anche le viste accessorie. Le porzioni originali restano consultabili
localmente. Le viste composte soltanto da spazi vengono omesse. Il corpo
conserva i caratteri e l'ordine restituiti da M26.3.

### Note e packing

- Ogni `refs` deriva da un richiamo utilizzabile, interamente compreso nella
  porzione inviata. Il richiamo visibile rimane nel corpo. Più richiami alla
  stessa nota nello stesso batch generano una sola copia. Quando la nota è
  pertinente a batch distinti, lo stesso testo usa lo stesso ID.
- La nota senza collegamento viene inclusa una sola volta. Fra i batch che
  possono ospitarla prevale quello con più pagine in comune, poi la minima
  distanza fra intervalli nativi in tali pagine e infine il primo batch.
  Senza un batch pertinente e capiente viene usato un batch di sole note.
- La nota parziale contiene esattamente le porzioni di proprietà M26.2a.
  Gli intervalli incerti rimangono nel residuo. Fra porzioni attribuite si
  usa uno spazio sintetico al posto del separatore di riga della vista.
  Segni, spazi originali e trattini restano quelli degli intervalli posseduti.
- Il packing riprende il criterio greedy e la soglia di M24. L'obiettivo è
  12.000 caratteri Python contando le note presenti in ciascun batch. Il
  limite indipendente predefinito è 65.536 byte di JSON UTF-8 effettivo. Un
  titolo viene spostato insieme al blocco seguente quando la coppia può
  stare in un batch. Per le viste troppo lunghe si preferiscono confini di
  frase, poi di parola e infine di cluster grafemico Qt. Un richiamo
  utilizzabile resta intero e ogni frammento conserva il testo esatto.
  [Documentazione Qt](https://doc.qt.io/qtforpython-6.11/PySide6/QtCore/QTextBoundaryFinder.html)
- In casi eccezionali si privilegia il blocco intero e si collocano le copie
  delle note che entrano. Se la nota o la sua prima porzione non entra insieme
  al blocco, `refs` può identificare la nota in un altro batch. Le porzioni
  successive hanno ID distinti e viaggiano in batch di sole note. Il manifest
  registra l'identità comune. Un cluster, un richiamo o uno spazio che deve
  rimanere con il testo adiacente può superare l'obiettivo in caratteri. Se
  il limite in byte non permette una separazione valida, l'export termina
  con un errore esplicito prima di scrivere i payload.

### Provenienza locale

Il manifest separato registra sessione, estrazione, policy, batch, SHA-256 dei
payload e mappa dagli ID all'elemento M26.3, alle pagine e all'intervallo
effettivamente spedito. La CLI usa l'impronta del PDF come identità della
propria estrazione offline riproducibile. L'API può ricevere un'identità locale
di sessione distinta. I range di corpo indicizzano direttamente le unità
paragrafo del `NormalizationLedger`. Per le note si aggiungono a un ramo
locale del ledger copie delle porzioni possedute e spazi con contesto sintetico
ai due estremi. Il ledger M26.2b originale rimane identico. La mappa locale
traduce offset Python relativi alla porzione negli intervalli del ledger,
anche con testo ripetuto, unione tra pagine, sillabazione o frammenti.
Il manifest resta fuori dalla directory dei payload. La riapertura del
manifest richiede la stessa estrazione e policy per ricostituire il ledger.

## Verifica sui sette PDF

Per ogni PDF i payload e i manifest coincidono byte per byte fra acquisizione
selettiva e completa. Identici anche i digest archiviati di ruoli M26.3,
ricostruzione e ledger M26.2b. Il replay verifica tutti gli intervalli inviati
e la loro appartenenza al corpo o alla nota, nessuna sovrapposizione di testo
nativo fra proprietari e corrispondenza esatta con i range originali. Tutti i
**2.064 blocchi `unknown`**, i **294 intervalli incerti** per la loro porzione
normalizzata e i **515 richiami utilizzabili** sono rappresentati. Tutti i
515 richiami trovano la propria nota nel medesimo batch con i limiti di default.
Le 525 note includono 40 parziali. Nei sette PDF non è stata necessaria alcuna
ripetizione interbatch. La ripetizione con ID stabile è coperta dai test.

| Caso | Risultato verificato |
| --- | --- |
| Essays 58 e 59, p. 37, batch 7 | `n57` completa e presente una sola volta senza `refs`. `n58` parziale e collegata a un richiamo utilizzabile. |
| Development 20, p. 15, batch 3 | `n20` completa. Tre righe e richiamo confermati contro gli intervalli 4a. |
| Historical 27, p. 24, batch 5 | `n27` completa. Due righe e richiamo confermati contro gli intervalli 4a. |
| Development 56, 74 e 150 | Le note `n55`, `n72`, `n141` coprono rispettivamente le pagine 30–31, 101–102, 224–225. |
| Historical 2 e 65, più le ipotesi 20 e 24 | Le note `n128` e `n224` coprono le pagine 145–146 e 211–212. Le note `n146` e `n150` restano parziali sulle pagine 163 e 167. Le continuazioni incerte appartengono al residuo. |
| Technical 16, pp. 33–34 | Rimane nel residuo come previsto dalle decisioni M26.2a. |

Gli esempi reali sono in `tmp/m26_4/essays-selective-default/batch-0007.json`
e `tmp/m26_4/development-selective-default/batch-0021.json`. Il primo mostra
una nota contestuale e una parziale collegata. Il secondo include una nota
su due pagine. I file `*.manifest.json` accanto alle directory legano gli ID
ai range senza entrare nei payload. I PDF originali e le ground truth sono
stati verificati con gli hash storici. I 12 sigilli di ground truth coincidono.

Con i limiti ridotti a 2.000 caratteri e 2.350 byte, *technical* produce
291 batch, raggiunge entrambi i limiti in almeno un batch e conserva tutto
il testo previsto. Con 400 caratteri e 700 byte, *essays* produce 1.426 batch
con un massimo di 691 byte. Mantiene tutte le 58 note e tutti i 56 richiami
utilizzabili. Di questi 40 hanno la nota nello stesso batch, 16 la riferiscono
in un altro. I test sintetici verificano anche la suddivisione di una singola
nota in frammenti e la ripetizione dello stesso ID tra batch.

## Dimensioni misurate

I caratteri contano il testo decodificato. I byte contano l'intero JSON
serializzato. La quota metadati include nomi dei campi, ID, ruoli, pagine,
richiami e sintassi, sottraendo i byte del testo e gli escape interni al testo.
La media per batch è arrotondata al byte.

| PDF | Batch | Blocchi | Note uniche / incluse | Caratteri | Byte UTF-8 | Media / max byte | Metadati | Caratteri esclusi | Caratteri duplicati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 51 | 2.417 | 149 / 149 | 584.480 | 741.097 | 14.531 / 16.005 | 19,6% | 663 | 0 |
| Historical | 66 | 968 | 318 / 318 | 720.105 | 806.259 | 12.216 / 20.875 | 9,0% | 671 | 0 |
| Essays | 36 | 1.927 | 58 / 58 | 425.003 | 543.396 | 15.094 / 15.923 | 20,7% | 464 | 0 |
| Technical | 45 | 587 | 0 / 0 | 461.305 | 504.088 | 11.202 / 13.827 | 6,6% | 0 | 0 |
| Prova | 4 | 132 | 0 / 0 | 44.183 | 52.142 | 13.036 / 14.102 | 13,8% | 0 | 0 |
| Schede novità | 3 | 143 | 0 / 0 | 30.963 | 39.164 | 13.055 / 15.221 | 19,5% | 1.372 | 0 |
| UDA Stemalive | 26 | 584 | 0 / 0 | 295.609 | 335.074 | 12.888 / 13.899 | 9,6% | 1.461 | 0 |
| **Totale** | **231** | **6.758** | **525 / 525** | **2.561.648** | **3.021.220** | **13.079 / 20.875** | | **4.631** | **0** |

| PDF | Blocchi M24 | Caratteri M24 | Byte JSON M24 | Byte del prototipo IA in audit | Delta byte M26.4 rispetto a M24 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 1.604 | 586.910 | 633.636 | 666.693 | +107.461 |
| Historical | 954 | 720.738 | 755.931 | 790.945 | +50.328 |
| Essays | 1.446 | 425.806 | 463.432 | 487.969 | +79.964 |
| Technical | 62 | 461.575 | 473.110 | 474.745 | +30.978 |
| Prova | 105 | 44.191 | 47.181 | 48.482 | +4.961 |
| Schede novità | 6 | 32.337 | 33.130 | — | +6.034 |
| UDA Stemalive | 239 | 297.071 | 310.061 | — | +25.013 |

M24 è stato rigenerato sui sette file. Le misure dei cinque PDF dell'audit
coincidono con quelle archiviate. Il confronto con il prototipo IA dell'audit
misura contratti diversi, prima delle viste M26.3 e dei nuovi confini. M26.4
invia meno caratteri del JSON M24 su tutti i documenti. La struttura aggiunge
byte perché ci sono più unità e ciascuna ha ruolo e pagine. Le esclusioni
tolgono 4.631 caratteri di folii e testatine. Lo scarto residuo nei caratteri
comprende le diverse ricostruzioni e le giunzioni delle note. La ripetizione
delle note contribuisce zero byte in questa misura di default. In technical
il picco scende da 41.107 byte del prototipo IA a 13.827 byte.

## Prestazioni

Cronometro dopo classificazione, in un processo per combinazione PDF e
modalità. Include il ramo del ledger delle note, il packing e il JSON UTF-8.
Esclude replay di verifica, scrittura dei file e generazione M24 comparativa.

| PDF | Selettiva ms | Completa ms | Picco processo selettivo prima / dopo, MiB |
| --- | ---: | ---: | ---: |
| Development | 95 | 98 | 140,3 / 140,7 |
| Historical | 75 | 77 | 159,2 / 159,2 |
| Essays | 74 | 76 | 98,9 / 98,9 |
| Technical | 163 | 172 | 91,6 / 98,7 |
| Prova | 3 | 3 | 57,3 / 57,3 |
| Schede novità | 6 | 6 | 59,8 / 59,8 |
| UDA Stemalive | 37 | 42 | 94,0 / 94,2 |

Technical include il primo caricamento di QtCore per dividere una vista
eccezionalmente lunga. I picchi sono del processo e includono le fasi
precedenti. Nell'ambiente non risultano installati `tiktoken`, `tokenizers`
o `sentencepiece`. Come sola stima aritmetica, assumendo 3–5 byte JSON per
token, il batch medio del corpus sarebbe di circa 2.600–4.400 token e il
più grande di historical di circa 4.200–7.000. Il conteggio effettivo
dipenderà dal tokenizer e dai limiti del modello scelto.

## Comandi, regressioni e limiti

```powershell
.\.venv\Scripts\python.exe -B -m experiments.m26_note_geometry $pdf --policy m26 --layout --classify --batch-output tmp/m26_4/esempio --batch-manifest tmp/m26_4/esempio.manifest.json
.\.venv\Scripts\python.exe -B -m tmp.m26_4.validate essays selective default
.\.venv\Scripts\python.exe -B -m tmp.m26_4.validate essays full default
.\.venv\Scripts\python.exe -B -m tmp.m26_4.validate technical selective stress
.\.venv\Scripts\python.exe -B -m tmp.m26_4.validate essays selective note-stress
.\.venv\Scripts\python.exe -B -m tmp.m26_4.summarize
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_batches.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_4/pytest-verified tests/test_editorial_batches.py tests/test_editorial_classification.py tests/m26_note_geometry_cases.py tests/test_editorial_layout.py tests/test_editorial_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_text_batching.py tests/test_document_ir_projected.py
git diff --check
```

- **AT-BATCH-01–04 PASS** sul corpus e sui casi mirati. I comandi
  `validate` con `default` sono stati eseguiti per tutti i sette PDF e per
  entrambe le modalità. La CLI su *prova* ha prodotto payload e manifest
  identici a quelli del verificatore.
- La regressione finale ha superato **256 test**. La prima esecuzione nel
  sandbox Windows ha riportato due errori di autorizzazione NTFS per gli
  hard link dei test M25. Entrambi sono passati insieme agli altri test
  nell'esecuzione con autorizzazione. Suite completa e gate Adobe non eseguiti.
- `editorial_batches.py` costruisce i payload e lega le porzioni al ledger.
  `m26_note_geometry.py` espone export e misurazione. `test_editorial_batches.py`
  copre i contratti del dominio con 13 casi. Specifica, architettura,
  accettazione e roadmap documentano il nuovo percorso.
- M26.5 potrà usare `ledger_range` con la binding dell'estrazione locale.
  Per invii con limiti eccezionali dovrà ricondurre eventuali proposte sulle
  porzioni di nota alla nota originaria e usare l'identità locale per verificare
  contenuto, stato e univocità del target. Il costo di un futuro budget in
  token può essere aggiunto al controllo di ammissione dei batch.
