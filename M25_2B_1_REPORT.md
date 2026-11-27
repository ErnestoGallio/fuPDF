# M25.2b.1 — Proiezione non distruttiva delle note

Data: 26 novembre 2026. Branch: `codex/m25-2b1-note-projection`.
Base: `main` aggiornato e inizialmente pulito,
`1518c9df87bbec850ccc2c59a9acddb72ca9aa29`.

## Risultato e perimetro

Implementata una proiezione di dominio pura, verificabile e reversibile, sopra
le evidenze native M25.2a. Conserva il sorgente e distingue intervalli residui,
intervalli attribuiti alle note, richiami semantici e candidati irrisolti.
Non cambia il testo estratto o la pipeline applicativa.

**224 test mirati superati**, di cui 58 nuovi. Verificata la reversibilità anche
sui 63 fixture PDF esistenti e sui documenti reali già usati in M25.2a.2.
Nel documento di sviluppo: **140 candidati ammessi, 31 esclusi**, copertura esatta
dei **596.447 caratteri nativi** su 264 pagine. Il falso candidato `a` a pagina 172
è escluso. Nessun conflitto o fallimento formale nei campioni reali verificati.

Le 20 note della ground truth di sviluppo sono ammesse, comprese 53, 56 e 74,
senza modificare contenuto, paragrafi o segmenti. **Questo non dimostra affidabilità
universale né certifica come vere tutte le 140 attribuzioni.** Le altre pagine
non dispongono di ground truth completa. L'ammissione resta un'ipotesi revocabile.

Nessun commit, merge, push, build, release, full suite, OCR o chiamata IA.
Nessuna nuova dipendenza. M25.2b.2 e M25.2b.3 non avviate.

## Architettura implementata

`project_notes(pages, diagnostics)` riceve direttamente `PageEvidence` e
`NoteDiagnostics`, con i `Placement`, `NoteSegment`, candidati e richiami esistenti.
Non legge PDF e non importa Qt, PyMuPDF, DocumentIR, API o DOCX.

`NoteProjection` conserva per riferimento la tupla originale delle pagine e
la diagnostica ricevuta; ciascuna decisione conserva il `NoteCandidate` originale.
Non vengono ricalcolati etichette, contenuti, paragrafi o continuazioni M25.2a.
Il componente valuta ammissibilità e conflitti e costruisce una partizione
dei caratteri del sorgente. `validate_projection` verifica gli invarianti;
`reconstruct_native` ricompone le pagine dai frammenti posizionati.

Il nuovo programma offline è:

```powershell
.venv\Scripts\python.exe -m experiments.m25_note_projection INPUT.pdf OUTPUT.json
```

Le due CLI diagnostiche condividono `read_evidence`, estratta dalla CLI M25.2a
senza modificarne la logica. Riusa l'adapter worker preesistente e un solo PDF
in lettura sul thread principale del processo standalone. Protezioni per PDF
non supportati e alias input/output conservate; testati anche gli hardlink.
Non esistono un secondo estrattore, una nuova normalizzazione o chiamanti nell'app.

## Contratto delle due viste

| Vista/campo | Contratto |
| --- | --- |
| `original` | Pagine, testo Unicode, ordine nativo, righe, font/span, geometrie e separatori originali, senza modifiche |
| `evidence` | DTO M25.2a ricevuti, inclusi candidati esclusi e continuazioni irrisolte |
| `intervals` | Partizione ordinata per pagina e offset nativo; proprietario nota oppure `None` per residuo non classificato |
| `decisions` | Nota originale, ammissione, motivi, evidenze favorevoli/contrarie e richiami affidabili |
| `references` | Richiamo originale, validità del legame nativo, eventuale destinazione e sua ammissione; nessun testo aggiunto |
| `conflicts` | Tipo, candidati/richiami coinvolti e intervallo comune quando disponibile |

Il residuo **non viene classificato come prosa principale**: conserva anche
intestazioni, numeri di pagina, bibliografie, note escluse e altri elementi.
I richiami rimangono nel residuo e sono annotazioni semantiche su intervalli
già presenti, con `adds_text=false`. Non vengono contati una seconda volta.
Una nota esclusa può conservare un link riconoscibile: le due decisioni restano
indipendenti. Nessun campo di M24 o DocumentIR viene popolato automaticamente.

## Intervalli, provenienza e separatori

`NativeInterval(page, start, end)` usa indici di **code point Unicode** `[start,end)`
locali alla pagina fisica, prima di ogni trasformazione M24. Non sono byte UTF-8,
unità UTF-16, offset globali del documento o offset di paragrafi normalizzati.

