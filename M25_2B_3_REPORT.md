# M25.2b.3 — Note e richiami in DocumentIR

Data: 27 novembre 2026. Branch mantenuto: `codex/m25-2b1-note-projection`.
HEAD invariato: `1518c9df87bbec850ccc2c59a9acddb72ca9aa29`.

Implementata l'integrazione esplicita di corpo, note ammesse, richiami e
provenienza nel nuovo wrapper editoriale. DocumentIR ordinario e il percorso
B2b sono invariati. Il campione visivo evidenzia però problemi editoriali reali
nel risultato sottostante: la correttezza dei contratti non certifica la
completezza delle note o la correttezza della paragrafazione.

Nessun commit, merge, push, consolidamento, build o release. Nessuna esportazione
DOCX, attivazione applicativa o modifica alla revisione IA/multimodale.

## 1. Contratto DocumentIR esistente

`domain.document_ir` definisce DTO immutabili e diagnostica schema 1. Sono già
presenti `PhysicalPage`, `Block`, `Paragraph`, `TextRun`, `Attribute`, `Note`,
`NoteReference`, `NativeReference`, `Transformation` e `Provenance`.
La tabella dei blocchi è separata da `reading_order`; i paragrafi di una nota
sono ordinati da `Note.content` e non possono appartenere al corpo narrativo.
Il validatore esistente controlla ID, gerarchie, intervalli, note e riferimenti.

Il bridge `from_m24` condivide gli oggetti `Paragraph` esistenti, verificandone
la mappatura; con una ricostruzione esplicita non riesegue M24. `review_batches`
legge solo l'ordine del corpo. La provenienza normalizzata delle porzioni non
equivale a una provenienza nativa PDF.

Limiti rilevanti del contratto: `NoteReference` richiede sempre blocco e offset
concreti; `Note` non contiene segmenti fisici, stato B1, integrità del contenuto
o backlinks; la provenienza core non rappresenta tutti i contesti e percorsi del
ledger. Le porzioni M24 non possono indicizzare direttamente il testo delle note.

## 2. Scelta architetturale

Scelta **B: wrapper specializzato `EditorialDocumentIR`**, che contiene un vero
`DocumentIR` popolato riusando i suoi tipi e i dettagli editoriali mancanti.
Non sono stati modificati i DTO, il validatore o il serializer ordinari.
Questo evita campi incompatibili, offset fittizi e una seconda implementazione
di note o paragrafi già modellati.

Il wrapper conserva per riferimento `ProjectedReconstruction`, binding
dell'estrazione, provenienze del corpo, decisioni originali di ammissione,
segmenti/suddivisioni delle note, richiami e candidati esclusi. Non copia
profondamente proiezione, geometrie, root testuali o ledger.

API esplicite:

```python
binding = bind_projected(projected, extraction_identity, source_pdf_sha256=optional_hash)
editorial = from_projected(projected, binding)
validate_editorial(editorial, expected_extraction=extraction_identity)
```

L'adapter non rilegge PDF, non chiama `detect_notes`, non normalizza, non
ricostruisce M24 e non cerca stringhe per localizzare i richiami. Esegue i
validatori B1/B2b esistenti, compreso il loro controllo della policy B1, senza
modificare o ripetere il riconoscimento M25.2a.

Comando offline di orchestrazione, separato dall'adapter di dominio:

```powershell
.venv\Scripts\python.exe -m experiments.m25_editorial_ir INPUT.pdf OUTPUT.json --document-id offline
```

Solo questa orchestrazione prepara il risultato dal PDF, con gli estrattori
esistenti e un solo proprietario read-only sul thread principale. Controlla alias
e hardlink input/output e SHA-256 prima/dopo; non salva il PDF. Nessun nuovo
caller applicativo, UI, IPC o pipeline IA abilita il percorso.

## 3. Modello di note e richiami

Ogni nota ammessa diventa un solo `Note` core, con tipo footnote/endnote,
etichetta visibile originale e blocchi di contenuto. `EditorialNote` conserva
la `ProjectionDecision` originale, quindi ID logico, label canonica del
riconoscitore, stato, integrità, evidenze, segmenti fisici e relazioni diagnostiche.
L'ammissione è una derivazione deterministica, non una certificazione umana.

