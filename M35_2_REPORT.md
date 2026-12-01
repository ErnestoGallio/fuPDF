# fuPDF · M35.2 · Consolidamento e riferimenti GitHub

## Consolidamento di M35.1

Il commit dedicato è `edbff4e96702e88fc98cff9017e36d3632eced71`
(`feat: consolidate permissive PDF derivation (M35.1)`) sul branch
`codex/m35-1-permissive-derivation`. La roadmap, i criteri di accettazione
e il [report M35.1](M35_1_REPORT.md) registrano il collaudo manuale
superato secondo conferma dell’utente. Le verifiche separate in Adobe
Acrobat e InDesign sui derivati restano NOT RUN.

Il README descrive la nuova politica di divisione ed estrazione, la
possibile perdita dei dati accessori e il mantenimento della resa
verificata dei campi di modulo. Restano documentati i rifiuti per PDF
protetti, moduli XFA dinamici, firme visibili, campi con resa non
verificabile e selezioni che separano una correzione dalle sue motivazioni.
Le note di v0.20.0 continuano a descrivere il comportamento del pacchetto
pubblicato.

Il commit contiene 15 file testuali, limitati a codice, test e
documentazione. La lista è stata controllata nell’indice e nel commit.
Corpus privato, PDF derivati, script e risultati diagnostici restano nelle
directory locali ignorate. L’unico PDF già tracciato è la fixture Adobe
pubblica di M10, fuori dal diff del commit.

## Riferimenti e remote GitHub

L’API GitHub restituisce l’ID repository `1462873337` per entrambi i nomi
e indica `Juan-DeDiosMartinez/fuPDF` come nome canonico. Sono stati
verificati i tag pubblicati v0.19.0 e v0.20.0 e gli URL degli asset
binari e sorgente. L’endpoint dell’ultima release restituisce v0.20.0.
[Repository](https://github.com/Juan-DeDiosMartinez/fuPDF) · [API](https://api.github.com/repos/Juan-DeDiosMartinez/fuPDF) · [Release](https://github.com/Juan-DeDiosMartinez/fuPDF/releases)

| Area | Aggiornamento |
| --- | --- |
| README e guida ai contributi | Download Windows x64, release e issue del repository canonico. La guida indica CPython 3.14.10, come il README e i metadati. |
| Metadati di progetto | `pyproject.toml` espone gli URL canonici di repository e release. Versione 0.20.0. |
| Documentazione di packaging Windows | Link alla matrice di redistribuzione, al collaudo Qt e agli asset della release. Gli script di packaging e pubblicazione erano privi di riferimenti al vecchio username. |
| Note e report delle release | Aggiornati i target dei link nelle note v0.20.0 e nei report M30.2 e M34.3. Testo storico e attribuzioni conservati. |
| Workflow e GitHub Pages | Assenti dal repository locale e dall’albero di `main` pubblico. GitHub indica `has_pages: false`. |

`origin` usa `https://github.com/Juan-DeDiosMartinez/fuPDF.git` per fetch
e push. `git ls-remote --symref origin HEAD` conferma `refs/heads/main`
a `9a91775568ed5b0353cde8d1cd69e97e6a554072`. La modifica locale riguarda
solo l’URL del remote. Credenziali, attribuzioni e cronologia conservate.

La scansione del checkout non ha rilevato URL operativi con
`ErnestoGallio`. Il nome precedente rimane come dato storico in questo
report e nelle revisioni Git precedenti. Il suo URL pubblico continuava
a risolvere verso il repository canonico durante la verifica.

Gli aggiornamenti dei riferimenti GitHub e questo report sono consolidati
separatamente dal commit dedicato M35.1.

## Corpus privato

La directory locale `tmp/test-corpus-full` contiene tutti e cinque gli
input richiesti dai test che usano `require_corpus_files`. Verificati
i tre header PDF, la leggibilità dei due JSON e l’esclusione di tutti e
cinque i file da Git.

| Input | Disponibilità |
| --- | --- |
| `0000.000_000_SezA_UDA1.pdf` | Presente |
| `Due Ragni in un Boccale.pdf` | Presente |
| `prova.pdf` | Presente |
| `prova_m24d_spacing_fixed.text.json` | Presente |
| `prova_m24_2_spacing_fixed.batches.json` | Presente |

I sei test che consumano il corpus sono passati in modalità strict
(`6 passed in 8.61s`). Il primo tentativo nel sandbox era fermo al primo
export con il worker asincrono. È stato interrotto dopo la ripetizione
riuscita in una sessione locale con la directory temporanea nel checkout.

## Isolamento di PyMuPDF

`tests.run_suite` avvia due processi pytest distinti. Nel primo il plugin
`tests.pytest_no_pdf_engine` intercetta gli import di `pymupdf` e
`fitz` durante la raccolta, il setup, l’esecuzione e il teardown.
I test che importano direttamente il motore sono nel secondo processo,
dedicato a `tests/pdf_engine`.

| Verifica | Esito |
| --- | --- |
| `tests.run_suite --collect-only` | PASS, 1.704 casi GUI e senza motore, 37 casi del motore |
| Test della guardia e derivazione tramite worker | PASS, 6 test. Rilevati gli import nel processo sbagliato, consentiti gli import nei processi figli. |
| Casi che usano il corpus in modalità strict | PASS, 6 test |
| `git diff --check` e controllo dell’indice | PASS |

## Eseguire la suite completa

Dalla radice del repository, in PowerShell con la `.venv` esistente.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:FUPDF_TEST_CORPUS = (Resolve-Path -LiteralPath 'tmp/test-corpus-full').Path
$env:FUPDF_TEST_CORPUS_STRICT = '1'
& .\.venv\Scripts\python.exe -B -m tests.run_suite
```

Il runner stampa il totale dei casi passati, falliti, saltati e degli
errori. In modalità strict, la mancanza di un input richiesto fallisce il
test relativo. Per una verifica di sola raccolta aggiungi `--collect-only`.
**Suite completa in modalità strict — PASS**, confermato dall’utente
prima della preparazione della candidata v0.20.1. Conteggi e durata
non sono stati comunicati.

## Comandi di verifica eseguiti

```powershell
git ls-remote --symref origin HEAD
git diff --check
git diff --cached --exit-code
git diff-tree --no-commit-id --name-status -r edbff4e
$env:QT_QPA_PLATFORM = 'offscreen'
$env:FUPDF_TEST_CORPUS = (Resolve-Path -LiteralPath 'tmp/test-corpus-full').Path
$env:FUPDF_TEST_CORPUS_STRICT = '1'
& .\.venv\Scripts\python.exe -B -m tests.run_suite --collect-only
& .\.venv\Scripts\python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_2/guard tests/test_pytest_no_pdf_engine.py tests/test_derived_documents.py::test_native_subset_navigation_geometry_and_resources
$env:TEMP = (Resolve-Path -LiteralPath 'tmp/m35_2').Path
$env:TMP = $env:TEMP
& .\.venv\Scripts\python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_2/corpus_strict tests/test_document_ir.py::test_real_prova_exact_m24_equivalence_and_offsets tests/test_m24_dehyphenation.py::test_school_all_pages_code_and_localization tests/test_m24_dehyphenation.py::test_novel_json_preserves_words_order_and_expressive_spacing tests/test_m24_paragraphs.py::test_real_documents_order_spacing_and_55_joins tests/test_m24_paragraphs.py::test_prova_twelve_pages_known_missed_boundaries tests/test_structured_text.py::test_real_44_page_document
```
