# M24.2 — Ricostruzione dei paragrafi e batching testuale

## Implementato

- Branch `codex/m24-2-text-batching`, creato da `main` dopo `git fetch origin`.
  `HEAD`, `main` e `origin/main` coincidevano in
  `d4e99182bde72e8911aef4128462f622a4478c87`. M24.1d non era ancora
  committato su main: tutte le sue modifiche locali sono state conservate nel
  nuovo branch, senza commit di consolidamento.
- Componente pura `domain.text_batching`, senza PyMuPDF, Qt o rete.
  Legge il JSON M24.1d tramite `PageText`; richiede pagine fisiche consecutive
  da 1, comprese quelle vuote. Rifiuta buchi, duplicazioni e riordini.
- Solo LF delimita i paragrafi. Fine pagina e pagine vuote non chiudono il
  paragrafo corrente. Titoli e punteggiatura non introducono nuove euristiche.
- Conserva ogni carattere originale delle porzioni, inclusi spazi e tab ai
  margini. Alla continuazione aggiunge un singolo spazio ASCII soltanto se
  nessuno dei due caratteri adiacenti è whitespace. Non ricompone parole o
  trattini tra pagine. Gli spazi aggiunti sono esplicitamente sintetici.
- Batch greedy di paragrafi interi consecutivi, soglia configurabile con
  default 12.000 caratteri Unicode del contenuto. Nessun overhead JSON nel
  conteggio, nessuna sovrapposizione; paragrafi oltre soglia in batch autonomi.
- CLI offline `experiments.m24_text_batches`, anteprima minimale e report
  opzionale senza testo. Protegge input/output/report da coincidenze di percorso
  e alias di file. Nessuna modifica a estrattore, UI o revisione multimodale;
  nessuna dipendenza, API, modello, prompt o annotazione aggiunta.

## Convenzione di mappatura

- ID dei paragrafi progressivi da 1, assegnati dopo l'esclusione dei paragrafi
  vuoti/composti soltanto da whitespace; deterministici a parità di JSON.
- Tutti gli intervalli sono `[start, end)` in indici di caratteri Unicode Python,
  non byte UTF-8 né unità UTF-16. Le pagine fisiche sono numerate da 1.
- `SourceRange(page, start, end)` riferisce il testo originale della pagina.
  `Portion.paragraph_start/paragraph_end` riferisce il testo ricostruito.
  I due intervalli hanno identico contenuto e lunghezza.
- `Paragraph.separators` contiene gli offset dei singoli spazi sintetici, privi
  di origine nel JSON. `Paragraph.pages` deriva dalle porzioni sorgente.
- Il testo dei paragrafi è conservato una volta nel risultato in memoria;
  i batch referenziano gli stessi oggetti. La mappatura resta disponibile nel
  risultato interno e non entra nell'anteprima né in un archivio parallelo.
- Gli LF sono delimitatori espliciti. Gli eventuali intervalli appartenenti a
  paragrafi di solo whitespace rimangono contabilizzati internamente, pur non
  essendo inviati ai batch. L'audit verifica copertura, ordine e corrispondenza
  delle porzioni e degli spazi sintetici.

## Collaudo offline di prova.pdf

Input: `tmp/prova_m24d_refined.text.json` (12 pagine).

Output da esaminare: `tmp/prova_m24_2.batches.json`.

Report numerico: `tmp/prova_m24_2.batches.report.json`.

| Batch | Paragrafi | Caratteri |
| --- | ---: | ---: |
| 1 | 33 | 11.590 |
| 2 | 31 | 11.771 |
| 3 | 20 | 11.998 |
| 4 | 21 | 9.277 |

Totale: 105 paragrafi, 4 batch, 44.636 caratteri di contenuto.
Paragrafi multipagina: 28 (pagine 2–3), 67 (6–7), 74 (7–8), 88 (9–10).
Nessun paragrafo oltre soglia; nessuna anomalia di ricostruzione.
44.741 caratteri sorgente = 44.636 caratteri mappati + 105 LF.
In questo documento non occorrono spazi sintetici e non ci sono porzioni di
solo whitespace omesse. Verificati anche il JSON effettivamente scritto e
l'identità/ordine dei paragrafi dopo l'appiattimento dei batch.
I file generati sotto `tmp` restano locali e ignorati da Git.

Comando riproducibile dalla root del repository, con l'ambiente `.venv`:

```powershell
.venv\Scripts\python.exe -m experiments.m24_text_batches tmp/prova_m24d_refined.text.json tmp/prova_m24_2.batches.json --report tmp/prova_m24_2.batches.report.json
```

## File modificati per M24.2

- `src/pdf_annotator/domain/text_batching.py`: lettura, DTO interni,
  ricostruzione, batching, serializzazione minimale e audit.
- `experiments/m24_text_batches.py`: comando di collaudo offline.
- `tests/test_text_batching.py`: 36 casi, inclusi Unicode/non-BMP, LF, pagine
  vuote, spazi, titoli, soglie, mappature corrotte, CLI e 100 input generati
  deterministicamente con controllo indipendente di ogni offset sorgente.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`:
  aggiunte normative M24.2 e AT-TEXT-09 sopra le modifiche M24.1d esistenti.
- `M24_2_REPORT.md`: questo report.

Preesistenti e preservati: modifiche ai quattro documenti normativi,
`domain/structured_text.py`, `worker/structured_text.py`,
`tests/test_structured_text.py`; file non tracciati `domain/paragraph_breaks.py`,
`worker/paragraph_evidence.py`, `tests/test_m24_paragraphs.py`,
`M24_1D_REPORT.md`, `M24_1D_REFINEMENT_REPORT.md`.

## Test

```powershell
.venv\Scripts\python.exe -m pytest tests/test_text_batching.py tests/test_m24_paragraphs.py tests/test_structured_text.py tests/test_structured_text_ui.py -q
git diff --check
```

- Test mirati: **74 passed in 17.24s**, esecuzione fuori dal sandbox.
- `git diff --check`: PASS.
- Primo giro del solo nuovo modulo: 35 PASS, 1 FAIL per un caso sintetico
  contenente una pagina di solo LF, non valida per il contratto `PageText`
  esistente. Il caso ora usa LF iniziale/finale con contenuto valido; i casi
  di pagina vuota e paragrafi vuoti restano coperti.
- Primo giro combinato nel sandbox: interrotto dopo mancato avanzamento nei
  test worker/Qt; nessun risultato globale dichiarato per quel giro.
  Lo stesso comando è poi passato integralmente fuori dal sandbox.
- Full suite, build e chiamate API: NON ESEGUITI per istruzione esplicita.

## Accettazione e limiti

- AT-TEXT-09: PASS automatico e collaudo offline sul JSON reale.
- Regressioni mirate M24 (incluse AT-TEXT-03/04/07/08): PASS nei moduli sopra.
- Ispezione editoriale umana dei batch: da svolgere insieme sul JSON prodotto.
- L'accuratezza dei confini dipende dagli LF già presenti in M24.1d; M24.2 non
  riclassifica i confini né corregge segmentazioni tipografiche incerte.
- Gate manuali Acrobat/InDesign: NON ESEGUITI, nessuna nuova pretesa di
  interoperabilità. Questo milestone non scrive annotazioni o PDF.
- Nessun commit, push o avanzamento al milestone successivo.
