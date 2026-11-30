# fuPDF M31.1 — Localizzatore multimodale

## Esito

Il replay offline ha riprodotto il risultato archiviato di **40 interventi applicati su 46**. Il localizzatore aggiornato ha applicato **46 interventi su 46**, con zero errori. Ha recuperato le sei sostituzioni, ha ancorato al testo il commento di p. 258 e ha preservato la geometria nativa di tutte le 34 localizzazioni testuali già riuscite.

La verifica indipendente del PDF annotato, confermata dall'utente, ha convalidato tutti i 46 interventi, la geometria delle correzioni precedenti e il contenuto originale. A p. 257 è stata osservata una lieve sovrapposizione delle icone delle motivazioni, registrata come difetto estetico non bloccante.

| Esito | Archivio e replay di base | Replay M31.1 |
|---|---:|---:|
| Proposte | 46 | 46 |
| Applicate su riferimenti testuali | 34 | 41 |
| Commenti applicati mediante fallback | 6 | 5 |
| Sostituzioni scartate | 6 | 0 |
| Errori di applicazione | 0 | 0 |

## Provenienza e riproduzione

- Branch `codex/m31-1-multimodal-localization` da `ac5ca3f`, verificato anche su `origin/main`. Riferimento stabile v0.19.0.
- Il job locale `c1fc6ac04f254848954a35552f2d61f1` è stato ritrovato nella cartella di archivio fuPDF dell’utente. Manifest, resoconto e cinque risultati di batch condividono lo stesso ID e lo stesso snapshot. La concatenazione dei batch coincide esattamente con le 46 proposte di `corrections.json`.
- Lo snapshot rigenerato da una copia byte per byte del PDF originale ha 19 pagine, 1.269.669 byte e SHA-256 `568985125adb0db8e0f4139cd4620e30829c96016d6341d8bb60433ed5603020`, identico al valore del job. Le due copie locali del PDF `-IA` hanno lo stesso hash e la loro geometria coincide con quella delle 40 annotazioni del replay di base.
- Entrambi i replay hanno usato gli stessi intervalli di batch, il profilo `schoolbook`, le risposte archiviate come trasporto in memoria e il percorso produttivo dal pianificatore alle mutazioni native e a Save As. Il replay di base riproduce tutti i 46 esiti, inclusi stato, motivo, prova di localizzazione e stato di riconferma. Nessuna chiamata alle API OpenAI.
- La nuova copia locale è `tmp/m31_1/final/0000.000_000_UC3_2B_AM_16_11-M31.1.pdf`. SHA-256 `e69fe22c448912496a00266964cbce5c886094b5ec36a040ca52d327720a937c`. PDF, copie di lavoro e archivi diagnostici sono rimasti locali e fuori dal diff.

## Diagnosi dei sette casi

ID a base zero nell’ordine di `corrections.json`. Gli indici di blocco e riga sono quelli di RAWDICT in ordine nativo. `search_for()` ha riscontrato tutti i riferimenti durante la diagnosi.