Le suddivisioni sono quelle di `NoteCandidate.paragraph_starts`. I blocchi di
lettura sono slice di `original_text` ai confini già riconosciuti, non una nuova
concatenazione o normalizzazione delle righe. La vista conserva etichetta iniziale,
spazi interni e LF interni esistenti. Gli LF fra righe sono dichiarati come
separatori della vista M25, distinti dai caratteri nativi delle pagine.
Ogni frammento ha intervallo nella vista e `Placement` nativo originale.

Questi paragrafi di nota non hanno porzioni M24: non si inventano offset nelle
pagine normalizzate del corpo. La loro provenienza nativa è separata e verificata.
`internal_list_items` conserva gli indici delle righe interne già riconosciute;
non si inventano nuovi livelli, liste annidate o numerazioni. L'originale resta
recuperabile tramite sorgente e intervalli, anche se la vista testuale usa LF
derivati e non è una copia contigua del PDF.

Ogni `EditorialReference` conserva il `ProjectedReference` originale: testo,
intervallo nativo, offset normalizzati verificati, candidati concorrenti,
stato del link e ragioni. Se la posizione è verificata, viene creato il
`NoteReference` core con offset iniziale e collegamento al blocco del corpo.
Il wrapper conserva anche l'estremo finale e gli indici delle porzioni coinvolte.
Senza posizione certa non viene creato un riferimento core con offset stimato:
il richiamo resta nel wrapper con la diagnostica originale.

## 4. Ordine logico e fisico

L'ordine narrativo contiene esattamente i paragrafi B2b, senza modificarne testo,
ordine, porzioni o confini. Ogni `Block.content` del corpo è il medesimo oggetto
`Paragraph` del risultato precedente. Non ci sono attributi tipografici aggiunti
per inferenza: i run assenti restano sconosciuti, come nel bridge M24 disponibile.

Gli ID dei blocchi del corpo usano il namespace `projected-paragraph`; non
dichiarano stabili gli ID ordinari dopo la separazione. Gli ID delle note
riusano l'identità logica nel namespace del documento corrente.

I blocchi delle note sono presenti nella tabella, ma mai in `reading_order`.
`Note.content` ne esprime l'ordine interno; i segmenti originali ne mantengono
separatamente collocazione e ordine fisico. Una continuazione su una nuova
pagina non crea né una nuova nota né un paragrafo aggiuntivo arbitrario.

Le ipotesi M25 su scope/sezione sono conservate come diagnostica. Non vengono
inventati blocchi SECTION o binding di capitolo: nel core le note sono raccolte
al livello del documento, senza `section_id`. Ciò non risolve né certifica
l'eventuale scope editoriale di un'endnote di capitolo; un futuro consumer deve
consultare il wrapper e definire quel contratto prima di esportare.

## 5. Provenienza e identità del documento

`ProjectedExtraction` associa una `ExtractionIdentity` esplicita
documento/generazione/revisione alla stessa istanza B2b, al contratto nativo
`content-only-text-sort-false-unicode-v1`, agli hash UTF-8 delle pagine native
e a un fingerprint del risultato e del ledger completati.

Il fingerprint viene calcolato per record compatti: pagine/righe, attribuzioni,
testi e porzioni ricostruiti, decisioni, confini, riferimenti, unità/stage/operazioni
del ledger. Non richiede copie profonde del PDF o delle geometrie. Il binding
rifiuta risultati mescolati e rileva mutazioni successive del ledger, che resta
un oggetto del caller: non si dichiara che sia stato reso immutabile in memoria.

L'eventuale SHA-256 del PDF è evidenza dichiarata dal caller; l'adapter, non
leggendo il PDF, non può autenticarla autonomamente. CLI e validazione reale
verificano invece i byte del sorgente prima/dopo la preparazione. Analogamente,
la generazione/revisione deve provenire dal caller autorevole, non è dedotta
dal testo. È possibile richiedere al validatore un'identità attesa esplicita.

ID e hash appartengono all'estrazione corrente e non sono identità editoriali
permanenti fra revisioni. La provenienza core del corpo contiene range nativi e
intervalli risultanti; `BodyBinding.original` conserva per riferimento le
`Contribution` esatte con discontinuità, percorsi delle operazioni e contesti
sintetici. I sintetici non ricevono caratteri nativi inventati. I confini incerti
B2b restano accessibili e serializzati separatamente.

