# fuPDF — M28.1, rifinitura dell’interfaccia

## Consolidamento M27.3

Il commit locale `57de0ae` sul branch `codex/m25-2b1-note-projection`
consolida M27.3 sopra `8692b3f`. Prima del commit l’indice era vuoto e le
nove modifiche corrispondevano al report M27.3. Il replay già eseguito aveva
applicato tutte le 31 proposte archiviate di Testoa, recuperando i due falsi
conflitti e mantenendo il blocco delle sovrapposizioni effettive.
[Report M27.3](M27_3_REPORT.md)

## Testi definitivi

**Revisione multimodale (scolastica)**

> L’IA analizza le pagine del PDF, considerando testo, immagini e impaginazione.
> Indicata per libri scolastici e documenti con contenuti grafici. Le pagine da
> analizzare vengono inviate a OpenAI, insieme alle eventuali pagine vicine
> utili come contesto.

**Revisione testuale**

> L’IA analizza il testo e le note estratti dal documento, individuando refusi
> ed errori linguistici. Indicata per narrativa e saggistica. A OpenAI viene
> inviato solo il testo da analizzare, compresi eventuali brani adiacenti e
> note pertinenti da altre pagine. Il PDF resta sul computer.

**Per entrambi i profili**

> Le eventuali informazioni editoriali che inserisci vengono inviate al
> servizio IA. Le correzioni vengono inserite nel PDF come annotazioni.
> L’utilizzo dell’IA comporta un costo.

Il profilo testuale aggiunge «Le annotazioni sono applicate soltanto alle
pagine selezionate». La finestra dispone di una sola localizzazione, in
italiano. L’altezza della descrizione segue la larghezza disponibile e il
modulo mostra o nasconde intere righe. Gli screenshot sono stati acquisiti
e controllati visivamente con Qt offscreen al 150%, su un PDF sintetico e
con credenziali simulate.
[Multimodale](tmp/m28_1/revisione-multimodale.png) · [Testuale](tmp/m28_1/revisione-testuale.png)

## Cursori e pannelli

