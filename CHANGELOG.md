# Changelog

## 0.20.1 — Candidata Windows x64

- Migliorata la compatibilità della divisione e dell’estrazione. I dati
  Enfocus e altre strutture proprietarie accessorie possono essere rimossi
  senza bloccare la selezione.
- I PDF derivati conservano contenuto nativo, risorse di stampa, livelli
  e annotazioni, comprese le modifiche confermate ancora da salvare.
- Alcuni accessori, tra cui tag, allegati documentali, segnalibri e
  certificazioni, possono andare persi. I campi di modulo con resa
  verificabile possono diventare statici. Il dialogo avvisa della
  possibile perdita delle informazioni accessorie.

[Note della candidata v0.20.1](RELEASE_NOTES_0_20_1.md)

## 0.20.0 — Windows x64

- Migliorata la localizzazione delle correzioni della revisione multimodale
  in pagine con testo ripetuto, legature, colonne e riquadri.
- Aggiunte divisione ed estrazione di pagine in PDF separati. I derivati
  conservano le annotazioni native delle pagine incluse, anche se ancora
  da salvare. I limiti delle strutture supportate sono descritti nel README.
- Aggiornate la tipografia, la cornice della finestra e le icone delle
  toolbar. Localizzate in italiano le conferme di chiusura.
- Aggiunta una schermata iniziale che mostra la versione e apre i PDF
  tramite trascinamento, pulsante o Ctrl+O.
- Rimossa dal menu File l'esportazione del testo strutturato. Restano
  disponibili la diagnostica interna e i due profili di revisione.

[Note della release v0.20.0](RELEASE_NOTES_0_20_0.md)

## 0.19.0 — Windows x64

### Revisione con IA

- Il nuovo profilo **Revisione testuale** affianca il profilo multimodale
  scolastico. Invia testo strutturato in JSON, con blocchi editoriali e note
  pertinenti. Il PDF e le informazioni usate per ritrovare i passaggi nel
  documento restano sul dispositivo.
- L'estrazione ricostruisce paragrafi e note, anche tra pagine, conserva i
  riferimenti verificabili e distribuisce i contenuti in gruppi autonomi.
- Il recupero Unicode usa i dati dei font incorporati per ricostruire
  letture verificabili di glifi anomali e legature, anche nelle note.
- Le proposte localizzate con certezza sufficiente diventano automaticamente
  annotazioni PDF native e annullabili sulle pagine selezionate. Le proposte
  ambigue o incompatibili restano fuori dall'applicazione automatica. Il testo
  originale del PDF resta intatto. Il profilo testuale può conservare un
  archivio locale delle proposte su richiesta.

### Annotazioni e interfaccia

- Cinque colori per creare e ricolorare le evidenziazioni native compatibili.
- Le annotazioni Line già presenti sono riconoscibili nel pannello e, dove
  consentito, si possono spostare come un unico oggetto.
- La selezione nel PDF e nel pannello delle annotazioni è sincronizzata in
  entrambe le direzioni. Un clic nel PDF apre la relativa scheda nel pannello.
- Maniglie di ridimensionamento e cursori più coerenti per riquadri e richiami.
  Aggiornate le descrizioni dei due profili e l'area di trascinamento del pannello.

### Stabilità

- Corrette separazioni di parole a fine riga e preservate le spaziature
  espressive durante l'estrazione.
- Ridotti i falsi conflitti tra correzioni testuali su righe distinte quando
  il PDF conferma che gli intervalli sono separati.
- Rafforzati i test di isolamento del motore PDF e resa facoltativa la
  configurazione locale del corpus editoriale.

### Problema noto

- **Salva con nome** può essere rifiutato su un PDF con allegati quando
  PyMuPDF cambia la modalità di apertura `/PageMode` da `/UseOutlines`
  a `/UseAttachments`. Il controllo protegge il PDF originale e mantiene
  le modifiche non salvate nella scheda. Il caso è riproducibile dalla v0.18.0.
