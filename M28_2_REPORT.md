# fuPDF — M28.2, interazione e sincronizzazione delle annotazioni

## Consolidamento M28.1

Il commit locale `0ee31eb` sul branch `codex/m25-2b1-note-projection`
consolida M28.1 sopra `57de0ae`. L’indice era vuoto prima
del consolidamento. L’utente ha verificato in Windows i cursori,
il separatore della barra Annotazioni e i nuovi testi della finestra
di revisione. Ha segnalato la discrepanza residua sulle maniglie
di Testo e Callout affrontata in M28.2.
[Report M28.1](M28_1_REPORT.md)

## Ridimensionamento

Il cursore reagiva entro un raggio di 16 pixel logici dall’angolo,
mentre il clic doveva prima entrare nel rettangolo della casella
o nell’area del Callout. Un punto sul bordo poteva cadere appena fuori
dal rettangolo dopo l’arrotondamento delle coordinate del mouse.
Anche per le annotazioni importate, il raggio della maniglia si
sovrapponeva a un’area di selezione più stretta.

Hover e pressione ora condividono la scelta della casella e
dell’angolo. L’area resta di 16 pixel logici, comprende l’esterno
della casella e si applica ai quattro angoli. I lati della casella
restano parte dell’area di spostamento. Gli angoli sono mappati
dal PDF al viewport, così il puntatore segue la diagonale visibile
e il gesto agisce sulle coordinate canoniche corrette anche sulle
pagine ruotate. Il bordo si sposta della differenza rispetto al
punto di presa, evitando il salto iniziale quando si afferra la
maniglia dall’esterno. Il gesto usa i limiti e i comandi nativi
esistenti, con l’angolo opposto e l’ancora del Callout invariati.

## Selezione ed espansione

