# fuPDF M34.2 · Candidata Windows x64 v0.20.0

Collaudo locale del 30 novembre e 1 dicembre 2026 su Windows 11 26H2
x64, build 26300.9974. La candidata è portabile, Windowed e priva di
firma digitale. Usa il Visual C++ Redistributable x64 v14 di sistema.

## Consolidamento

Sul branch `codex/m31-1-multimodal-localization` sono stati creati due
commit locali.

| Commit | Contenuto |
| --- | --- |
| `53563d18e61d3162ec92daf8b6711a95e0c3b060` | M33.3, schermata iniziale, test e nove catture della sola schermata vuota. |
| `651841337dcc93a89bc8acbf133631262e0d8fe0` | M34.1a, correzione della sola fixture di polling e relativo report. |

L'utente ha confermato i collaudi manuali M32 e M33. La suite completa
comunicata per M34.1 ha dato **1701 passati, 1 fallito e 1 skip storico
previsto** in 1193,92 secondi. Il test di equità del polling falliva con
`AttributeError` su `session.deriving`. La fixture ora inizializza il
campo a `False`, come il modello di produzione. Il gruppo mirato dopo
la correzione ha dato **31 passati** in 28,64 secondi fuori dal sandbox.
La prima esecuzione mirata nel sandbox si era fermata a un hard link
negato in una prova distinta. La suite completa non è stata rieseguita.
[Report M34.1a](M34_1_REPORT.md)

## Versione e procedura

La versione 0.20.0 è in `pyproject.toml` e nelle risorse PE generate
da `packaging/windows/prepare.py`. Il bundle include lo stesso TOML
da cui la schermata iniziale legge la versione. README, informativa,
changelog, note di release e avvisi Windows accompagnano la candidata.

La procedura M30.1 è stata riutilizzata offline. Lo snapshot parte da
`651841337dcc93a89bc8acbf133631262e0d8fe0` e applica i file M34.2
elencati in `BUILD-SOURCE.json`. La build usa uno snapshot estratto
in `tmp/m34_2/input/app`, un venv separato e i pin esistenti, fra cui
CPython 3.14.10 x64, PyInstaller 6.22.3, Qt/PySide6 6.11.2
e PyMuPDF 1.28.2.

Il primo tentativo è stato respinto dal controllo della cartella
portabile. L'elenco delle risorse ammesse ora include il wordmark e
la configurazione della versione, con verifica byte per byte. La spec
scarta i metadati della distribuzione locale di fuPDF, che possono
includere `direct_url.json` con il percorso della build. Il controllo
di riservatezza del bundle resta attivo. La modifica riguarda il
packaging e ha un test mirato.

## Artefatti

Directory `dist/windows/v0.20.0-rc/` del checkout.
L'eseguibile collaudato è `dist/windows/v0.20.0-rc/fuPDF/fuPDF.exe`.

| Artefatto | Byte | SHA-256 |
| --- | ---: | --- |
| `fuPDF-0.20.0-windows-x64.zip` | 63.646.790 | `f5adf49295b7238f7042baf61636f6391e0c965873268372591a2a451f655668` |
| `fuPDF-0.20.0-windows-x64-sources.zip` | 273.066.999 | `ce988c1bc6d38774f229295edb85989f11c8a4af0e12d899a2b026ee43798038` |
| `fuPDF/fuPDF.exe` | 8.740.848 | `cb2b17b2588a22787f6035a8b8710a90e5555ee14af07ed2897668309d4c8f13` |

Il bundle estratto occupa **141.498.610 byte in 186 file**. Contiene
l'EXE, 3 file di documentazione e licenza alla radice, 22 avvisi in
`LICENSES` e 160 file in `_internal`. Questi includono 47 DLL/PYD
x64, 96 cataloghi Qt, 8 TTF, 2 licenze dei font, ICO, logo e wordmark,
i 2 prompt, il TOML di progetto e la libreria standard Python.
Le 47 DLL/PYD coincidono con la v0.19.0. Le nuove icone delle toolbar
sono nel codice compilato di `ui_chrome`. La candidata ha mostrato le
icone della palette e della selezione del testo durante il collaudo.

`BUNDLE-INVENTORY.txt` elenca percorso relativo, byte e SHA-256 di
ogni file. `SHA256SUMS.txt` e `RELEASE-ASSETS.json` identificano gli
ZIP e li legano alla ricevuta contenuta nello ZIP sorgenti. L'archivio
dello snapshot, con 522 file applicativi, ha SHA-256
`d0945f069977d4e45ea5febd228cae2b6250c4a5bc1bbacc9ee7960f48786a87`.
Lo ZIP sorgenti comprende anche i dieci archivi upstream verificati.

## Integrità e riservatezza · AT-M34.2-01

