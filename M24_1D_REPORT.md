> Report della prima implementazione. Per le soglie definitive e il collaudo prova.pdf vedere M24_1D_REFINEMENT_REPORT.md.

# M24.1d — Confini conservativi nel testo nativo

## Implemented

Branch `codex/m24-1d-paragraph-breaks`, creato da `main` con working tree pulito.
Nessun commit o push. L'istruzione M24.1d sostituisce esplicitamente il precedente
vincolo «nessun LF nelle stringhe»; resta invariato lo schema pages/page/text.

Il testo proviene sempre da `base_textpage` e `get_text(..., sort=False)`.
DICT/WORDS della stessa TextPage forniscono solo indizi temporanei per classificare
gli accapo esistenti. Prima di usare una posizione, la concatenazione delle
righe DICT deve coincidere **esattamente** con il testo nativo; altrimenti si
rinuncia alla classificazione e si applica M24.1c. Non vengono cercate stringhe,
riordinati elementi, creati gruppi di paragrafi o salvate geometrie.

L'uguaglianza della mappatura è stata verificata su tutte le 19 + 44 pagine reali.
I frammenti di parole sulla stessa baseline non possono produrre un paragrafo.
Non sono reintrodotti `_paragraph_groups` o `_reading_order`.

## Classificazione e soglie

La funzione pura `domain/paragraph_breaks.py` usa un blocco nativo; se insufficiente,
campiona al massimo 17 righe vicine **nell'ordine nativo**, compatibili per corpo
del font (±10%) e margine sinistro (entro quattro corpi). È una stima locale,
non una suddivisione geometrica o un nuovo ordine di lettura.

- Campione minimo: **6 righe ordinarie**, con almeno quattro parole e larghezza
  di almeno otto corpi. Corpo stimato con la mediana, tolleranza ±10%.
- Margine sinistro: mediana; almeno **75%** delle righe entro **0,4 corpi**.
- Giustificato: almeno **65%** dei destri entro **0,4 corpi** dalla mediana.
  Le righe corte isolate non determinano il margine del corpo.
- Allineato a sinistra: supporto destro inferiore al 50% e variazione delle
  estremità superiore a tre corpi. Negli altri casi: **incerto**.
- Interlinea: mediana di almeno tre passi positivi fra 0,8 e 2 corpi. Non si
  interpretano frammenti alla stessa quota né salti all'indietro.
- Rientro: riga successiva spostata di **1,5–4 corpi** dal margine ordinario,
  con larghezza significativa (almeno 35% della corsia). Entrambe le righe
  devono contenere almeno tre parole.
- Riga corta in giustificato: deficit destro di almeno **3 corpi e 20%** della
  larghezza, almeno tre parole e sinistro regolare. Vale anche per la riga
  nativa finale della pagina.
- Spazio verticale: passo superiore a **1,75 interlinee**, inferiore a sei,
  con sovrapposizione orizzontale e testo non minimale. Può distinguere anche
  un titolo dalla prosa, senza riconoscimento linguistico.
- Non giustificato: la brevità da sola non basta. La prima parola successiva
  deve essere misurabile, dello stesso corpo; lo spazio disponibile deve
  superarne la larghezza di almeno un corpo e superare il 25% della corsia.

Questi margini privilegiano la rinuncia, tollerano piccoli scarti geometrici e
non dipendono da valori assoluti in punti. Non sono garanzie semantiche.

**Esclusioni conservative:** righe con indentazione letterale, sequenze interne
di almeno tre spazi, direzione non orizzontale, e blocchi con tabulazioni.
In questi casi il bbox non è un margine affidabile di prosa. Sono ammessi falsi
negativi per proteggere impaginazioni espressive, quesiti, tabelle e listati.

## Normalizzazione e più pagine

Il classificatore restituisce esclusivamente posizioni LF nel testo originale.
La normalizzazione protegge queste posizioni **prima** della ricomposizione:
un trattino adiacente a un confine confermato non viene eliminato. Le altre
sillabazioni seguono M24.1c. Si rimuovono soltanto gli spazi/indentazioni
adiacenti al confine; le altre spaziature interne sono preservate.

- `\n` interno: confine riconosciuto.
- `\n` finale: fine paragrafo sostenuta dall'ultima riga corta di un corpo
  giustificato sufficientemente documentato.
- Nessun `\n` finale: nessuna fine paragrafo dimostrata; M24.2 potrà trattare
  la pagina successiva come possibile continuazione.

