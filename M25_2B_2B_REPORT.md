# M25.2b.2b — Ricostruzione M24 con separazione non distruttiva delle note

Data: 26 novembre 2026. Branch mantenuto: `codex/m25-2b1-note-projection`.
HEAD invariato: `1518c9df87bbec850ccc2c59a9acddb72ca9aa29`.

Implementato il percorso sperimentale esplicito. Il corpo è privo degli intervalli
attribuiti dalla proiezione alle note ammesse, con verifica tramite provenienza
nativa e contabilità completa. M24 ordinario rimane predefinito e coincide con
le baseline precedenti all'intervento. Nessun commit, merge o push.

## 1. Architettura dell'integrazione

L'adapter puro `domain.projected_reconstruction.reconstruct_projected` combina:

1. `NoteProjection` M25.2b.1, conservata nel risultato con gli oggetti originali;
2. `NativeM24Context`: sorgente nativo autorevole, binding di blocchi/righe e
   interruzioni M24 originali, distinte fra paragraph e protected;
3. selezione degli intervalli nativi e pianificazione dei confini;
4. l'unico `normalize_page_text`, chiamato una volta per pagina selezionata;
5. gli esistenti `reconstruct_paragraphs` e `build_batches`, con ledger opzionale.

La selezione precede la normalizzazione. Non vengono cercate o rimosse stringhe
nei paragrafi normalizzati. Non esiste un normalizzatore alternativo per frammenti.
`ProjectedReconstruction` è distinto dai DTO pubblici M24: conserva pagine,
ricostruzione, batch, proiezione, ledger, decisioni sui confini, riferimenti,
provenienza dei paragrafi e contabilità per pagina.

La preparazione offline riusa gli estrattori esistenti. `extract_page` può
raccogliere il contesto con un parametro esplicito `capture`; riusa il traversal
DICT di M24. La nuova chiamata è nel solo esperimento offline, non nelle
operazioni applicative. Un solo documento PDF è posseduto dal processo offline
sul suo thread principale; nessun oggetto PyMuPDF attraversa IPC o thread.

## 2. Modalità di attivazione

Chiamata di dominio: `reconstruct_projected(projection, tuple(contexts))`.
Strumento offline:

```powershell
.venv\Scripts\python.exe -m experiments.m25_projected_reconstruction INPUT.pdf OUTPUT.json
```

Il comando verifica input/output distinti anche per alias/hardlink, apre il PDF
senza salvarlo, controlla SHA-256 prima/dopo e scrive una diagnostica separata.
Documenti protetti, riparati o incompatibili vengono rifiutati. Il comando non
modifica il PDF e non abilita funzionalità dell'applicazione.

Nessun nuovo parametro UI, operazione IPC, revisione IA o attivazione automatica.
`capture=None` e `ledger=None` rimangono i valori ordinari.

## 3. Contratto della ricostruzione con note separate

Contratto nativo verificato: `content-only-text-sort-false-unicode-v1`, offset
Unicode `[start,end)` locali alla pagina fisica, prima della normalizzazione.
La cattura M24 confronta il testo estratto con `TextPage.extractText(sort=False)`;
l'adapter verifica inoltre uguaglianza con `PageEvidence.native_text`, identità
e intervalli delle righe, mapping esatto e interruzioni LF valide. Non basta usare
lo stesso motore PDF per presumere che gli offset coincidano.

Sono richieste pagine consecutive da 1: un sottoinsieme sparso non può simulare
adiacenze fisiche. Il risultato appartiene all'estrazione corrente. Gli ID dei
paragrafi sono quelli della nuova ricostruzione; non sono identità permanenti e
non devono coincidere con gli ID del percorso ordinario.

La policy B1 non è stata modificata. L'adapter e il validatore confrontano la
proiezione ricevuta con il risultato della policy originale. Candidati esclusi
restano input residuo; non vengono recuperati automaticamente. Residuo significa
testo non classificato: comprende anche testatine, bibliografie e note non
riconosciute. Le note ammesse conservano candidati, ID logici e segmenti originali.
Il testo diagnostico delle note è quello M25 già esistente; gli intervalli fisici
restano autorevoli, senza normalizzazione delle note o correzioni Unicode.

## 4. Politica dei separatori e dei confini

