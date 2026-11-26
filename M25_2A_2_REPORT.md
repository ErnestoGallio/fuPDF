# M25.2a.2 — Riconoscimento delle note e collegamento dei richiami

Data: 26 novembre 2026. Branch: `codex/m25-2a-note-detection`, non consolidato.

## Implementato

Sul campione originario di sviluppo: **20/20 note complete, riconoscibili e
correttamente collegate**, contro 7/20; zero falsi inizi, zero richiami autentici
persi e zero collegamenti errati. Il risultato misura una regressione sul
campione utilizzato per lo sviluppo, non l'accuratezza generale del riconoscitore.

La nuova fase deterministica modifica solo evidenze e certezza di note/richiami
dopo la ricostruzione dei contenuti. M25.2a.1, estrazione worker, M24 e DocumentIR
restano invariati. Passano **166 test mirati** e il confronto stretto dei
**45 fixture precedenti**. Aggiunti 18 fixture controllati.

Su altri due volumi editoriali sono state annotate nove note in pagine
preselezionate, in due fasi distinte: tutte complete, otto con link riconoscibile
corretto e una con link irrisolto. Il controllo matematico su un terzo documento
conserva falsi candidati grezzi ma nessun richiamo riconoscibile falso o link.
Questi conteggi non costituiscono una stima generale: campioni piccoli,
non casuali, un solo revisore visivo. I risultati per documento e fase sono
riportati separatamente sotto.

Nessun commit, merge, push, build, release o full suite. **M25.2b non avviata.**

## Preparazione e preservazione

Preservato il working tree già contenente M25.2a/M25.2a.1, i tre report precedenti,
i fixture e le modifiche normative. Nessuna sostituzione delle diagnostiche A1.
Baseline A2: `C:/Users/matte/Desktop/fuPDF/tmp/m25_2a/real/a2/baseline_detection.json`.
Diagnostica finale: `C:/Users/matte/Desktop/fuPDF/tmp/m25_2a/real/a2/full_detection.json`.

Integrità verificata con SHA-256:

| Originale preservato | SHA-256 |
| --- | --- |
| `prova con note.pdf` (264 pagine) | `10b47a6192d141eae0f8b3c6f2e1aa093b4e0131f143357b49ff0ec71ea8d407` |
| Ground truth originaria | `fe18faf85d571934980256cfdda6ecee36fe534f73012919e8cdb8b553999e95` |

La ground truth originaria non è stata corretta o ampliata. Gli altri PDF sono
stati letti nel loro percorso locale, senza modificarli né copiarli nel repository.
Piani, render, ground truth aggiuntive sigillate e diagnostiche sono sotto
`C:/Users/matte/Desktop/fuPDF/tmp/m25_2a/real/a2/`, ignorato da Git. Nessuna
chiamata IA, OCR o API; nessuna nuova dipendenza. Utilizzata la skill PDF per
la verifica visiva tramite render Poppler, con l'adapter nativo esistente per
trascrivere le coordinate delle decisioni visive.

## Cause dei tredici link non riconoscibili

I dieci link ambigui e i tre irrisolti non richiedevano una soglia generale più
permissiva. Nove ambiguità dipendevano dalla classificazione della destinazione,
una dal poco contesto del marcatore e tre irrisolti dal veto sugli esponenti.
La nota 73 presentava contemporaneamente il conflitto bibliografico/elenco.

