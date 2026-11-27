# M25.2b.2a — Normalization ledger e provenienza M24

Data: 26 novembre 2026. Branch mantenuto: `codex/m25-2b1-note-projection`.
HEAD invariato: `1518c9df87bbec850ccc2c59a9acddb72ca9aa29`.
Modifiche M25.2b.1 non consolidate preservate.

## Risultato

Implementato un ledger opzionale che registra le trasformazioni **nei punti
in cui M24 le esegue**, fino ai paragrafi M24.2. Nessun riallineamento di stringhe,
`difflib`, ricerca di sottostringhe o secondo algoritmo di normalizzazione.
Disattivato per default; nessun chiamante applicativo lo abilita automaticamente.

**283 test mirati superati**, inclusi 45 nuovi test del ledger e regressioni
M24, worker, DocumentIR e M25.2b.1. Su quattro campioni, per **83 pagine**, output
standard e tracciato coincidono con la baseline precedente alle modifiche:
testi, struttura, ID, offset, paragrafi multipagina, batch e diagnostica IR.
Passano inoltre **1.200 casi differenziali deterministici** contro il normalizzatore
precedente congelato, sia con ledger acceso sia spento.

`prova.pdf` conferma **105 paragrafi, quattro multipagina, batch 33/31/20/21**.
La provenienza nativa dei contributi testuali è verificata sulle slice effettive,
non sulla sola uguaglianza delle stringhe finali. Gli inserti sintetici non
ricevono un carattere nativo inventato.

Nessuna esclusione di note, modifica della politica M25.2b.1, popolazione delle
note in DocumentIR, modifica IA/multimodale/UI o annotazione PDF. Nessuna nuova
dipendenza, chiamata IA/OCR, conversione DOCX, full suite, build, release, commit,
merge o push. **M25.2b.2b e M25.2b.3 non avviate.**

## Analisi del flusso e delle trasformazioni esistenti

Il percorso effettivo è:

1. `worker.structured_text.extract_page` usa il `TextPage` content-only esistente
   con `EXTRACTION_FLAGS`, estrazione nativa `sort=False` e classificazione delle
   interruzioni tramite `text_break_offsets`.
2. `domain.structured_text.normalize_page_text` produce il `PageText` M24.1d.
3. `domain.text_batching.reconstruct_paragraphs` usa quei testi normalizzati per
   produrre i veri `Paragraph`, `Portion`, separatori sintetici e omissioni M24.2.
4. `build_batches` raggruppa gli stessi paragrafi senza modificarne il testo.
   L'adapter DocumentIR riusa la stessa ricostruzione, senza popolare note o
   inferire provenienza nativa.

La revisione IA multimodale conserva il proprio percorso di preparazione PDF:
questo intervento non la collega ai nuovi ledger o ai batch testuali offline.

| Trasformazione realmente presente | Registrazione |
| --- | --- |
| Contenuto interno delle righe, inclusi spazi multipli | Copia esatta: non esiste una riduzione generale degli spazi interni |
| Spazi ASCII finali prima di una normale interruzione di riga | Eliminazione esplicita, seguita dalla gestione del separatore |
| Interruzioni non confermate, incluse CRLF e gli altri separatori già riconosciuti | Eliminazione dell'interruzione e inserimento di uno spazio sintetico contestualizzato |
| LF confermato come confine di paragrafo | Copia del LF, rimozione degli spazi/tab adiacenti già prevista da M24 |
| Sillabazione alfabetica a fine riga | Copia dei frammenti; eliminazione di trattino, interruzione e spazi/tab consumati dalla regola corrente |
| Pulizia dei bordi dei paragrafi dopo l'unione delle righe | Copie ed eliminazioni in uno stadio successivo, riferito al risultato dello stadio precedente |
| Pagina normalizzata contenente soltanto whitespace | Riduzione a stringa vuota, registrata come eliminazione di normalizzazione |
| Continuazione M24.2 fra porzioni di pagine diverse | Copie delle porzioni; spazio sintetico soltanto quando nessun bordo è whitespace |
| LF che delimita un paragrafo M24.2 | Esclusione strutturale, distinta dalle cancellazioni di normalizzazione |
| Paragrafo composto soltanto da whitespace | Esclusione di ricostruzione, mantenendo le porzioni omesse originarie |
| Batching | Nessuna trasformazione: riferimento ai medesimi oggetti `Paragraph` |

