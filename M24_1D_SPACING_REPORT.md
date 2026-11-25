# M24.1d — Correzione mirata degli spazi artificiali

## Causa e correzione

Il normalizzatore sostituiva ogni accapo tipografico con un nuovo spazio,
senza considerare gli spazi terminali già estratti. `Voleva \nascoltare` diventava
quindi `Voleva  ascoltare`. La correzione rimuove soltanto gli spazi ASCII
terminali al confine di una normale continuazione e inserisce un separatore.
Gli spazi interni alla riga nativa non vengono compressi.

La normalizzazione opera sugli offset degli accapo originali, prima che le
ricomposizioni possano modificarli. Conserva la ricomposizione alfabetica
M24.1c e la precedenza degli LF di paragrafo, inclusa la precedente rimozione
degli spazi ai margini di un paragrafo confermato.

L'adapter riutilizza lo stesso DICT/WORDS già letto e la stessa verifica di
identità con il testo nativo. Non cambia classificatore, soglie, ordine, flag
di estrazione o pipeline multimodale. Protegge i blocchi con spaziatura non
affidabile, indentazioni intenzionali e tabulazioni, i confini adiacenti a righe
vuote e i frammenti sulla stessa baseline o con salti all'indietro. Le sole
righe vuote non rendono protetto l'intero blocco di prosa. Se manca la mappatura
esatta, conserva la normalizzazione precedente. Il normalizzatore protegge
anche le spaziature ai confini con trattini lunghi.

M24.2 è invariato: non cancella caratteri sorgente, non duplica separatori già
presenti e mantiene i riferimenti `[start, end)` Unicode del nuovo JSON.
Gli spazi originali presenti in input precedenti rimangono conservati anche
quando doppi; la correzione avviene a monte.

## Collaudo reale prima/dopo

I JSON prima della correzione sono stati acquisiti prima di cambiare il codice.
Per prova.pdf la baseline coincide esattamente con il precedente
`tmp/prova_m24d_refined.text.json`; i relativi batch coincidono con
`tmp/prova_m24_2.batches.json`. Questi file sono rimasti disponibili e invariati.

| Misura su prova.pdf (12 pagine) | Prima | Dopo |
| --- | ---: | ---: |
| Sequenze di almeno due spazi ASCII | 445 | 1 |
| Caratteri del JSON testuale, escluso overhead | 44.741 | 44.296 |
| Paragrafi ricostruiti | 105 | 105 |
| Paragrafi multipagina | 4 | 4 |
| Batch | 4 | 4 |
| Caratteri batch 1 | 11.590 | 11.478 |
| Caratteri batch 2 | 11.771 | 11.657 |
| Caratteri batch 3 | 11.998 | 11.871 |
| Caratteri batch 4 | 9.277 | 9.185 |

Sono stati rimossi 445 spazi ridondanti ai confini delle righe. La singola
sequenza multipla rimasta è un'indentazione iniziale di otto spazi a pagina 11.
La composizione dei batch resta 33 / 31 / 20 / 21 paragrafi; nessun paragrafo
supera la soglia e non occorrono separatori sintetici multipagina.

| ID multipagina | Pagine fisiche | Caratteri prima | Dopo |
| --- | --- | ---: | ---: |
| 28 | 2–3 | 949 | 939 |
| 67 | 6–7 | 748 | 740 |
| 74 | 7–8 | 643 | 636 |
| 88 | 9–10 | 1.570 | 1.553 |

Su ogni pagina e ogni paragrafo, la sequenza non-whitespace e i confini LF
restano identici. Il confronto delle modifiche prima/dopo ammette solo spazi
ASCII; controlli indipendenti per carattere verificano ogni offset sorgente,
la copertura esatta, l'assenza di duplicazioni e l'ordine dopo il batching.
Il confronto con il nativo di prova.pdf e del romanzo è identico anche nella
sequenza non-whitespace, senza eccezioni.

Altri documenti verificati:

- PDF scolastico, 19 pagine: sequenze multiple 611 → 416; 221 spazi terminali
  ridondanti rimossi. Tutte le **55 ricomposizioni M24.1c** sono conservate,
  senza altri cambiamenti non-whitespace rispetto alla baseline.
- Romanzo, 44 pagine: sequenze multiple 1.549 → 238; 1.311 spazi ridondanti
  rimossi nella prosa. **Pagine espressive 22–24 identiche alla baseline** e
  **sezione espressiva di pagina 21 identica**; controllo anche del testo a
  pagina 25, dei trattini e degli offset. Nessuna normalizzazione globale.

## Artefatti

- Nuovo testo: `tmp/prova_m24d_spacing_fixed.text.json`.
- Nuovi batch: `tmp/prova_m24_2_spacing_fixed.batches.json`.
- Report batch: `tmp/prova_m24_2_spacing_fixed.batches.report.json`.
- Confronto numerico completo: `tmp/m24_spacing_comparison.json`.
- Audit locale riproducibile: `tmp/m24_spacing_audit.py`.
- Baseline acquisite: `tmp/{prova,school,novel}_spacing_before.text.json`.
- Nuove estrazioni aggiuntive: `tmp/{school,novel}_spacing_after.text.json`.

## File modificati in questo intervento

- `src/pdf_annotator/domain/structured_text.py`: normalizzazione dei soli
  confini nativi, con offset originari e protezioni esplicite.
- `src/pdf_annotator/worker/paragraph_evidence.py`: restituisce anche i confini
  protetti dalla normalizzazione, riusando le evidenze già estratte.
- `src/pdf_annotator/worker/structured_text.py`: inoltra entrambe le serie di
  offset al normalizzatore.
- `tests/test_m24_spacing.py`: 27 test mirati su spazi, LF, sillabazione,
  geometrie anomale, righe vuote, espressività e mappatura multipagina.
- `tests/test_structured_text.py`: adeguamento dello stub dell'adapter.
- `tests/test_m24_paragraphs.py`: i controlli espressivi confrontano ora il
  flattening storico esatto del nativo, anziché usare il normalizzatore
  modificato come risultato atteso; nessuna tolleranza aggiunta.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`: precisazione
  circoscritta del comportamento e dei test AT-TEXT-08/09.
- `M24_1D_SPACING_REPORT.md`: questo report.

Tutte le modifiche M24.1d e M24.2 già presenti sono conservate; il branch resta
`codex/m24-2-text-batching`. Nessuna modifica al codice di batching.

## Verifiche

```powershell
.venv\Scripts\python.exe -m pytest tests/test_m24_spacing.py tests/test_m24_paragraphs.py tests/test_text_batching.py tests/test_structured_text.py tests/test_structured_text_ui.py -q
.venv\Scripts\python.exe tmp/m24_spacing_audit.py
.venv\Scripts\python.exe -m experiments.m24_text_batches tmp/prova_m24d_spacing_fixed.text.json tmp/prova_m24_2_spacing_fixed.batches.json --report tmp/prova_m24_2_spacing_fixed.batches.report.json
git diff --check
```

- Test mirati: **101 passed in 15.55s**, fuori dal sandbox per worker/Qt.
- Audit reale dei tre PDF e degli offset: PASS.
- Rigenerazione dei batch: PASS, zero anomalie.
- `git diff --check`: PASS.
- AT-TEXT-07/08/09: PASS nei controlli mirati descritti.
- Full suite, API, build, commit e push: NON ESEGUITI, come richiesto.

Limite deliberato: i confini protetti conservano la spaziatura precedente;
non si tenta di reinterpretare spaziature intenzionali o geometrie incerte.
L'ispezione editoriale dei nuovi JSON resta disponibile al proprietario.
