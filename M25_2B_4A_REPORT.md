# M25.2b.4a — Affidabilità delle delimitazioni delle note

Branch mantenuto: `codex/m25-2b1-note-projection`.
HEAD invariato: `1518c9df87bbec850ccc2c59a9acddb72ca9aa29`.

Recuperate integralmente le note 20 e 27 dei due casi di sviluppo. Le stesse
regole recuperano altre due code bibliografiche. Nove note precedentemente
ammesse con contenuto parziale vengono invece mantenute nel residuo, con
incertezza esplicita. Nessuna modifica alla paragrafazione generale o alle fusioni
di didascalie. Nessun commit, merge, push, consolidamento o avvio di M25.2b.4b.

## 1. Diagnosi delle note 20 e 27

Esaminati i report A1/A2/B1/B2a/B2b/B3, i rendering originali e i fatti nativi.
Le nuove GT manuali sono distinte dalle sette GT precedenti, rimaste invariate.
Le due note sono casi di sviluppo già noti, non holdout indipendenti.

### Development, nota 20, pagina fisica 15

L'inizio è corretto: etichetta 20 ridotta/rialzata, font del contenuto circa
9,9604 pt, marcatore circa 6,4802 pt e richiamo nel corpo. La nota ha tre righe
nello stesso blocco 32, con font, margine e interlinea compatibili. È un solo
paragrafo e non continua nella pagina seguente. Numero pagina, nota 19 e corpo
di p16 sono estranei.

| Riga nativa | Intervallo Unicode | Prima | Dopo |
| --- | --- | --- | --- |
| b32/l0, etichetta 20 | [2430,2546) | nota 20 | nota 20 |
| b32/l1, iniziale `M.` | [2547,2661) | candidato autonomo `m`, residuo | continuazione della nota 20 |
| b32/l2, chiusura della citazione | [2662,2722) | contenuto del candidato `m`, residuo | continuazione della nota 20 |

Il confine dopo la prima riga era errato. La riga termina con `in`, quindi non
soddisfaceva la vecchia regola dell'iniziale d'autore, limitata a virgola/punto e
virgola. Il falso nuovo inizio `M.` impediva la prosecuzione e diventava poi,
circolarmente, prova della fine della nota precedente. Il contenuto della vera
nota passava da 116 a **290 caratteri nativi**; i 174 caratteri recuperati non
sono più nel corpo. I due LF esterni alle righe mantengono la contabilità separata.

### Historical, nota 27, pagina fisica 24

L'inizio e il richiamo sono corretti. L'etichetta è circa 5,22 pt, il contenuto
9 pt; la seconda riga mantiene font/interlinea e usa un rientro diverso ma
compatibile. È un paragrafo, senza continuazione multipagina. La nota 28 che segue
ha un proprio marcatore editoriale e deve restare distinta.

| Riga nativa | Intervallo Unicode | Prima | Dopo |
| --- | --- | --- | --- |
| b3/l0, etichetta 27 | [2709,2801) | nota 27 | nota 27 |
| b3/l1, `p. XIII.` | [2802,2810) | candidato autonomo `p`, residuo | continuazione bibliografica della nota 27 |

`p.` soddisfaceva il riconoscimento lessicale di una lettera etichetta e le
quattro lettere di `XIII` superavano il minimo alfabetico. Non c'era però un nuovo
marcatore editoriale. Inoltre, la verifica delle code non assegnate ignorava
righe sotto tre parole e non considerava quelle già rivendicate da un candidato
debole. Il contenuto corretto passa da 92 a **100 caratteri nativi**.

GT aggiuntive in `tmp/m25_2b4a/`: `development.fix-cases.ground_truth.json` e
`historical.fix-cases.ground_truth.json`, con righe/range, riferimenti, suddivisioni,
segmenti ed elementi estranei. Sigillate prima delle modifiche, rispettivamente:

- `2550c58fd5d890cb3618938713616eeed10afdb1d6ae421c5ae575575cda0842`;
- `270c5c6a196349f3db5e20b194a5a40bc27083c0ac3cce252e39bee5cb39a344`.