Le regole sui composti a fine riga, sulla spaziatura espressiva e sui confini
incerti rimangono quelle precedenti. La classificazione geometrica non riordina
il testo e non viene riscritta; il ledger registra le decisioni testuali risultanti.

## Baseline precedente alle modifiche

Baseline prodotta prima di intervenire sui moduli M24, con gli entry point
preesistenti. Conservati per ciascun campione: pagine, ricostruzione completa,
batch e diagnostica DocumentIR. File JSON sigillati con SHA-256 e hash binari dei
PDF. Salvati anche gli input nativi, i break confermati/protetti e i quattro
moduli M24 precedenti; questi ultimi coincidono con il contenuto di `main` alla
base indicata. I file congelati non vengono sovrascritti dagli script successivi.

Artefatti locali sotto `C:/Users/matte/Desktop/fuPDF/tmp/m25_2b2a/`:

- `baseline_manifest.json`, `baseline_context.json`, `baseline-*.json`;
- `native_inputs.json` e quattro `*_before.py`;
- `after_validation.json`, `after_validation.log`, `compatibility_performance.json`;
- riepiloghi `*.ledger-summary.json`, script di verifica e `final_code_hashes.json`.

Sono esclusi da Git; nessun PDF reale è stato copiato nel repository. Il fixture
sintetico è generato localmente dal generatore M24 preesistente. Il confronto
prima/dopo usa lo stesso contratto JSON, senza confondere tuple Python con le
liste della serializzazione e senza confronti approssimativi.

## Architettura e modello del ledger

`NormalizationLedger` appartiene a una singola estrazione/ricostruzione del
chiamante; non esiste stato globale, servizio in background o nuovo comando IPC.
Le strutture di registrazione sono esterne ai DTO pubblici M24.

| Modello | Significato |
| --- | --- |
| `NativeTextSource` | Testo nativo autorevole per pagina, contratto nominato e metadati blocco/riga disponibili |
| `NativePiece` / `NativeRange` | Binding di un intervallo di input al relativo intervallo nativo, con pagina/blocco/riga dove noti |
| `LedgerUnit` | Unità nominata: input, buffer intermedio, pagina normalizzata, candidato paragrafo o paragrafo effettivo; lunghezza e hash |
| `TextRange` | Intervallo `[start,end)` nell'unità nominata, non implicitamente nel PDF |
| `LedgerStage` | Fase, unità di input e di output; definisce il dominio della copertura |
| `LedgerOperation` | Tipo, modalità, input, output, eventuale testo generato e contesto d'inserimento |
| `Contribution` | Provenienza composta di una porzione di output, con intervalli nativi, dipendenze sintetiche, contesto e motivi di incertezza |

Modalità:

- `copy`: corrispondenza esatta fra un intervallo di input e uno di output;
- `replace`: relazione generale tra intervalli, senza falsa corrispondenza
  carattere-per-carattere; supporta cardinalità diverse e input discontinui;
- `delete`: input presente, output vuoto nel boundary registrato;
- `insert`: output sintetico, nessun carattere sorgente, contesto esplicito;
- `exclude`: porzione elaborata ma esclusa dalla selezione strutturale, non
  cancellata dalla normalizzazione.

Il modello supporta uno-a-uno, uno-a-molti, molti-a-uno e molti-a-molti. Le
sostituzioni generali sono verificate con fixture dedicati; **non introducono
nuove regole M24**. Le trasformazioni concrete di M24 sono registrate con copie,
eliminazioni, inserti e selezioni espliciti.

Per esempio, `ab- \n cd-\nef` produce `abcdef`. I contributi nativi sono
`[0,2)`, `[6,8)` e `[10,12)`; i caratteri intermedi consumati restano documentati
nelle operazioni di eliminazione. Dopo la pulizia dei bordi e la ricostruzione
dei paragrafi, tali contributi continuano a riferirsi alle medesime posizioni.

## Contratto Unicode e binding nativo

