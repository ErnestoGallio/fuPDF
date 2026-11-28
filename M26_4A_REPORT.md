# fuPDF — M26.4a Coesione editoriale dei payload

## Consolidamento

M26.4 è nel commit locale `6515460`, figlio di `d73ceca`, sul branch
`codex/m25-2b1-note-projection`. Prima del commit l'indice era vuoto e il
working tree conteneva gli otto percorsi della consegna. La baseline di
payload, manifest e misure in `tmp/m26_4/` è rimasta disponibile. I quattro
campioni di righe native, confini e viste sono stati sigillati prima delle
modifiche in `tmp/m26_4a/*-before.probe.json`. Render, script di verifica ed
estratti reali restano in `tmp/m26_4a/`.

## Diagnosi e confronto visivo

Le pagine 36–42 di *essays* sono state lette nei render Poppler e incrociate
con le porzioni M26.4, le righe native e i paragrafi. Le sette code segnalate
erano già nello stesso paragrafo M26.2b. La corsia di prosa M26.3 non aveva
assegnato loro un ruolo autonomamente e il cambio a `unknown` produceva una
nuova vista. Il packing riportava quelle viste intere. Il caso b352 mostra
anche il ritorno alla larghezza piena sotto l'illustrazione di pagina 37.
La didascalia resta autonoma. La collocazione lineare incerta della didascalia
flottante conserva l'ordine precedente.

| Prima | Dopo nel nuovo batch 7 | Evidenza |
| --- | --- | --- |
| b342, b347, b350, b352, b354, b356, b395 | Le sette code sono integrate rispettivamente in `b294`, `b298`, `b300`, `b301`, `b302`, `b303`, `b345` | Ultima riga compatibile, adiacente nello stesso blocco nativo, sintassi aperta nella riga precedente. |
| b374, pp. 38–40 | Ultima voce bibliografica `b321` e firma `b322` distinte a p. 38. Titolo di sezione `b323` a p. 39 e intestazione `b325` a p. 40. | Firma breve allineata a destra dopo una chiusura. Pagina di sezione con unico titolo centrato e in grassetto. Intestazione della scheda in un blocco tipografico prima della prosa. |
| 40 dentro b374 e b388 con il solo 41 | Riconosciuti come folii, separati nella ricostruzione ed esclusi dal payload predefinito | Il 41 è l'unica riga nativa della pagina fotografica. Posizione, carattere e progressione concordano con le ancore numeriche vicine. |
| Interruzione fra il corpo di p. 40 e quello di p. 42 | La pagina fotografica resta una barriera e il 42 resta un folio | Alla lettura la frase continua dopo la foto, da «intervento chirurgico al» a «cuore)». Il caso non fornisce una regola generale per ricongiungere prosa attraverso pagine prive di testo. |

L'eredità del ruolo opera soltanto sulla coda di un paragrafo esistente,
con caratteri compatibili e continuità nella stessa unità nativa. Se il
PDF registra un blocco per riga, servono margini ripetuti, righe precedenti
giustificate e interlinea costante. Ruoli positivi e intervalli incerti
impediscono l'eredità. I nuovi confini di sezione
e folio sono decisi nel layout, prima della normalizzazione, e passano
dal percorso e dal ledger esistenti. Una cifra marginale su una pagina
scarna richiede ancore dense da entrambi i lati. Il titolo di apertura e
la firma di chiusura usano il contesto di una pagina divisoria riconosciuta.
Le regole non dipendono da nomi, documenti o pagine del corpus.

Il campione aggiuntivo comprende *development* 101/102/181, *historical*
11/53 e *technical* 138. Le cinque code di prosa sono tornate con il testo
che le precede. Le tre di *development* hanno richiesto il controllo del
caso a blocco nativo per singola riga. In *technical* il titolo tipografico
sulla firma digitale rimane separato dal paragrafo precedente e da quello
successivo. I render del campione sono in `tmp/m26_4a/control-*.png`.

## Packing e provenienza