## 2. Cause e fase responsabile

La catena effettiva era:

1. `_start` riconosce ipotesi lessicali, comprese lettere e numeri romani.
2. `internal_start` non riconosceva questi due ruoli interni.
3. `_continuation` interrompeva il raggruppamento davanti al nuovo candidato.
4. `reconstruct_content` trattava un qualunque candidato successivo nella corsia
   come `next_editorial_note_boundary`, senza supporto editoriale indipendente.
5. Le righe rivendicate dal falso candidato non apparivano come testo non assegnato;
   quelle brevi erano inoltre escluse dal controllo ordinario delle code.
6. B1 riceveva una nota `recognizable`, `bounded`, con link valido e intervalli
   coerenti, ma senza un veto per la possibile incompletezza editoriale.

L'errore nasce dunque nella **delimitazione del contenuto M25.2a**, prima di B1.
B1 amplificava l'insufficienza delle evidenze; ledger e DocumentIR conservavano
fedelmente un'attribuzione già incompleta. Non si trattava di inizio errato della
nota autentica, errore di estrazione, riordino nativo o problema del serializer IR.

## 3. Altri casi analoghi

La scansione baseline ha individuato **38 finestre potenzialmente anomale**:
candidati esclusi vicini a code di note ammesse, con dimensione/corsia compatibili.
Non sono 38 errori accertati: alcune finestre contengono autentiche note successive.

Dopo il congelamento delle regole, il controllo di tutti i nuovi intervalli ha
confermato altri due recuperi, separati dal campione riservato:

| Documento e nota | Problema precedente | Recupero |
| --- | --- | --- |
| development 44, p23 | `P. Olivelli…` dopo `in` scambiato per candidato `p` | una riga, [2833,2949), 116 caratteri |
| historical 4, p93 | `F. Traniello…` dopo `in` scambiato per candidato `f` | due righe, [2579,2668) e [2669,2729), 149 caratteri |

Rendering e verifica visiva confermano che tutte e sei le righe attribuite ex novo
nelle quattro note appartengono alle rispettive citazioni. Totale: **447 caratteri**,
nessuna nuova assegnazione errata osservata in questi intervalli. Non è stata
spostata proprietà da una nota precedentemente ammessa a un'altra nota.

L'audit successivo ha anche verificato tutte le nove note ritirate dall'ammissione:

| Documento, nota, pagina | Coda effettiva ancora non recuperata |
| --- | --- |
| development 90, p130 | abbreviazione normativa `L. 24 giugno…` |
| development 99, p144 | elenco alfabetico dopo l'introduzione, con possibile prosecuzione |
| development 119, p181 | riga finale che inizia con 483 |
| development 135, p206 | iniziale d'autore dopo `a cura di` |
| development 46, p24 | data iniziale `29 ottobre…` |
| historical 21, p191 | riferimento editoriale iniziante con `4 voll.` |
| historical 1, p217 | continuazione parentetica romana `(VIII)` |
| historical 4, p218 | riga finale iniziante con `2 per cento…` |
| historical 30, p231 | data iniziale `18 novembre…` |

Sono note autentiche ancora parziali nel riconoscitore, ora escluse in sicurezza.
Questi controlli sono **post hoc**, non holdout e non usati per modificare le regole.

## 4. Modifiche algoritmiche

Intervento nel componente esistente `note_content`, senza seconda ricostruzione:

- Un'iniziale d'autore può proseguire dopo introduttori come `in`, con evidenze
  bibliografiche indipendenti, radice editoriale rialzata e compatibilità nativa
  di font, corpo, corsia e interlinea. Non basta l'iniziale o la vicinanza.
- Riferimenti brevi di pagina, anche con numeri romani, possono continuare una
  citazione quando contesto, profilo e relazione con la riga precedente convergono.
- Un marcatore rialzato o un richiamo indipendente della riga entrante prevalgono:
  una vera nuova nota non viene assorbita perché la precedente citazione è aperta.