| Pagina, nota | Stato link A1 | Causa verificata | Esito A2 |
| --- | --- | --- | --- |
| 6, 1 | ambiguous | Citazione bibliografica interpretata come conflitto sull'inizio | recognizable |
| 6, 2 | ambiguous | Stesso conflitto | recognizable |
| 8, 4 | unresolved | Apice immediatamente dopo 1995, sospetto esponente | recognizable |
| 9, 6 | ambiguous | Contenuto bibliografico dentro una nota autentica | recognizable |
| 10, 7 | unresolved | Apice immediatamente dopo 1995, sospetto esponente | recognizable |
| 27, 54 | ambiguous | Riga breve senza sufficiente prosa locale | recognizable |
| 30, 55 | ambiguous | Citazione bibliografica dentro la nota | recognizable |
| 30, 56 | ambiguous | Stesso conflitto, indipendente dalla continuità multipagina | recognizable |
| 31, 57 | ambiguous | Citazione bibliografica dentro la nota | recognizable |
| 37, 64 | ambiguous | Citazione bibliografica dentro la nota | recognizable |
| 101, 73 | unresolved | Apice dopo 81/2015; conflitti bibliografico e possibile elenco | recognizable |
| 101, 74 | ambiguous | Contenuto normativo/bibliografico; elenco interno già ricostruito | recognizable |
| 102, 75 | ambiguous | Citazione bibliografica dentro la nota | recognizable |

Le altre sette associazioni riconoscibili rimangono tali. I dieci inizi ambigui
erano le nove destinazioni dei link ambigui bibliografici e la nota 73.

## Regole introdotte

### Apici numerici, anni e identificatori normativi

Il sospetto iniziale `possible_math_exponent` è conservato nel JSON. Può essere
superato solo da evidenze convergenti: marcatore realmente ridotto/rialzato,
intervallo nativo esatto e geometria del marcatore esatta, contesto di prosa,
anno preceduto da indicatore temporale oppure identificatore numero/anno con
lessico normativo, destinazione con etichetta uguale e supporto editoriale
indipendente. Per le note a piè di pagina sono richiesti corpo più piccolo,
etichetta iniziale tipograficamente distinta e collocazione sotto il corpo nella
corsia compatibile. Le note finali mantengono ambito e precedenza nativa.

I richiami 4 e 7 ottengono `supported_numeric_citation_marker` e
`dated_prose_context`; il 73 ottiene `supported_numeric_citation_marker` e
`legal_identifier_context`. La nota 73 viene poi riconosciuta grazie all'etichetta
editoriale corroborata, senza modificare il contenuto o l'elenco interno.
Non esistono eccezioni per questi numeri, pagine, autori o titoli.

Un contesto con operatori o lessico matematico esplicito produce
`mathematical_context_veto`: il candidato resta ambiguo e non viene collegato,
anche se esiste una nota con numero uguale. Un anno senza indizi temporali,
un numero ordinario alla linea di base o un apice orfano non acquisiscono un
link riconoscibile per la sola corrispondenza numerica.

### Bibliografia e note autentiche

`possible_bibliographic_entry` rimane un fatto diagnostico, non un veto assoluto.
Una nota a piè di pagina con etichetta distinta, profilo editoriale e richiamo
riconoscibile compatibile riceve `editorial_label_corroborated_by_body_marker` e,
quando pertinente, `bibliographic_or_legal_citation_inside_note` oppure
`editorial_label_distinct_from_internal_numbering`. Nessun uso di `bounded`.

Una vera intestazione bibliografica, riconosciuta sull'intera riga, stabilisce
invece un contesto di sezione: candidati al suo interno restano ambigui e non
diventano destinazioni editoriali. La frase ordinaria «References to previous
sections…» non è un'intestazione. L'ambito non attraversa pagine non osservate.
Restano i veti per formule, testo ripetuto assimilabile a piè di pagina, listing
monospaziati, esercizi e mappatura nativa irrisolta. Un elenco o una voce
bibliografica senza corroborazione editoriale non viene promosso dalla nuova fase.

### Righe brevi, ambiti e molteplicità

Il richiamo 54 usa al massimo due righe native immediatamente precedenti,
compatibili per corpo, margine sinistro e interlinea, non assegnate a note e
senza chiusura di frase. I loro locator sono esposti come
`adjacent_native_prose:…`. Nessun riordino nativo o ricostruzione M24; il campo
di contesto originale e gli offset del richiamo non vengono riscritti.
Righe distanti o scollegate non offrono questo supporto.