Lo stato `CONFIRMED` della provenienza indica un binding nativo verificato,
non autenticità editoriale della nota. Nessun link editoriale automatico viene
marcato `CONFIRMED`.

## 6. Candidati esclusi

`EditorialDocumentIR.excluded` conserva gli stessi oggetti `ProjectionDecision`
esclusi da B1. Non li trasforma in `Note` e non aggiunge una copia del loro testo
ai blocchi. Restano disponibili ID, pagine/range, stato, integrità, evidenze,
motivi dell'esclusione e richiami correlati.

La loro conservazione nel residuo è già controllata dal validatore B2b; quello
editoriale la compone con la verifica della lista esclusa e dell'assenza di
note aggiuntive. Un candidato escluso e un richiamo irrisolto rimangono concetti
distinti da una nota semanticamente separata.

Il falso candidato `a` a p172 non diventa una nota. In essays, 58 e 59 restano
escluse; il loro contenuto non viene cancellato e il richiamo localizzabile di
59 non viene forzato verso una nota separata inesistente.

## 7. Integrità referenziale

Un collegamento utilizzabile richiede contemporaneamente: provenienza nativa
valida, posizione B2b esatta, identificazione e link `recognizable`, candidato
di destinazione univoco, target ammesso e riscontro reciproco negli elenchi
dei richiami affidabili della nota. Non si inferisce la destinazione dal testo.

Questi link core sono `UNCERTAIN`: ipotesi automatiche deterministiche e
utilizzabili nel modello, non conferme umane. I richiami posizionati che non
soddisfano i requisiti diventano core `UNRESOLVED`, senza destinazione, mentre
il wrapper conserva target diagnostici, candidati concorrenti e ragioni originali.

I backlinks `EditorialNote.reference_ids` comprendono i link utilizzabili;
quelli diagnostici originali restano nel candidato. Più richiami alla stessa
nota sono supportati senza duplicarla. Il validatore confronta entrambe le
direzioni e rifiuta destinazioni pendenti, ID duplicati o relazioni alterate.
Non viene reinserito alcun numero nel corpo.

## 8. Compatibilità dello schema

`document_ir.py`, `document_ir_m24.py`, i DTO pubblici e `diagnostic_json`
ordinario sono invariati. Nessun vecchio output viene aggiornato retroattivamente.
Il nuovo serializer usa un envelope distinto:

- `kind = editorial-document-ir`;
- `schema_version = 1` per il wrapper;
- `document_schema_version = 1` per il DocumentIR contenuto.

La diagnostica include corpo/note core, metadati di segmenti e frammenti,
richiami/esclusioni, identità, confini e un riassunto del ledger. Non serializza
l'intero oggetto trattenuto, le geometrie dei glifi o l'intero grafo del ledger.
Le provenienze core non copiano i quads: le geometrie originali rimangono nel
risultato B2b condiviso. La diagnostica è esplicita e deterministica, non un
formato di persistenza o un input IA attivato automaticamente.

## 9. File modificati

Nuovi file della fase:

- `src/pdf_annotator/domain/document_ir_projected_identity.py`: binding e fingerprint dell'estrazione.
- `src/pdf_annotator/domain/document_ir_projected.py`: wrapper, adapter e validatore.
- `src/pdf_annotator/domain/document_ir_projected_json.py`: diagnostica editoriale versionata.
- `experiments/m25_editorial_ir.py`: orchestrazione offline e protezione del sorgente.
- `tests/m25_editorial_ir_fixtures.py`: scenari sintetici riusando i fixture precedenti.
- `tests/test_document_ir_projected.py`: contratti, integrità, compatibilità e CLI.
- `M25_2B_3_REPORT.md`: questo report.

Aggiornati soltanto i quattro documenti normativi `PROJECT_SPEC.md`,
`ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md` con il nuovo scope e
AT-NIR-01..06. Il confronto con lo snapshot iniziale distingue queste aggiunte
dal lavoro B1/B2a/B2b già presente e non consolidato.