- Il normale gate di prosecuzione continua a respingere titoli, didascalie,
  geometria incompatibile e inizi non risolti come contenuto interno.
- Un candidato grezzo successivo non certifica più da solo la fine. Il controllo
  richiede supporto editoriale del nuovo inizio e considera anche code brevi o
  rivendicate da concorrenti deboli, fino al successivo inizio supportato.

Nessuna eccezione per autori, numeri di nota, pagine o PDF. Nessun riordino
geometrico. Blocchi PDF, punteggiatura e numerazione sono evidenze contestuali,
non criteri individuali sufficienti. Le regole multipagina e i confini M24 non
sono stati sostituiti; i test ne verificano la conservazione.

Versioni esplicite:

- riconoscitore: `m25.2b.4a-editorial-delimitation-v1`;
- ammissibilità: `m25.2b.4a-conservative-v2`.

Gli schemi diagnostici 1/2 mantengono i campi pubblici precedenti. Cambiano fatti,
contenuti e versioni degli algoritmi, non la forma dei DTO.

## 5. Evidenze di incompletezza

Nuova evidenza: **`possible_editorial_tail_unresolved`**. Esprime la presenza
di testo compatibile successivo che non consente una delimitazione editoriale
affidabile. Non assegna automaticamente quel testo alla nota o al concorrente.

`bounded` mantiene il significato di delimitazione formalmente supportata, non
completezza certificata. Quando la precedente prova di confine era un candidato
debole, viene ritirata e la nota diventa `potentially_partial`. Inoltre, B1
aggiunge il veto **`editorial_completeness_unresolved`** anche se un caller fornisce
ancora `bounded` insieme alla nuova evidenza: il caso è verificato direttamente.

Le note escluse lasciano integralmente i propri intervalli nel residuo; le righe
degli altri candidati esclusi o non attribuite rimangono anch'esse contabilizzate.
Le sole evidenze non autorizzano promozioni o una correzione locale in DocumentIR.

| Documento | `potentially_partial` prima → dopo | Nuove occorrenze dell'evidenza |
| --- | ---: | ---: |
| development | 6 → 16 | 13 |
| historical | 2 → 6 | 5 |
| essays | 1 → 1 | 0 |
| technical | 3 → 4 | 2 |

Le occorrenze comprendono candidati già esclusi o già parziali: non equivalgono
al numero di ammissioni ritirate. Le nove revoche sono cinque in development e
quattro in historical, tutte esaminate visivamente come descritto sopra.

## 6. File modificati e diagnostica

Modifiche di produzione:

- `src/pdf_annotator/domain/note_content.py`: ruoli bibliografici, confini supportati e code dubbie.
- `src/pdf_annotator/domain/note_projection.py`: veto esplicito e versione della policy.
- `src/pdf_annotator/domain/note_evidence.py`: versione dell'algoritmo, senza nuovi campi DTO.

Nuovi file:

- `src/pdf_annotator/domain/note_boundary_diagnostics.py`: diagnostica per riga.
- `experiments/m25_note_boundaries.py`: strumento offline esplicito.
- `tests/m25_note_delimitation_fixtures.py`: fixture nativi sintetici.
- `tests/test_note_delimitation.py`: test di delimitazione e propagazione.
- `M25_2B_4A_REPORT.md`: questo report.

Aggiornati i quattro documenti normativi con lo scope e AT-NBOUND-01..06.
Preservati tutti gli altri file preesistenti, report, test e fixture B1/B2a/B2b/B3.
Nessuna modifica a `note_detection.py`, `note_links.py`, worker, ledger,
ricostruzione proiettata, adapter IR o pipeline ordinaria; il detector usa le
funzioni di delimitazione esistenti ora raffinate.

Comando diagnostico:

```powershell
.venv\Scripts\python.exe -m experiments.m25_note_boundaries INPUT.pdf OUTPUT.json --page 15 --page 16
```