`projected_boundaries` lavora nell'ordine nativo, senza riordinamento geometrico.
Le zone di esclusione si estendono soltanto sui gap/separatori fino alle righe
residue confinanti. Le righe di candidati esclusi sono protette anche quando
contengono soltanto spazi.

| Situazione | Decisione |
| --- | --- |
| Nota fra due porzioni residue nella stessa pagina | Confine rigido, con incertezza esplicita |
| Esclusione iniziale | Nessun paragrafo vuoto iniziale |
| Pagina composta solo da note | Pagina selezionata vuota; non collega corpi lontani |
| Esclusione finale | Chiusura conservativa, salvo continuità supportata |
| Continuazione supportata fra pagine | Mantiene aperto il corpo e riusa M24 |
| Nessun LF nativo disponibile per un confine rigido | LF sintetico con contesto, senza fonte nativa inventata |

Un LF residuo reale viene riutilizzato quando disponibile. Gli altri separatori
esterni non vengono attribuiti alla nota: rimangono contabilizzati nel root e in
operazioni `exclude` verso un sink separato. Nel caso CRLF viene mantenuta distinta
la contabilità del CR; il controllo del confine originale considera l'offset LF.
Le esclusioni delle righe delle note usano sink distinti per nota.

Gli offset paragraph/protected originali vengono trasferiti attraverso copie
affini esatte. Si aggiungono i confini strutturali rigidi e si normalizza l'intera
pagina selezionata, preservandone il contesto. Nessuna sillabazione attraversa
un gap interno escluso. L'uso di `find` nella selezione riguarda soltanto un LF
nativo nei gap già identificati, mai l'allineamento o la rimozione del testo.

## 5. Paragrafi multipagina

Una nuova adiacenza fra pagine può continuare soltanto con evidenze convergenti:
confine nativo disponibile, non paragraph/protected, almeno tre parole in entrambe
le righe residue, coda non chiusa da punteggiatura finale, ingresso minuscolo non
indentato, font comune, corpo e margine compatibili, testo orizzontale.

In assenza di queste condizioni si registra `separate_across_page` con ragioni
esplicite e si chiude il corpo precedente. Se le condizioni non sono cambiate
dalla selezione, resta il comportamento M24. Non si eliminano testatine o numeri
di pagina per ottenere artificialmente una continuità.

I test coprono continuità supportata su due/tre pagine, nota finale, continuazione
iniziale, nuova nota dopo una continuazione, pagina intermedia senza note e
pagina composta soltanto da note. La nota multipagina resta un unico oggetto con
i segmenti originali; nessun segmento contribuisce al corpo.

Queste condizioni sono euristiche conservative, non una dimostrazione semantica
della paragrafazione. Possono spezzare continuazioni autentiche, in particolare
con testatine, contesti brevi, maiuscole o geometria incompatibile.

## 6. Collegamento dei richiami

Ogni `ProjectedReference` conserva il `SemanticReference` originale, quindi
testo, intervallo nativo, candidati di destinazione, stato del collegamento ed
eventuali ragioni di ambiguità. Nessun numero viene reinserito come testo sintetico.

La posizione normalizzata deriva dall'intersezione fra intervalli del richiamo e
contributi affini della provenienza del paragrafo. Sono richieste copertura
completa, univocità, continuità degli offset e corrispondenza del testo nel punto
calcolato. Non si cerca una stringa uguale in un altro punto del documento.
Se queste condizioni mancano, `locations` è vuoto e lo stato normalizzato è
`unresolved`; il riferimento nativo rimane disponibile. Un test verifica
esplicitamente che una provenienza nativa non verificata non produca offset stimati.

Sul documento di sviluppo sono mappati esattamente tutti i **157 candidati di
richiamo**. Questo non risolve i collegamenti editoriali: restano 145 link
`recognizable`, 11 `unresolved` e uno `ambiguous`. Posizione testuale e affidabilità
del collegamento sono stati separati, conservati anche nel JSON.

## 7. Provenienza e validazione del ledger

Il primo stage consuma l'intero root nativo, distinguendo copie residue,
`admitted_note_text`, `unused_native_separator` e inserti di confine. Le esclusioni
strutturali sono `exclude`, non cancellazioni di normalizzazione `delete`.
Gli stage successivi sono quelli effettivi di M24 e della ricostruzione.