Tutti gli intervalli usano **code point Unicode Python**, non byte UTF-8, unità
UTF-16 o coordinate geometriche. L'hash UTF-8 identifica il contenuto dell'unità;
non cambia l'unità di misura degli offset.

Sono domini distinti:

- testo nativo content-only prima della normalizzazione;
- buffer intermedi del normalizzatore;
- testo normalizzato locale alla pagina M24;
- testo del paragrafo M24.2.

I `SourceRange` e `Portion` preesistenti continuano a indicizzare il testo
normalizzato, esattamente come prima. Il nuovo ledger collega quelle unità ai
range nativi; non ne reinterpreta gli interi come offset PDF.

Nel percorso tracciato il worker confronta esplicitamente il testo M24 con
`TextPage.extractText(sort=False)`, il contratto testuale usato da M25.2b.1.
Il traversamento DICT già necessario al classificatore raccoglie opzionalmente
gli identificativi reali di blocco/riga e gli offset; vengono conservati soltanto
quando la concatenazione coincide esattamente con la sorgente nativa.

La documentazione ufficiale descrive `Page.get_text("text")` come wrapper dei
metodi `TextPage` e chiarisce il riuso del `TextPage` fornito. Questa informazione
è accompagnata, non sostituita, dai controlli di uguaglianza sul runtime:
[Page.get_text](https://pymupdf.readthedocs.io/en/latest/page.html#Page.get_text),
[TextPage.extractText](https://pymupdf.readthedocs.io/en/latest/textpage.html#TextPage.extractText).

Verificata anche la coincidenza con l'adapter M25 esistente sulle 83 pagine dei
campioni: testo e intervalli di blocco/riga. Nessuna equivalenza è presunta
soltanto perché entrambe le estrazioni usano PyMuPDF.

Fallback espliciti, coperti da test:

- Testi dei due contratti nativi diversi: `native_text_contract_mismatch`,
  senza range nativi inventati; il testo M24 rimane invariato.
- Testo nativo noto ma binding del layout incoerente: offset di pagina conservati,
  blocco/riga sconosciuti e `native_line_binding_unavailable`.
- Vecchio JSON M24 senza storia: `normalized_json_has_no_native_ledger`.
  Nessun tentativo di ricostruire la provenienza cercando stringhe nel PDF.

Accenti combinanti, astrali e U+FFFD sono conservati. Non vengono riparati
difetti Unicode o geometrie; il ledger non estrae nuove geometrie né annotazioni.

## Composizione e provenienza dei paragrafi

Gli stadi si collegano mediante unità nominate: un'operazione successiva
referenzia il risultato reale dello stadio precedente, non una nuova sorgente
nativa. Le eliminazioni precedenti rimangono nel grafo, anche quando non
contribuiscono più a un intervallo di output.

`native_origins` compone gli offset delle copie. Per una relazione generale
non biunivoca, una porzione di output mantiene tutti gli input che la sostengono,
senza suddividerli arbitrariamente in coppie di caratteri. Le dipendenze
discontinue e i contributi con origine sconosciuta restano distinti.

Uno spazio sintetico di unione delle righe non eredita il carattere LF come
se fosse una copia: ha input testuale vuoto e contesto sul confine consumato.
Lo spazio M24.2 fra pagine ha la posizione nel paragrafo e i boundary delle due
unità di pagina. Un boundary normalizzato non viene forzato su un singolo
carattere nativo quando le trasformazioni precedenti non lo permettono.

`ledger.paragraph_units` associa gli ID dei veri paragrafi M24.2 alle rispettive
unità. I batch mantengono i medesimi `Paragraph`; non duplicano ledger o testo.
DocumentIR rimane invariato: l'eventuale ledger esterno non viene inserito
automaticamente nei suoi campi di provenienza o nelle note.

## Attivazione opzionale

Solo un chiamante esplicito nel processo proprietario del PDF, o uno strumento
offline, può passare il ledger:

```python
ledger = NormalizationLedger()
pages = tuple(extract_page(document, i, ledger=ledger)
              for i in range(document.page_count))
result = reconstruct_paragraphs(pages, ledger=ledger)
batches = build_batches(result.paragraphs)
expected = {ledger.page_units[p.page]: p.text for p in ordinary_pages}
expected.update({ledger.paragraph_units[p.id]: p.text
                 for p in ordinary_result.paragraphs})
validate_ledger(ledger, expected=expected)
```

`ordinary_pages` e `ordinary_result` provengono dal percorso standard o da una
baseline autorevole. Il confronto non richiede una seconda implementazione
delle regole. Senza `expected`, il validatore verifica integrità e composizione
del grafo, ma non dichiara di aver confrontato un risultato M24 standard esterno.

Le chiamate preesistenti omettono gli argomenti opzionali e conservano i contratti
di ritorno. Nessun campo aggiunto a `PageText`, `Paragraph`, `Portion`,
`Reconstruction`, `TextBatch` o ai JSON dell'estrazione/revisione.

## Validazione formale e dominio di copertura

Il validatore controlla:

1. Tipi/limiti degli intervalli, identità delle unità e binding nativo esatto;
2. input/output dichiarati degli stadi e composizione senza cicli o unità mancanti;
3. copertura completa ed esclusiva di ogni **unità elaborata dallo stadio**;
4. ordine dei contributi M24 e dei boundary delle eliminazioni;
5. copie esatte, testo generato esplicito e semantica di inserti/eliminazioni/esclusioni;
6. replay, lunghezze/hash e confronto con gli output standard forniti;
7. identità di pagine e paragrafi tracciati.

Non pretende una bijezione fra caratteri nativi e normalizzati. I contesti degli
inserti non consumano o duplicano input. Un errore produce un'eccezione esplicita,
senza riallineare, estendere o correggere gli intervalli.

La copertura non riguarda l'intero PDF: immagini, commenti, testo non estratto e
altri contenuti fuori dall'input M24 non diventano cancellazioni del ledger.
Il modello ammette sorgenti registrate più ampie delle unità effettivamente
elaborate; un test verifica frammenti nativi discontinui senza dichiarare
eliminati i caratteri che non sono mai entrati nell'unità di input.

I LF strutturali e i paragrafi whitespace omessi da M24.2 sono `exclude`;
la riduzione di una pagina whitespace a stringa vuota è invece `delete` perché
avviene realmente nella normalizzazione. Questa distinzione resta ispezionabile.

## Regressioni reali e confronto prima/dopo

| Campione | Pagine | Paragrafi | Multipagina | Batch, numero di paragrafi | Baseline = spento = acceso |
| --- | --- | --- | --- | --- | --- |
| `prova.pdf` | 12 | 105 | 4 | 33 / 31 / 20 / 21 | PASS |
| Fixture M24 preesistente | 8 | 1 | 1 | 1 | PASS |
| `0000.000_000_SezA_UDA1.pdf` | 19 | 36 | 12 | 11 / 14 / 9 / 1 / 1 | PASS |
| `Due Ragni in un Boccale.pdf` | 44 | 20 | 13 | 3 / 2 / 1 / 1 / 1 / 2 / 1 / 2 / 2 / 2 / 1 / 1 / 1 | PASS |

I valori storici 105/4/33-31-20-21 si applicano soltanto a `prova.pdf` e non sono
imposti agli altri campioni. In quel PDF i quattro paragrafi multipagina sono
gli ID 28 (2–3), 67 (6–7), 74 (7–8), 88 (9–10): provenienza composta fino alle
pagine native verificata. L'hash binario del sorgente resta
`ec171c5d08a966bfabffe6545e3e9c360479dcca7666b1f0643db44eb8f1b166`.

Per **ogni** contributo non sintetico nei paragrafi dei quattro campioni è
verificata l'uguaglianza fra la slice nativa indicata e la slice di output;
per i contributi sintetici sono verificati assenza di un carattere nativo e
presenza del contesto. Controllate lunghezze, intervalli, ID e output IR, non
soltanto il testo concatenato. File PDF e baseline sigillate restano invariati.

M25.2b.1: policy, serializer, CLI, generatori/test e report precedenti conservano
i loro hash. Anche i due moduli DocumentIR sono invariati. I test della proiezione
includono i 63 fixture PDF esistenti; nessuna esclusione è stata applicata a M24.

## Prestazioni e memoria

Sei misure alternate per modalità sul medesimo PDF aperto, mediana di estrazione
più ricostruzione M24. Memoria Python tramite `tracemalloc`, misurata separatamente
dal tempo. Il replay formale e le interrogazioni di provenienza sono controlli
espliciti, non inclusi nel tempo di registrazione. Non sono misure di RSS o della
memoria C/C++ interna di MuPDF; i numeri sono indicativi per questi campioni locali.

| Campione | Spento | Acceso | Picco Python spento / acceso, MB decimali |
| --- | --- | --- | --- |
| Fixture | 1,63 ms | 2,24 ms | 0,012 / 0,044 |
| prova.pdf | 52,18 ms | 66,09 ms | 0,302 / 1,758 |
| UDA | 184,22 ms | 234,46 ms | 0,548 / 2,764 |
| Due Ragni | 323,70 ms | 408,27 ms | 0,573 / 4,356 |

Sui tre documenti reali il costo di attivazione osservato è circa **26–27%**;
non viene nascosto nel percorso standard. Il costo include binding nativo,
oggetti per intervalli, unità, operazioni e hash, senza oggetti per ogni carattere.

Confronto separato del solo normalizzatore standard con la copia precedente,
16 prove alternate con dieci ripetizioni per prova: variazione della mediana
circa **−0,52%…+1,19%** sui campioni, compatibile con il rumore di misura locale.
Gli output restano esatti; nessuna promessa generale sulle prestazioni da questi
valori. Dati completi in `compatibility_performance.json`.

Sono conservate per riferimento le stringhe radice necessarie alla provenienza;
gli intermedi trattengono solo lunghezza/hash. Sul campione prova: 45.055
caratteri nativi, 261 unità e 2.878 operazioni; **zero stringhe intermedie
trattenute dal ledger**. Il validatore libera i buffer di replay dopo l'ultimo
consumatore. I paragrafi e i batch conservano il proprio deposito di testo esistente.

`ledger_diagnostic` è esplicita: riepilogo content-free con `kind`, schema 1,
contratto degli offset, conteggi, ID delle unità e cause di provenienza mancante.
Non viene chiamata automaticamente e non esporta testo sorgente o copie dei
paragrafi. Nei campioni il JSON senza indentazione misura **751–3.363 byte**;
nessun formato da centinaia di MB è richiesto dal funzionamento ordinario.

## Test e comandi

45 nuovi test: nessuna trasformazione, spazi interni/bordi, LF/CRLF e altri
separatori, unione righe, sillabazioni concatenate, pulizia successiva dei
paragrafi, testo su due pagine, inserti, eliminazioni, esclusioni, input vuoti,
accenti combinanti, astrali, U+FFFD, testo ripetuto, sorgenti discontinue,
cardinalità generali e composizione, binding mancante/incoerente, grafo corrotto,
fallback del worker e ledger disattivato. Ripetute le registrazioni confrontando
unità, sorgenti, stadi e operazioni completi, non soltanto le statistiche.

Un test iniziale del nuovo fallback importava l'adapter PDF nel processo dei
test GUI: la guardia preesistente lo ha rilevato. Il test è stato spostato in un
subprocess dedicato; la guardia non è stata indebolita. Il set finale passa.

```powershell
.venv\Scripts\python.exe -m pytest tests/test_normalization_ledger.py tests/test_structured_text.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py tests/test_note_projection.py tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py -q
# 283 passed in 25.73s

.venv\Scripts\python.exe -m tmp.m25_2b2a.validate_after > tmp/m25_2b2a/after_validation.log
# exit 0: quattro baseline esatte, provenienza e contratti nativi verificati

.venv\Scripts\python.exe -m tmp.m25_2b2a.benchmark_compat
# exit 0: 1200 casi differenziali, output spento/acceso identico al precedente

git diff --check
# PASS; controllati separatamente anche i nuovi file non tracciati
```

La baseline iniziale è stata acquisita con `python -m tmp.m25_2b2a.baseline`
prima delle modifiche. Snapshot, hash e manifest permettono di verificarla senza
rigenerarla erroneamente usando il codice successivo. Nessuna full suite o
verifica manuale Adobe richiesta/eseguita per questo intervento testuale.

## File interessati da M25.2b.2a

| File | Scopo |
| --- | --- |
| [normalization_ledger.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/normalization_ledger.py) | Modelli, registrazione, composizione, validazione e piccolo riepilogo esplicito |
| [normalization_trace.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/normalization_trace.py) | Hook delle trasformazioni M24, senza regole di normalizzazione proprie |
| [structured_text.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/structured_text.py) | Registrazione opzionale durante le trasformazioni esistenti |
| [text_batching.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/text_batching.py) | Registrazione opzionale fino ai paragrafi effettivi; DTO e batching invariati |
| [worker/structured_text.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/worker/structured_text.py) | Attivazione esplicita e verifica del contratto nativo |
| [paragraph_evidence.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/worker/paragraph_evidence.py) | Raccolta opzionale di blocco/riga nel traversamento esistente |
| [test_normalization_ledger.py](C:/Users/matte/Desktop/fuPDF/tests/test_normalization_ledger.py) | Nuovi test sintetici e fallback isolati |
| [PROJECT_SPEC.md](C:/Users/matte/Desktop/fuPDF/PROJECT_SPEC.md), [ARCHITECTURE.md](C:/Users/matte/Desktop/fuPDF/ARCHITECTURE.md) | Scope e contratti aggiornati |
| [ACCEPTANCE_TESTS.md](C:/Users/matte/Desktop/fuPDF/ACCEPTANCE_TESTS.md), [ROADMAP.md](C:/Users/matte/Desktop/fuPDF/ROADMAP.md) | AT-NLEDGER-01..06 e incarico corrente |
| [M25_2B_2A_REPORT.md](C:/Users/matte/Desktop/fuPDF/M25_2B_2A_REPORT.md) | Questo report |

Le modifiche M25.2b.1 già presenti non vengono attribuite a questo incarico.
Nessun cambiamento a `DocumentIR`, alla sua conversione, alla policy delle note,
al serializer della proiezione, alle annotazioni o ai servizi di revisione IA.

## Limiti aperti e contratto proposto per M25.2b.2b

Il ledger è relativo a una singola estrazione immutabile; gli ID delle unità
sono locali al suo oggetto, non identità permanenti fra documenti/revisioni.
Il chiamante deve conservarlo insieme alle corrispondenti pagine/ricostruzione.
I vecchi JSON non acquisiscono retroattivamente un legame nativo. Il validatore
verifica le sorgenti fornite e le relazioni esplicite, non certifica l'autenticità
editoriale del contenuto o del riconoscimento delle note.

Il riepilogo JSON non è un formato di persistenza completo del grafo; le
operazioni restano ispezionabili in memoria. Interrogazioni/replay su documenti
molto più grandi non sono profilati qui; l'attivazione resta intenzionale.
Il modello distingue copie precise e relazioni generali: queste ultime non
autorizzano un mapping inverso univoco di ogni carattere.

Per una futura M25.2b.2b occorrerà usare insieme proiezione nativa M25.2b.1 e
ledger, mantenendo il contratto di sorgente e l'identità dell'estrazione.
L'eventuale selezione dei frammenti deve precedere la normalizzazione; non basta
sottrarre offset nativi da stringhe M24 già normalizzate.

Operazioni che attraversano proprietari diversi, delimitazioni incerte o
provenienze sconosciute dovranno restare esplicite e conservative. Gli spazi
sintetici hanno contesti, non un proprietario nativo inventato; le parti rimosse
e le esclusioni strutturali restano consultabili. Andrà definita la politica
dei separatori e dei confini di paragrafo dopo la selezione, senza normalizzare
arbitrariamente ciascun frammento isolato o cambiare silenziosamente le regole M24.

Un futuro adapter potrà collegare paragrafi/porzioni ai range nativi tramite
questo grafo; nessuna nota o trasformazione viene ora inserita automaticamente
in DocumentIR. Nessuna di queste integrazioni è implementata in M25.2b.2a.

AT-NLEDGER-01..06: **PASS nel perimetro verificato**. Branch lasciato non
consolidato; M25.2b.2b e M25.2b.3 richiedono un incarico separato.