- Ogni blocco viene considerato con l'unione delle note dei suoi richiami.
  Se l'unità non entra, passa al batch successivo. Se supera 12.000 caratteri
  pur rientrando nel limite byte, può occupare da sola un batch. Note ripetute
  nello stesso batch si contano una volta. Una nota identica ripetuta in
  batch diversi conserva l'ID. Le note senza richiamo seguono ancora la
  pertinenza per pagine e distanza, con un solo invio.
- Le viste eccezionalmente lunghe possono essere divise a confini di frase,
  parola o cluster grafemico. Il test in byte per ogni porzione include le
  note dei richiami che contiene. Un richiamo utilizzabile rimane indiviso.
- Se la nota intera non entra neppure con il segmento indivisibile del
  richiamo, il packer riserva un prefisso compatibile con tutti i richiami
  alla stessa nota. Quel prefisso mantiene l'ID base e viaggia con ciascun
  richiamo. Le porzioni rimanenti ricevono ID distinti e viaggiano in batch
  di sole note. La scelta del prefisso segue l'ordine delle porzioni
  possedute. `fragment: true` distingue tutte le porzioni di packing da una
  nota inviata integralmente. `partial: true` continua a descrivere soltanto
  la situazione editoriale di origine. I due campi possono coesistere.
- Se non entra neppure l'unità indivisibile con i metadati minimi necessari,
  la generazione segnala l'errore prima dell'export. Nessun `refs` punta fuori
  dal suo batch. Offset, appartenenza alla nota e relazione fra frammenti
  restano nel manifest legato al ledger esistente.

## Corpus, dimensioni e costo

Payload e manifest coincidono byte per byte tra geometria selettiva e
completa su tutti i sette PDF. Il numero di pagine acquisite è quello
M26.4. Il replay del ledger e delle porzioni inviate ha confermato **525
note (40 parziali), 515 richiami e 294 intervalli incerti**. Le note hanno
la stessa proprietà, lo stesso testo e le stesse pagine della baseline.
I 515 richiami risolvono tutti nello stesso payload. Il confronto delle
occorrenze dei caratteri non bianchi mostra 178 cifre in meno, tutte dei
folii appena esclusi e ancora presenti nella ricostruzione locale. Restano integri
i 12 sigilli storici di ground truth e i quattro campioni sigillati per
questa verifica.

Le coppie indicano M26.4 → M26.4a. I tempi in millisecondi misurano
generazione e serializzazione dopo la classificazione selettiva, senza
scrittura su disco o replay. Sono misure puntuali soggette a variabilità
locale. Le note inviate sono tutte uniche e nessun batch di default supera
la soglia orientativa.

| PDF | Batch | Blocchi | Unknown | Note | Caratteri | Byte UTF-8 | Media byte | Max byte | Tempo ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 51 → 51 | 2.417 → 2.084 | 617 → 284 | 149 | 584.480 → 584.429 | 741.097 → 722.559 | 14.531 → 14.168 | 16.005 → 16.005 | 95 → 102 |
| Historical | 66 → 66 | 968 → 906 | 433 → 371 | 318 | 720.105 → 720.105 | 806.259 → 802.783 | 12.216 → 12.163 | 20.875 → 20.815 | 75 → 42 |
| Essays | 36 → 37 | 1.927 → 1.634 | 367 → 71 | 58 | 425.003 → 424.752 | 543.396 → 526.890 | 15.094 → 14.240 | 15.923 → 15.479 | 74 → 89 |
| Technical | 45 → 45 | 587 → 523 | 197 → 133 | 0 | 461.305 → 461.305 | 504.088 → 500.610 | 11.202 → 11.125 | 13.827 → 13.497 | 163 → 137 |
| Prova | 4 → 4 | 132 → 105 | 27 → 0 | 0 | 44.183 → 44.183 | 52.142 → 50.709 | 13.036 → 12.677 | 14.102 → 13.634 | 3 → 2 |
| Schede novità | 3 → 3 | 143 → 143 | 98 → 98 | 0 | 30.963 → 30.963 | 39.164 → 39.164 | 13.055 → 13.055 | 15.221 → 15.221 | 6 → 6 |
| UDA Stemalive | 26 → 26 | 584 → 572 | 325 → 313 | 0 | 295.609 → 295.609 | 335.074 → 334.426 | 12.888 → 12.863 | 13.899 → 13.899 | 37 → 28 |