- Il bordo della finestra senza cornice impostava il cursore di
  ridimensionamento su tutta la finestra principale. Qt lo trasmetteva ai
  widget figli senza un cursore proprio. Il passaggio dal margine a un
  figlio poteva avvenire senza un evento di uscita dalla finestra e senza
  un nuovo movimento ricevuto dalla finestra stessa. Il cursore rimaneva
  quindi ereditabile nella schermata iniziale e nel visualizzatore, anche
  durante un clic su una nota. I percorsi del clic erano indipendenti da
  questo stato. Il codice applicativo non usa override globali del cursore.
  [Proprietà QWidget.cursor](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QWidget.html#PySide6.QtWidgets.QWidget.cursor)
- Il cursore di ciascun lato o angolo ora appartiene alla sua area nel
  margine. Il clic nella stessa area delega il ridimensionamento a Qt e al
  sistema operativo. In modalità massimizzata o a tutto schermo le aree
  si ritirano. Nel visualizzatore, gli strumenti condividono il ripristino
  del proprio cursore. Il rilascio rivaluta la posizione del puntatore.
  L’icona della nota usa la mano con indice, i controlli del lettore usano
  la freccia e il testo selezionabile mantiene il cursore di testo.
  [QWindow.startSystemResize](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QWindow.html#PySide6.QtGui.QWindow.startSystemResize)
- La **barra laterale Annotazioni** è l’unico pannello interno
  ridimensionabile. Il separatore dipendeva dall’aspetto nativo e la
  posizione percepita della divisione non era esplicita sullo sfondo
  della barra. La linea di un pixel logico è ora centrata nei sette
  pixel logici che Qt riserva a cursore e trascinamento. Il dock mantiene
  layout nativo, limiti e larghezza al ripristino dopo la chiusura.
  [Separatore QMainWindow](https://doc.qt.io/qt-6/stylesheet-reference.html)
- Sono stati esaminati anche il lettore flottante della Sticky Note, la
  scheda espandibile della barra Annotazioni, la ricerca e il pannello
  credenziali. Sono superfici a misura automatica o apribili e richiudibili,
  prive di un separatore trascinabile. La finestra di revisione ha il
  proprio bordo nativo con larghezza regolabile. In fuPDF non ci sono
  istanze di `QSplitter`.

## File modificati

- `review_dialog.py` — descrizioni dei profili e impaginazione del modulo.
- `window_chrome.py`, `ui_chrome.py` — margini della finestra e
  separatore del dock.
- `pdf_view.py`, `external_interaction.py`, `sticky_notes.py` —
  cursori di strumenti, selezione, gesti e lettore note.
- `tests/test_document_chrome_m17a2.py`, `tests/test_sticky_note_reader.py`,
  `tests/test_review_dialog.py`, `tests/test_callout_m9.py` — regressioni Qt.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`,
  `ROADMAP.md` — requisiti, implementazione, accettazione e sequenza.

## Test mirati

Eseguiti dalla radice, con `PYTHONPATH=src;.`, `TEMP` e `TMP` sotto
`tmp/m28_1` e `QT_QPA_PLATFORM=offscreen`.

```powershell
foreach ($scale in @('1', '1.5')) {
    $env:QT_SCALE_FACTOR = $scale
    .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp "tmp/m28_1/pytest-final-$scale" tests/test_document_chrome_m17a2.py::test_frame_edges_delegate_resize_only_outside_interactive_content tests/test_document_chrome_m17a2.py::test_annotation_dock_separator_cursor_and_drag_share_the_visible_gap tests/test_sticky_note_reader.py::test_cursor_is_local_to_frame_note_reader_and_active_tool tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths
}
```

Esito **11 passati al 100% e 11 passati al 150%**. I test misurano
geometria e pixel del separatore, verificano la larghezza del dock prima e
dopo il trascinamento, controllano le forme dei cursori dei widget e
verificano l’impaginazione della finestra di revisione.

Regressioni al 100%, con lo stesso ambiente Qt.

| Comando | Esito |
| --- | --- |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_1/pytest-chrome-notes tests/test_document_chrome_m17a2.py tests/test_sticky_note_reader.py` | 91 passati. |
| `.venv/Scripts/python.exe -B -m pytest -x -q --tb=short --basetemp tmp/m28_1/pytest-review-worker tests/test_review_dialog.py` | 21 passati fuori dal sandbox, con trasporto simulato. |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_1/pytest-tools-final tests/test_transient_pan_m17a.py tests/test_callout_m9.py` | 26 passati. |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_1/pytest-external-gestures tests/test_external_edits_m151.py -k 'external_viewer_gestures or external_existing_editor_and_read_only_affordances'` | 8 passati. |
| `git diff --check` e `git diff --cached --exit-code` | Diff verificato e indice vuoto. |

Nel sandbox un tentativo più ampio e la riproduzione isolata del primo
test di avvio revisione sono andati in timeout in attesa del report e
della chiusura del worker. La ripetizione fuori dal sandbox ha superato
l’intero modulo della finestra di revisione con lo stesso trasporto
simulato. La prima esecuzione di Callout e panoramica ha rilevato che il
test chiamava l’handler con un `QPoint`. La ripetizione usa il
`QPointF` consegnato dagli eventi mouse Qt.

## Accettazione e verifica manuale

| Controllo | Esito |
| --- | --- |
| AT-UI-POLISH-01 | **PASS** Qt offscreen e ispezione dei due screenshot. |
| AT-UI-POLISH-02 | **PASS** Qt offscreen. Ridimensionamento nativo del bordo Windows **NOT RUN**. |
| AT-UI-POLISH-03 | **PASS** Qt offscreen al 100% e 150%. Trascinamento con puntatore fisico e cambio monitor **NOT RUN**. |

1. Avvia fuPDF senza documenti. Passa dal bordo al centro e trascina un
   lato e un angolo. Verifica frecce orizzontale, verticale e diagonale
   sul bordo e freccia standard sui controlli. Ripeti dopo aver massimizzato
   e ripristinato la finestra.
2. Apri un PDF con una Sticky Note. Clicca l’icona, seleziona il testo nel
   lettore, chiudilo con **×** e con **Esc**. Alterna Penna e uno strumento
   di correzione, prova **Ctrl+trascinamento** e chiudi il PDF.
3. Riapri il PDF e mostra **Annotazioni**. Trascina la linea tra PDF e barra.
   Rilascia dentro e fuori dalla zona sensibile. Verifica i clic sui
   controlli vicini e chiudi e riapri la barra. Ripeti con la finestra
   stretta e, se disponibile, a una diversa scala di Windows.
4. Apri **File → Revisione con IA**. Alterna i profili, passa a **Intervallo**
   e riduci la larghezza della finestra. Controlla che descrizione, campi e
   pulsanti restino interamente leggibili.

Revisione IA reale, full suite, build, merge, push e release non eseguiti.
M28.1 rimane nel working tree con indice vuoto.