L'associazione considera tutte le destinazioni plausibili: nessuna scelta del
numero più vicino e nessun consumo uno-a-uno. Due note compatibili con la stessa
etichetta conservano `ambiguous`; più richiami possono puntare alla stessa nota.
Le note finali richiedono lo stesso ambito ipotizzato e precedenza del richiamo.
Per le note a piè di pagina valgono pagina fisica, relazione sopra/sotto e corsia.

Il confronto stretto dei vecchi fixture ha scoperto un veto di ambito troppo
rigido introdotto nella prima versione A2: nel fixture `chapter_restart`
l'intestazione era inserita dopo il corpo nel flusso nativo pur comparendo in
alto visivamente. Per le sole note a piè di pagina tale ambito ipotizzato non
è quindi un veto; il disaccordo resta visibile come
`native_heading_scope_mismatch_same_page_footnote`. Aggiunto un fixture dedicato,
senza ordinare geometricamente il testo. La correzione deriva dal vecchio
fixture, non dal caso irrisolto del corpus indipendente.

## Campione originario: confronto prima/dopo

Pagine fisiche: 6, 8, 9, 10, 25, 26, 27, 30, 31, 37, 52, 79, 101, 102, 128,
167, 210, 246. Matching per pagina, etichetta e intervallo nativo esatto.
Un link candidato è ogni arco elencato, compresi gli ambigui. La metrica stretta
conta solo stati `recognizable`; gli altri veri casi riducono il richiamo.

| Misura sulle 20 note/richiami | M25.2a.1 | M25.2a.2 |
| --- | --- | --- |
| Inizi TP / FP / FN | 20 / 0 / 0 | 20 / 0 / 0 |
| Precisione / richiamo degli inizi | 100% / 100% | 100% / 100% |
| Note recognizable TP / FP / FN | 10 / 0 / 10 | 20 / 0 / 0 |
| Precisione / richiamo note recognizable | 100% / 50% | 100% / 100% |
| Richiami grezzi TP / FP / FN | 20 / 0 / 0 | 20 / 0 / 0 |
| Precisione / richiamo richiami grezzi | 100% / 100% | 100% / 100% |
| Richiami recognizable TP / FP / FN | 16 / 0 / 4 | 20 / 0 / 0 |
| Precisione / richiamo richiami recognizable | 100% / 80% | 100% / 100% |
| Archi candidati corretti / errati / mancanti | 17 / 0 / 3 | 20 / 0 / 0 |
| Precisione / richiamo archi candidati | 100% / 85% | 100% / 100% |
| Link recognizable corretti / errati / mancanti | 7 / 0 / 13 | 20 / 0 / 0 |
| Precisione / richiamo link recognizable | 100% / 35% | 100% / 100% |
| Link recognizable / ambiguous / unresolved | 7 / 10 / 3 | 20 / 0 / 0 |
| Contenuto esatto, tutti i segmenti | 20/20 | 20/20 |
| Note complete + recognizable + link corretto recognizable | 7/20 | 20/20 |

Completezza verificata sulle 101 righe native annotate, senza righe perse o
aggiunte; confermati i paragrafi e le continuazioni 56 (30–31) e 74 (101–102).
Questi valori perfetti si applicano soltanto al campione noto.

## Validazione su documenti indipendenti

### Metodo e separazione delle fasi

Ricerca nel materiale locale; selezione prima di leggere le predizioni dei
documenti. Ground truth da render originali Poppler e trascrizione esplicita
di righe/range nativi, sigillata con SHA-256. Nessuna derivazione delle etichette
corrette dall'output del detector. Le pagine matematiche sono state selezionate
da contenuto nativo e render originali; nessun OCR.

Prima fase: 12 pagine sigillate e usate esclusivamente per valutazione, dopo la
prima versione delle regole. Visti questi risultati, il controllo dei 45 vecchi
fixture ha rilevato il problema dell'intestazione tardiva. Prima di correggerlo
sono state riservate e annotate altre tre pagine, mai viste nelle predizioni.