La fine fisica della pagina da sola non aggiunge un confine. Non si uniscono
testi o sillabazioni attraverso pagine e non si implementano batching/M24.2.
Un footer estratto per ultimo può impedire di confermare la fine del corpo:
non viene scartato o spostato per aggirare il problema.

## Test sintetici e controllo PDF

I test puri coprono giustificato con righe corte, rientri, interlinea aggiuntiva,
ragged-right variabile senza paragrafi falsi, misura affidabile/non disponibile
della parola successiva, campioni insufficienti, geometrie anomale, frammenti
alla stessa quota, titoli/dialoghi tipografici, tabulazioni e normalizzazione.

I PDF sintetici controllati coprono sei situazioni: continuazione, ultima riga
corta, rientro, spazio verticale, titolo e dialoghi rientrati. **Sei confini
attesi riconosciuti, nessun confine inatteso** nei sei casi. La convenzione
continuazione/fine pagina e il fallback sulla mappatura non coincidente passano.

I vecchi test che proibivano qualsiasi LF sono aggiornati al nuovo requisito;
i confronti di ordine verificano l'intera sequenza non-whitespace, preservando
controlli separati delle spaziature espressive e del JSON minimale.

## Documenti reali e limiti osservati

**PDF scolastico (19 pagine): 30 confini proposti**, alle pagine fisiche
2:3, 4:5, 6:2, 8:3, 9:5, 10:4, 11:1, 12:3, 13:1, 14:1, 15:1, 19:1.
Tutte le **55 ricomposizioni** sono conservate. L'intera sequenza dei caratteri
non-whitespace coincide con M24.1c: nessuna nuova inversione o perdita.

Nel campione verificato sono corretti, per esempio, la separazione titolo/corpo
di pagina 4 e i confini prima di «Ciascun sottoproblema…», «La tecnica top-down…».
Il controllo visivo di pagina 4 mostra anche **falsi negativi**: non vengono
identificati tutti i passaggi tipografici, per esempio prima di «Per scomporre…»
e prima del testo successivo al diagramma. Non si equiparano le 30 proposte a
30 confini semanticamente certificati: non è disponibile una ground truth completa.

**Romanzo (44 pagine): nessun confine sufficientemente affidabile.** Il JSON
testuale resta identico a M24.1c, incluse le spaziature espressive di 21–24 e
la sequenza corretta di pagina 25. Non si afferma che il romanzo non abbia
paragrafi: è una rinuncia del classificatore, con falsi negativi possibili
su titoli brevi, dialoghi o corpo con evidenza insufficiente.

Durante il collaudo sono stati individuati **falsi positivi** su righe espressive
e quesiti tabulati; le esclusioni tipografiche sopra descritte li eliminano
nei controlli ripetuti. Non sono emersi altri falsi positivi certi nel campione
esaminato, ma precisione/recall globali non sono misurati. La brevità può ancora
essere intenzionale senza rappresentare un paragrafo semantico: il criterio D
resta un'euristica e il formato minimale non conserva livelli di confidenza.

## Files changed

- `domain/paragraph_breaks.py` (nuovo): evidenze transitorie e classificazione pura.
- `worker/paragraph_evidence.py` (nuovo): mappatura verificata DICT/WORDS → offset LF.
- `worker/structured_text.py`: collega gli indizi alla normalizzazione M24.
- `domain/structured_text.py`: protegge i confini e permette LF nel solo testo.
- `tests/test_m24_paragraphs.py` (nuovo): unitari, PDF controllati e prove reali.
- `tests/test_structured_text.py`: aspettative LF e regressione di ordine aggiornate.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`: M24.1d / AT-TEXT-08.
- `M24_1D_REPORT.md`: questo report.

Nessuna modifica alla pipeline multimodale, a dipendenze o alla struttura JSON.
Nessuna chiamata API, build, full suite, commit o push.

## Tests

```text
.venv\Scripts\python.exe -m pytest tests/test_m24_paragraphs.py tests/test_structured_text.py tests/test_m24_dehyphenation.py tests/test_structured_text_ui.py tests/test_review_application.py -q -s --tb=short
```

Risultato finale: **62 passed in 38.65s**. `git diff --check`: **PASS**. AT-TEXT-08 e
regressioni pertinenti di AT-TEXT-01..07 verificate con trasporto offline.
Gate manuali Adobe: NOT RUN; nessuna nuova compatibilità dichiarata.
