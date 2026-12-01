# fuPDF v0.20.0 · Windows x64

La revisione multimodale ritrova meglio i passaggi da correggere nei PDF
con testo ripetuto, colonne o legature. Restano disponibili i profili
multimodale scolastico e testuale.

Dal menu **File → Dividi ed estrai pagine…** puoi produrre parti di un
documento o estrarre una selezione di pagine in un PDF separato. I derivati
mantengono le annotazioni native sulle pagine incluse, comprese le modifiche
confermate che devi ancora salvare. Il PDF sorgente rimane intatto.

La nuova schermata iniziale mostra la versione e accetta i PDF trascinati
dal desktop o da Esplora file. Anche la tipografia, la cornice della
finestra e le icone delle toolbar sono state aggiornate. La funzione
utente di esportazione del testo strutturato è stata rimossa.

## Compatibilità e limiti

- La selezione parziale rimuove i link verso pagine escluse. Strutture
  globali come tag di accessibilità, allegati di documento e azioni di
  apertura possono bloccare la selezione parziale. Relazioni native fra
  annotazioni attraverso il confine della selezione possono impedirla.
- Campi interattivi, widget, firme e permessi di certificazione bloccano
  la derivazione. I PDF protetti vengono rifiutati in apertura. Il
  comportamento in Acrobat Desktop e InDesign sui derivati resta da
  verificare.
- Resta aperto il caso di **Salva con nome** su alcuni PDF con allegati
  e una modalità di apertura esplicita `/PageMode`. Il validatore può
  respingere la copia se la riscrittura cambia quella modalità.

## Avvio portabile

Estrai tutto lo ZIP e mantieni `_internal` accanto a `fuPDF.exe`. La
release portabile è priva di firma digitale e usa il Microsoft Visual C++
Redistributable x64 v14 di sistema. [Istruzioni di avvio](https://github.com/Juan-DeDiosMartinez/fuPDF/blob/v0.20.0/README.md#windows-e-avvio-portabile)