| ID | Pagina / indice PDF | Causa accertata | Esito M31.1 |
|---:|---:|---|---|
| 0 | 241 / 0 | Il testo termina con spazio al blocco 17, riga 1, e prosegue con `<script>` al blocco 18, riga 0. Le righe sono centrate nello stesso riquadro, con la medesima tipografia e circa 12 pt di interlinea. La ricerca per singolo segmento spezzava la frase. | Un candidato normalizzato, due quadrilateri. |
| 1 | 241 / 0 | Le due righe del blocco 22 terminano con spazi. Le ultime due parole sono al blocco 23, riga 0, dove la stessa tipografia continua al centro dello stesso riquadro. La normalizzazione degli spazi operava entro i singoli segmenti. | Un candidato normalizzato, tre quadrilateri. |
| 31 | 255 / 14 | Il blocco 9, riga 0, usa uno span monospaziato per `id` e uno span di prosa per il resto. In `identifica`, RAWDICT scompone `fi` in una `f` con avanzamento e una `i` a larghezza zero. Il localizzatore sostituiva la `i` con una barriera. La tabulazione dopo il numero e U+0008 dopo il punto sono esterni al bersaglio. | Un candidato esatto, un quadrilatero. |
| 37 | 257 / 16 | La risposta C inizia dopo una tabulazione nel blocco 26, riga 4, e prosegue con un rientro coerente nel blocco 27, riga 0. RAWDICT conserva l’ordine nativo, ma il confine di blocco separava le due righe. | Un candidato normalizzato, due quadrilateri. |
| 39 | 257 / 16 | La prima occorrenza è nel blocco 8, riga 2. La `i` di `fi` ha larghezza zero. La riga 3 ripete solo l’etichetta `B\t`, poi la riga 4 riparte con gli stessi glifi nelle stesse coordinate. Il contesto successivo dell’archivio richiede anche il testo della risposta B. | Due candidati esatti. Il contesto A / risposta B completa conferma solo il primo. Un quadrilatero. |
| 40 | 257 / 16 | La seconda occorrenza è nel blocco 8, riga 4, con la stessa scomposizione a larghezza zero di `fi`. Il contesto prima e dopo il refuso è nella stessa riga e differisce da quello della risposta A. | Due candidati esatti. Il contesto della risposta B conferma solo il secondo. Un quadrilatero distinto. |
| 43 | 258 / 17 | Le due righe della domanda erano già nello stesso segmento del blocco 7. La `i` a larghezza zero in `file` interrompeva il riferimento. La tabulazione del numero è fuori bersaglio. | Un candidato normalizzato, due quadrilateri. Nota accanto alla prima riga della domanda. |

## Implementazione

- `src/pdf_annotator/worker/review_localization_text.py` unisce solo righe di blocchi consecutivi nell’ordine nativo quando direzione orizzontale, tipografia, interlinea e allineamento sostengono la continuità. La zona grafica deve essere coerente. Una separazione grafica interrompe il collegamento. La verifica grafica legge il solo contenuto della pagina, così il risultato resta stabile dopo le prime mutazioni del replay. Una prima prova che leggeva anche le annotazioni faceva divergere due riconferme live dallo snapshot.
- Una sequenza di legatura compatibile può riutilizzare il quadrilatero del glifo precedente nello stesso span quando il carattere successivo è a larghezza zero e sulla stessa linea di base, al bordo del glifo. Gli offset nativi restano presenti e la selezione rispetta l’indivisibilità del glifo. Controlli, tabulazioni e normalizzazione conservano il trattamento precedente.
- La verifica del contesto successivo può leggere la riga completa che ripete un’etichetta tabulata, con corrispondenza esatta di testo, blocco e quadrilateri dell’etichetta. La riga aggiunta serve solo come contesto. Il conteggio dei candidati e il rifiuto di una scelta ambigua restano nel percorso esistente.
- `tests/m21_review_fixtures.py` e `tests/test_review_application.py` coprono PDF sintetici con legatura estratta da una mappa ToUnicode, ripetizioni, CropBox e rotazione, riquadri e colonne separate, Save As e riapertura. La fixture RAWDICT delle etichette verifica anche che una coordinata o un blocco diverso impediscano la disambiguazione.

Il cambiamento è confinato al localizzatore multimodale e ai relativi test. Contratto JSON, prompt, scrittura nativa e revisione testuale seguono il percorso precedente. Nessun uso di `search_for()` nel codice di produzione.

