# fuPDF — M26.5 Localizzazione deterministica delle correzioni testuali

## Consolidamento

M26.4b è nel commit locale `089c940`, figlio di `4871515`, sul branch
`codex/m25-2b1-note-projection`. I nove percorsi corrispondevano alla consegna
validata e l'indice era vuoto. I risultati precedenti sono stati usati per il
consolidamento. Fixture, proposte simulate, diagnostiche e rendering M26.5
sono sotto `tmp/m26_5/`.

## Contratto delle proposte

Una proposta contiene `id`, `action` e `reason`. `before` e `after`, quando
presenti, sono contesto testuale immediatamente adiacente. Le correzioni
usano testo Unicode semplice e possono riferirsi a `blocks` o `notes`.

| Azione | Campi aggiuntivi |
| --- | --- |
| `replace` | `original` e `replacement` obbligatori. |
| `delete` | `original` obbligatorio. |
| `insert` | `replacement` obbligatorio. Almeno un contesto, preferibilmente entrambi. Il contesto identifica un confine. |
| `comment` | `original` facoltativo. Il commento che riguarda tutto l'elemento usa la pagina pertinente quando è univoca. |

La CLI riceve le proposte in buste locali con `proposal_id`, `batch` e
`proposal`. Identità del documento, sessione, estrazione e batch sono
prelevate dal binding locale. Offset, pagine e coordinate non fanno parte
della proposta. L'azione o i campi incoerenti danno `invalid_proposal`.

## Ricerca e provenienza

1. Il processo standalone apre una sola istanza in sola lettura su byte
   immutabili. Verifica lo SHA-256 del PDF, rigenera i batch e confronta il
   manifest. La sessione valida il ledger e conserva la propria copia dei
   contenitori delle relazioni. Per ogni proposta controlla di nuovo il
   binding locale e confronta gli esatti byte del batch inviato.
2. Cerca nel solo elemento identificato. Controlla i contesti anche quando
   la citazione compare una sola volta. Le occorrenze multiple restano
   ambigue a meno di un contesto che ne lasci esattamente una. Se la ricerca
   esatta fallisce, può usare NFC ai soli confini dei cluster grafemici. La
   corrispondenza conserva l'intervallo originale del testo inviato.
3. Traduce l'intervallo nella sezione del ledger associata all'ID. Le
   relazioni esistenti devono riprodurre esattamente la citazione e
   conservare pagina, riga e sorgente. Gli intervalli copiati consecutivi
   della stessa riga possono essere riuniti. Gli spazi sintetici restano
   contesto senza quad. Un carattere U+FFFD nel target blocca quel target e
   lascia utilizzabile il resto dello stesso elemento.
4. L'owner riusa le righe M26.1 con geometria e acquisisce solo le righe
   mancanti dei target, verificando inventario RAWDICT e stringa nativa sulla
   pagina richiesta. Una cache locale limita le pagine RAWDICT a quattro e
   le righe verificate a 256. I quads sono in coordinate canoniche non
   ruotate. Lo spazio senza quad non riceve un rettangolo inventato. I
   cluster indivisibili e i caratteri visibili privi di geometria affidabile
   causano un rifiuto.

Per `insert`, i due lati devono indicare lo stesso confine nativo quando
entrambi sono presenti. Una riga, una pagina o un separatore sintetico che
li disgiunge rende il punto non applicabile. Su una stessa riga, due bordi
fisici che non concordano causano lo stesso rifiuto. I limiti del cluster e
l'affinità seguono il bordo del glifo, come nel Caret esistente.

La localizzazione locale conserva azione, identità, intervallo del batch,
range del ledger, intervalli nativi, pagine, quads o Caret, sostituzione e
motivazione. L'identità del target usa i range nativi e il binding del
documento. Lo stesso target di una nota ripetuta è riconoscibile tra batch.
Il confronto segnala duplicati, azioni diverse sullo stesso target,
sovrapposizioni e inserimenti concorrenti, senza sceglierne uno.

## Compatibilità con le annotazioni native

`applicable` indica una localizzazione compatibile con la forma geometrica
dei target esistenti. M26.6 potrà adattare una singola pagina ai DTO
`TextRangeTarget` e `TextInsertionTarget` e inviarli al servizio di comandi
M19. Replace usa un solo testo sostitutivo e il gruppo nativo previsto.
Delete usa il range di pagina. Insert usa un singolo Caret. Per un commento
senza citazione su una pagina univoca viene riutilizzato il posizionamento
M20. Il motivo accompagna la proposta locale per l'eventuale risposta
nativa collegata secondo M19.

Un target a cavallo fra pagine conserva gli intervalli e la geometria di
ogni pagina. Rimane `unsupported` per le operazioni native attuali. Anche
un intervallo che lascerebbe un carattere visibile escluso tra le sue
porzioni resta non applicabile. Un normale accapo o uno spazio contratto
può invece essere attraversato quando il range è verificato. Una futura
operazione multipagina richiederebbe un contratto esplicito per la semantica
editoriale e l'atomicità, con la relativa verifica di interoperabilità.
Il localizzatore offline non scrive annotazioni.

## Validazione e rendering

**AT-LOC-01–03 superati sui casi verificati.** Le 20 proposte reali simulate
sono state sigillate prima di implementare il localizzatore, dieci di
sviluppo e dieci riservate. Due prove supplementari hanno usato il residuo
incerto *historical* p. 217 e un quad deliberatamente omesso su *prova*.
I controlli automatici verificano pagina, intervalli, stringhe native e
parità esatta della geometria in modalità completa e selettiva. Le 22
proposte hanno avuto l'esito atteso su entrambe le modalità.

