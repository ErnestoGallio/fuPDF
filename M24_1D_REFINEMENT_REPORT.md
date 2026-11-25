# M24.1d — Affinamento delle righe finali giustificate

## Intervento

Continuato sul branch `codex/m24-1d-paragraph-breaks`, conservando il lavoro
M24.1d preesistente e non committato. Non sono modificati estrazione nativa,
adapter DICT/WORDS, verifica di mappatura, normalizzazione, schema JSON o pipeline
multimodale. Nessun batching, dipendenza, API, build, commit o push.

Il cambiamento applica la nuova sensibilità **solo dopo** la classificazione
locale come giustificato. Restano invariati i campioni minimi e le soglie per
classificare giustificato/sinistra/incerto; per sinistra/incerto non è aggiunta
nessuna regola basata sulla sola brevità.

## Vincoli rimossi e tolleranza

- Eliminato il minimo di tre parole della riga finale.
- Eliminato il vincolo indiretto sulle tre parole della riga successiva.
- Eliminata, per questo criterio, la sovrapposizione minima di due corpi:
  impediva di riconoscere perfino una sillaba larga meno di tale soglia.
- Eliminati deficit minimo di tre corpi e 20% della corsia.

La stima dell'allineamento richiede ancora sei righe ordinarie, almeno quattro
parole/otto corpi per riga campione, sinistri regolari e almeno 65% di estremità
destre vicine al margine. Questi requisiti riguardano il **campione**, non le
righe candidate a terminare un paragrafo.

Nel campione giustificato già accettato si selezionano le estremità entro
0,4 corpi dalla precedente mediana. La mediana di questo gruppo dà il riferimento;
la mediana degli scarti assoluti (**MAD**) misura robustamente la dispersione.

```text
tolleranza = max(0,1 × corpo del font, 3 × 1,4826 × MAD)
fine giustificata candidata = margine destro − estremità > tolleranza
```

Il secondo termine corrisponde a tre deviazioni standard robuste; il primo è
un piccolo pavimento tecnico (circa 1,10 pt nel corpo principale di prova.pdf).
Non viene usata una percentuale della larghezza della pagina. Una singola riga
finale leggermente corta non amplia da sola la tolleranza, come accadrebbe
usando lo scarto massimo. Nei campioni con oscillazioni più ampie la tolleranza
aumenta; i test verificano che non compaiano falsi paragrafi.

## Protezione del contesto

La riga candidata deve mantenere sinistro e corpo del riferimento locale;
una citazione rientrata o un titolo con corpo diverso non viene confrontato
automaticamente con il margine del corpo principale.

La prova di regressione ha richiesto due salvaguardie mirate:

- Un trattino finale non autorizza il nuovo criterio di riga corta: può essere
  una continuazione sillabata. Gli altri indizi forti restano indipendenti.
  Questo conserva tutte le 55 ricomposizioni scolastiche.
- Il riferimento deve avere supporto vicino, entro otto righe native per lato,
  senza attraversare testo non compatibile o quote non progressive. Si possono
  attraversare righe vuote attorno ai titoli, ma non impaginazione espressiva
  incompatibile. Non vengono creati gruppi o riordinate righe.

Una riga vuota successiva non sopprime più una fine giustificata già provata.
Non è aggiunta una regola generale «riga vuota = paragrafo»: la decisione
rimane legata alla riga significativa e al suo riferimento affidabile.

## Diagnosi dei riferimenti segnalati

| Riferimento | Causa precedente | Risultato |
| --- | --- | --- |
| p. 1, prima di «La donna era andata a rovistare…» | deficit circa 28,62 pt, sotto le vecchie soglie | risolto |
| p. 1, prima di «Arni prese una frittella…» | riga `te».`, una sola unità e larghezza minima | risolto |
| p. 2, prima di «Certe notti mi svegliavo…» | deficit circa 63,27 pt, sotto il vecchio 20% | risolto |
| p. 2, prima di «Quando i tarassachi spuntarono…» | deficit circa 78,05 pt, sotto il vecchio 20% | risolto |
| p. 3, attorno al brano «Guarda. Svesti gli occhi…» | deficit delle righe e riga vuota successiva che bloccava il criterio | risolti i confini esterni |
| p. 10, «Al termine delle libagioni» | profilo già giustificato, ma riga vuota successiva causava rinuncia anticipata | titolo isolato |

Questi casi non richiedevano di allentare la classificazione dell'allineamento.
Il titolo di pagina 10 non è stato risolto soltanto rimuovendo il minimo di
parole: contiene già quattro parole e il suo deficit era ampio. La rinuncia
anticipata sulla riga vuota era un problema diverso, verificato separatamente.