Riferimenti API verificati per l’estrazione dei caratteri, la ricerca di controllo e il log grafico. [RAWDICT](https://pymupdf.readthedocs.io/en/latest/app1.html#rawdict-or-rawjson) · [Page.search_for](https://pymupdf.readthedocs.io/en/latest/page.html#Page.search_for) · [Page.get_bboxlog](https://pymupdf.readthedocs.io/en/latest/functions.html#Page.get_bboxlog)

## Verifica del PDF

- Le 34 correzioni già localizzate hanno identici stato live, quadrilateri di localizzazione e geometria nativa riaperta. Il confronto del PDF finale con la copia storica ha incluso rettangoli e vertici delle annotazioni.
- I cinque commenti residui usano fallback senza riferimento testuale. Quattro mantengono lo stesso rettangolo. Il quinto, su p. 258, occupa lo spazio sul lato destro liberato dal commento ora ancorato alla domanda. È il risultato della stessa scelta di posizione in base allo spazio disponibile.
- Le sei nuove sostituzioni contengono il testo sostitutivo esatto. Tutte le 46 motivazioni sono state confrontate con l’archivio, nel commento autonomo o nella risposta nativa associata. I quadrilateri delle due risposte `offine` sono su righe diverse.
- Nelle tre sostituzioni a cavallo di blocchi, il contrassegno nativo comprende gli spazi di fine riga già inclusi nella selezione del worker, mentre la prova normalizzata li esclude. Lo scarto a destra è da 2,64 a 5,23 pt sulle righe interessate. Le coordinate delle lettere e la riga di destinazione coincidono.
- Dopo Save As e riapertura, contenuto delle pagine, RAWDICT nativo, CropBox, rotazione, raster senza annotazioni e annotazioni originali coincidono sulle 19 pagine. Ispezione visiva con Poppler delle pagine stampate 241, 255, 257 e 258. Poppler ha segnalato un peso di font non valido durante il rendering, ma le immagini sono state prodotte e ispezionate.

## Tempi e test

Con Python 3.14 e PyMuPDF 1.28.2, su questa macchina, il replay documentale ha richiesto 28,11 s prima e 30,28 s dopo, rispettivamente con 40 e 46 mutazioni. Save As ha richiesto 0,96 s e 0,99 s. Il tempo del replay include estrazione, localizzazione, conferma, scrittura e aggiornamento del registro locale. Il solo localizzatore, raggruppando le 46 proposte per pagina, ha richiesto 1,98 s prima e 2,19 s dopo (mediana di tre prove dopo il riscaldamento, circa +10%). Le misure descrivono questo campione e questa macchina. Il trasporto simulato non ha prodotto costi API.

- `$env:QT_QPA_PLATFORM = "offscreen"` e `& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m31_1/pytest_new_verified tests/test_review_application.py -k multimodal` → **2 passati**.
- `$env:QT_QPA_PLATFORM = "offscreen"` e `& .venv/Scripts/python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m31_1/pytest_verified tests/test_review_application.py tests/test_review_snapshot.py tests/test_textual_review_application.py tests/test_editorial_localization.py` → **46 passati**. I tentativi iniziali con l’IPC confinata non hanno terminato e le prime fixture hanno richiesto una correzione di interlinea e di identità sintetica. Il risultato riportato è quello della ripetizione completa dei test mirati.
- `& .venv/Scripts/python.exe -u -X utf8 tmp/m31_1/replay.py baseline_verified` con `PYTHONPATH` rivolto alla copia locale del sorgente di base, e lo stesso comando con argomento `final` e `PYTHONPATH` rivolto al sorgente corrente → **40/46** e **46/46**. Ogni replay ha usato un solo worker del documento e il processo Qt non ha importato PyMuPDF.
- `& .venv/Scripts/python.exe -X utf8 tmp/m31_1/verify.py` → confronto a riapertura del PDF originale, della copia storica e delle due copie del replay completato.
- `& .venv/Scripts/python.exe -X utf8 tmp/m31_1/benchmark.py` con entrambi i sorgenti → misure del localizzatore riportate sopra.
- `git diff --check` → PASS. Indice Git vuoto.

## Accettazione e limiti residui

- M21.4, A-06 e AT-CMD-01, AT-EDIT-03/04, AT-COORD-01/02, AT-SAVE-02/04 e isolamento M29.1 → **PASS per le verifiche mirate di M31.1**.
- AT-ACROBAT-06..09 e AT-INDESIGN-01..04 → **NOT RUN**. La riapertura e il rendering non verificano l’accettazione editoriale in Adobe.
- Le regole di continuità sono conservative e usano indizi geometrici. Impaginazioni con una separazione strutturale che non emerge dal contenuto nativo possono restare irrisolte. Nei due negativi sintetici e nel campione reale non sono emerse corrispondenze spurie.
- Suite completa, build e rilascio non eseguiti. Versione e installazione stabile intatte.
