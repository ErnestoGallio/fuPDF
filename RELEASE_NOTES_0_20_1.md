# fuPDF v0.20.1 · Candidata Windows x64

Dal menu **File → Dividi ed estrai pagine…** puoi dividere o estrarre
pagine anche da PDF Enfocus che prima venivano rifiutati per i dati di
preflight. La stessa politica si applica alle altre strutture proprietarie
accessorie. Gli interventi confermati e non ancora salvati sono inclusi
nei derivati, mentre il file sorgente rimane intatto.

I derivati mantengono testo estraibile, immagini, vettori, impaginazione,
risorse e profili di stampa, visibilità dei livelli e annotazioni native.
Queste ultime conservano aspetto, geometria e motivazioni quando la
selezione permette di mantenere le relazioni editoriali.

Il dialogo avvisa della possibile perdita di informazioni accessorie
come metadati, dati preflight, segnalibri, tag di accessibilità, allegati
documentali e firme digitali. I link verso pagine escluse possono essere
rimossi o disattivati. Un campo di modulo con resa verificabile può
restare visibile come contenuto statico. I derivati sono privi della firma
e della certificazione del documento sorgente.

## Limiti

- FuPDF rifiuta i PDF protetti in apertura. Moduli XFA dinamici, firme
  visibili, resa dei campi ambigua e selezioni che separano una
  correzione dalla sua motivazione possono impedire la derivazione.
- Per **Salva con nome** resta il caso storico di PDF con allegati e
  modalità di apertura esplicita `/PageMode`.
- L’interoperabilità dei derivati con Adobe Acrobat Desktop e Adobe
  InDesign resta da verificare.

## Avvio portabile

Estrai l’intero ZIP in una cartella separata e mantieni `_internal`
accanto a `fuPDF.exe`. Il pacchetto è privo di firma digitale e richiede
il Microsoft Visual C++ Redistributable x64 v14 di sistema.
[Istruzioni Windows](packaging/windows/WINDOWS-PORTABLE.md)