## Confronto quantitativo di prova.pdf

Il PDF locale ha 12 pagine. Il JSON preesistente `prova.text.json` coincide nei
conteggi con l'algoritmo precedente, rieseguito prima di modificarlo.
Il PDF e quel JSON non sono stati sovrascritti.

| Pagina | Prima | Dopo |
| --- | ---: | ---: |
| 1 | 12 | 16 |
| 2 | 8 | 11 |
| 3 | 2 | 8 |
| 4 | 8 | 14 |
| 5 | 3 | 8 |
| 6 | 5 | 9 |
| 7 | 5 | 7 |
| 8 | 4 | 7 |
| 9 | 3 | 7 |
| 10 | 0 | 3 |
| 11 | 4 | 9 |
| 12 | 3 | 6 |
| **Totale** | **57** | **105** |

Questi numeri contano LF riconosciuti, anche finali, **non paragrafi certificati**.
I sei riferimenti richiesti sono verificati esplicitamente nei test. Il
controllo visivo di pagine 3 e 10 conferma il brano separato dal corpo e il
titolo isolato; l'intera sequenza non-whitespace delle 12 pagine è invariata.

Per il nuovo collaudo: `tmp/prova_m24d_refined.text.json`. Le copie di confronto
e il codice precedente usato per misurare il prima restano in `tmp`, ignorato
da Git; non costituiscono livelli di compatibilità nella produzione.

## Falsi positivi, falsi negativi e altre regressioni

- **Caso da verificare manualmente:** a pagina 3 compare anche un LF interno
  alla citazione dopo «Una voce di vetri rotti.». La riga è corta e la successiva
  potrebbe contenere una nuova unità tipografica; se il brano deve rimanere un
  paragrafo unico, questo è un possibile falso positivo. Non è contato come
  recupero certo soltanto perché aumenta il totale.
- Anche gli estratti interrotti da grandi spazi bianchi, per esempio a pagina
  11 dopo «stava cercando un», richiedono giudizio editoriale: il confine è
  tipografico, non una prova di completezza semantica della frase.
- Nessuna misurazione di precisione/recall globale: non esiste una ground truth
  annotata per tutti i 105 confini. Campioni brevi, font differenti, rientri di
  citazioni e paragrafi che finiscono esattamente al margine possono ancora
  produrre falsi negativi. Non sono stati modificati tali criteri per gonfiare
  artificialmente il risultato.
- PDF scolastico: da 30 a 35 confini proposti, **55 ricomposizioni mantenute**;
  ordine completo dei caratteri preservato.
- Romanzo di 44 pagine: 20 confini proposti invece di zero, prevalentemente
  finali. Pagina 25 resta nell'ordine corretto. In pagina 21 viene riconosciuta
  la fine della prosa prima della disposizione espressiva; la parte espressiva
  mantiene spaziature identiche. Pagine 22–24 restano identiche a M24.1c.

Il test precedente che richiedeva identità dell'intera pagina 21 è aggiornato
per accettare quel confine di prosa, controllando esattamente il suffisso
espressivo. I primi esperimenti che alteravano righe espressive o impedivano
le ricomposizioni sono falliti e hanno portato alle due salvaguardie sopra.

## Test e file modificati

```text
.venv\Scripts\python.exe -m pytest tests/test_m24_paragraphs.py tests/test_structured_text.py tests/test_m24_dehyphenation.py tests/test_structured_text_ui.py tests/test_review_application.py -q -s --tb=short
-> 74 passed in 38.21s

git diff --check
-> PASS
```

Test aggiunti: parola singola, sillaba più stretta di due corpi, due parole,
piccolo deficit significativo, fine pagina/continuazione, rumore ordinario e
più ampio, altro margine/corpo, campione incerto, titolo con riga vuota,
continuazione sillabata e riferimenti reali di prova.pdf. Nei PDF controllati
si verificano anche sillaba/parola singola e riga quasi piena.

Modifiche di questo affinamento:

- `src/pdf_annotator/domain/paragraph_breaks.py`: soglia adattiva e separazione del criterio giustificato.
- `tests/test_m24_paragraphs.py`: casi limite, collaudo narrativo e controllo espressivo aggiornato.
- `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `ACCEPTANCE_TESTS.md`, `ROADMAP.md`: criteri aggiornati.
- `M24_1D_REPORT.md`: indicazione che le vecchie soglie sono storiche.
- `M24_1D_REFINEMENT_REPORT.md`: questo report.

Adapter, estrattore, normalizzatore e test degli altri moduli non sono modificati
da questo affinamento; le loro modifiche M24.1d precedenti restano nel working
tree. Nessuna full suite o gate Adobe manuale eseguito, nessun commit/push.