**PASS.** Header PE AMD64, sottosistema Windows GUI, FileVersion e
ProductVersion `0.20.0`, nome originale `fuPDF.exe` e firma
`NotSigned`. I file estratti coincidono byte per byte con la build.
Verificati CRC e SHA-256 degli archivi, risorse grafiche, font,
licenze, configurazione e prompt.

L'inventario dei due commit e i controlli sul bundle, sul bytecode
compresso e sullo snapshot hanno escluso documenti privati, corpus,
credenziali reali, percorsi personali della macchina di build e
artefatti diagnostici. Lo ZIP sorgenti conserva la fixture pubblica
di Acrobat Reader e un valore fittizio usato da un test offline.
Gli hash confermano l'integrità dei 723 file delle build precedenti
nel checkout e dei 184 file in `C:\fuPDF\stable\`.

## Avvio, navigazione e isolamento · AT-M34.2-02

**PASS con la limitazione sul selettore nativo descritta sotto.**
L'EXE estratto dallo ZIP è stato avviato con directory di lavoro
`C:\fuPDF`, PATH limitato alle directory di Windows, variabili
Python/Qt/OpenAI prive di override e cartelle locali di prova.
Senza PDF ha mostrato **fuPDF · v0.20.0**. Passando due percorsi come
argomenti sono comparse due schede, compresa la copia annotata.
Verificati rendering, scroll da pagina 1 a 2, zoom da 100% a 110%,
stato indipendente delle schede e ritorno alla schermata iniziale
dopo l'ultima chiusura.

Con due documenti aperti, ciascun worker ha caricato
`_mupdf.pyd`, `_extra.pyd` e `mupdfcpp64.dll` dalla cartella
`_internal\pymupdf`. La GUI era priva di tali moduli. Verificati
Python e Qt dal bundle, CRT 14.44.35211.0 da System32 e zero
processi della candidata dopo la chiusura.

Il pulsante iniziale ha aperto il dialogo nativo in italiano.
L'automazione Windows non riusciva ad attivarne il campo percorso.
Per completare le azioni di apertura, salvataggio e scelta delle
destinazioni è stato riavviato lo stesso EXE con il solo override
`QT_QPA_PLATFORM=windows:dialogs=none`. I controlli standard di
questi dialoghi Qt di ripiego sono apparsi in inglese. La conferma
di fuPDF **Modifiche non salvate** ha mostrato **Salva**, **Non
salvare** e **Annulla**. È stato esercitato **Annulla** e la scheda
è rimasta aperta. La conferma **Sovrascrivi PDF** ha mostrato **Sì**
e **Annulla**. Annullando, il PDF di destinazione ha mantenuto il suo
SHA-256. [Opzione del backend Windows di Qt 6.11.2](https://github.com/qt/qtbase/blob/v6.11.2/src/plugins/platforms/windows/qwindowsintegration.cpp#L1950)

## Annotazioni e derivazione · AT-M34.2-03

**PASS.** Creata un'evidenziazione nativa gialla, ricolorata in
azzurro e salvata con **Salva con nome** su una copia. La copia
riaperta in un nuovo avvio della candidata ha mostrato il colore
salvato. Lo stesso PDF è stato diviso dopo pagina 2 e ne sono state
estratte le pagine 1 e 3.

| PDF di prova | Pagine fisiche del sorgente | Evidenziazioni native |
| --- | --- | ---: |
| `prova-salvata.pdf` | 1–4 | 1 |
| `prova-salvata_p001-002.pdf` | 1–2 | 1 |
| `prova-salvata_p003-004.pdf` | 3–4 | 0 |
| `prova-salvata_estratto.pdf` | 1, 3 | 1 |

La verifica in sola lettura ha confermato il sottotipo PDF Highlight,
quad, rettangolo, colore, testo e stream di pagina. Le sei pagine
derivate hanno raster identici alle pagine corrispondenti della
copia annotata, renderizzate separatamente con Poppler. Il sorgente
sintetico ha mantenuto il suo SHA-256.

Ripetendo la divisione verso la stessa cartella, il riepilogo ha
segnalato entrambe le destinazioni come **già esistenti** e ha mostrato
**Sostituisci e crea PDF** e **Indietro**. Il ritorno alla selezione ha
mostrato **Operazione annullata**. I due derivati hanno mantenuto
i rispettivi SHA-256.

## Profili e prompt · AT-M34.2-04

**PASS.** Nell'EXE sono stati aperti il profilo multimodale scolastico
e quello testuale, con le rispettive descrizioni e la casella di
archiviazione locale del profilo testuale. I due prompt incorporati
coincidono con lo snapshot. Nessun job, richiesta a OpenAI o costo API.

## Comandi e risultati

I comandi sono relativi al checkout. Il comando di build è stato
eseguito da `tmp/m34_2/input/app`.

| Comando | Esito |
| --- | --- |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -Mode Windowed -DistributionCandidate -SystemVCRuntime` | PASS finale per preflight, build, provenienza e controllo del bundle. |
| `& tmp/m34_2/input/app/.venv/Scripts/python.exe -I -B tmp/m34_2/verify_release.py` | PASS per PE, risorse, licenze, ZIP, inventario, riservatezza e confronto hash delle build precedenti. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_2/qa/launch.py` | PASS per avvio a vuoto con ambiente ripulito. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_2/qa/launch.py --qt-dialogs` | PASS per apertura da interfaccia, modifica, salvataggio, derivazione e profili. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_2/qa/launch.py --qt-dialogs prova-salvata.pdf` | PASS per le conferme di sovrascrittura di Salva con nome e della divisione, con annullamento e confronto SHA-256. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_2/qa/launch.py prova-avvio.pdf prova-salvata.pdf` | PASS per avvio da percorsi con ambiente ripulito e riapertura dell'annotazione. |
| `& tmp/m34_2/qa/runtime.ps1 -Workers 0`, `-Workers 1`, `-Workers 2` e `-Workers -1` | PASS per GUI inattiva, sessioni con worker e chiusura. L'ispezione CIM è stata eseguita fuori dal sandbox. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_2/qa/verify_pdfs.py` | PASS per i quattro PDF di prova. Corretto un refuso nella trascrizione dell'hash atteso nel verificatore locale. |
| `pdftoppm -r 72 -png <PDF> <prefisso>` | PASS per i quattro PDF e confronto SHA-256 delle sei immagini corrispondenti. Poppler ha segnalato avvisi locali sui font Symbol e ArialUnicode. |
| `git diff --check` e verifica dell'indice | PASS. |

