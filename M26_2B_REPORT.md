# fuPDF — M26.2b Paragrafazione e ordine di lettura

## Consolidamento e metodo

M26.2a è consolidata nel commit locale `a0716ab`, figlio di `ca8e789`,
su `codex/m25-2b1-note-projection`. Prima del commit, branch, HEAD, indice e
i 15 percorsi visibili coincidevano con la consegna. Il diff atteso non
richiedeva di ripetere le 420 regressioni per il solo consolidamento. Il commit
include il report M26.2a e lascia fuori gli artefatti di `tmp/`.

Prima di cambiare il codice è stata ricostruita e sigillata la baseline dei
sette PDF. I digest B2b e ledger coincidono con M26.2a. Il manifest
`tmp/m26_2b/seals.json` protegge 32 file, incluse le pagine Poppler, i
risultati per documento e la ground truth. Ogni annotazione usa pagina fisica,
blocco/riga e intervalli Unicode nativi. Il campione comprende 33 coppie di
confine e cinque relazioni d’ordine. Ventiquattro confini e quattro relazioni
sono di sviluppo. Nove confini e una relazione sono riservati a historical
11–12/24–25 ed essays 7–8. I controlli comprendono sia vere continuazioni sia
confini da conservare. Le ground truth precedenti sono state verificate
mediante hash.

## Diagnosi e risultati locali

| Pagine fisiche | M24 ordinario e baseline M26.2a | Esito M26.2b |
| --- | --- | --- |
| Development 6–7 | Il folio 7 precede il corpo nello stream benché sia a piè di pagina. M24 non lo separa. Dopo la sottrazione delle note, il confine protetto e l’adiacenza nativa con il folio fanno chiudere il periodo in B2b. | Le ultime righe di p6 e le prime di p7 appartengono allo stesso paragrafo. Il folio è autonomo dopo il suo completamento. |
| Development 101–102 | M24 vede corpo, il blocco lungo della nota 74 e il folio in ordine nativo. La proiezione separa correttamente la nota. B2b spezza ancora il corpo e M24 fonde l’intestazione numerata di p102 con la prosa che segue. | Il corpo continua da p101. Il folio 102 e l’intestazione numerata sono autonomi. Le due porzioni fisiche della nota 74 e i richiami restano invariati. |
| Essays 12–13 | Il folio in testa allo stream, le didascalie e i paragrafi con attacco rientrato restano fusi già in M24. B2b eredita la fusione anche al cambio pagina. | Le figure 9 e 10 hanno didascalie autonome. I capoversi rientrati recuperano i confini annotati, compresi due inizi di p13. |
| Essays 37–38 | Le note 58 e 59 sono già fuori dal corpo in M26.2a. Restano insieme la didascalia nativa tardiva, il folio 38 e il titolo «Bibliografia». Il titolo e le fusioni bibliografiche hanno origine prima del ledger. | Didascalia, folio, titolo e voci non condividono più quel paragrafo. La didascalia larga su due righe resta unita. La figura affiancata a p37 non ha un punto d’inserimento lineare univoco. L’ordine relativo della didascalia resta quello nativo con una decisione di incertezza. |
| Historical 11–12 | Il cambio pagina del secondo paragrafo era correttamente continuo, ma M24 e B2b inserivano il folio 12 tra le porzioni. | Continuità conservata, folio autonomo dopo la prima chiusura di p12. Il successivo capoverso rientrato resta separato. |
| Historical 24–25 | La frase finale è chiusa e la pagina dopo inizia con un rientro. B2b preservava già la separazione. | Confine conservato. La nota 27 mantenuta da 4a resta separata. |
| Essays 7–8 | La separazione fra pagine era supportata. Il titolo di p7 e alcune didascalie erano inglobati nella prosa. | Confine fra pagine conservato, titolo e didascalie 3/4 isolati. |

