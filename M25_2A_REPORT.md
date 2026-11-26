# M25.2a — Analisi strutturale delle note native

## Implementato

- `git fetch origin` eseguito; `main...origin/main`: **0 / 0**. Working tree
  iniziale pulito, base `230563e`. Branch `codex/m25-2a-note-detection`.
- Riconoscitore deterministico offline di candidati footnote/endnote, sezioni
  di note finali e richiami. Nessuna modifica a M24, DocumentIR, UI, annotazioni
  o pipeline multimodale. Nessuna dipendenza aggiunta.
- Nuovi criteri AT-NOTE-01..05 nei documenti normativi; regressioni locali
  AT-TEXT-03/04/07/08/09 e AT-IR-01..04.

## Algoritmo e indizi

L'adattatore worker riusa `base_textpage`, `EXTRACTION_FLAGS`, `page_bounds` e
`character_quad`. Estrae il testo content-only in ordine `sort=False` e le
stesse righe RAWDICT, con blocco/riga, font, dimensione, flag, baseline e quads.
Una seconda estrazione content-only con `TEXT_COLLECT_VECTORS` raccoglie i
rettangoli sottili dei tratti grafici come possibili separatori. Questi non
sono una prova semantica della presenza di note. Non viene usato `get_drawings`,
che nella versione installata cambia temporaneamente la rotazione ed esegue
anche le appearance delle annotazioni.

Il dominio puro combina:

- Prefisso numerico, alfabetico, romano o simbolico seguito da prosa.
  Lettere e numeri romani senza delimitazione richiedono uno span distinto
  in apice: parole comuni come «il», «di», «e» non diventano etichette di note.
- Dimensione inferiore rispetto al corpo, stimato con una moda pesata per
  caratteri; supporto locale nelle righe sovrapposte orizzontalmente.
- Presenza di corpo sovrastante nella stessa zona orizzontale e/o di un
  separatore vicino, oltre a eventuali richiami compatibili.
- Continuità delle righe in ordine nativo, dimensione simile, interlinea e
  rientro compatibili. Un gap più grande registra un'ipotesi di nuovo paragrafo.
- Intestazioni «Note», «Notes», «Endnotes» e varianti limitate, successioni
  numeriche e richiami precedenti; capitoli esplicitamente numerati forniscono
  ipotesi di ambito. Il titolo da solo lascia la sezione ambigua.
- Conflitti espliciti per footer ripetuti, elenchi numerati, esercizi con
  segnaposto, bibliografia, formule e testo monospaziato.

Nessun singolo indizio basta a rendere riconoscibile una nota. Una nota con
sola etichetta più corpo ridotto resta ambigua. Non esiste una fascia inferiore
fissa; i test comprendono note a metà pagina e colonne scritte in ordine
nativo destra-prima. Le geometrie valutano compatibilità, senza riordinare il
testo. «recognizable» è l'esito di regole riproducibili, non una percentuale
di accuratezza o una conferma editoriale.

I richiami usano caratteri, apice tipografico/Unicode, parentesi e contesto.
Gli esponenti matematici espliciti restano senza collegamento. Le associazioni
usano etichetta e pagina/zona per le footnote, oppure l'ambito di capitolo
ipotizzato e la precedenza nativa per le endnote. Tutti i candidati compatibili
restano elencati: non viene scelto un vincitore fra duplicati. Una nota può
avere più richiami o nessuno; `status` della nota/del richiamo e `link_status`
sono separati. Il link è riconoscibile solo con un unico candidato supportato
e intervalli nativi disponibili; gli altri casi sono ambigui o irrisolti.

## Diagnostica, offset e geometrie

Comando offline:

```powershell
.venv\Scripts\python.exe -m experiments.m25_note_detection INPUT.pdf OUTPUT.json
```

Il processo standalone possiede un PDF aperto senza salvataggi, sul solo thread
principale. Non si collega alla GUI né crea nuovi worker dell'applicazione.
Rifiuta PDF protetti, anche con sola password proprietario e password utente
vuota, PDF riparati e coincidenze/alias tra input e output.

JSON interno `schema_version=1`, algoritmo `m25.2a-conservative-v1`:

- `pages`: testo nativo, inventario di righe/span, dimensioni e separatori;
- `notes`: tipo, pagina fisica, testo originale multilinea, etichetta,
  intervalli/coordinate, ipotesi di paragrafi, indizi, stato e richiami candidati;
- `references`: contesto, etichetta visibile, intervallo separato dalla posizione
  d'inserimento, geometria, candidati nota e stato indipendente del collegamento;
- `sections`: intestazione, posizione, indizi, stato e membri candidati.

Gli offset sono Unicode Python `[start,end)` nel testo nativo della pagina,
prima delle trasformazioni M24, con contratto nominato. Sono usati soltanto se
le righe RAWDICT concatenate con LF coincidono esattamente con il testo nativo.
Altrimenti sono `null`, con avviso esplicito e intervalli locali alle righe
ancora disponibili. Il fallback dell'adattatore è verificato con mismatch
controllato. La geometria di un glifo espanso in più code point non viene
spacciata per geometria esatta dei singoli caratteri.