Seconda fase conclusiva: regole congelate dopo la correzione guidata dal fixture,
poi predizioni sulle tre nuove pagine. Nessun successivo aggiustamento basato
sui risultati. La prima fase è riportata come preliminare ed è stata ripetuta
anche con le regole finali; gli esiti non cambiano. Conservati entrambi i freeze,
la valutazione preliminare e quella finale. Nessuna aggregazione tra sviluppo
e indipendente, né percentuale generale di accuratezza.

### Documenti e ground truth

| Identificatore | PDF locale, pagine totali | Prima fase | Conferma finale |
| --- | --- | --- | --- |
| historical | `22E0174p01L_9788849872507_SIC_Balzani_Fiorentino.pdf`, 272 | 1, 17, 37, 269; note 15, 8, 9; copertina e indice nomi negativi | 61; note 2, 3 |
| essays | `23E0599p01L_9788849878936_VAR_Sculli_I.pdf`, 252 | 1, 17, 37, 38, 249; note 20, 58, 59; pagina bianca, bibliografia e sommario negativi | 19; nota 24 |
| technical | MacCormick, `9 algoritmi che hanno cambiato il futuro`, 176 | 100, 138, 139; numeri ordinari, formule e 13 apici matematici annotati; nessuna nota | 49; formule e 3 esponenti autentici; nessuna nota |

I percorsi assoluti sono nei piani locali. Il primo volume ha formato e profilo
tipografico diversi dal PDF di sviluppo; il secondo include annotazioni di bozza
e testo intorno a immagini, esclusi i commenti dall'estrazione content-only.
Un ulteriore PDF tecnico esaminato risultava scansione priva di testo nativo:
escluso, non contato come controllo negativo superato. Nessun caso di ground
truth manualmente indecidibile è stato inventato; l'incertezza di associazione
è rappresentata dal caso reale 58 e dai fixture con destinazioni concorrenti.

### Prima fase, mantenuta distinta dal controllo conclusivo

| Documento | Inizi/richiami grezzi TP/FP/FN, prima → dopo | Note recognizable | Link R/A/U, prima → dopo | Complete | Link errati |
| --- | --- | --- | --- | --- | --- |
| historical | entrambi 3/0/0 → 3/0/0 | 2/3 → 3/3 | 2/1/0 → 3/0/0 | 3/3 → 3/3 | 0 → 0 |
| essays | entrambi 3/0/0 → 3/0/0 | 1/3 → 3/3 | 0/2/1 → 2/0/1 | 3/3 → 3/3 | 0 → 0 |
| technical | inizi 0/0/0; richiami 0/14/0, invariati | nessuna nota | 0/0/14 → 0/0/14 | non applicabile | 0 → 0 |

Per historical, precisione/richiamo stretti dei link: 100%/66,7% → 100%/100%.
Per essays: precisione prima non definita (nessun link riconoscibile), richiamo
0%; dopo precisione 100%, richiamo 66,7%. I richiami autentici sono 3/3
riconoscibili in entrambi i volumi, prima e dopo; precisione 100% sui campioni.
Nel tecnico i falsi richiami **recognizable** passano da 4 a 0, ma rimangono tutti
i 14 falsi candidati grezzi come `ambiguous`/`unresolved`. Non si dichiara
precisione perfetta del rilevamento grezzo: qui è 0/14, mentre il richiamo è
non applicabile in assenza di richiami editoriali veri.

**Limite indipendente non corretto:** nota 58, pagina 37 di essays. Il richiamo è
nel testo stretto a destra di una figura; la nota breve è in basso a sinistra.
Le corsie dei rispettivi bounding box non si sovrappongono. Nota e richiamo sono
riconosciuti e il contenuto è completo, ma manca la prova spaziale per il link,
che resta `unresolved`. Non è stata aggiunta un'eccezione ricavata dal controllo.

### Tre pagine riservate per la conferma finale