I confronti usano l’ordine nativo delle righe, i bbox, il corpo tipografico,
i font, i LF M24 confermati o protetti e le decisioni B2b. Gli intervalli di
nota e i residui incerti sono contrassegnati nelle diagnostiche locali.
Le verifiche di qualità riguardano il campione annotato, con i controlli
riservati riportati separatamente.

| Misura sul campione | M26.2a | M26.2b |
| --- | ---: | ---: |
| Confini corretti, su 25 richiesti | 10 | 25 |
| Adiacenze correttamente unite, su 8 richieste | 6 | 8 |
| Fusioni errate | 15 | 0 |
| Separazioni errate | 2 | 0 |
| Continuazioni multipagina corrette, su 3 richieste | 1 | 3 |
| Separazioni multipagina corrette, su 4 richieste | 2 | 4 |
| Errori d’ordine, su 5 relazioni | 3 | 0 |
| Confini e adiacenze corretti nei controlli riservati, su 9 | 5 | 9 |
| Precisione / richiamo sui confini | 83,3% / 40,0% | 100% / 100% |

Precisione e richiamo considerano come positivo un confine di paragrafo.
Le coppie sono state selezionate per riprodurre difetti noti e includere
controlli. Sono misure locali su coppie annotate, senza estrapolazione al corpus.

## Implementazione

`reconstruct_projected(..., layout=True)` abilita la politica con la
proiezione M26.2a. Il comando offline equivalente usa
`experiments.m26_note_geometry --policy m26 --layout`. I percorsi storici
mantengono le regole e gli output precedenti.

- Confini locali. Una corsia di prosa richiede righe larghe e un margine
  destro coerente. Un nuovo capoverso richiede chiusura precedente, rientro,
  attacco e ritorno alla corsia, con font e ritmo compatibili. Il solo blocco
  PDF, font, corpo o segno di punteggiatura è insufficiente.
- Blocchi autonomi. Un’etichetta di figura/tabella con profilo tipografico
  distinto e righe del blocco compatte può motivare una barriera. Un blocco
  breve con grassetto coerente può essere isolato come intestazione. I folii
  richiedono fascia inferiore, isolamento e numerazione verificata su una
  pagina vicina. Il testo rimane correggibile.
- Continuità. Una coda piena e aperta, un ingresso minuscolo allineato
  all’inizio della pagina e corsie/font compatibili possono superare una
  protezione locale M24. Un elemento autonomo o una pagina fisicamente vuota
  può interrompere l’unione. In un salto nativo dovuto a note, l’unione
  interna richiede anche interlinea e corsia di due righe di prosa effettivamente
  adiacenti. Il carattere U+00AD, con continuità verificata, è rimosso e
  tracciato. Il trattino ASCII mantiene la sua ambiguità e il carattere originario.
- Ordine. Un titolo tardivo può essere anticipato quando è sopra e in corsia
  rispetto all’inizio del corpo. Un folio nativo iniziale può passare dopo la
  prima chiusura verificata se interrompe un paragrafo multipagina. Il
  riordino è locale, con al più un movimento per pagina. Le corsie parallele
  e gli elementi flottanti senza collocazione certa conservano l’ordine nativo.
- Provenienza. La selezione B2b mantiene in ordine la proprietà nativa
  M26.2a. Lo stadio `m26.editorial_line_order` scambia due intervalli
  contigui tramite copie esatte. La convalida controlla il partizionamento
  integrale e l’identità della pagina. Gli offset dei confini si trasferiscono
  al testo ordinato prima dell’unico normalizzatore M24. I paragrafi, i
  separatori sintetici e i richiami usano il ledger esistente.

La sola presenza di un candidato escluso, una nota parziale o un residuo
incerto non genera un confine. Le note complete e parziali, i 294 intervalli
incerti e i 515 richiami utilizzabili sono identici a M26.2a. I digest su
testo, confini, posizioni dei richiami e ledger coincidono fra acquisizione
completa e selettiva su tutti i sette PDF. La versione selettiva richiede
le stesse pagine RAWDICT di M26.2a.

