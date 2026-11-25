# M25.1 — Modello intermedio canonico del documento

## Implementato

Prerequisito verificato con `git fetch origin`: main e origin/main sincronizzati,
working tree pulito, commit M24.1d `ac52412` e M24.2 `36424e7` consolidati.
Branch creato: `codex/m25-1-document-ir`, base `36424e7`.

`domain.document_ir` definisce dataclass immutabili per:

- `DocumentIR`: ID documento, pagine fisiche, tabella dei blocchi, ordine logico
  del corpo indipendente dalla collocazione fisica, note, richiami e metadati.
- `Block`: paragrafi, titoli, sezioni, elenchi, voci ed elementi non classificati;
  relazioni gerarchiche tramite ID dei figli. Nessun riconoscimento automatico.
- `TextRun` e `Attribute`: intervalli nel contenuto, con attributi nominati per
  bold/italic, baseline normale/apice/pedice, link e altri fatti tipografici.
  Attributo assente/irrisolto significa sconosciuto, non falso. Un valore
  esplicito False o None rappresenta invece un fatto noto.
- `Note` e `NoteReference`: ID separato dall'etichetta visibile, contenuto
  multiparagrafo, tipo footnote/endnote, ambito documento/sezione e richiami a
  offset testuale. Le note ordinano i propri paragrafi separatamente dal corpo.
  Collegamenti confermati, incerti con eventuale candidato o irrisolti senza
  destinazione. La pagina fisica non determina tipo o ambito editoriale.
- `Provenance`, `NativeReference` e `Transformation`: spazio esplicito per
  riferimenti nativi e cronologia delle trasformazioni future, senza inventarli.

Il contratto usa solo libreria standard e DTO geometrici puri del dominio.
Nessun import Qt, PyMuPDF, client API o DOCX. Nessuna nuova dipendenza.
La validazione controlla ID univoci, riferimenti e cicli, intervalli, stato dei
link, contenuto delle note e separazione dal corpo. Non assegna percentuali
di affidabilità: `explicit`, `deterministic`, `unresolved` indicano la natura
dell'evidenza, non una misura di accuratezza.

## Adattamento M24 e identità

`domain.document_ir_m24.from_m24` accetta pagine M24 e opzionalmente una
`Reconstruction` già calcolata. Riusa ricostruzione/audit M24.2 senza riscriverli.
Ogni blocco conserva lo stesso oggetto `Paragraph`, quindi testo, ID numerico,
porzioni e separatori sintetici non sono duplicati. Le pagine dell'IR contengono
numero e lunghezza del testo normalizzato, non una seconda copia del testo.
Dimensioni PDF e metadati mancanti restano assenti.

Gli ID dei blocchi sono `<document_id>:paragraph:<M24 id>` e non dipendono dai
batch. L'identità di documento può essere fornita dal chiamante. Il fallback
della CLI è SHA-256 del JSON M24 validato e canonicamente serializzato: identifica
quella estrazione normalizzata, **non** l'identità o l'hash del PDF sorgente.
Ordine delle chiavi e whitespace della serializzazione di input non incidono.

La proiezione `review_batches` segue l'ordine logico del corpo, conserva gli
oggetti e chiama l'esistente `build_batches`. Note escluse fino a M25.3.
Blocchi testuali di tipi non ancora supportati provocano un errore esplicito;
non vengono scartati silenziosamente. Contenitori privi di testo sono ammessi.

## Provenienza: cosa è noto e cosa no

- `Paragraph.portions` riusa `SourceRange`/`Portion` M24.2: pagina fisica da 1,
  intervalli Unicode Python `[start,end)` nel JSON normalizzato e nel testo del
  paragrafo. `separators` distingue gli spazi sintetici. I richiami usano un
  offset di confine, ammesso anche a fine testo. Non sono offset byte/UTF-16.
- Il legame al testo normalizzato non dimostra corrispondenza con i glifi PDF.
  Nelle estrazioni M24 i riferimenti nativi sono vuoti e lo stato è `unresolved`.
  Non sono create geometrie, misure o localizzazioni.
- I riferimenti nativi futuri possono indicare pagina, intervalli e quads
  canonici non ruotati. Gli intervalli nativi richiedono un nome di contratto
  `text_source`, per non confonderli con quelli del JSON M24. Una conferma
  riguarda soltanto i riferimenti forniti, non promette copertura dei glifi.