| Documento/pagina | Inizi TP/FP/FN | Richiami autentici TP/FP/FN | Link R/A/U | Complete | Note/link sbagliati |
| --- | --- | --- | --- | --- | --- |
| historical, 61 | 2/0/0 | 2/0/0 | 2/0/0 | 2/2 | 0/0 |
| essays, 19 | 1/0/0 | 1/0/0 | 1/0/0 | 1/1 | 0/0 |
| technical, 49 | 0/0/0 | 0/2/0 candidati grezzi | 0/0/2 | non applicabile | 0/0 |

Le tre note autentiche e i loro richiami sono `recognizable`; precisione e
richiamo 100% soltanto per questi tre casi. Nella pagina tecnica i due falsi
candidati sono `(i)` e la sequenza nativa `64` (base ed esponente confluiti);
entrambi ambigui e senza destinazioni. Zero falsi richiami riconoscibili.
Non tutti gli esponenti generano candidati, né è un obiettivo rilevarli come note.
Non è stato calcolato un prima/dopo A1 su queste tre pagine: controllo finale
del modello congelato, distinto dal confronto di regressione.

SHA-256 dei tre sorgenti, verificati invariati dopo l'analisi:

```text
historical d7b2a4ca9a7c167eb22326361f51d0af0d515f9d176486796b8333f90e0e84dd
essays     f1162883f9a0af971a9312242ec2cd31e14225e24ad8c82b2bb5834df130dd23
technical  bcf10f491fafbf88f6557911ddc4e593e3c9be8f692f4f6efa4f95338a827b5e
```

## Intero volume originario: diagnostica, non accuratezza

| Conteggio su 264 pagine | A1 | A2 |
| --- | --- | --- |
| Candidati nota | 171 | 171 |
| Note recognizable / ambiguous | 99 / 72 | 152 / 19 |
| Candidati richiamo | 157 | 157 |
| Richiami recognizable / ambiguous | 120 / 37 | 147 / 10 |
| Link recognizable / ambiguous / unresolved | 78 / 60 / 19 | 145 / 1 / 11 |

Nessun candidato iniziale aggiunto o rimosso; 53 note e 27 richiami acquistano
certezza, nessun riconoscibile precedente viene degradato in questo volume.
Le 171 identità, contenuti, paragrafi, segmenti, ambiti e geometrie sono identici
alla baseline; identici anche i locator e gli offset dei 157 richiami.
Tre note multipagina invariate: 56, 74, 150. Integrità invariata: 163 `bounded`,
6 `potentially_partial`, 2 `undetermined`. Zero proprietà duplicate di righe.
I 1141 U+FFFD nativi, 99 placement con geometria parziale e 108 quad nulli non
sono stati corretti o nascosti. Nessun errore di estrazione/mappatura.

Fuori dalle 18 pagine con ground truth **non si misura precisione**. È noto il
falso inizio preesistente `a` a pagina 172, nella citazione del corpo già esaminata
in A1: resta `recognizable` e `potentially_partial`, senza nuova estensione
multipagina. Non viene introdotto né promosso da A2, ma impedisce di interpretare
152 note riconoscibili come 152 note certamente vere.

## Fixture, test e regressioni

Nuovi 18 PDF sintetici, indipendenti dai nomi e dai numeri del corpus:

| Fixture | Verifica |
| --- | --- |
| year_marker, legal_marker | Anno e numero/anno normativo con apice autentico |
| true_exponent, year_shaped_power | Potenza autentica anche con nota omonima |
| unmatched_superscript | Apice senza destinazione compatibile |
| bibliographic_footnote | Citazione dentro una nota autentica |
| standalone_bibliography | Voci bibliografiche autonome non promosse |
| chapter_restarts | Numero ripetuto fra capitoli |
| late_native_heading | Intestazione tardiva senza riordino nativo |
| two_equal_labels, genuinely_ambiguous | Due destinazioni plausibili conservate |
| repeated_references | Due richiami alla stessa nota |
| short_context, disconnected_short_context | Contesto adiacente utile contro contesto distante |
| no_notes, ordinary_baseline_number | Documento negativo e numero ordinario |
| numeric_suffix_without_citation_context | Corrispondenza numerica insufficiente |
| ordinary_reference_sentence | Prosa ordinaria non scambiata per intestazione |