`bbox` è il rettangolo della riga contenente il range; i quads descrivono il
range selezionato. Geometrie in punti PyMuPDF canonici non ruotati. L'offset
del richiamo precede l'etichetta; l'intervallo visibile comprende anche le
parentesi nei marcatori `[1]` e `(1)`. Non viene inferita alcuna corrispondenza
con gli offset normalizzati M24. I quads dei candidati sono esportati senza
duplicare quelli di tutti i glifi nell'inventario generale delle pagine.

## PDF sintetici e JSON consegnati

**29 PDF, 36 pagine**, generati in `tmp/m25_2a/synthetic/`, ognuno con JSON
omonimo. La directory è esclusa da Git; i fixture sono riproducibili dal codice.
Indice completo con percorsi e SHA-256: `tmp/m25_2a/manifest.json`.

| Casi richiesti | Fixture principali | Esito |
| --- | --- | --- |
| Nota semplice, apice | `simple`, `superscript` | una nota, richiamo e link riconoscibili |
| Due note, richiamo ripetuto | `two_notes` | due note, tre richiami, identità distinte |
| Più righe | `multiline` | due righe nella stessa nota |
| Più paragrafi | `multiple_paragraphs` | tre righe, due paragrafi candidati |
| Numero di pagina, nessuna nota | `page_number`, `no_notes` | nessuna nota o richiamo inventato |
| Fine capitolo | `chapter_endnotes` | due note finali con richiami |
| Ripartenza da 1 | `numbering_restart` | etichette ripetute, ambiti e ID distinti |
| Richiamo ambiguo | `ambiguous_reference` | due note riconoscibili, link ambiguo |

Altri fixture: `orphan_midpage`, `columns_native_order`, `math_exponent`,
`title_only`, `bibliography_ambiguity`, `unscoped_restart`, `symbol_label`,
`letter_label`, `roman_label`, `bracket_label`, `parenthesis_label`,
`unicode_superscript`, `repeated_footer`, `bare_words`, `numbered_exercises`,
`crop_rotation_0/90/180/270`.

Controlli aggiuntivi: intervalli di tutti i candidati verificati contro il
testo nativo; font/geometria canonica; commenti esclusi dal testo e dai
separatori; oggetti PDF, rotazioni, stato clean e risultati M24 identici
prima/dopo estrazione; determinismo della CLI; protezione input/hard-link;
assenza di import Qt/PyMuPDF nel dominio. Riepilogo di preservazione per ogni
fixture: `tmp/m25_2a/synthetic/preservation.json`.

Controllo visivo tramite Poppler di `multiple_paragraphs`, `columns_native_order`
e pagina 2 di `numbering_restart`: testo leggibile, geometrie e layout coerenti.
PNG omonimi nella directory sintetica.

## Esame dei PDF reali

Originali letti sul posto senza copiarli nel repository. Hash SHA-256 prima e
dopo identici, registrati nel manifest. Tutte le **75 pagine** estratte hanno
corrispondenza nativa esatta.

| Campione locale | Pagine | Note candidate | Richiami candidati | Diagnostica |
| --- | --- | --- | --- | --- |
| `Desktop/prova.pdf` | 12 | 0 | 0 | `tmp/m25_2a/prova.notes.json` |
| `Desktop/0000.000_000_SezA_UDA1.pdf` | 19 | 7, tutte ambigue | 11, tutti senza link risolto | `tmp/m25_2a/school.notes.json` |
| `Desktop/MATTEO/Documenti definitivi/Due Ragni in un Boccale.pdf` | 44 | 0 | 0 | `tmp/m25_2a/novel.notes.json` |

Controllo visivo delle pagine scolastiche 4 e 17: cinque candidati sono
intestazioni numerate di sezioni (pagine 4/5/8/9/13), due sono esercizi
(pagina 17, numeri 1 e 25). Sono **falsi positivi fra i candidati**, mantenuti
ambigui. Gli 11 richiami comprendono apici matematici e span tipograficamente
anomali; nessuno genera un'associazione. Restano falsi positivi di identificazione
anche alcuni span alfabetici con contesto di prosa: l'assenza di link non ne
dimostra la natura di richiamo.

Controllo visivo anche di prova pagina 1 e romanzo pagina 25; nessuna nota in
queste pagine campione. I tre documenti non costituiscono un corpus positivo
annotato di note reali. La scansione completa non dimostra assenza di falsi
negativi nelle altre pagine. **Il riconoscimento positivo è validato soltanto
sui sintetici**, non sulle note di un corpus editoriale reale.

## File modificati

