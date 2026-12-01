# Contribuire a fuPDF

## Segnalare un problema

Usa le issue del repository pubblico. Indica la
versione di fuPDF, il sistema Windows, i passi per riprodurre il problema,
il risultato atteso e quello osservato. Per problemi grafici può essere utile
indicare la scala dello schermo e il layout del documento. [Issue GitHub](https://github.com/Juan-DeDiosMartinez/fuPDF/issues)

Usa un PDF sintetico e controlla testo, annotazioni, metadati, allegati e
screenshot prima di pubblicarli. Invia solo le righe di log pertinenti,
ripulite da chiavi, percorsi personali e contenuti dei documenti. Tieni i PDF
riservati, le credenziali, gli output della revisione e i dati personali fuori
da issue, pull request e commit. Per una vulnerabilità usa il
[canale riservato](SECURITY.md).

## Preparare una modifica

1. Leggi [specifica](PROJECT_SPEC.md), [architettura](ARCHITECTURE.md),
   [test di accettazione](ACCEPTANCE_TESTS.md), [roadmap](ROADMAP.md) e
   [istruzioni del repository](AGENTS.md).
2. Configura CPython 3.14.10 x64 e l'ambiente virtuale come descritto nella
   [guida da sorgente](README.md#avvio-da-sorgente), poi installa i test.
3. Mantieni la modifica focalizzata. Scegli una fixture sintetica per
   riprodurre il caso e aggiungi o aggiorna i test pertinenti.
4. Nella pull request indica come riprodurre il comportamento, i controlli
   eseguiti e l'esito di eventuali verifiche manuali. Dichiara la provenienza
   e i termini dei materiali di terze parti che proponi di aggiungere.

~~~powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -e '.[test]'
$env:QT_QPA_PLATFORM = 'offscreen'
& $python -m pytest -q tests/test_coordinates.py
git diff --check
~~~

Per la revisione con IA, usa le fixture e i trasporti simulati dei test. Per
l'interoperabilità Adobe, segui la [procedura delle fixture PDF](tests/manual/public_pdf_fixtures.md)
e indica quali gate sono stati eseguiti.

## Suite automatica completa

Dalla radice del repository, esegui in PowerShell:

~~~powershell
& .\.venv\Scripts\python.exe -m tests.run_suite
~~~

Il runner configura `PYTHONPATH` e avvia due processi pytest. Tutti i test
ordinari, inclusi i test Qt e quelli che usano PyMuPDF tramite un worker o
un subprocess di fixture, restano sotto `tests/`. Il processo che li
esegue verifica l'assenza di `pymupdf` e `fitz` dopo la raccolta e al
termine di ogni test. Se trova una contaminazione, mostra lo stack del
primo import e interrompe il gruppo dopo il teardown del test corrente.
I test che importano PyMuPDF direttamente nel processo
pytest, anche attraverso un adapter o una fixture, vanno in
`tests/pdf_engine/`. Se un modulo raggruppa entrambi i casi, colloca la
sola prova che richiede l'import diretto in quel pacchetto. Gli assert
sull'isolamento restano nel gruppo ordinario. Classifica un'utility
offline in base a come viene invocata: una chiamata Python usa il
processo pytest, mentre `subprocess.run` avvia un interprete separato.

Aggiungi `--collect-only` al comando della suite per vedere i due gruppi
senza eseguire i test. Il runner restituisce un codice diverso da zero
se uno dei processi fallisce, e al termine dell'esecuzione stampa i totali
di test passati, falliti, saltati ed errori. Per i singoli moduli di test
resta disponibile l'invocazione mirata di pytest.

### Corpus editoriale facoltativo

Per eseguire anche i controlli sui documenti reali, imposta
`FUPDF_TEST_CORPUS` sulla directory che contiene questi file originali.
I nomi si riferiscono ai campioni verificati nei report M24 e M25.

| File nella directory | Verifiche |
| --- | --- |
| `0000.000_000_SezA_UDA1.pdf` | Ricomposizione delle sillabe, localizzazione e confini di paragrafo. |
| `Due Ragni in un Boccale.pdf` | Estrazione diagnostica di 44 pagine, ordine del testo e spaziatura espressiva. |
| `prova.pdf` | Confini di paragrafo sul campione di 12 pagine. |
| `prova_m24d_spacing_fixed.text.json` | Estrazione M24 storica di `prova.pdf` usata per verificare DocumentIR. |
| `prova_m24_2_spacing_fixed.batches.json` | Batch M24.2 storici di `prova.pdf` usati come riferimento da DocumentIR. |

~~~powershell
$env:FUPDF_TEST_CORPUS = 'D:\fuPDF-test-corpus'
$env:FUPDF_TEST_CORPUS_STRICT = '1'
& .\.venv\Scripts\python.exe -m tests.run_suite
~~~

Con `FUPDF_TEST_CORPUS_STRICT=1`, ogni test segnala come fallimento
l’assenza dei file che gli servono. Senza questa impostazione, soltanto
i test privi dei propri input sono saltati e il riepilogo spiega quali
file mancano. La raccolta resta identica. Conserva il corpus e i JSON
di riferimento fuori da Git.