Un'attribuzione ammessa possiede soltanto gli intervalli delle righe native
complete verificate. Etichetta iniziale, spazi iniziali/finali e spazi interni
contenuti nella riga seguono la nota. I caratteri esterni agli intervalli delle
righe, inclusi separatori LF/CRLF, righe vuote e gap, restano residui. Non si
estende automaticamente un intervallo fino alla riga successiva.

Ne consegue che una nota multiparagrafo o multipagina è normalmente composta da
più frammenti discontinui. Non viene generata una nuova stringa di nota mediante
concatenazione o normalizzazione. `NoteCandidate.original_text` resta il dato
diagnostico M25.2a preesistente, non una seconda attribuzione di caratteri.

Ogni frammento di nota porta l'indice del segmento originario: identità fisica
`(note.id, segment_index)`, relazione initial/continuation e pagina conservate.
`logical_id` è riutilizzato, non rigenerato. Queste identità valgono per
l'estrazione immutabile, non promettono stabilità fra revisioni diverse del PDF.

La provenienza è verificata contro il testo e le righe ricevute: pagina,
blocco/riga univoci, slice nativa uguale al testo della riga, intervallo locale,
posizione dell'etichetta e `Placement` coerente con le geometrie originali.
Una geometria parziale può restare parziale se il legame testuale è esatto;
non vengono inventati quad mancanti. Mapping irrisolto o incoerente impedisce
l'ammissione, senza reverse mapping da M24.

## Politica conservativa di ammissibilità

Politica versionata: `m25.2b.1-conservative-v1`. La decisione riguarda l'insieme
dei candidati e delle loro rivendicazioni, non soltanto due proprietà della nota.

Sono necessari congiuntamente:

1. Identificazione `recognizable`; integrità `bounded` e fatti espliciti di
   delimitazione/range nativi registrati.
2. Provenienza nativa esatta per contenuto ed etichetta, testo coerente, ordine
   nativo preservato e identità logica presente senza collisioni.
3. Segmenti che partizionano esattamente il contenuto, sulle pagine corrette;
   continuazioni su pagine consecutive con le evidenze fisiche M25.2a.1.
4. Inizio editoriale supportato indipendentemente. Per le note a piè di pagina:
   corpo ridotto, regione sotto il corpo nella corsia compatibile, etichetta
   rialzata/ridotta oppure separatore. Per note finali: sezione riconoscibile,
   provenienza della sezione e progressione delle etichette supportate.
5. Almeno un richiamo riconoscibile con link riconoscibile e unica destinazione,
   etichetta coerente con il testo nativo, boundary esatto, evidenza editoriale,
   posizione/ambito compatibili e backlinks reciproci. Più richiami alla stessa
   nota sono ammessi. Un richiamo correlato contraddittorio impedisce l'ammissione.
6. Assenza di evidenze negative non risolte e conflitti. Citazioni bibliografiche
   ed elenchi richiedono le corroborazioni editoriali già prodotte da M25.2a.2;
   formule, listing, piè di pagina ripetuti, bibliografie autonome e ownership
   irrisolta non vengono ignorati.

Le etichette usano la stessa convenzione di confronto del riconoscitore
(inclusi apici Unicode); ciò non normalizza il sorgente o il testo M24.
Le evidenze originali e quelle inizialmente contrarie restano ispezionabili.

Le rivendicazioni sovrapposte di **tutti** i candidati, anche già esclusi o ambigui,
bloccano tutti i proprietari coinvolti. Anche una rivendicazione di continuazione
irrisolta o l'intersezione con un richiamo impedisce l'attribuzione. Nessuna
scelta del primo candidato e nessuna risoluzione per vicinanza o confidence.
Decisioni e conflitti sono canonici rispetto agli ID/locator, indipendenti
dall'ordine d'ingresso dei candidati e dei richiami.

L'esclusione produce `unresolved` con motivi espliciti e lascia tutti i caratteri
nel residuo. Una collisione di ID o pagine duplicate/non ordinate rende invece
invalido l'input: errore esplicito, senza scegliere o ricostruire identità.

## Garanzie di reversibilità e rilevazione degli errori

Per ogni pagina il validatore controlla intervalli non vuoti, indici interi
validi, ordine, adiacenza della partizione, assenza di buchi/sovrapposizioni e
limiti rispetto alla lunghezza originale. Controlla inoltre proprietari ammessi,
segmenti, preservazione dei candidati/richiami e permanenza dei marker nel residuo.