| Esito | Sviluppo | Controlli riservati | Supplemento |
| --- | ---: | ---: | ---: |
| Applicabile | 6 | 7 | 1 |
| Multipagina localizzato e geometricamente verificato | 2 | 0 | 0 |
| Ambiguità | 1 | 0 | 0 |
| Artefatto U+FFFD | 1 | 0 | 0 |
| Fuori batch o ID inesistente | 0 | 2 | 0 |
| Citazione assente | 0 | 1 | 0 |
| Geometria incompleta simulata | 0 | 0 | 1 |

La ricerca ha confermato 17 posizioni testuali, compresi i due multipagina,
il caso U+FFFD e il caso a geometria incompleta. Un altro caso usa il
fallback di pagina per un commento. Nei 15 target testuali con geometria
completa, la verifica visiva ha controllato l'aderenza ai glifi e, per il
Caret, il confine fra caratteri. Nel campione non ci sono posizioni
testuali errate, geometrie errate o target attesi applicabili persi.

Il controllo include la grafia `Vienna` (pp. 64–65), il composto autentico
`anglo-francesi`, la nota 74 su due pagine e un suo intervallo applicabile
su una sola pagina. La nota 59 di *essays* è ancora parziale e il
localizzatore usa il solo testo inviato. Sul paragrafo con U+FFFD viene
rifiutato il sostitutivo e resta applicabile la correzione della parola
vicina. Gli altri controlli includono una citazione NFC con accento
combinante all'origine, il titolo con spazi contratti, un frammento di
packing e un blocco `unknown`.

I manifest M26.4b sono stati riprodotti integralmente sui sette PDF, con
**232 batch, 525 note, 40 parziali, 515 richiami, 294 intervalli incerti e
1.141 U+FFFD**. La sostituzione della geometria selettiva con quella completa
lascia identici esiti, intervalli, quads e punti di inserimento.

I rendering disegnano quads azzurri e un segmento rosso per il Caret. Le
coordinate del PDF sono trasformate nello spazio del raster soltanto per
la diagnostica visiva. [Riferimento PyMuPDF](https://pymupdf.readthedocs.io/en/latest/grounding.html)

- `tmp/m26_5/two-lines-p064.png` — sostituzione su due righe.
- `tmp/m26_5/insert-p001.png` — Caret prima di «slacciarsi».
- `tmp/m26_5/note59-p037.png` — citazione nella porzione posseduta della nota parziale.
- `tmp/m26_5/vienna-p064.png` e `tmp/m26_5/vienna-p065.png` — porzioni di
  «Vienna» sulle due pagine, con lo stato nativo non applicabile.
- `tmp/m26_5/ufffd-rejected-p103.png` — PDF originale senza sovrapposizione.
  Il testo visibile è «È fondamentale», mentre la proposta su `E�` è stata
  respinta come artefatto di estrazione.

## Prestazioni e regressioni

Mediane in millisecondi dopo l'apertura e la validazione della sessione.
Ogni colonna considera i soli casi che hanno eseguito quella fase. La
ripetizione a cache calda comprende i casi con quads o Caret.

| Modalità | Validazione | Ricerca | Ledger | Geometria | Totale |
| --- | ---: | ---: | ---: | ---: | ---: |
| Selettiva, prima passata | 0,089 | 0,209 | 0,159 | 2,519 | 2,178 |
| Completa, prima passata | 0,062 | 0,194 | 0,142 | 0,553 | 1,102 |
| Selettiva, cache calda | 0,049 | 0,076 | 0,157 | 0,296 | 0,579 |

La prima passata ha richiesto RAWDICT su 7 pagine e prodotto quads per
12 righe mancanti. Ha riusato anche le geometrie delle righe già acquisite
in M26.1. La seconda passata ha registrato 23 hit di righe senza nuove
acquisizioni RAWDICT. La colonna completa parte da geometria acquisita
in anticipo e non include il suo costo di estrazione integrale.

```powershell
.\.venv\Scripts\python.exe -B -m tmp.m26_5.verify historical selective
.\.venv\Scripts\python.exe -B -m tmp.m26_5.verify historical full
.\.venv\Scripts\python.exe -B -m tmp.m26_5.compare
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_localization.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_5/pytest-core tests/test_editorial_localization.py tests/test_editorial_batches.py tests/m26_note_geometry_cases.py tests/test_normalization_ledger.py tests/test_projected_reconstruction.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_5/pytest-legacy-isolated tests/test_review_application.py -k 'offline_pipeline_worker_undo_redo_then_user_save or worker_rejects_changed_page_and_tampered_snapshot_evidence'
git diff --check
```

Sono passati **10 test mirati**, inclusi nei **154 test del gruppo PDF**.
I **2 controlli storici della GUI** sono passati in un processo pytest
separato. Nell'esecuzione iniziale accorpata i due controlli verificavano
l'assenza di PyMuPDF in un processo dove i test PDF l'avevano già importato.
La CLI è stata provata anche con una proposta di inserimento su *prova*.

Il comando di uso offline è `python -m experiments.m26_localize PDF MANIFEST
DIRECTORY_BATCH PROPOSTE RISULTATO`. Il file di risultato deve essere nuovo.
La suite completa e i gate manuali Acrobat/InDesign non sono stati
eseguiti. Le prove verificano localizzazione e geometria, non l'accettazione
editoriale di annotazioni Adobe. M26.5 resta nel working tree con indice
vuoto. M26.6 non è stata avviata.