- La cronologia delle trasformazioni M24.1d non è presente nei dati di input:
  `transformations=null` significa non registrata. Una tupla vuota significherebbe
  registrata senza trasformazioni. Il contratto può ospitare eventi come
  dehyphenation, line flattening e rimozione di spazi, con intervalli di risultato
  e riferimenti nativi, ma non deduce questi eventi a ritroso dal testo finale.

## Diagnostica e risultati reali

JSON diagnostico interno con `schema_version=1`, UTF-8, chiavi ordinate e
serializzazione deterministica; non è dichiarato formato pubblico definitivo.

- Input: `tmp/prova_m24d_spacing_fixed.text.json`.
- Diagnostica: `tmp/prova_m25_1.document_ir.json` (127.443 byte UTF-8).
- Batch proiettati: `tmp/prova_m25_1.batches.json`.
- Note e strutture sintetiche: `tmp/m25_1_synthetic_notes.document_ir.json`.

| Verifica | Risultato |
| --- | --- |
| Pagine / paragrafi | 12 / 105 |
| Paragrafi multipagina | 28: 2–3; 67: 6–7; 74: 7–8; 88: 9–10 |
| Paragrafi per batch | 33 / 31 / 20 / 21 |
| Caratteri per batch | 11.478 / 11.657 / 11.871 / 9.185 |
| Equivalenza con batch corretti M24.2 | JSON identico dopo parsing |
| Testo, ID, porzioni e separatori | stessi oggetti M24; offset verificati |
| Note, titoli o sezioni inventati su prova | nessuno |
| Rigenerazione diagnostica su disco | identica |

I test sintetici rappresentano una nota a piè di pagina su due paragrafi,
due note finali con etichetta 1 in sezioni differenti, una nota finale di
documento, richiami confermati/incerti/irrisolti ed elementi non classificati.
Coprono anche gerarchie, formattazione, provenienza nativa esplicitamente
fornita e una nota collocata fisicamente a pagina 2 con ambito documento.
Si tratta di dati sintetici, non di note riconosciute nel PDF reale.

## File modificati

- `src/pdf_annotator/domain/document_ir.py`: contratto, validazione, diagnostica.
- `src/pdf_annotator/domain/document_ir_m24.py`: ponte M24 e proiezione batch.
- `experiments/m25_document_ir.py`: CLI offline, ID deterministici e protezione
  da coincidenze/alias fra input e output.
- `tests/test_document_ir.py`: 15 test su contratto, dati sintetici, prova reale,
  equivalenza batch, assenza di dipendenze, determinismo e casi invalidi.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`:
  perimetro M25.1 e test AT-IR-01..04.
- `M25_1_REPORT.md`: questo report.

Nessuna modifica ai componenti M24 esistenti, al loro formato pubblico, alla
pipeline multimodale, alle annotazioni o alla UI.

## Comandi e test

```powershell
.venv\Scripts\python.exe -m experiments.m25_document_ir tmp/prova_m24d_spacing_fixed.text.json tmp/prova_m25_1.document_ir.json --batches tmp/prova_m25_1.batches.json
.venv\Scripts\python.exe -m pytest tests/test_document_ir.py tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_structured_text.py tests/test_structured_text_ui.py -q
git diff --check
```

- Collaudo diagnostico e confronto con il JSON batch precedente: PASS.
- Test mirati: **116 passed in 16.36s** (worker/Qt fuori dal sandbox).
- AT-IR-01..04 e regressioni locali M24: PASS.
- `git diff --check`: PASS.
- Full suite, build, chiamate API, commit e push: NON ESEGUITI.
- Gate manuali Adobe: NON ESEGUITI, nessuna nuova funzionalità PDF da validare
  in questo milestone e nessuna nuova dichiarazione di interoperabilità.

## Limiti e lavoro successivo

M25.2 deve acquisire evidenze native e trasformazioni tracciabili e affrontare
il riconoscimento di note/richiami, il loro contenuto, ambito e collegamento,
gestendo esplicitamente ambiguità e casi irrisolti. Il contratto da solo non
fornisce riconoscimento, localizzazione dei glifi, formattazione estratta o
conversione DOCX. Titoli, elenchi e sezioni restano rappresentabili ma non
classificati automaticamente. M25.3 dovrà definire l'inclusione delle note
nella revisione/batching. Nessuno di questi lavori è iniziato qui.