La concatenazione delle slice ordinate deve essere **identica carattere per
carattere** alla pagina originale; le lunghezze residuo + note devono coincidere
con quella originaria. Ogni pagina ha statistiche di copertura e SHA-256 della
stringa nativa codificata UTF-8. Tale hash non è l'hash binario del PDF.
U+FFFD, accenti combinanti, caratteri astrali, spazi e ritorni a capo restano esatti.

I test alterano deliberatamente buchi, sovrapposizioni, ordine, proprietari,
segmenti, pagine, metadati mancanti e versioni. Il validatore e il serializer
sollevano errori; non riparano né emettono una diagnostica dichiarata integra.
Gli input con provenienza candidata insufficiente producono invece esclusioni
ispezionabili, con la pagina interamente contabilizzata nel residuo.

## Diagnostica JSON: contratto versione 1

Identificatore `kind=native-note-projection`, `schema_version=1`, politica
versionata e contratto esplicito di sorgente, offset, separatori e geometria.
È un formato **distinto** dagli schemi 1 e 2 della diagnostica M25.2a, preservati.

`source.pages` contiene il testo nativo una sola volta, con righe/provenienza e
geometrie disponibili. Gli altri campi contengono locator/intervalli, non copie
complete delle stringhe attribuite. Dati di layout o candidati che non possono
essere ricondotti coerentemente alla sorgente vengono conservati esplicitamente
come dati non verificati, comprese geometrie contraddittorie, senza sostituirli
con valori inferiti. Le sezioni e le continuazioni originarie restano esposte.

`structured` contiene la partizione, le decisioni per nota, i richiami, le
sezioni e i conflitti. `coverage` verifica ogni pagina; `statistics` separa
candidati, ammessi/esclusi e caratteri nativi/residui/nota. `integrity_failures=0`
significa che i controlli formali della partizione sono passati, non che tutti
i candidati siano autentici o completi. Un errore formale interrompe l'operazione.

La ricostruzione è possibile anche dal solo JSON, ordinando i frammenti e
applicando i loro range a `source.pages[].native_text`; questo percorso è testato.
Il testo dei richiami è già incluso nelle slice residue e non va aggiunto.

## Validazione reale e conteggi

Riutilizzate le ground truth già sigillate e i documenti locali originali:
nessun PDF incorporato nel repository, modificato o annotato. Nessuna ground
truth corretta. Confermati gli hash dei quattro PDF e delle **sette ground truth**.
Riutilizzate le decisioni visive e i render della precedente validazione; questa
fase verifica proprietà native, non modifica l'aspetto delle pagine.

| Documento e pagine verificate | Candidati | Ammessi | Esclusi | Caratteri nativi | Residuo | Nota |
| --- | --- | --- | --- | --- | --- | --- |
| `prova con note.pdf`, tutte le 264 | 171 | 140 | 31 | 596.447 | 555.852 | 40.595 |
| historical, 1/17/37/61/269 | 5 | 5 | 0 | 10.225 | 9.456 | 769 |
| essays, 1/17/19/37/38/249 | 4 | 2 | 2 | 10.289 | 10.145 | 144 |
| technical, 49/100/138/139 | 0 | 0 | 0 | 10.413 | 10.413 | 0 |

Per tutti: copertura/ricostruzione esatta, **zero conflitti osservati e zero
fallimenti formali**. Conflitti artificiali sono invece presenti e correttamente
bloccati nei test sintetici. Copertine, pagine bianche, indici, bibliografia e
formule restano disponibili nel residuo; il documento tecnico non acquisisce note.
I falsi marker matematici del riconoscitore restano ambigui/irrisolti e non
duplicano contenuto né determinano ammissioni.

Questi documenti erano già impiegati nelle validazioni precedenti: sono qui
**controlli di regressione reale**, non un nuovo campione cieco per stimare
l'affidabilità generale della politica. La politica non è stata adattata per
far ammettere i due casi autentici esclusi nell'impaginazione con figura.

Nel campione di sviluppo di 18 pagine: 20/20 note ammesse con gli stessi range
delle 101 righe annotate, tutti i richiami conservati come riferimenti residui.
Nota 53: continuazione con iniziale di autore conservata. Nota 56: segmenti
30–31; nota 74: segmenti 101–102, elenco interno e paragrafi preservati.
Resta ammessa anche la continuazione 150, pagine 224–225, già presente in M25.2a.1.

### Falso candidato della pagina 172

Il candidato `a` resta `recognizable` nel riconoscitore e `potentially_partial`
per integrità. **Non è ammesso**; tutto il suo testo resta residuo. Motivi:

- `content_not_bounded`;
- `delimitation_evidence_missing`;
- `independent_editorial_start_not_supported`;
- `reliable_reference_missing`.