- `src/pdf_annotator/domain/note_evidence.py`: DTO immutabili, contratti e JSON.
- `src/pdf_annotator/domain/note_detection.py`: riconoscitore puro e collegamenti.
- `src/pdf_annotator/worker/note_evidence.py`: estrazione nativa in sola lettura.
- `experiments/m25_note_detection.py`: CLI offline e protezione del sorgente.
- `tests/m25_note_fixtures.py`: generazione dei 29 campioni e preservazione.
- `tests/test_note_detection.py`: 30 test mirati.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`:
  perimetro autorizzato M25.2a e AT-NOTE-01..05.
- `M25_2A_REPORT.md`: algoritmo, risultati, limiti e proposta successiva.

## Test e comandi

```powershell
.venv\Scripts\python.exe -m tests.m25_note_fixtures tmp/m25_2a/synthetic --diagnostics
.venv\Scripts\python.exe -m pytest tests/test_note_detection.py tests/test_document_ir.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_structured_text.py tests/test_structured_text_ui.py -q
.venv\Scripts\python.exe -m pytest tests/test_note_detection.py -q
git diff --check
```

- Generazione campioni e diagnostiche: PASS.
- Test M25.2a + regressioni locali: **146 passed in 21.56s**.
- Dopo gli ultimi affinamenti esclusivamente M25.2a (precedenza dei richiami,
  contratto bbox e inventario JSON compatto), test mirati: **30 passed in 5.02s**.
- AT-NOTE-01..05: PASS per il perimetro sintetico/diagnostico, con i limiti reali
  dichiarati sopra. AT-TEXT-03/04/07/08/09 e AT-IR-01..04: PASS nelle regressioni.
- `git diff --check`: PASS; verificati anche i file nuovi non ancora tracciati.
- Full suite, build, release, chiamate IA/OCR/DOCX, commit e push: NON ESEGUITI.
- Gate manuali Adobe: NON ESEGUITI; nessuna annotazione o compatibilità modificata.

## Limiti strutturali e proposta M25.2b — non avviata

Limiti del primo riconoscitore: continuazioni solo entro una pagina e su righe
native consecutive; etichette separate in proprie righe non ricucite; soglie
tipografiche conservative; titoli/ambiti lessicali limitati; note senza prefisso,
sezioni non intitolate e layout non orizzontali non riconosciuti sistematicamente.
Un salto fra colonne nel flusso nativo interrompe la continuazione. I paragrafi
e gli ambiti sono ipotesi, non struttura editoriale già confermata. Footer,
elenchi e bibliografia richiedono più evidenza o revisione umana.

M24 normalizza sillabazioni, LF e spazi senza conservare un registro delle
trasformazioni; M24.2 riferisce gli offset al JSON già normalizzato. Una nota
può essere già fusa nello stesso paragrafo del corpo. Non è corretto tagliare
quelle stringhe usando direttamente gli offset nativi appena introdotti.

Alternative da valutare prima di modificare M24:

1. **Traccia opzionale nella stessa normalizzazione M24**, raccomandata:
   registrare intervalli sorgente/risultato e trasformazioni molti-a-molti,
   senza cambiare i caratteri prodotti dal percorso esistente. Richiede una
   modifica interna circoscritta e prove di equivalenza esatta dell'output,
   ma evita due implementazioni divergenti delle regole di normalizzazione.
2. Allineamento a posteriori fra testo nativo e M24: minore impatto, ma ripetizioni,
   legature, dehyphenation e spazi rendono molte corrispondenze non univoche.
   Ammissibile solo come evidenza incerta, non per separazioni automatiche.
3. Adattatore IR indipendente dal testo nativo: più libertà strutturale, ma
   duplica la ricostruzione M24 e rischia divergenze. Non raccomandato ora.

Con una traccia affidabile, M25.2b potrà proiettare soltanto intervalli confermati
in corpo/nota/etichetta, dividere le porzioni senza perdere gli offset originali,
registrare omissioni e spazi sintetici e verificare copertura senza duplicazioni.
I paragrafi intatti continueranno a riusare gli oggetti M24; quelli divisi avranno
ID derivati stabili e mapping verificabile. Le note avranno ID indipendenti dalle
etichette e contenuto multiparagrafo; il corpo userà il proprio ordine e ogni
richiamo un offset ricalcolato dopo l'eventuale rimozione dell'etichetta visibile.

L'attuale `NoteReference` ha un solo offset, non il range completo del marcatore.
Per persistere quest'ultimo servirà valutare un'estensione minima versionata o
un sidecar di provenienza esplicito, preservando il contratto M25.1 per i
consumatori attuali. Non nascondere il range dentro l'etichetta testuale né
dedurlo dalla lunghezza del numero generato da Word. La scelta richiede il
perimetro di M25.2b; nessuna incompatibilità impone modifiche adesso.

Prima della separazione automatica occorre inoltre un campione positivo reale
con annotazione manuale di note, richiami e ambiti. **M25.2b non è iniziata.**

## Fonti tecniche verificate

- [PyMuPDF TextPage / RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html):
  testo nativo, righe/span, caratteri e blocchi vettoriali.
- [PyMuPDF costanti di estrazione](https://pymupdf.readthedocs.io/en/latest/vars.html):
  flag `TEXT_COLLECT_VECTORS`.
- [PyMuPDF Page](https://pymupdf.readthedocs.io/en/latest/page.html): geometrie
  non ruotate; controllo anche del codice della versione installata 1.28.2.