`validate_projected` verifica:

- reversibilità, policy e attribuzioni esclusive della proiezione;
- binding sorgente/righe, pagine e contabilità completa nativo = note + residuo;
- residuo = copiato + separatori non utilizzati;
- selezionato = copiato + separatori sintetici;
- conformità delle operazioni di selezione alla proprietà originale;
- conservazione come input di tutti i range validi dei candidati esclusi;
- replay del ledger contro le pagine e i paragrafi realmente prodotti;
- provenienza completa dei paragrafi, senza sovrapposizione con note ammesse;
- corrispondenza dei contributi nativi con il testo prodotto e contesto per i sintetici;
- riferimenti ricalcolabili dalla provenienza e batch che condividono i paragrafi.

Incoerenze producono errori espliciti; non esiste fallback sperimentale silenzioso.
Il percorso ordinario rimane utilizzabile. L'oggetto conserva i root originali;
il ledger mantiene hash/lunghezze intermedi, non copie complete per ogni stage.
`NativeOriginResolver` indicizza localmente il ledger completato per ripetute
composizioni: nessuna cache globale, identità permanente o grafo per carattere.

Sul PDF di sviluppo: **264 root, 4.918 unità, 1.043 stage, 41.120 operazioni,
1.866 output verificati, zero sovrapposizioni nota/corpo e zero errori di integrità**.
L'audit indipendente dei range GT ha verificato 101 intervalli delle 20 note,
11 intervalli delle cinque note historical e quattro intervalli delle quattro
note essays. I range ammessi sono esclusi dal corpo per proprietà nativa; quelli
GT di essays 58/59 non hanno alcuna esclusione strutturale.

## 8. File modificati

Nuovi file di questa fase:

- `src/pdf_annotator/domain/projected_boundaries.py`: contesto e policy dei confini.
- `src/pdf_annotator/domain/projected_reconstruction.py`: adapter, risultato, mapping e validazione.
- `src/pdf_annotator/domain/projected_reconstruction_json.py`: diagnostica compatta schema 1.
- `experiments/m25_projected_reconstruction.py`: comando offline esplicito.
- `tests/m25_projected_reconstruction_fixtures.py`: casi di integrazione nativi.
- `tests/test_projected_reconstruction.py`: test della ricostruzione/provenienza e CLI.
- `M25_2B_2B_REPORT.md`: questo report.

Estensioni mirate a file già presenti nel working tree:

- `normalization_trace.py`: input intermedi verificati per lunghezza/hash, oltre ai root.
- `normalization_ledger.py`: indice locale per composizione ripetuta, stesso contratto pubblico.
- `worker/structured_text.py`: cattura opzionale del contesto, disattivata per default.
- `experiments/m25_note_detection.py`: parametri opzionali per riusare estrazione e contesto.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`: fase esplicita e AT-NSEP-01..06.

Il confronto con lo snapshot iniziale distingue queste estensioni dal lavoro B1/B2a
preesistente. Non sono stati modificati ulteriormente `note_projection.py`, la sua
policy/diagnostica, i report B1/B2a, i test/fixture precedenti, il normalizzatore
`domain/structured_text.py`, `text_batching.py`, `paragraph_evidence.py` o i moduli
DocumentIR. Le modifiche B2a già presenti in alcuni di questi file sono preservate.

Baseline, script di misurazione/audit, diagnostiche e ground truth rimangono sotto
`tmp/`, ignorato da Git. I PDF reali restano nei percorsi originali; non sono stati
aggiunti al progetto o tracciati. Tutto il nuovo lavoro resta non committato.

## 9. Nuovi test e fixture

Fixture nativi costruiti riusando i DTO e i generatori B1, con oltre 20 scenari:
assenza di note, nota semplice, due consecutive, multiparagrafo, due/tre pagine,
continuazioni finale/iniziale, nuova nota successiva, separatori isolati, righe
vuote, gap interni, sillabazione, apici Unicode, più richiami, candidati esclusi
o parziali, Unicode complesso, CRLF, confine confermato/incerto, testo uguale nel
corpo e nella nota, pagina solo note, pagina intermedia senza note, assenza di
separatore nativo e spazi appartenenti a un candidato escluso.

I controlli ispezionano gli intervalli e il ledger, includono input incompatibili,
statistiche/provenienza/riferimenti corrotti, esclusione falsamente riclassificata
come delete, pagine mancanti, determinismo e import di dominio senza PDF/Qt/DOCX.
Il test CLI verifica una nota multipagina, hash sorgente e protezione degli alias.
Preservati tutti i test e generatori precedenti M25.2a, B1 e B2a.

Comando finale mirato:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_projected_reconstruction.py tests/test_normalization_ledger.py tests/test_structured_text.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_document_ir.py tests/test_note_projection.py tests/test_note_links.py tests/test_note_content.py tests/test_note_detection.py -q
```