Nessuna eccezione per pagina, lettera, autore o PDF. Il rifiuto combina condizioni
generali e non cambia lo stato originale del candidato.

### Note autentiche lasciate nel residuo

Nel volume essays, pagina 37, la nota 58 è `bounded` ma priva di un link
riconoscibile: il richiamo si trova nel testo stretto accanto alla figura e la
corsia della nota non coincide. La nota 59 ha link riconoscibile ma integrità
`undetermined`: il contenuto completo secondo la ground truth non viene comunque
promosso a delimitazione certa dalla proiezione. Entrambe restano interamente
residue, con motivazioni; le note 20 e 24 sono ammesse.

Nel volume di sviluppo tutti gli otto candidati `potentially_partial` o
`undetermined` restano esclusi. I 31 rifiuti possono avere motivi multipli:
26 senza richiamo affidabile, 19 con identificazione non riconoscibile, 15 senza
inizio editoriale indipendente, 14 con conflitto elenco non risolto, 8 con
conflitto bibliografico, 8 senza contenuto bounded/delimitazione e un caso con
richiamo correlato non affidabile. Le categorie non vanno sommate come note distinte.

## Test, fixture e preservazione

Nuovo generatore puro di 17 casi: nota semplice, più note, multiparagrafo,
due/tre pagine, continuazione prima di nuova nota, richiami multipli, ambigua,
parziale, senza link, sovrapposizione, provenienza mancante, segmenti incoerenti,
nessuna nota, candidati riordinati, Unicode e CRLF/spazi.
Non richiede PDF o dipendenze esterne. I test aggiungono corruzioni controllate,
input vuoti, cambi di metadati/versione e combinazioni di evidenze insufficienti.

Verificati inoltre tutti i **63 fixture PDF preesistenti**: 29 M25.2a, 16
M25.2a.1 e 18 M25.2a.2. Per ognuno: ricostruzione nativa esatta, sorgente PDF
immutato e diagnostica riconoscitore immutata prima/dopo la proiezione.
I 45 fixture precedenti sono quindi inclusi, insieme ai test comportamentali
originari. Anche l'intera diagnostica di sviluppo M25.2a.2 coincide testualmente
con il file precedente, prima della proiezione.

Tutti i moduli `src` preesistenti sono confrontati con i blob Git di `main`:
**invariati**, inclusi riconoscitore, adapter PDF, M24, DocumentIR e revisione
multimodale. Le ricerche dei chiamanti confermano che la proiezione è importata
soltanto dalla nuova CLI, dal serializer e dai test. Nessuna attivazione nell'app.

Comandi dalla directory `C:/Users/matte/Desktop/fuPDF`:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_note_projection.py tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py tests/test_document_ir.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py -q
# 224 passed in 16.78s

.venv\Scripts\python.exe -m tmp.m25_2b1.validate_real > tmp/m25_2b1/validation.log
# exit 0: quattro documenti, sorgenti e sette GT invariati, copertura esatta