Payload schema 1: testo/range di ogni riga, proprietari riconosciuti e ammessi,
prefissi grezzi, rivendicazioni concorrenti/irrisolte, font/corpo/baseline/bbox,
relazioni con predecessore/successore nativi, ruolo di continuazione e ragioni
di arresto/integrità. Non duplica i quads dei glifi e non viene generato dall'app.

Gli output `*.boundaries.before.json` ricostruiscono proprietari ed evidenze della
baseline con il detector precedente sigillato; i campi di analisi del supporto
sono esplicitamente valutati dal diagnostico corrente. I fatti storici e il
nuovo criterio di analisi non vengono confusi.

## 7. Test nuovi e regressioni

**47 nuovi test**, con 20 scenari: citazioni su più righe, iniziali puntate,
pagine romane, bibliografia finale, righe brevi interne e nuovi inizi autentici,
note consecutive, multipagina/rientro variato, elenchi, corpo piccolo simile,
concorrenti falsi, code incerte, documento senza note e numerazione ripetuta.
Coperti anche font/corsie differenti e bibliografie autonome.

I test verificano proprietà esclusive, range/testo nativo, reversibilità,
assenza di proprietà di nota ammessa sul corpo negativo, distinzione fra
`bounded` e incertezza editoriale, continuità/elenchi e passaggio completo a IR.
Il diagnostico ha controlli di determinismo, import puri, selezione pagine e CLI
con protezione dell'input. Nessuna nuova dipendenza.