Esito: **342 test PASS**, di cui 59 nuovi test di integrazione B2b.
La full suite non è stata eseguita, come richiesto. Nessuna build/release.
Nessuna nuova dipendenza. AT-NSEP-01..06: PASS con i limiti reali documentati sotto.
Nessun nuovo gate manuale Acrobat/InDesign è richiesto per questo adapter senza
mutazioni PDF; tali verifiche non sono state eseguite e non si estendono le
precedenti dichiarazioni di interoperabilità.

## 10. Confronto con M24 standard

Prima delle modifiche sono stati salvati pagine, ricostruzione completa, porzioni,
offset sintetici, batch e diagnostica DocumentIR per tutti i cinque PDF.
`baseline_manifest.json` sigilla hash dei PDF e delle baseline JSON.
Il confronto finale è esatto su tutti questi output, non soltanto sui conteggi.
La cattura opzionale del contesto produce inoltre gli stessi `PageText` ordinari.

| Documento | Pagine | Paragrafi ordinari → separati | Multipagina ordinari → separati | Batch ordinari → separati |
| --- | ---: | ---: | ---: | ---: |
| development | 264 | 1.604 → 1.602 | 163 → 109 | 51 → 47 |
| historical | 272 | 954 → 926 | 219 → 95 | 65 → 59 |
| essays | 252 | 1.446 → 1.454 | 104 → 86 | 37 → 36 |
| technical | 176 | 62 → 62 | 36 → 36 | 32 → 32 |
| prova.pdf | 12 | 105 → 105 | 4 → 4 | 4 → 4 |

`prova.pdf` conserva esattamente i batch **33/31/20/21**, anche con adapter
attivato perché non ha note ammesse. Quando ci sono esclusioni, il numero dei
paragrafi può aumentare per i confini conservativi o diminuire eliminando le
porzioni delle note. Non è stato imposto artificialmente un numero atteso.

DocumentIR non è popolato con note; i suoi moduli e i suoi output ordinari sono
invariati. Nessuna modifica funzionale alla revisione IA o pipeline multimodale,
alle annotazioni, alla UI o alla conversione DOCX.

## 11. Risultati sull'intero PDF di sviluppo

SHA-256 di `prova con note.pdf`:
`10b47a6192d141eae0f8b3c6f2e1aa093b4e0131f143357b49ff0ec71ea8d407`.
Verificate tutte le **264 pagine**, non solo il campione GT.

| Proprietà | Baseline B1 | B2b |
| --- | ---: | ---: |
| Candidati | 171 | 171 |
| Ammessi | 140 | 140 |
| Esclusi | 31 | 31 |
| Caratteri nativi | 596.447 | 596.447 |
| Caratteri delle note ammesse | 40.595 | 40.595 |
| Caratteri residui | 555.852 | 555.852 |

Le 20 note GT sono ammesse e i loro 101 range fisici sono interamente separati,
senza contributi al corpo. Verifica specifica: nota 53 a p25; 56 con segmenti
p30–31; 74 con segmenti p101–102; 150 con segmenti p224–225. Il falso candidato
`a` a p172 resta escluso dalla separazione e nel residuo, senza promozione automatica.

613 caratteri di separatore residuo non utilizzati sono contabilizzati come
esclusioni strutturali distinte. Nessun confine sintetico necessario in questo
PDF. Sono presenti 74 chiusure di coda e 11 gap interni rigidi; le 74 decisioni
`separate_across_page` descrivono anche il rapporto con la pagina successiva e
non vanno contate come altrettanti gap aggiuntivi. Le ragioni interpagina sono
42 confini protetti originali, 29 paragraph end originali e tre contesti brevi.
Nessuna nuova continuità interpagina è stata ammessa dall'euristica su questo
PDF; restano 109 paragrafi multipagina ottenuti dal percorso M24 condiviso.