Il totale passa da 231 a 232 batch e da 6.758 a 5.967 blocchi. I blocchi
`unknown` passano da 2.064 a 1.270. Il volume complessivo passa da
3.021.220 a 2.977.141 byte UTF-8.

Con 2.000 caratteri e 2.350 byte *technical* conserva il testo in 291
batch e raggiunge i due limiti. Con 400 caratteri e 700 byte *essays*
conserva tutte le 58 note e risolve localmente tutti i 56 richiami. In
M26.4 solo 40 dei 56 erano locali con questi limiti. Il replay M26.4a
misura 1.428 batch, 16 oltre l'obiettivo orientativo, con massimo di 490
caratteri e 693 byte. I casi sintetici coprono una nota divisa dal packing,
la ripetizione interbatch dello stesso ID e l'errore su un limite
incompatibile.

## Esempi da esaminare

- `tmp/m26_4a/essays-selective-default/batch-0007.json` contiene i passaggi
  del batch 7 originale, la nota 59 parziale e collegata e la transizione
  fra le sezioni. La nota 58, priva di un richiamo utilizzabile, appare una
  sola volta in `tmp/m26_4a/essays-selective-default/batch-0037.json`. Il
  batch 7 è l'unico con blocchi di pagina 37 e gli restano 7 caratteri
  dell'obiettivo, mentre la nota ne richiede 16.
- `tmp/m26_4a/development-selective-default/batch-0021.json` contiene la
  nota 74 su due pagine, con il richiamo e l'oggetto nota nello stesso JSON.
- `tmp/m26_4a/historical-selective-default/batch-0014.json` mostra un
  batch di saggistica in prevalenza di prosa.
- `tmp/m26_4a/synthetic-over-target.json` invia insieme un paragrafo da
  11.000 caratteri e una nota da 2.000. Il batch è di 13.000 caratteri e
  13.121 byte. Il manifest dell'esempio è separato.

## Regressioni e limiti

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_editorial_batches.py tests/test_editorial_classification.py tests/test_editorial_layout.py
.\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m26_4a/pytest-final tests/test_editorial_batches.py tests/test_editorial_classification.py tests/test_editorial_layout.py tests/test_editorial_note_projection.py tests/m26_note_geometry_cases.py tests/test_projected_reconstruction.py tests/test_normalization_ledger.py tests/test_text_batching.py tests/test_document_ir_projected.py
.\.venv\Scripts\python.exe -B -m tmp.m26_4a.validate essays selective default
.\.venv\Scripts\python.exe -B -m tmp.m26_4a.validate essays full default
.\.venv\Scripts\python.exe -B -m tmp.m26_4a.validate essays selective note-stress
.\.venv\Scripts\python.exe -B -m tmp.m26_4a.validate technical selective stress
.\.venv\Scripts\python.exe -B -m tmp.m26_4a.compare
git diff --check
```

**34 test mirati e 264 regressioni pertinenti superati**. L'esecuzione
estesa ha usato l'autorizzazione necessaria ai test esistenti con hard link
NTFS. Suite completa e gate manuali Adobe non eseguiti. I comandi `validate`
con `default` sono stati ripetuti su tutti e sette i PDF in entrambe le
modalità.

**AT-COHESION-01–03 PASS** sul campione e sul corpus descritti. Le modifiche
riguardano `editorial_layout.py` per i confini, `editorial_classification.py`
per le viste di prosa ed `editorial_batches.py` per i bundle e le note.
I tre moduli di test omonimi coprono le regressioni. Specifica, architettura,
accettazione e roadmap riportano il contratto aggiornato.

La separazione di singole voci bibliografiche, una gerarchia completa dei
capitoli e i passaggi attraverso pagine fotografiche restano fuori da questa
rifinitura. M26.5 non è stata avviata. M26.4a resta nel working tree e
l'indice Git è vuoto.