Il modulo di test contiene anche verifica degli intervalli esatti/insertion
offset, esclusività delle righe e un test che varia `content_integrity` mantenendo
identica la promozione; gli oggetti content/segments sono riutilizzati.

Confrontati tutti i 29 fixture originari e i 16 A1 con le diagnostiche A1:
**45/45 invariati** per inizi, contenuti, segmenti, integrità, paragrafi, posizioni
native, classificazioni e destinazioni. La regressione temporanea di ambito è
stata corretta e coperta dal nuovo test; nessun test precedente indebolito.
Confronto immutabilità ripetuto anche sull'intero volume e sui tre nuovi documenti.

Comandi dalla directory `C:/Users/matte/Desktop/fuPDF`:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py tests/test_document_ir.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py -q
# 166 passed in 8.23s

.venv\Scripts\python.exe -m experiments.m25_note_detection 'tmp/m25_2a/real/prova con note.pdf' tmp/m25_2a/real/a2/full_detection.json
# exit 0: 264 pagine, 171 note, 157 richiami, nessuna mappatura inesatta

.venv\Scripts\python.exe -m tests.m25_note_fixtures tmp/m25_2a/real/a2/regression/legacy_fixtures --diagnostics
.venv\Scripts\python.exe -m tests.m25_note_content_fixtures tmp/m25_2a/real/a2/regression/new_fixtures
# entrambi exit 0

.venv\Scripts\python.exe tmp/m25_2a/real/a2/evaluate_original.py
.venv\Scripts\python.exe tmp/m25_2a/real/a2/final_corpus_check_v2.py
.venv\Scripts\python.exe tmp/m25_2a/real/a2/confirmatory_check.py
.venv\Scripts\python.exe tmp/m25_2a/real/a2/audit_regressions_v2.py
# tutti exit 0; valutazioni sigillate e audit 45/45 PASS