Il risultato **20/20 riguarda il campione di sviluppo già utilizzato**. Non è
un test cieco e non dimostra affidabilità universale del riconoscimento,
dell'ammissibilità o della nuova paragrafazione. I 140 ammessi restano ipotesi
reversibili della policy, non 140 note certificate manualmente.

## 12. Risultati sugli altri documenti reali

Ripetuti controlli sull'intero contenuto dei volumi disponibili. Le GT precedenti
sono riusate come regressione, non presentate come nuova valutazione cieca.

| Documento | Candidati / ammessi / esclusi | Nativi / note / residui | Richiami con posizione esatta |
| --- | --- | --- | ---: |
| historical, 272 pagine | 330 / 291 / 39 | 731.694 / 47.847 / 683.847 | 327 |
| essays, 252 pagine | 60 / 53 / 7 | 431.544 / 2.633 / 428.911 | 59 |
| technical, 176 pagine | 17 / 0 / 17 | 461.650 / 0 / 461.650 | 55 |

Historical: le cinque note GT 15, 8, 9, 2, 3 restano ammesse; audit completo dei
loro range. Essays: 20 e 24 restano ammesse; **58 e 59 a p37 restano escluse e
non vengono eliminate**, anche nei range della GT. Le ragioni restano quelle B1:
58 senza richiamo affidabile; 59 senza contenuto delimitato/evidenza di delimitazione.
Il richiamo di 59 resta mappato nel corpo senza promuoverne la nota.

Technical non ha note ammesse, quindi pagine/corpo/batch sperimentali coincidono
con M24. I suoi 55 candidati di richiamo restano link irrisolti, pur essendo
localizzati esattamente nel testo; non diventano note o collegamenti corretti.
Historical conserva 13 link irrisolti; essays due irrisolti e uno ambiguo.

Tutti i documenti passano replay, copertura e disgiunzione nativa nota/corpo.
SHA-256 dei cinque PDF e delle sette GT invariati. La GT di sviluppo conserva
SHA-256 `fe18faf85d571934980256cfdda6ecee36fe534f73012919e8cdb8b553999e95`.
Gli altri hash sono nel manifest e in `tmp/m25_2b2b/validation.json`.

## 13. Differenze, anomalie e casi irrisolti

- I confini conservativi possono aumentare la frammentazione del corpo: la
  riduzione dei multipagina non è una misura di miglioramento semantico.
- Restano falsi candidati, note autentiche escluse, link ambigui/irrisolti,
  limiti di ordine nativo e di estrazione/geometria già documentati da M25.2a/B1.
  La selezione non corregge tali fenomeni e non classifica il residuo come prosa.
- Font, margini e minuscole sono evidenze di continuità, non prove linguistiche.
  Rotazioni, colonne, testatine e contesti brevi possono impedire la continuità.
- U+FFFD, combinazioni Unicode, apici e caratteri non recuperabili restano
  invariati; nessun OCR, correzione Unicode o ricostruzione del testo PDF.
- Una mappatura non esatta interrompe l'esperimento oppure lascia il singolo
  riferimento normalizzato irrisolto, secondo il contratto; non si stima un offset.
- JSON e risultati non sono un nuovo formato DocumentIR né un input IA attivo.

Verifiche offline riproducibili conservate in `tmp/m25_2b2b/`:

```powershell
.venv\Scripts\python.exe -m tmp.m25_2b2b.validate_real
.venv\Scripts\python.exe -m tmp.m25_2b2b.audit_gt
.venv\Scripts\python.exe -m tmp.m25_2b2b.memory
.venv\Scripts\python.exe -m tmp.m25_2b2b.benchmark_standard
git diff --check
```

Esiti: exit 0; cinque baseline esatte, audit GT superato e misure salvate.
Il controllo whitespace include separatamente i file non tracciati con
`git -c core.autocrlf=false diff --no-index --check -- /dev/null <file>`.
Nessuna modifica estranea rilevata rispetto allo snapshot iniziale; conservati
il branch, HEAD e tutto il lavoro precedente non consolidato.