git diff --check
# PASS; verificati separatamente anche i file nuovi non tracciati
```

I test includono CLI, alias input/output, schema projection 1, schemi note 1/2,
conservazione di annotazioni/oggetti PDF nei fixture esistenti e assenza di
import PDF/Qt/DOCX nel dominio. Nessuna nuova dichiarazione di compatibilità
Adobe; gate manuali Acrobat/InDesign non eseguiti, fuori da questo intervento.

## File modificati e artefatti locali

| File | Scopo |
| --- | --- |
| [note_projection.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/note_projection.py) | DTO delle viste, politica, conflitti, partizione e controlli formali |
| [note_projection_json.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/note_projection_json.py) | Diagnostica separata schema 1, source/locator/statistiche |
| [m25_note_projection.py](C:/Users/matte/Desktop/fuPDF/experiments/m25_note_projection.py) | CLI offline della proiezione |
| [m25_note_detection.py](C:/Users/matte/Desktop/fuPDF/experiments/m25_note_detection.py) | Estrazione della funzione di lettura condivisa, comportamento invariato |
| [m25_note_projection_fixtures.py](C:/Users/matte/Desktop/fuPDF/tests/m25_note_projection_fixtures.py) | Nuovi fixture puri |
| [test_note_projection.py](C:/Users/matte/Desktop/fuPDF/tests/test_note_projection.py) | 58 test, inclusi integrazione sui 63 PDF e corruzione formale |
| [PROJECT_SPEC.md](C:/Users/matte/Desktop/fuPDF/PROJECT_SPEC.md), [ARCHITECTURE.md](C:/Users/matte/Desktop/fuPDF/ARCHITECTURE.md) | Perimetro esplicito, contratti e vincoli |
| [ACCEPTANCE_TESTS.md](C:/Users/matte/Desktop/fuPDF/ACCEPTANCE_TESTS.md), [ROADMAP.md](C:/Users/matte/Desktop/fuPDF/ROADMAP.md) | AT-NPROJ-01..06 e milestone corrente |
| [M25_2B_1_REPORT.md](C:/Users/matte/Desktop/fuPDF/M25_2B_1_REPORT.md) | Questo report |

Artefatti esclusivamente locali sotto `C:/Users/matte/Desktop/fuPDF/tmp/m25_2b1/`:
quattro `*.projection.json`, `validation.json`, `validation.log`, script di
validazione e `policy_freeze.json`. I percorsi reali dei PDF e le ground truth
restano quelli registrati in M25.2a.2; nessuna copia dei PDF nel repository.

Il JSON completo conserva tutte le geometrie native ed è voluminoso: circa
286 MB per le 264 pagine, circa 5 MB per ciascuno degli altri campioni. È un
artefatto diagnostico offline, non un payload dell'app o della revisione IA.
La CLI serializza in streaming senza creare una seconda stringa JSON completa,
ma conserva in memoria le evidenze come la precedente CLI diagnostica.

## Limiti strutturali

La reversibilità dimostra conservazione del contenuto, non correttezza editoriale
delle attribuzioni. `recognizable`, `bounded` e anche `admitted` restano ipotesi.
Un falso candidato dotato di tutti gli indizi richiesti potrebbe ancora essere
ammesso: nessuna garanzia universale è ricavabile dai campioni noti.

La politica è deliberatamente restrittiva per note senza richiamo, link ambigui,
mapping mancante, note finali senza sezione corroborata, delimitazioni incerte
o segmenti non conformi all'attuale contratto M25.2a. Può lasciare note autentiche
nel residuo. Non ripara U+FFFD, quad assenti o geometrie parziali; conserva queste
condizioni. Scansioni senza testo nativo rimangono fuori ambito, senza OCR.

Il controllo degli ID è interno all'estrazione immutabile; non è una gestione
di revisioni del documento. Non c'è un reader pubblico del JSON che popoli
DocumentIR: il formato è ispezionabile e auto-contenuto, con ricostruzione dai
range testata. La partizione residua non va concatenata e inviata alla revisione
come se fosse già il nuovo corpo M24.

## Contratto proposto per M25.2b.2 — non implementato

La proiezione dovrà avvenire **prima** della normalizzazione. L'eventuale futura
trasformazione dovrà conservare sia questi intervalli nativi sia un ledger
prodotto nel punto effettivo in cui M24 cambia il testo, senza dedurlo a posteriori
per ricerca di stringhe o riallineamento approssimativo.

Ogni operazione dovrà dichiarare contratto sorgente/destinazione, intervalli
nativi di input e range di output normalizzato. Sono necessarie relazioni
uno-a-molti e molti-a-uno: dehyphenation, spazi eliminati/accorpati, LF preservati
o appiattiti e caratteri sintetici. Le rimozioni richiedono tracce senza output;
le inserzioni sintetiche tracce senza input testuale, con boundary esplicito.
Nessuna bijezione fittizia fra singoli caratteri.

I frammenti devono mantenere pagina, proprietario, segmento e locator della riga;
i paragrafi futuri dovranno conservare la relazione fra porzioni normalizzate,
intervalli nativi ed eventuali confini introdotti dalle esclusioni. Non basta
normalizzare ciascun frammento residuo separatamente: cambierebbe il contesto
dei confini e potrebbe alterare il comportamento M24. La politica dei separatori
residui dovrà essere gestita e registrata esplicitamente in quella fase.

I range M24.2/DocumentIR esistenti continuano a indicizzare esclusivamente le
stringhe normalizzate del loro contratto. Gli indici di questa proiezione non
possono essere applicati direttamente a quelle stringhe. Eventuali adapter,
integrazione dei paragrafi o popolazione IR richiederanno un nuovo incarico.

## Accettazione

AT-NPROJ-01..06: **PASS nel perimetro verificato**. Regressioni AT-NOTE,
AT-NCONT, AT-NLINK, M24 e AT-IR: test mirati PASS. PDF e sette ground truth
preservati. Nessuna modifica funzionale a M24, DocumentIR, annotazioni o pipeline
multimodale/IA; nessuna attivazione automatica, ledger o conversione DOCX.
Branch lasciato non consolidato, con tutte le modifiche disponibili per revisione.
