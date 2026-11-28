# fuPDF — M26.3 Classificazione editoriale

## Controllo conclusivo M26.2b

Il branch `codex/m25-2b1-note-projection` partiva da `a0716ab` con indice
vuoto e i 14 percorsi attesi. Il controllo ha confrontato PDF originali,
paragrafi M26.2a e paragrafi M26.2b. La selezione per quartile e regola è
riproducibile, ordinata per SHA-256 entro ogni strato. Le pagine già esaminate
sono state escluse dal campionamento pertinente.

| Documento | Interventi eleggibili | Esaminati | Miglioramenti | Regressioni | Neutri | Ambigui |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Technical, confini locali | 245 | 24 | 24 | 0 | 0 | 0 |
| Historical, continuazioni | 110 | 24 | 24 | 0 | 0 | 0 |

Technical include 12 nuove separazioni di elementi autonomi e 12 capoversi
rientrati. Historical include continuazioni sintattiche della stessa regola
in quattro quartili. A p54–55 rimane il trattino ASCII nel testo ricongiunto.
I digest prima/dopo coincidono con le consegne precedenti. Gli algoritmi
M26.2b sono stati consolidati nel commit locale `eccaa35` con l’integrazione
del report. Le 428 regressioni non sono state ripetute al consolidamento.
Il percorso del comando nell’integrazione ha ricevuto una correzione
tipografica nel diff non committato successivo.

## Contratto e criteri

`classify_editorial(reconstruction)` accetta una ricostruzione B2b con
`layout=True`. La vista conserva il risultato originale. Gli elementi di
corpo referenziano l’oggetto Paragraph, la sua provenienza esistente e
l’intervallo di output. Per una nota, gli elementi referenziano gli intervalli
già posseduti nella partizione M26.2a e conservano lo stato incompleto.
L’identificativo è locale alla ricostruzione. Il testo si legge su richiesta.
Le viste adiacenti di un paragrafo ricompongono il testo esatto nell’ordine
iniziale. Possono attribuire più ruoli a un paragrafo misto.

| Ruolo | Evidenza |
| --- | --- |
| `heading` | Riuso dei blocchi autonomi M26.2b. Altri candidati richiedono brevità, isolamento, una relazione spaziale con testo seguente e dimensione maggiore, enfasi o marcatura di sezione. Un indicatore romano centrato può condividere il ruolo del titolo adiacente. |
| `caption` | Riuso delle didascalie M26.2b. Anche un’etichetta senza numero può bastare con isolamento, blocco compatto e corsivo o dimensione distinta. Il riordino incerto resta nella ricostruzione originale. |
| `running_header` | Testo ripetuto su almeno tre pagine, con posizione marginale e isolamento, firma tipografica e fascia coerenti. Il confronto ammette l’alternanza pari/dispari. |
| `page_number` | Riuso dei folii M26.2b, esteso per la vista alla progressione araba o romana con un eventuale altro elemento sulla stessa fascia di piè pagina. |
| `paragraph` | Righe compatibili con la corsia storica di prosa per orientamento, corpo, ampiezza e quantità di testo. |
| `note` | Intervalli esclusivi di M26.2a, anche quando il candidato è parziale. |
| `unknown` | Evidenza insufficiente per attribuire un ruolo. Lo stato non sottrae testo alla revisione. |

Non si ricostruisce una gerarchia. Più righe compatibili della stessa
porzione condividono una vista quando ruolo ed evidenza coincidono.
Su paragrafi distinti, i titoli continuano a esporre porzioni separate e
rimandano alla provenienza originale. Le testatine restano nel testo
correggibile. Le decisioni d’ordine per gli elementi flottanti restano
accessibili nel risultato M26.2b. Non si usano quads aggiuntivi.

## Metodo di validazione

Prima dell’implementazione sono state sigillate 80 etichette su righe native
visivamente identificabili nei sette PDF. Ogni record lega documento, pagina,
blocco/riga e intervallo nativo. Lo scoring usa i caratteri copiati dal ledger,
dando alla riga il ruolo con maggiore copertura. È una misura su righe
annotate, non su tutti gli elementi del corpus. Il campione comprende casi
di sviluppo e riservati. Un primo passaggio su entrambi ha mostrato limiti
su folii affiancati, titoli e corsie. La misura finale sui controlli segnala
regressioni locali ma non costituisce una stima indipendente dopo l’affinamento.

Titoli numerati, non numerati e a più righe, didascalie numerate e flottanti,
testatine, folii, note e falsi positivi sono coperti dai PDF. Un caso
sintetico copre anche la didascalia senza numero, altri coprono numeri romani
e un titolo estratto in ritardo. Il campione reale di testatine e didascalie
rimane piccolo. Rendering, script e risultati sono in `tmp/m26_3/`.

## Risultati per categoria

Matrice di confusione sulle 80 righe annotate. Le colonne a destra
riportano precisione (P) e richiamo (R) per ruolo.