## 14. Prestazioni e memoria

Misure locali, senza profiler per i tempi della seguente tabella. Preparazione
comprende estrazione delle evidenze native/geometriche, contesto M24, riconoscimento
e proiezione; adapter comprende selezione, ledger, normalizzazione, ricostruzione,
provenienza e validazione. Non comprende la scrittura JSON. Il percorso ordinario
misurato comprende estrazione, ricostruzione e batching, senza diagnostica.

| Documento | M24 ordinario, s | Preparazione sperimentale, s | Adapter, s | JSON, byte |
| --- | ---: | ---: | ---: | ---: |
| development | 1,188 | 29,156 | 3,447 | 5.001.545 |
| historical | 2,100 | 36,902 | 4,214 | 5.923.515 |
| essays | 1,380 | 15,203 | 0,985 | 3.325.304 |
| technical | 0,932 | 16,145 | 1,419 | 3.422.762 |
| prova.pdf | 0,144 | 2,197 | 0,155 | 309.382 |

Queste sono osservazioni singole, con variabilità di carico/cache; non soglie
prestazionali. Un A/B intercalato su tre ripetizioni confronta il worker ordinario
pre-intervento preservato con quello attuale: mediane 2,807 s prima e 2,543 s dopo,
output esatti, intervalli osservati 1,15–2,88 s. Non emerge un rallentamento
ordinario misurabile in questa prova; la variabilità non autorizza a dichiarare
un'accelerazione. Il nuovo ramo ordinario aggiunge soltanto un controllo opzionale,
senza estrazioni, ledger o diagnostiche supplementari.

Memoria misurata sull'intero PDF development, in **processi Windows separati**,
con `GetProcessMemoryInfo`, includendo allocazioni native del motore PDF:

| Processo / fase | Working set corrente | Picco cumulativo working set |
| --- | ---: | ---: |
| Ordinario dopo ricostruzione | 60.563.456 byte | 66.523.136 byte (63,44 MiB) |
| Sperimentale dopo preparazione | 430.247.936 byte | 430.817.280 byte (410,86 MiB) |
| Sperimentale dopo adapter | 462.499.840 byte | 464.056.320 byte (442,56 MiB) |
| Sperimentale con payload diagnostico | 472.670.208 byte | 474.427.392 byte (452,45 MiB) |

I picchi sono del processo e cumulativi, non heap Python esclusivo dell'adapter.
L'incremento corrente fra preparazione e adapter è 32.251.904 byte; non è una
misura isolata delle sole allocazioni temporanee. Il costo dominante è la
preparazione con le evidenze native/geometriche già previste dal riconoscitore.
Un tentativo iniziale con tracemalloc rallentava fortemente la misura: non è
usato per stimare i tempi reali o sostituire questi picchi Windows.

Il risultato trattiene root/proiezione per reversibilità e il ledger compatto.
Il JSON non duplica geometrie per carattere; contiene paragrafi/provenienza,
esclusioni native, note/richiami, confini e riassunto del ledger. Il costo totale
resta significativo: questa fase prova un percorso offline esplicito, senza
dimostrare ancora scalabilità per un'attivazione applicativa generale.

## 15. Contratto proposto per M25.2b.3

Solo proposta, nessuna implementazione o popolamento DocumentIR avviato:

1. Consumare un `ProjectedReconstruction` validato e legato all'identità della
   medesima estrazione/revisione, verificando il contratto nativo e i suoi hash.
2. Mantenere distinti corpo M24, ipotesi di note ammesse, candidati esclusi,
   segmenti fisici, richiami e stato del link; non convertire recognizable in certezza.
3. Importare offset del corpo esclusivamente dalle provenienze composte del ledger,
   senza trasferire ID ordinari dopo la separazione o stimare corrispondenze testuali.
4. Conservare esclusioni/separatori, contributi sintetici, confini e incertezze,
   con riferimenti nativi anche per mappature normalizzate irrisolte.
5. Definire separatamente schema/versionamento IR, attivazione esplicita,
   compatibilità con il ramo ordinario e limiti di memoria/cancellazione prima
   di collegare una pipeline applicativa o la revisione IA.

M25.2b.3 resta subordinato alla revisione di questo report e a un incarico esplicito.
