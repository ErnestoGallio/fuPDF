# fuPDF

fuPDF è un'applicazione desktop per leggere e annotare PDF su Windows. Puoi
lavorare su più documenti in schede indipendenti e salvare i commenti come
annotazioni native, mantenendo il testo originale del PDF.

## Funzionalità

- Scorrimento verticale continuo, vista singola o affiancata anche con copertina,
  zoom e ricerca nel testo selezionabile.
- Penna, riquadro di testo, evidenziatore e richiamo (Callout). Il pannello dei
  commenti permette di passare alle annotazioni nel documento.
- Commenti editoriali per eliminare, inserire o sostituire testo. Il PDF conserva
  la richiesta di correzione come commento.
- Salva, Salva con nome, annulla e ripristina. La revisione con IA è facoltativa.
- Divisione ed estrazione di pagine in PDF separati, comprese le annotazioni correnti.
- Schermata iniziale con apertura tramite trascinamento, pulsante **Apri PDF…**
  o scorciatoia Ctrl+O. La schermata ricompare quando chiudi l'ultima scheda.

## Windows e avvio portabile

Il sistema di riferimento è **Windows 11 x64**. Il pacchetto portabile è stato
provato anche su Windows 10 Pro 22H2 x64 (build 19045) nelle build storiche.
Il pacchetto include Python. La variante per la prima distribuzione richiede
il [Visual C++ Redistributable x64 v14 ufficiale più recente](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
La qualifica documenta le configurazioni provate e i limiti delle prove DPI. [Qualifica Windows](tests/manual/windows_release_qualification.md)

1. Estrai tutto l'archivio ZIP in una cartella locale.
2. Mantieni insieme `fuPDF.exe` e l'intera cartella `_internal`, con tutti i file
   estratti e la struttura originale.
3. Avvia `fuPDF.exe` dalla cartella estratta. Trascina un PDF sulla schermata
   iniziale o usa **File → Apri**. Puoi anche passare il percorso del PDF
   come argomento a `fuPDF.exe`.

La v0.20.0 portabile è **priva di firma digitale**. Su Windows 11, Smart App
Control può impedirne l'esecuzione se il binario è sconosciuto. [Documentazione Microsoft su Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview)

[Scarica fuPDF v0.20.0 per Windows x64](https://github.com/Juan-DeDiosMartinez/fuPDF/releases/download/v0.20.0/fuPDF-0.20.0-windows-x64.zip) · [Release e sorgenti](https://github.com/Juan-DeDiosMartinez/fuPDF/releases/tag/v0.20.0)

Questo checkout prepara la candidata locale v0.20.1. Il download qui sopra
resta quello della versione stabile pubblicata. [Note della candidata v0.20.1](RELEASE_NOTES_0_20_1.md)

## Dividi ed estrai pagine

Apri un PDF e scegli **File → Dividi ed estrai
pagine…**. Usa i numeri fisici a partire da 1. Le eventuali etichette
logiche del PDF compaiono sotto il numero fisico.

- **Dividi PDF**. Seleziona **Dividi dopo questa pagina** sulle miniature o
  digita i punti di divisione, per esempio `15, 30`. In un PDF di 42 pagine
  ottieni i gruppi 1–15, 16–30 e 31–42. Scegli una cartella e controlla
  i nomi proposti, come `Documento_p001-015.pdf`, prima di creare i file.
- **Estrai pagine**. Seleziona le miniature con clic, Ctrl o Shift oppure
  digita numeri e intervalli, per esempio `1–5, 8, 12–16`. Puoi anche
  selezionare tutte le pagine o azzerare la selezione. Le pagine nel nuovo
  PDF seguono l’ordine del sorgente. Scegli il nome con **Salva con nome**.

I PDF risultanti includono le annotazioni correnti, anche quelle già
confermate e ancora da salvare. La sostituzione di un file esistente
richiede una conferma. Puoi annullare fino all’inizio della pubblicazione
e aprire la cartella di destinazione dal riepilogo.

Nella candidata v0.20.1, fuPDF mantiene testo selezionabile,
grafica, livelli, risorse di stampa e annotazioni native sulle pagine
incluse. Alcune informazioni accessorie possono andare perse, tra cui
metadati, dati Enfocus, tag di accessibilità, segnalibri e allegati di
documento. I link verso pagine escluse vengono rimossi o disattivati.
I PDF derivati sono privi della firma e della certificazione del sorgente.
I campi di modulo con resa verificabile possono diventare contenuto statico
mantenendo aspetto e valore visibile.

fuPDF rifiuta i PDF protetti in apertura. La divisione o l'estrazione può
fermarsi per un modulo dinamico XFA, una firma visibile, una resa dei campi
ambigua o una selezione che separa una correzione dalla sua motivazione.
La pubblicazione è atomica per singolo file. Un'interruzione durante la
pubblicazione di un gruppo può lasciare risultati parziali.
Il collaudo dei PDF derivati in Adobe Acrobat e InDesign resta da eseguire.
[Politica e limiti M35.1](M35_1_REPORT.md) · [Comportamento della v0.20.0 pubblicata](RELEASE_NOTES_0_20_0.md#compatibilità-e-limiti)

## Revisione con IA

Apri un PDF e scegli **File → Revisione con IA…**. In **Chiave API…**, inserisci
la tua chiave OpenAI e seleziona **Salva chiave**. Windows la conserva in Gestione
credenziali. Scegli profilo, modello e intervallo fisico, poi seleziona
**Avvia revisione**. L'uso dell'API può generare costi sul tuo account OpenAI.

La revisione multimodale scolastica invia estratti PDF, che possono contenere
pagine adiacenti, metadati e annotazioni. La revisione testuale invia il testo
estratto in JSON, comprese le note pertinenti, e conserva localmente PDF e
geometrie. Entrambi i profili inviano il contesto editoriale che inserisci e
possono applicare le proposte utilizzabili come annotazioni native. Salvi le
modifiche con i normali comandi. Lettura e annotazione manuale funzionano offline.
[Informativa sulla privacy](PRIVACY.md) · [Changelog](CHANGELOG.md) ·
[Note della release v0.20.0](RELEASE_NOTES_0_20_0.md)

## Interoperabilità PDF

I collaudi manuali storici in Acrobat Desktop coprono il riconoscimento delle
correzioni editoriali e i round trip documentati per le annotazioni, inclusi
FreeText e Callout. I report registrano anche i limiti del profilo FreeText
nell'editor Acrobat. Il riferimento pubblico annotato in Acrobat Reader
copre i test automatici di importazione e preservazione. InDesign ha prove
separate per tipo, posizione e risultato esatto di `Accept`, da ripetere con una coppia sorgente/export
sintetica. [Report Acrobat M10](M10_REPORT.md) · [Report M15](M15_REPORT.md) ·
[Report M15.1](M15_1_REPORT.md) · [Procedura delle fixture Adobe](tests/manual/public_pdf_fixtures.md)

## Avvio da sorgente

Usa **CPython 3.14.10 x64 standard**. Con il gestore Python ufficiale,
puoi estrarre il runtime nel checkout senza registrarlo in Windows.
Esegui questi comandi in PowerShell dalla radice di un checkout senza una
`.venv` preesistente. Se hai già il runtime esatto, usa il percorso del suo
eseguibile per creare l'ambiente virtuale.

~~~powershell
py install --target=.runtime/python31410 3.14.10-64
& '.\.runtime\python31410\python.exe' -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -e .
& $python -m pdf_annotator
~~~

Il progetto fissa PySide6 6.11.2, PyMuPDF 1.28.2, fontTools 4.69.1 e pypdf 7.2.0.
Per eseguire i test, installa
`.[test]` con pip. Le fixture automatiche sono generate localmente.
[Istruzioni per contribuire](CONTRIBUTING.md)

### Compilare la cartella portabile

Usa lo stesso ambiente virtuale per installare le dipendenze di build e
avviare PyInstaller tramite lo script del progetto.

~~~powershell
& $python -m pip install -r packaging/windows/requirements-build.txt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -Mode Windowed
~~~

L'output è `dist/windows/Windowed/fuPDF/`. Per produrre la variante diagnostica,
usa `-Mode Console`. Per ambiente sanificato, smoke test e inventario nativo,
consulta le [istruzioni di packaging](tests/manual/windows_packaging.md) e la
[qualifica dell'ambiente](tests/manual/windows_build_environment.md).
Per preparare gli ZIP della prima distribuzione usa la
[procedura di release Windows](tests/manual/windows_first_release.md).

## Licenza e contributi

Il codice di fuPDF è distribuito sotto **GNU AGPLv3** (`AGPL-3.0-only`).
I componenti di terze parti mantengono i propri termini.
[Testo della licenza](LICENSE) · [Avvisi e sorgenti delle
dipendenze](THIRD_PARTY_NOTICES.md)

Per bug e richieste di modifica, usa le issue del repository pubblico
con esempi sintetici. Per le vulnerabilità è previsto il canale riservato.
[Issue GitHub](https://github.com/Juan-DeDiosMartinez/fuPDF/issues) ·
[Contributi](CONTRIBUTING.md) · [Segnalazioni di sicurezza](SECURITY.md) ·
[Roadmap](ROADMAP.md) · [Note storiche di sviluppo](DEVELOPMENT_HISTORY.md)