Non sono stati modificati riconoscitore, policy B1, normalizzatore M24, confini,
ricostruzione B2b, ledger, DTO/serializer DocumentIR ordinari, UI, IPC, annotazioni
o revisione. Preservati i report, test e fixture precedenti. Script, baseline,
rendering e diagnostiche reali restano sotto `tmp/m25_2b3/`, ignorato da Git;
nessun PDF reale o ground truth viene aggiunto ai file tracciati.

## 10. Test nuovi e regressioni

**54 nuovi test**, con oltre 20 scenari di integrazione: documento senza note,
nota semplice, più note, multiparagrafo, multipagina, elenco numerato interno,
apici/etichette originali Unicode, più richiami per nota, posizione non certa,
link ambiguo, candidato escluso/falso, continuità del corpo, ordine fisico diverso,
provenienza discontinua e sintetica, identità incoerente, mutazione del ledger,
ID duplicati, link pendenti, serializer e compatibilità ordinaria.

I test verificano oggetti condivisi, intervalli e relazioni, non soltanto stringhe.
Un test impedisce nuove chiamate a normalizzazione, ricostruzione e riconoscimento
durante l'adattamento. Un processo separato verifica l'assenza di import
PyMuPDF/Qt/DOCX nel dominio. CLI e protezione di alias/hardlink sono esercitate.