Test mirati finali, con **69 passati in 19,35 secondi**. Prima della
correzione del packaging, lo stesso gruppo contava 68 passati.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
& .venv/Scripts/python.exe -B -m pytest -q --basetemp tmp/m34_2/pytest-final tests/test_packaging_resources.py tests/test_packaging_environment.py tests/test_packaging_bootstrap.py tests/test_windows_source_archives.py tests/test_welcome_panel_m33_3.py tests/test_document_chrome_m17a2.py tests/test_document_lifecycle.py::test_active_session_ticked_first_with_bounded_background_fairness tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths
```

## Verifiche residue

- **NOT RUN** per trascinamento da Esplora file sull'EXE, completamento
  dei percorsi con i dialoghi nativi Windows e scrittura effettiva
  su destinazioni esistenti. I test M33.3 coprono il drop tramite
  eventi Qt sintetici.
- **NOT RUN** per Windows 11 pulito, collaudo a più DPI dell'EXE,
  Acrobat Desktop e InDesign. I collaudi utente M32 e M33 si riferiscono
  alle milestone precedenti alla candidata.
- Sul sistema di prova i pulsanti zoom nel menu **Visualizza**
  mostravano un'ellissi. Il pulsante destro ha aumentato regolarmente
  lo zoom da 100% a 110%. L'origine del difetto visivo resta da verificare.

## Collaudo manuale della candidata

1. Verifica lo SHA-256 dello ZIP e scompattalo in una cartella a parte.
   Tieni `_internal` accanto a `fuPDF.exe` e usa il prerequisito
   Microsoft Visual C++ x64 indicato in `WINDOWS-PORTABLE.md`.
2. Avvia senza argomenti. Verifica la schermata iniziale e la dicitura
   **fuPDF · v0.20.0**. Trascina da Esplora file un PDF di prova di almeno
   quattro pagine. Ripeti l'apertura dal pulsante e passando all'EXE il
   percorso fra virgolette da una directory di lavoro diversa.
3. Scorri il documento e cambia zoom. Evidenzia del testo, ricolora
   l'evidenziazione, usa **Salva con nome** e riapri la copia. Verifica
   testo, geometria e colore dell'annotazione. Con una modifica non
   salvata, chiudi la scheda e verifica **Salva**, **Non salvare** e
   **Annulla**. Dopo l'ultima chiusura deve ricomparire la schermata.
4. Su una copia annotata, usa **File → Dividi ed estrai pagine…**.
   Dividi dopo pagina 2 ed estrai le pagine 1 e 3. Controlla ordine,
   testo e annotazioni dei derivati. Prova a scegliere una destinazione
   già esistente e annulla alla conferma.
5. Apri **File → Revisione con IA…** e seleziona entrambi i profili.
   Chiudi la finestra senza selezionare **Avvia revisione**.

Per i derivati restano i limiti delle strutture PDF documentati nel
README. Per **Salva con nome** resta il caso storico di allegati con
`/PageMode` esplicito. [Guida utente](README.md#dividi-ed-estrai-pagine) ·
[Note della candidata](RELEASE_NOTES_0_20_0.md)

Lo snapshot sorgenti citato in ricevuta è quello compilato e precede
l'aggiunta degli esiti finali nel piano di accettazione e nella roadmap.
L'utente ha confermato il superamento del collaudo manuale della
candidata esatta e ha autorizzato M34.3. Restano distinti i limiti e
le prove residue documentati sopra.