Comando finale:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_note_delimitation.py tests/test_document_ir_projected.py tests/test_projected_reconstruction.py tests/test_normalization_ledger.py tests/test_structured_text.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py tests/test_note_projection.py tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py -q
```

Esito: **443 PASS in 33,09 s**, inclusi i 396 test pertinenti precedenti.
Full suite, build e release non eseguite, come richiesto. `git diff --check`
superato, con controllo separato anche dei file non tracciati.
AT-NBOUND-01..06: verificati nei fixture/campioni descritti, con limiti dichiarati.
Nessuna nuova mutazione PDF o dichiarazione di compatibilità Acrobat/InDesign.

## 8. Confronto prima/dopo sui PDF reali

Baseline acquisita prima di cambiare il codice: PDF verificati per hash, evidenze
native e contesti M24 sigillati, detector precedente riproducibile, proiezione,
corpo e IR. Il confronto dopo usa gli stessi DTO nativi completi, verificandone
gli hash e quelli dei PDF, senza riutilizzare le vecchie decisioni. La baseline
ordinaria è confrontata esattamente con quella B3 per tutti i cinque PDF.

| Documento | Pagine | Candidati prima → dopo | Ammessi | Esclusi | Caratteri di nota ammessa |
| --- | ---: | ---: | ---: | ---: | ---: |
| development | 264 | 171 → 169 | 140 → 135 | 31 → 34 | 40.595 → 39.592 |
| historical | 272 | 330 → 328 | 291 → 287 | 39 → 41 | 47.847 → 46.950 |
| essays | 252 | 60 → 60 | 53 → 53 | 7 → 7 | 2.633 → 2.633 |
| technical | 176 | 17 → 17 | 0 → 0 | 17 → 17 | 0 → 0 |
| prova.pdf | 12 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |

Quattro falsi inizi autonomi diventano contenuto della vera nota; non vengono
promossi o cancellati dal testo sorgente. Development acquista 290 caratteri di
contenuto corretto e ne restituisce 1.293 al residuo per cinque revoche;
historical acquista 157 caratteri e ne restituisce 1.054 per quattro revoche.
Il calo netto dei caratteri separati è quindi una scelta conservativa documentata.

I totali nativi restano 596.447 / 731.694 / 431.544 / 461.650 / 45.055.
Residui dopo: **556.855 / 684.744 / 428.911 / 461.650 / 45.055**.
Su tutte le 976 pagine: contabilità completa, reversibilità, zero sovrapposizioni
nota/corpo attribuite e zero errori formali nel ledger e nel nuovo IR.

Le **20 note della GT development restano complete e ammesse**, con gli stessi
locator delle righe effettive. Nessuna regressione di 53, 56, 74 e 150;
56/74/150 mantengono due segmenti sotto un unico oggetto logico. Il falso `a`
a p172 resta escluso. Le cinque note GT historical precedenti restano complete
e ammesse. Le quattro GT essays restano complete nei range annotati, con 58/59
ancora escluse secondo le evidenze disponibili.

Gli ID/range/stati/target diagnostici di tutti i richiami sono invariati sui
cinque PDF; cambia solo l'utilizzabilità verso note ritirate. Link utilizzabili
nel nuovo IR: development 140→135, historical 291→287, essays 53, technical 0.
L'audit degli undici richiami nei casi manuali sviluppo/controllo conferma range
e destinazioni, senza errori di target o offset; nessun link viene forzato.

## 9. Esiti dei casi negativi

Bibliografia autonoma essays p38, indice p249, matematica technical p49 e
formule/tabella p138: nessuna nota separata introdotta. In technical rimangono
17 candidati grezzi e 55 richiami irrisolti, senza link utilizzabili.

Nei fixture negativi, corpo piccolo, didascalie, font/corsie diverse e nuove note
autentiche non vengono inglobati nella nota precedente. I prefissi sospetti
possono restare ipotesi diagnostiche; l'assenza di un'ammissione è distinta
dall'assenza di candidati grezzi.

Tutti i nuovi intervalli realmente assegnati nel corpus, sei righe, sono stati
controllati visivamente. Non si estende questo risultato a testi non valutati
o alla correttezza di tutte le precedenti note ammesse.

## 10. Controlli riservati alla verifica conclusiva

Piano sigillato **prima delle modifiche**, SHA-256:
`59bd74ec90a938e790d25dd38394519f9a9142349bf999aec100dd3eb9fdcc16`.
Sviluppo: soltanto i due difetti noti e i fixture sintetici. Selezione conclusiva:
prime finestre anomale e primi positivi multiriga fuori dalle pagine già campionate,
più quattro pagine negative predefinite. Le regole sono state congelate prima
dell'ispezione/valutazione dei controlli e non modificate dopo gli esiti.

GT manuale riservata sigillata prima del confronto dopo, SHA-256:
`352d94a732cee1efdc68f1d9ad62aa91ca7e1c4318468597a3ed2ee476770780`.

| Documento | Controlli positivi riservati | Esito |
| --- | --- | --- |
| development | 90/p130, 94/p139, 78/p107 | 94/78 completi e invariati; 90 ancora incompleta, ora esclusa |
| historical | 20/p103, 13/p124, 16/p100 | tre complete e invariate; nessuna nota successiva assorbita |
| essays | 12/p15, 13/p15, 48/p34 | tre complete e invariate; numero romano e note brevi preservati |

Totale: **otto note complete preservate, una incompleta rilevata ed esclusa,
zero nuovi intervalli estranei nei nove controlli positivi**; quattro pagine
negative senza nuove note. Prima, l'unica incompleta del campione era ammessa.
Il campione non mostra un recupero aggiuntivo di quella coda normativa: mostra
il funzionamento del rifiuto conservativo senza penalizzare gli otto positivi.

Sono controlli riservati rispetto allo sviluppo di questa correzione, su documenti
già usati dal progetto: **non un corpus cieco indipendente né una misura di
accuratezza generale**. I due recuperi aggiuntivi e l'audit delle nove revoche
sono dichiarati separatamente come analisi post hoc.

## 11. Note autentiche ancora escluse

Essays 58 resta senza richiamo affidabile; 59 non ha delimitazione sufficientemente
supportata. I testi rimangono nel residuo e i loro richiami diagnostici non
diventano collegamenti a note separate inesistenti.

Restano le nove note ritirate descritte al §3, comprese code numeriche, normative,
parentetiche romane e liste alfabetiche. Il caso 90 è stato osservato nel campione
riservato e **non usato per aggiungere una regola a posteriori**. Anche gli altri
casi non giustificano nuove eccezioni per quei numeri, parole o pagine.

Restano inoltre esclusioni preesistenti per richiamo, provenienza, delimitazione
e identificazione: la correzione non recupera indiscriminatamente tutto il
testo vicino alle note e non presenta i residui come prosa certamente corretta.

## 12. Impatto su proiezione, M24 sperimentale e IR

Le modifiche di contenuto passano dagli adapter esistenti, senza riparazioni IR:

| Documento | Paragrafi sperimentali prima → dopo | Multipagina prima → dopo |
| --- | ---: | ---: |
| development | 1.602 → 1.600 | 109 → 108 |
| historical | 926 → 924 | 95 → 95 |
| essays | 1.454 → 1.454 | 86 → 86 |
| technical | 62 → 62 | 36 → 36 |
| prova.pdf | 105 → 105 | 4 → 4 |

La coda di nota 20 non viene più incorporata nel precedente paragrafo 78;
`p. XIII.` non forma più un paragrafo autonomo del corpo. Le altre differenze
derivano dai range recuperati o restituiti al residuo. I confini B2b e le regole
M24 non sono cambiati. In essays, technical e prova il corpo sperimentale è
esattamente identico alla baseline, non soltanto uguale nei conteggi.

Paragrafi, segmenti, link/backlink e provenienze sono validati fino a
`EditorialDocumentIR`. I locator nativi delle note rimaste sono conservati;
gli ID logici ordinali possono scalare quando scompaiono falsi inizi. Non erano
identità permanenti fra revisioni dell'algoritmo: binding/fingerprint vanno
ricostruiti, senza riutilizzare vecchi ID come equivalenze stabili.

Il percorso ordinario M24/DocumentIR e i batch coincidono esattamente con le
baseline sui cinque documenti. `prova.pdf` conserva 105 paragrafi, quattro
multipagina e batch **33/31/20/21**. Nessuna modifica funzionale a revisione
IA/multimodale, annotazioni, UI, IPC, worker o conversioni.

Riproducibilità e artefatti locali in `tmp/m25_2b4a/`: manifest/hashes baseline,
cache native sigillate, snapshot del detector precedente, GT aggiuntive e
riservate, diagnostiche prima/dopo per riga, assessment post hoc e audit dei
richiami. `validate_real.py` ricalcola entrambi i percorsi sui medesimi dati nativi;
`audit_changes.py` e `record_posthoc.py` conservano il controllo dei nuovi range.
Gli script di sigillatura non sovrascrivono le GT già create. Nessun PDF reale,
rendering, GT o diagnostica temporanea viene tracciato nel progetto.

## 13. Problemi residui per la fase successiva

- Le fusioni fra didascalie, titoli e residui restano invariate. In particolare
  essays 12–13 e 37–38 non sono stati corretti in questa fase.
- Restano separazioni conservative del corpo multipagina, incluse quelle già
  diagnosticate vicino alle note: il numero di paragrafi non misura la correttezza.
- Una coda non attribuita ma riconosciuta come dubbia resta nel residuo; può
  ancora interferire con la lettura del corpo. Questo non autorizza a rimuoverla
  senza evidenze o a inventare una destinazione editoriale.
- Le regole bibliografiche non coprono ogni abbreviazione, lingua, disposizione,
  font o citazione. `bounded`, `recognizable` e `admitted` restano ipotesi.
- Sono invariati i limiti Unicode/U+FFFD, geometrici e dell'ordine nativo.

Il miglioramento riduce le ammissioni editorialmente incomplete osservate,
conservando i positivi e senza nuove assegnazioni errate nei range controllati.
Non dimostra affidabilità universale e non rende il percorso pronto per DOCX
o attivazione applicativa. M25.2b.4b resta da definire e avviare separatamente
dopo la revisione di questo report; nessun intervento di paragrafazione è iniziato.