Le annotazioni native avevano già un percorso verso la barra. Le
annotazioni del visualizzatore, fra cui Penna, Testo, Callout e
correzioni testuali, potevano aggiornare soltanto la selezione del
PDF. La selezione ora aggiorna l’ID logico nella sessione per
entrambi i percorsi. Un clic dalla pagina chiede al pannello di
selezionare, espandere e portare in vista la scheda. I clic ripetuti
mantengono aperta la scheda, che l’utente può ancora richiudere
manualmente. La navigazione dalla barra alla pagina usa il percorso
esistente. L’aggiornamento in direzione opposta sopprime quel segnale
per evitare spostamenti della pagina ed eventi di ritorno.
[QListWidget.scrollToItem](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QListWidget.html#PySide6.QtWidgets.QListWidget.scrollToItem)

Una richiesta di espansione resta nella sessione fino a quando la
barra è visibile e la riga è disponibile. Se la selezione cambia
oppure l’annotazione viene cancellata, viene eliminata anche la
richiesta precedente. Le schede mostrano il contenuto e le motivazioni
tramite il canale di dettaglio esistente. Il limite di altezza della
scheda resta quello già previsto e l’intero testo è accessibile
mediante lo scorrimento interno.

Sono stati verificati Penna, Testo, Callout, Highlight, Elimina,
Inserisci e Sostituisci testo, Sticky Note, Linea e annotazioni
grafiche esterne. I gruppi di correzione con risposte sono
rappresentati dalla riga della radice logica. Un tratto Penna
perfettamente orizzontale o verticale produce un riquadro di
inventario di spessore positivo, mantenendo integro il percorso PDF.

La regressione con la nota IA riaperta ha evidenziato che il lettore
veniva chiuso quando il viewport cambiava misura durante l’apertura
della scheda. Anche un limite aggiornato della barra di scorrimento
poteva essere interpretato come scorrimento dell’utente. Il lettore
ora si riposiziona quando l’icona resta visibile, conservando il
caricamento del testo.

## File modificati

- `src/pdf_annotator/viewer/pdf_view.py`, `external_interaction.py`,
  `sticky_notes.py` — maniglie, selezione, cursori e lettore della nota.
- `src/pdf_annotator/app/main_window.py`, `annotation_sidebar.py`,
  `document_session.py`, `document_manager.py` — sincronizzazione,
  espansione, scroll e proiezione degli ID.
- `tests/test_annotation_interaction_m28_2.py`,
  `test_annotation_inventory_m12.py`, `test_annotation_replies_m191.py`,
  `test_sticky_note_reader.py`, `test_review_dialog.py` — regressioni
  Qt e flussi con PDF nativi o provider simulato.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`,
  `ROADMAP.md` — requisiti, architettura e accettazione.

## Test mirati

Eseguiti dalla radice con `PYTHONPATH=src;.`, `TEMP` e `TMP` sotto
`tmp/m28_2` e `QT_QPA_PLATFORM=offscreen`.

```powershell
foreach ($scale in @('1', '1.5')) {
    $env:QT_SCALE_FACTOR = $scale
    .venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp "tmp/m28_2/acceptance-$scale" tests/test_annotation_interaction_m28_2.py tests/test_annotation_replies_m191.py::test_pdf_click_expands_original_native_correction_and_its_replies tests/test_sticky_note_reader.py::test_note_with_reply_keeps_parent_reader_and_groups_child_in_sidebar tests/test_annotation_inventory_m12.py::test_sidebar_and_viewer_share_external_selection
}
```

Esito **7 passati al 100% e 7 passati al 150%**.

Regressioni a scala Qt 100%.

| Comando | Esito |
| --- | --- |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_2/sidebar-final tests/test_annotation_replies_m191.py tests/test_sticky_note_reader.py tests/test_freetext_viewer_m8.py tests/test_callout_m9.py` | 129 passati. |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_2/imported-gestures tests/test_external_edits_m151.py -k 'external_viewer_gestures or external_existing_editor_and_read_only_affordances or imported_box_move_resize or imported_callout_box_and_anchor_geometry'` | 10 passati. |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_2/ai-reflow tests/test_review_dialog.py::test_ai_note_is_painted_and_readable_at_page_edge_before_and_after_save` | 4 passati fuori dal sandbox con trasporto simulato, prima e dopo salvataggio e riapertura. |
| `.venv/Scripts/python.exe -B -m pytest -q --tb=short --basetemp tmp/m28_2/note-dismiss tests/test_sticky_note_reader.py -k 'dismissal or note_with_reply or high_dpi or sidebar_cards_wrap'` | 10 passati. |
| `git diff --check` e `git diff --cached --exit-code` | Diff verificato e indice vuoto. |

La prova sulla nota IA inizialmente riproduceva la chiusura del
lettore dopo la riapertura del PDF nelle quattro rotazioni. La
correzione del riposizionamento e del cambio di estensione dello
scroll è verificata dalla ripetizione indicata sopra.

| Accettazione | Esito |
| --- | --- |
| AT-UI-POLISH-04 | **PASS** Qt offscreen ai due fattori di scala. |
| AT-SIDE-05 | **PASS** Qt offscreen ai due fattori di scala, con gruppi nativi e revisione simulata. |

## Verifica manuale in Windows

1. Apri un PDF con caselle di testo e Callout su una pagina normale e
   una ruotata. Trascina ciascun angolo dal bordo e subito all’esterno.
   Ripeti con un altro zoom e alla scala di Windows del 150%. Prova
   lo spostamento del riquadro e dell’ancora, poi Annulla e Ripeti.
2. Apri **Annotazioni** e scorri il pannello lontano dalla riga desiderata.
   Clicca nel PDF una nota, un tratto di Penna e una correzione con
   motivazione. Verifica selezione, espansione e scroll della barra.
   Clicca due volte separatamente la stessa annotazione, poi comprimi
   la scheda col suo pulsante. Clicca il titolo nella scheda per
   verificare la navigazione nella direzione opposta.
3. Nascondi la barra, seleziona un’altra annotazione e riapri la barra.
   Cambia documento e torna al primo. Verifica deselezione con **Esc**,
   cancellazione, Annulla e Ripeti.

L’utente ha confermato **PASS** in Windows per le maniglie di
ridimensionamento e per la sincronizzazione e l’espansione delle schede
delle annotazioni (AT-UI-POLISH-04 e AT-SIDE-05).

M28.2 viene consolidata in un commit locale dedicato. Full suite, build,
revisione IA reale, merge, push e release sono stati esclusi dalle prove.