| Atteso | paragraph | heading | caption | note | running_header | page_number | unknown | P | R |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| paragraph | 25 | 0 | 0 | 0 | 0 | 0 | 0 | 100% | 100% |
| heading | 0 | 18 | 0 | 0 | 0 | 0 | 0 | 90% | 100% |
| caption | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 100% | 100% |
| note | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 100% | 100% |
| running_header | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 100% | 100% |
| page_number | 0 | 0 | 0 | 0 | 0 | 9 | 0 | 100% | 100% |
| unknown | 0 | 2 | 0 | 0 | 0 | 0 | 13 | 100% | 86,7% |

Esito **78/80**, con 29/31 nel campione di sviluppo e 49/49 nei controlli
riservati. Entrambi i falsi positivi sono attribuzioni autoriali scambiate per
intestazioni, a development 182 e Schede novità 1. Nessuna delle 25 righe
di prosa annotate è stata classificata come elemento accessorio. Essays
37 mantiene la didascalia flottante identificata e le note separate.
Il campione di due testatine osserva il medesimo tipo di piè pagina.
I valori per le classi piccole descrivono i soli casi osservati.

I sette PDF conservano testo, ordine, confini, richiami e ledger secondo
i digest M26.2b. I 294 intervalli incerti e i 515 richiami utilizzabili
sono invariati. Le due acquisizioni concordano anche sui ruoli e sugli
intervalli delle viste in tutti e sette i documenti.

## Verifiche e file

- `editorial_classification.py` realizza la vista e le evidenze supplementari.
  `editorial_layout.py` e `projected_reconstruction.py` trasmettono i fatti
  di layout già calcolati.
- `experiments/m26_note_geometry.py` espone il benchmark con
  `--policy m26 --layout --classify`. I test verificano le viste, i casi
  limite e la parità. I quattro documenti normativi precisano la milestone.
- 24 casi mirati nel test diretto, 346 regressioni pertinenti nel processo
  principale. Full suite e gate Adobe **NOT RUN**.
- **AT-ROLE-01–04 PASS sul campione e sui contratti verificati.**

```powershell
.\.venv\Scripts\python.exe -B -m tmp.m26_3.gate technical
.\.venv\Scripts\python.exe -B -m tmp.m26_3.gate historical
.\.venv\Scripts\python.exe -B -m tmp.m26_3.evaluate $nome $modalita $replica
.\.venv\Scripts\python.exe -B -m tmp.m26_3.summary
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_classification.py tests/m26_note_geometry_cases.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_3_final tests/test_editorial_classification.py tests/test_editorial_layout.py tests/test_editorial_note_projection.py tests/test_selective_note_evidence.py tests/test_note_detection.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_text_batching.py tests/test_document_ir.py
git diff --check
```

## Prestazioni

Misura selettiva finale su sorgenti identiche. Il cronometro fino a M26.2b
include l’acquisizione, la proiezione delle note e la ricostruzione con ledger
e fatti di layout. Il tempo di classificazione è misurato nello stesso processo
subito dopo. Il tempo totale include anche il campionamento intermedio della
memoria. Hash, digest e scoring seguono la misura.

| PDF | Fino alla ricostruzione s | Classificazione s | End-to-end s | Picco prima / dopo MiB |
| --- | ---: | ---: | ---: | ---: |
| development | 10,402 | 0,210 | 10,629 | 140,1 / 140,1 |
| historical | 12,398 | 0,123 | 12,537 | 158,6 / 158,6 |
| essays | 6,629 | 0,075 | 6,723 | 97,8 / 97,8 |
| technical | 4,320 | 0,041 | 4,375 | 90,6 / 90,6 |

La classificazione aggiunge tra 0,04 e 0,21 s e non aumenta il massimo
working set alla precisione indicata. I totali sono più alti delle misure
storiche anche prima della classificazione. Il confronto nello stesso
processo isola il costo misurato del nuovo passaggio, senza attribuire
alla classificazione la differenza fra sessioni.

## Limiti e indicazioni per M26.4

La sovrapposizione di un ruolo al testo conserva sia i casi misti sia la
possibilità di classificare una didascalia che il layout lascia in ordine
nativo. I ruoli restano ipotesi basate su evidenza. Una riga di attribuzione
autoriale può ancora ereditare il ruolo del gruppo dei titoli. Gli elementi
senza etichetta o profilo tipografico netto e le impaginazioni a più corsie
restano difficili. La rappresentazione lascia separati i gruppi di titoli
che M26.2b ha collocato in paragrafi distinti.

Per M26.4, usare gli ID locali e gli intervalli delle viste quando un paragrafo
ha ruoli misti. Conservare i riferimenti nativi e lo stato incompleto delle
note. La decisione sui ruoli da inviare e sulla gestione degli `unknown`
richiede una politica esplicita e verifiche proprie.