git diff --check
# PASS; controllati separatamente anche i file nuovi non tracciati
```

Full suite/build/release intenzionalmente non eseguite, come richiesto.
Nessun test Adobe necessario per questa diagnostica; nessuna nuova dichiarazione
di compatibilità Acrobat/InDesign o gate manuale editoriale eseguito qui.

## Diagnostica e file modificati

Schema 2 mantenuto, proiezione esplicita schema 1 mantenuta; cambia soltanto
l'identificatore dell'algoritmo: `m25.2a.2-editorial-evidence-v1`. Evidenze nuove
ispezionabili nei candidati, stati di identificazione/link/integrità separati.
Le evidenze di sospetto iniziale rimangono anche quando vengono superate.

| File interessato in questo incarico | Scopo |
| --- | --- |
| [note_links.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/note_links.py) | Nuova fase pura di corroborazione e idoneità al link |
| [note_detection.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/note_detection.py) | Invocazione dopo ownership; riuso delle regole di link |
| [note_evidence.py](C:/Users/matte/Desktop/fuPDF/src/pdf_annotator/domain/note_evidence.py) | Solo identificatore dell'algoritmo; DTO/schema invariati |
| [m25_note_link_fixtures.py](C:/Users/matte/Desktop/fuPDF/tests/m25_note_link_fixtures.py) | Generazione 18 casi |
| [test_note_links.py](C:/Users/matte/Desktop/fuPDF/tests/test_note_links.py) | Test dei nuovi comportamenti e invarianti |
| [PROJECT_SPEC.md](C:/Users/matte/Desktop/fuPDF/PROJECT_SPEC.md), [ARCHITECTURE.md](C:/Users/matte/Desktop/fuPDF/ARCHITECTURE.md) | Perimetro A2 e regole della fase pura |
| [ACCEPTANCE_TESTS.md](C:/Users/matte/Desktop/fuPDF/ACCEPTANCE_TESTS.md), [ROADMAP.md](C:/Users/matte/Desktop/fuPDF/ROADMAP.md) | AT-NLINK-01..04 e incarico corrente |
| [M25_2A_2_REPORT.md](C:/Users/matte/Desktop/fuPDF/M25_2A_2_REPORT.md) | Risultati e limiti |

Le modifiche A1 preesistenti non sono attribuite a questo incarico. In particolare,
hash invariati per note_content.py, worker/note_evidence.py e i moduli M24/IR
congelati in `frozen_hashes.json`. CLI diagnostica e vecchi test/fixture invariati.
Nessun cambiamento alla pipeline multimodale, annotazioni, UI, IPC o documenti.

Evidenze riproducibili locali sotto la directory A2:

- `sample_evaluation.json`, `full_summary.json`: regressione originale.
- `corpus_plan.json`, `confirmatory_plan.json`, inventari nativi e render:
  selezione e fonte della trascrizione.
- `*.ground_truth.json` e relativi `.sha256`: riferimenti aggiuntivi separati.
- `*.before.json`, `*.after.json`, `*.confirmatory.after.json`: diagnostiche.
- `preliminary_evaluation.json`, `independent_evaluation.json`,
  `confirmatory_evaluation.json`: fasi mantenute distinte.
- `final_rules_freeze.json`, `final_rules_freeze_v2.json`: prima versione e
  versione finale congelata, non sovrascritte.
- `regression_audit.json`: immutabilità, ownership e vecchi 45 fixture.

## Accettazione, limiti e maturità

| Requisito | Esito |
| --- | --- |
| AT-NLINK-01 | PASS: anni/norme corroborati, potenze e numeri negativi |
| AT-NLINK-02 | PASS nei fixture e campioni: bibliografia distinta, ripetizioni, ambiguità e molteplicità |
| AT-NLINK-03 | PASS: contesto nativo breve, intervalli e indipendenza dall'integrità |
| AT-NLINK-04 | PASS: 20 complete, nessun falso inizio/link errato nel campione, controlli indipendenti distinti, 45 regressioni |
| AT-NOTE-01..05 / AT-NCONT-01..05 | Regressioni locali PASS, nessun nuovo gate Adobe dichiarato |
| M24 / AT-IR-01..04 | Test mirati PASS, sorgenti congelati invariati |

Miglioramento misurabile senza perdita del contenuto o nuovi link sbagliati nei
campioni annotati. Il comportamento prudente su destinazioni multiple rimane
verificato; il caso indipendente con immagine rimane irrisolto. La diagnostica
è più utile, ma **non autorizza ancora una separazione automatica delle note**:
il falso inizio preesistente e i candidati matematici grezzi mostrano che
`recognizable` e `bounded` non costituiscono certificazioni universali.

Limiti residui: lessico temporale/normativo/matematico finito e soprattutto
italiano/inglese; un veto lessicale matematico può essere troppo prudente anche
in prosa non matematica; bibliografie senza titoli canonici o scope nel flusso
nativo possono restare incerti. La corsia richiesta ai link perde layout con
figure flottanti. Scansioni escluse, Unicode e geometrie parziali non riparati.
Non sono validate generalizzazioni a ogni endnote, lingua, impaginazione o
riavvio di numerazione reale. I controlli finali comprendono solo tre note nuove.

Per valutare la maturità verso M25.2b servono più pagine tenute fuori dallo sviluppo,
più layout con note finali/colonne/figure e una decisione esplicita sulla politica
di revisione dei candidati e sui mapping futuri. Nessuna progettazione operativa,
separazione, popolazione IR o conversione DOCX è stata iniziata. Il branch resta
aperto per esame del report; consolidamento e milestone successive richiedono
un nuovo incarico.