## Verifiche

- AT-LAYOUTTEXT-01/02 **PASS**. Casi mirati per rientri, folio, intestazione
  tardiva, corsie parallele, note fra prosa, pagina vuota, sillabazione
  discrezionale, ledger e parità su PDF sintetico con M26.2a.
- AT-LAYOUTTEXT-03 **PASS sul campione**. Baseline sigillata e confronto dei
  33 confini e cinque coppie d’ordine. I limiti visivi sono riportati sotto.
- AT-LAYOUTTEXT-04 **PASS**. 428 regressioni mirate e benchmark end-to-end.
  Full suite e gate Adobe **NOT RUN**.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_layout.py tests/m26_note_geometry_cases.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_2b_regressions tests/test_editorial_layout.py tests/test_editorial_note_projection.py tests/test_selective_note_evidence.py tests/test_note_detection.py tests/test_note_content.py tests/test_note_links.py tests/test_note_projection.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py tests/test_document_ir_projected.py tests/test_note_delimitation.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py
.\.venv\Scripts\python.exe -B -m tmp.m26_2b.corpus $nome $modo $replica
.\.venv\Scripts\python.exe -B -m tmp.m26_2b.verify_final
.\.venv\Scripts\python.exe -B -m experiments.m26_note_geometry "$pdf" --mode selective --policy m26 --layout
git diff --check
```

Il modulo `editorial_layout.py` pianifica confini e ordine.
`projected_boundaries.py` e `projected_reconstruction.py` applicano il piano
con la partizione esistente. `normalization_ledger.py`,
`normalization_trace.py` e `text_batching.py` registrano l’unico riordino
ammesso e la sillabazione discrezionale. Il comando offline espone la scelta
esplicita. I due file di test e i quattro documenti normativi documentano
contratti, controlli e sequenza della milestone.

## Controllo visivo fuori campione e limiti

Il confronto fra righe native, paragrafi prima/dopo e rendering ha coperto
tutte le coppie annotate e un campione aggiuntivo dei tipi di variazione.

- Development 14–16 e historical 26–27 confermano il recupero della continuità
  tra due pagine con folio riordinato. La discontinuità fra development 15 e 16
  è preservata e la nota 20 resta distinta.
- Development 182 ed essays 15 confermano la separazione delle intestazioni e
  di alcuni nuovi capoversi. La testata su più righe di development 182
  conserva righe autonome, senza ricomposizione semantica di numero, titolo
  e autore.
- Historical 217–218 mostra un falso confine **residuo**. La frase del corpo
  prosegue a p218, ma la coda incerta della nota 1 precede il cambio pagina
  nel testo residuo. Il piano non scavalca quella coda. Il caso distingue una
  limitazione reale di continuità da una regressione nella proprietà delle note.
- Technical 138 mostra titolo, didascalia tabellare e prosa correttamente
  separati nei punti cambiati. Le formule esposte di technical 49 non
  acquisiscono automaticamente un nuovo confine o una proprietà di nota.
- Prova 1–2 conserva il passaggio di narrativa osservato. Schede novità 2
  e UDA Stemalive 6–7 mantengono la sequenza nativa con ordine dichiarato
  incerto per i pannelli paralleli.

Restano fusioni già presenti all’interno della bibliografia di essays 38.
La sillabazione ASCII di essays 14–15 è leggibile sul PDF, mentre il trattino
nei dati nativi resta distinto dal caso U+00AD. Gli specifici confini visuali
non certificano l’intero corpus. Per M26.3, i casi prioritari sono le
didascalie flottanti, le intestazioni non marcate tipograficamente e le
testate su più righe. Le code incerte che intercettano il corpo richiedono
ulteriore verifica editoriale prima di un loro riordino.

## Prestazioni e inventario del corpus

Due prove selettive per politica in processi distinti. La misura comprende
apertura, acquisizione, contesto M24, proiezione, layout se attivo,
ricostruzione, ledger e relativa validazione. Gli hash e le diagnostiche di
confronto sono fuori misura. La prima passata M26.2b si è sovrapposta per
parte del tempo alle regressioni mirate. I valori riportano anche le singole
repliche e sono indicativi della scala del costo.

| PDF | Tempi M26.2a s | Tempi M26.2b s | Media M26.2a / M26.2b s | Picco massimo MiB M26.2a / M26.2b |
| --- | ---: | ---: | ---: | ---: |
| development | 6,354 / 6,406 | 7,148 / 6,914 | 6,380 / 7,031 | 137,0 / 139,2 |
| historical | 7,492 / 8,350 | 8,580 / 8,581 | 7,921 / 8,581 | 156,8 / 159,1 |
| essays | 4,408 / 4,177 | 4,335 / 4,299 | 4,293 / 4,317 | 95,1 / 96,6 |
| technical | 3,066 / 2,993 | 3,126 / 3,134 | 3,030 / 3,130 | 88,6 / 90,1 |

Il costo cresce di circa 0,65 s e 2,2 MiB su development e 0,66 s e 2,3 MiB
su historical. Con M26.2b il percorso geometrico completo sugli stessi PDF
impiega 19,54 e 22,96 s. L’acquisizione selettiva conserva il beneficio e
non richiede un passaggio supplementare sui glifi.

| PDF | Paragrafi M26.2a → M26.2b | Paragrafi multipagina M26.2a → M26.2b | Pagine RAWDICT selettive |
| --- | ---: | ---: | ---: |
| development | 1.603 → 2.022 | 105 → 124 | 97 |
| historical | 922 → 1.069 | 73 → 183 | 176 |
| essays | 1.454 → 1.731 | 83 → 84 | 25 |
| technical | 62 → 332 | 36 → 78 | 36 |
| prova | 105 → 105 | 4 → 4 | 0 |
| Schede novità | 6 → 8 | 6 → 6 | 9 |
| UDA Stemalive | 239 → 240 | 82 → 82 | 36 |

I conteggi misurano la scala delle variazioni. La valutazione editoriale
rimane quella delle coppie annotate e dei controlli visivi. M26.2b resta
nel working tree con indice vuoto. M26.3 resta da avviare.

## Controllo editoriale conclusivo prima del consolidamento

Gli output ricostruiti riproducono i digest della baseline M26.2a e della
consegna M26.2b. Il campionamento usa coppie di righe native con provenienza
nel ledger, stratificate per quartile della pagina e regola applicata.
L’ordine entro ciascuno strato è determinato da SHA-256. Sono state escluse
le pagine già valutate nei controlli pertinenti e selezionato al più un
intervento per pagina iniziale.

| Documento | Popolazione eleggibile | Campione | Miglioramenti | Regressioni | Neutri | Ambigui |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Technical, nuovi confini locali | 245 | 24 | 24 | 0 | 0 | 0 |
| Historical, nuove continuazioni | 110 | 24 | 24 | 0 | 0 | 0 |

In technical, 12 confini separano elementi autonomi e 12 recuperano un
capoverso rientrato. In historical tutte le nuove continuazioni campionate
seguono la stessa regola e ricongiungono una frase visivamente interrotta
dalla pagina. A p54–55 la continuità del paragrafo è corretta e rimane il
trattino ASCII già documentato come limite. Il campione non evidenzia
regressioni sistematiche. Gli algoritmi restano quelli verificati dalla
consegna M26.2b.

`.\.venv\Scripts\python.exe -B -m tmp.m26_3.gate technical` e il comando
analogo per historical riproducono la selezione. Estratti, rendering e
valutazioni individuali restano in `tmp/m26_3/`.