Comando finale mirato:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_document_ir_projected.py tests/test_projected_reconstruction.py tests/test_normalization_ledger.py tests/test_structured_text.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py tests/test_note_projection.py tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py -q
```

Esito: **396 PASS**, comprendendo i 342 test pertinenti precedenti.
La full suite non è stata eseguita, come richiesto. Nessuna build/release o nuova
dipendenza. `git diff --check` superato; anche i file non tracciati sono controllati
con `git -c core.autocrlf=false diff --no-index --check -- /dev/null <file>`.

AT-NIR-01..05: PASS. AT-NIR-06: regressioni reali, valutazione campionaria e misure
eseguite; limiti di copertura e problemi editoriali sono riportati sotto, senza
trasformarli in una pretesa di qualità universale. Non sono stati ripetuti gate
manuali Acrobat/InDesign: nessuna nuova mutazione PDF o dichiarazione di
interoperabilità è introdotta da questa fase.

## 11. Risultati sui cinque PDF reali

Prima delle modifiche è stata acquisita una nuova baseline di DocumentIR
ordinario e batch per tutti i cinque PDF, confrontata anche con quella B2b.
Il confronto finale è esatto su contenuto, ordine, attributi, provenienza,
schemi e batch. Il corpo editoriale e tutti i confini coincidono esattamente
con le diagnostiche B2b precedenti. Il batching del solo corpo riusa gli stessi
paragrafi ed è uguale ai batch B2b.

| Documento | Pagine | Paragrafi corpo | Note ammesse | Esclusi | Richiami posizionati | Link utilizzabili |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 264 | 1.602 | 140 | 31 | 157 | 140 |
| historical | 272 | 926 | 291 | 39 | 327 | 291 |
| essays | 252 | 1.454 | 53 | 7 | 59 | 53 |
| technical | 176 | 62 | 0 | 17 | 55 | 0 |
| prova.pdf | 12 | 105 | 0 | 0 | 0 | 0 |

Su tutte le 976 pagine: zero errori formali di integrità e zero sovrapposizioni
native fra intervalli attribuiti alle note ammesse e corpo.

Development conserva 171 candidati, 140 ammessi, 31 esclusi, **596.447 caratteri
nativi**, **40.595 delle note ammesse**, **555.852 residui**. Tutte le 20 note GT
sono presenti nel nuovo IR, identificate tramite pagina, etichetta e range nativo
dell'etichetta iniziale della nota, con frammenti e testo verificati dai validatori.
Il precedente audit B2b dei loro 101 range rimane applicabile perché proiezione,
corpo e range sono invariati; non è una nuova GT o valutazione cieca.

| Nota richiesta | Pagine fisiche | Oggetti logici | Paragrafi M25 importati | Elenco interno |
| --- | --- | ---: | ---: | --- |
| 53 | 25 | 1 | 1 | nessuno |
| 56 | 30, 31 | 1 | 2 | nessuno |
| 74 | 101, 102 | 1 | 5 | indici originali 4, 8, 13, 20 |
| 150 | 224, 225 | 1 | 1 | nessuno |

Ogni nota della tabella ha il backlink al richiamo utilizzabile. Il falso `a`
a p172 resta escluso. Dei 157 richiami posizionati, 140 hanno un target separato
utilizzabile; cinque link originali recognizable puntano a candidati esclusi,
11 restano unresolved e uno ambiguous. Nessuno di questi 17 viene forzato.

Historical conserva le cinque note GT precedenti. Essays conserva 20/24 come
note separate e 58/59 come candidati esclusi, senza perdere il loro input residuo;
59 ha posizione del richiamo verificata ma nessun target separato. Technical
conserva tutti i 55 richiami originali unresolved senza link editoriali o note.

Il percorso ordinario di `prova.pdf` conserva esattamente **105 paragrafi, quattro
multipagina e batch 33/31/20/21**. L'IR editoriale senza note conserva lo stesso
corpo, pur avendo provenienza esplicita e namespace proiettato.

I cinque PDF e le sette GT conservano gli hash originali. Development:
`10b47a6192d141eae0f8b3c6f2e1aa093b4e0131f143357b49ff0ec71ea8d407`;
GT20: `fe18faf85d571934980256cfdda6ecee36fe534f73012919e8cdb8b553999e95`.
Manifest, output e riepiloghi sono in `tmp/m25_2b3/`.

**20/20 riguarda il campione di sviluppo già riutilizzato; non certifica le 140
note e non dimostra affidabilità universale.** Il controllo visivo seguente
mostra concretamente perché questa distinzione è necessaria.

## 12. Controllo campionario della paragrafazione

Prima di valutare il layout sono stati fissati 11 casi, su 22 pagine originali,
usando categorie/range delle diagnostiche B2b e i casi esplicitamente richiesti.
Manifest sigillato `paragraph_sample.preselected.json`, SHA-256:
`c7a19384a7c4f1105d128fb9c4b762797d1f3c61fc951460761cf772f42a66ac`.
Selezione deterministica del primo multipagina vicino a note, primo confine
incerto per documento, più 53/56/74/150 ed essays 58/59. Non sono stati sostituiti
i casi quando la lettura ha contraddetto la loro categoria statistica iniziale.

Render Poppler a 110 dpi, ispezione visiva di tutte le pagine e confronto con
testi/porzioni B2b. Il giudizio primario riguarda il paragrafo o confine
preselezionato; non certifica tutti i paragrafi della pagina.

| Caso, pagine fisiche | Giudizio primario | Evidenza |
| --- | --- | --- |
| development 15–16, par. 78 | Fusione errata | La coda bibliografica della nota 20, rimasta come candidato escluso `m`, è unita al nuovo paragrafo del corpo a p16. La nota 20 è ammessa soltanto sulla prima riga. |
| development 6–7, par. 18/19 | Separazione conservativa probabilmente eccessiva | La frase finale del corpo a p6 continua sintatticamente nelle prime righe di p7; il confine protetto e il numero pagina residuo impediscono carry B2b. |
| historical 11–12, par. 10 | Corretta, continuità preservata | Il secondo paragrafo a p11 prosegue nel primo testo di p12 fino al successivo capoverso indentato. |
| historical 24–25, par. 41/43 | Separazione corretta | Periodo concluso a p24 e nuovo capoverso indentato a p25. Resta però `p. XIII.` della nota 27 come candidato escluso `p`, par. 42. |
| essays 12–13, par. 24 | Fusione errata | Didascalia figura 9, prosa a p12 e didascalia figura 10 a p13 sono un unico paragrafo, pur essendo visivamente distinti. |
| essays 7–8, par. 14/15 | Separazione interpagina corretta | A p8 inizia un nuovo capoverso; a p7 restano fusioni interne fra prosa/didascalia e, altrove, titolo/prosa. |
| development 25–26, nota 53 | Separazione corretta | Il paragrafo finisce; segue un nuovo capitolo. Nota 53 separata. |
| development 30–31, nota 56 | Separazione corretta | Il corpo chiude il periodo; p31 inizia un nuovo capoverso. La nota continua sotto il corpo, in un solo oggetto logico. |
| development 101–102, par. 680/681, nota 74 | Separazione conservativa probabilmente eccessiva | La proposizione sul trattamento dei lavoratori continua fra le due pagine, ma il corpo è spezzato. La nota resta unica con i suoi paragrafi/elenco. |
| development 224–225, nota 150 | Separazione corretta | Corpo con periodo concluso e nuovo capoverso; continuazione della nota mantenuta distinta. |
| essays 37–38, par. 174 | Fusione errata | Testo residuo delle note escluse 58/59, didascalia figura 14 e titolo Bibliografia finiscono nello stesso paragrafo. |

Riepilogo dei giudizi primari: **6 corretti, 2 separazioni probabilmente eccessive,
3 fusioni errate, 0 non decidibili**. È un campione mirato di regressione, non
una stima statistica di precisione o un test cieco. I conteggi multipagina
163→109, 219→95 e 104→86 non sono stati usati come misura di correttezza.

Il campione include titoli di capitolo/sezione e interferenza dei numeri pagina
nell'ordine nativo. Le ricerche supplementari di una prima riga ripetuta in almeno
cinque pagine, prima nel 12% superiore e poi nel 20% rimuovendo numeri pagina
isolati, non hanno individuato un caso nei quattro PDF scanditi.
**Layout con testatine correnti ripetute: non coperti da questo
campione**, senza inventare un esito positivo per tale sottocaso.

Non sono stati cambiati riconoscitore, ammissibilità o confini. Le anomalie sono
già presenti in B2b: il nuovo IR le importa fedelmente. In particolare, la
disgiunzione formale dei range ammessi non impedisce che una parte di una vera
nota, non attribuita a quella nota, rimanga nel residuo. Nota 20 e nota 27
mostrano che `bounded`/ammissione non certificano completezza editoriale reale.

## 13. Prestazioni e memoria

Tempi locali senza tracemalloc. Preparazione comprende evidenze/riconoscimento/
proiezione; ricostruzione comprende B2b; binding comprende validazione e fingerprint;
adapter comprende creazione e validazione del nuovo IR; diagnostica comprende
validazione e costruzione del payload, separata dalla scrittura su disco.

| Documento | Preparazione, s | B2b, s | Binding, s | Adapter IR, s | Payload, s | JSON, byte |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 27,202 | 3,142 | 2,447 | 5,126 | 3,143 | 5.566.235 |
| historical | 36,185 | 3,991 | 3,346 | 6,916 | 4,074 | 6.498.716 |
| essays | 22,346 | 2,151 | 1,723 | 3,698 | 2,125 | 3.775.423 |
| technical | 23,188 | 1,431 | 1,402 | 2,946 | 1,684 | 3.434.277 |
| prova.pdf | 2,204 | 0,154 | 0,174 | 0,339 | 0,204 | 339.213 |

Il costo incrementale development, con `ProjectedReconstruction` già disponibile,
è circa **2,447 s di binding + 5,126 s di adapter**. Comprende controlli formali
ripetuti, non soltanto allocazione dei DTO; non si è introdotta una cache o
un'ottimizzazione generale per evitarli. Misure singole, sensibili a carico/cache,
non soglie prestazionali o confronti prestazionali fra sistemi.

Memoria del processo development misurata separatamente con
`GetProcessMemoryInfo`, dopo raccolta dei temporanei ai punti indicati. Comprende
allocazioni native PDF e heap Python; il picco è cumulativo del processo.

| Fase | Working set corrente | Picco cumulativo |
| --- | ---: | ---: |
| Preparazione | 427.016.192 byte (407,234 MiB) | 429.686.784 byte (409,781 MiB) |
| B2b disponibile | 458.661.888 byte (437,414 MiB) | 462.524.416 byte (441,098 MiB) |
| Binding disponibile | 458.465.280 byte (437,227 MiB) | 462.524.416 byte (441,098 MiB) |
| IR disponibile | 460.812.288 byte (439,465 MiB) | 467.365.888 byte (445,715 MiB) |
| Payload diagnostico disponibile | 485.879.808 byte (463,371 MiB) | 507.793.408 byte (484,270 MiB) |

Incremento corrente IR rispetto a B2b: **2.150.400 byte**, circa 2,05 MiB;
rispetto al binding già disponibile: 2.347.008 byte. Incremento del picco
cumulativo IR rispetto al punto B2b: 4.841.472 byte. Il payload aggiunge invece
25.067.520 byte correnti al punto IR e porta il picco a circa 484,27 MiB.
Sono differenze osservate del processo/allocatore, non una misura esatta della
sola memoria proprietaria dei nuovi DTO o un limite massimo garantito.

La prova separata di memoria ha osservato binding 2,780 s, adapter 5,831 s e
payload 3,447 s. Il precedente valore complessivo B2b di circa 452 MiB riguardava
anche la sua diagnostica; non va sottratto da queste misure come baseline isolata.
Il costo dominante resta la preparazione delle evidenze native. La nuova
diagnostica è opzionale e ha un costo rilevante, tenuto distinto dall'IR trattenuto.

## 14. Limiti residui e verifiche riproducibili

- La fedeltà del nuovo IR è al risultato validato B2b, non a una struttura
  editoriale universalmente corretta. Il residuo può contenere note vere,
  bibliografie, didascalie, numeri pagina e titoli, anche fusi da M24.
- Note 20/27 del campione mostrano delimitazioni editorialmente incomplete;
  58/59 essays restano autentiche ma escluse. Nessun recupero automatico introdotto.
- Restano limiti Unicode/U+FFFD, geometria, ordine nativo, continuità e ambiguità
  precedenti; nessuna correzione Unicode, OCR o nuova normalizzazione delle note.
- Attributi tipografici non presenti nell'input restano sconosciuti. Scope di
  sezione ed eventuale struttura di liste annidate non vengono inventati.
- Il core isolato non contiene tutta la semantica sperimentale: un futuro
  consumer deve usare il wrapper, specialmente per posizioni assenti e incertezze.
- I sorgenti/ledger condivisi richiedono il contratto di estrazione immutabile;
  il validatore rileva mutazioni, non rende l'oggetto ledger fisicamente immutabile.
- Testatine correnti ripetute non coperte dal campione disponibile. Nessuna
  dichiarazione di interoperabilità DOCX/Acrobat/InDesign o usabilità IA.

Script e risultati locali conservati sotto `tmp/m25_2b3/`:

```powershell
.venv\Scripts\python.exe -m tmp.m25_2b3.validate_real
.venv\Scripts\python.exe -m tmp.m25_2b3.render_sample
.venv\Scripts\python.exe -m tmp.m25_2b3.record_assessment
.venv\Scripts\python.exe -m tmp.m25_2b3.memory
git diff --check
```

Esecuzioni completate con exit 0; gli script di sigillatura selezione/baseline e
registrazione giudizi rifiutano di sovrascrivere i manifest già esistenti, quindi
non vanno rilanciati sullo stesso output. Rendering, manifest, assessment,
`validation.json` e `memory.json` sono artefatti locali non tracciati.

## 15. Maturità di M25.2b rispetto al consolidamento

L'integrazione di dominio e i suoi contratti sono verificati: nessuna duplicazione
di oggetti nota, identità/range controllati, link reciproci, provenienza e sorgente
reversibile, compatibilità ordinaria esatta e attivazione soltanto esplicita.
Non è stata introdotta alcuna modifica funzionale alla revisione IA/multimodale,
al percorso M24 ordinario o ai confini B2b.

**Non raccomando di considerare M25.2b una pipeline editoriale affidabile pronta
per DOCX o attivazione applicativa.** Il campione mostra fusioni e separazioni
eccessive, oltre a note ammesse editorialmente parziali, pur con tutti i controlli
formali superati. Correggere questi problemi richiede un successivo incarico
esplicito su riconoscimento/delimitazione/paragrafazione, con nuovi criteri di
valutazione e corpus adeguato, senza eccezioni per pagine o numeri di nota.

Un eventuale consolidamento può essere valutato soltanto mantenendo lo scope
**offline, sperimentale e diagnostico**, i limiti documentati e l'assenza di
attivazione automatica. Non è stato eseguito e resta una decisione separata
dell'utente. Nessuna esportazione DOCX o milestone successiva è stata avviata.
