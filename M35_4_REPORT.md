# fuPDF · M35.4 · Candidata Windows x64 v0.20.1

## Consolidamento

L’utente ha confermato il superamento della suite completa eseguita
manualmente in modalità strict. L’esito è registrato nel
[report M35.2](M35_2_REPORT.md), nella [roadmap](ROADMAP.md) e nei
[criteri di accettazione](ACCEPTANCE_TESTS.md). Conteggi e durata
non sono stati comunicati. La suite completa non è stata rieseguita.

| Commit locale su `codex/m35-1-permissive-derivation` | Contenuto |
| --- | --- |
| `8e8e6ea28ab848d0d8dfa5d35ae958791bfa6aba` | Riferimenti GitHub M35.2 e registrazione della suite strict. |
| `576034c437a7d8e67134d5a16ff280d6d41d689a` | Versione, metadati Windows, changelog, note e documentazione della candidata. È il commit compilato. |

Il commit precedente `edbff4e` contiene la modifica funzionale M35.1.
Il diff di preparazione della candidata riguarda versione, metadati e
documentazione. `origin` è configurato su
`https://github.com/Juan-DeDiosMartinez/fuPDF.git` e la verifica Git in
sola lettura ha risolto `origin/HEAD` a `refs/heads/main`.

## Build e sorgenti

Riutilizzata la procedura M34.2 in Windowed, con CRT Microsoft di
sistema. La build parte dall’archivio Git esatto del commit
`576034c437a7d8e67134d5a16ff280d6d41d689a` estratto in
`tmp/m35_4/input/app/`. La ricevuta `RELEASE-SOURCE.json`, inclusa
nello ZIP sorgenti, lega il commit e il tree
`13fb66c4a97ecfb5964c43719fa4f132ce268987` all’archivio compilato.
L’archivio applicativo ha SHA-256
`e978c403abe5cd03afeb4a5fa8a5bf96416f832203091ee28b4275a4a80b94a6`.

Ambiente separato con CPython 3.14.10 x64, PyInstaller 6.22.3,
Qt/PySide6 6.11.2 e PyMuPDF 1.28.2. I file dei pacchetti fissati
provengono dall’ambiente M34.2, con hash controllati sui rispettivi
`RECORD`. Il file di bootstrap di setuptools mancante in quella copia
è stato recuperato dalla venv del checkout e verificato sullo stesso
hash del pacchetto. Installazione e build sono avvenute offline.

## Artefatti

Percorso della candidata nel checkout `dist/windows/v0.20.1-rc/`.
L’eseguibile estratto si trova nella sottocartella `fuPDF\fuPDF.exe`.

| Artefatto | Byte | SHA-256 |
| --- | ---: | --- |
| `fuPDF-0.20.1-windows-x64.zip` | 63.663.131 | `adfa11e76ef1ffaac4387e47839bb10c8e2ed66f053db7852e6d68cf4940dc91` |
| `fuPDF-0.20.1-windows-x64-sources.zip` | 273.063.399 | `a47f9b0174f9bf2b5ab4c6286a7dbb01f628622b4afdcf66921aab8b5cf89516` |
| `fuPDF/fuPDF.exe` | 8.757.578 | `5f33b9191a23c04f161659c0049d0af12fdbad001b33cc030a8db7dfa6718160` |
| `BUNDLE-INVENTORY.txt` | 21.229 | `5a32c5d06692b4696137168059cb48a75eed64decafc2238778e0fff9a5c2202` |
| `SHA256SUMS.txt` | 198 | `c92f6523186b95085b82aabb8932299559bb8e0e0140cabf85b76339b52b493b` |
| `RELEASE-ASSETS.json` | 639 | `117d730f76a7d327055c903077a09438fdce7889945736d0533c1350a8967e15` |

Il bundle estratto contiene **186 file** per **141.515.452 byte**,
tra cui 20 DLL, 27 PYD, 96 cataloghi Qt, otto font TTF, logo, wordmark,
icona e due prompt. Lo ZIP sorgenti comprende **530 file applicativi**
nell’archivio Git e **10 archivi upstream**. La ricevuta incorporata
`RELEASE-SOURCE.json` ha SHA-256
`2178d93ae074fc7008ffa80a3912b7c3ce475a80e1a5a34f8119a7878c9c562f`.

## Verifiche statiche

**AT-M35.4-01 PASS.**

| Controllo | Esito |
| --- | --- |
| Preflight e formato Windows | Build Windowed riuscita. PE32+ AMD64, sottosistema GUI, `FileVersion` e `ProductVersion` 0.20.1, risorsa numerica 0.20.1.0, nome originale `fuPDF.exe` e stato `NotSigned`. |
| Archivi e inventari | ZIP riaperti e CRC validi, percorsi univoci e senza link, SHA-256 verificati. File estratti identici alla cartella di build. |
| Risorse grafiche, font e prompt | Sette frame dell’icona PE identici all’ICO dello snapshot. Logo, wordmark, otto font, licenze dei font, 96 cataloghi e i due prompt corrispondono alle risorse di origine. |
| Dipendenze native | Tutte le 47 DLL/PYD x64 coincidono con v0.20.0 e con i file di provenienza verificati. Controllati anche gli import PE e le 45 DLL di sistema risolvibili sull’host. Il CRT Microsoft è un prerequisito di sistema. |
| Licenze | Testo AGPL del progetto, 22 file di licenza, avvisi Windows e istruzioni portabili verificati. Tutti i 10 archivi upstream corrispondono al manifesto dei sorgenti. |
| Corrispondenza dei sorgenti | Archivio rigenerato dal commit con SHA-256 identico alla ricevuta. I 530 file corrispondono allo snapshot usato per la build, con normalizzazione dei fine riga per la risorsa versione rigenerata. Verificati 145 moduli applicativi incorporati confrontando il bytecode con i sorgenti. |
| Riservatezza | I controlli su sorgenti, bundle, archivio della libreria standard e bytecode decompresso non hanno rilevato corpus privati, credenziali reali, percorsi personali o diagnostica di build. Lo ZIP dei sorgenti fuPDF conserva la fixture PDF pubblica M10 e il valore fittizio di un test offline. |
| Conservazione delle build | SHA-256 invariati per 918 file già presenti in `dist/windows`, 54 file in `build/windows` e 186 file in `C:\fuPDF\stable`. L’EXE stabile espone ancora la versione 0.20.0. |

I test automatici mirati di risorse e packaging hanno dato **8 passati**.
La preparazione ha eseguito solo verifiche statiche. **AT-M35.4-02 PASS**,
collaudo manuale della candidata esatta confermato dall’utente in M35.5.

Comandi eseguiti dalla radice del checkout, salvo il comando di build
lanciato dalla cartella dello snapshot.

```powershell
git ls-remote --symref origin HEAD
git diff --check
git diff --cached --exit-code

& .\.venv\Scripts\python.exe -I -B packaging/windows/stage_source_archives.py --cache tmp/m34_2/sources --output tmp/m35_4/sources --release-commit 576034c437a7d8e67134d5a16ff280d6d41d689a
powershell.exe -NoProfile -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -Mode Windowed -DistributionCandidate -SystemVCRuntime
& .\tmp\m35_4\input\app\.venv\Scripts\python.exe -I -B tmp/m35_4/verify_candidate.py

$env:QT_QPA_PLATFORM = 'offscreen'
& .\.venv\Scripts\python.exe -B -m pytest -q --tb=short -p tests.pytest_no_pdf_engine --basetemp tmp/m35_4/pytest-package tests/test_packaging_resources.py::test_ico_has_all_decodable_transparent_frames_and_is_reproducible tests/test_packaging_resources.py::test_windows_metadata_comes_from_project_version tests/test_packaging_resources.py::test_windows_bundle_includes_the_registered_review_prompt_and_wordmark tests/test_packaging_resources.py::test_system_crt_spec_excludes_only_known_dlls tests/test_packaging_environment.py::test_provenance_requires_matching_known_native_sources tests/test_packaging_environment.py::test_portable_contents_rejects_sensitive_bytes tests/test_packaging_environment.py::test_portable_checks_members_of_stdlib_zip
```

I log interni, gli helper e l’inventario nativo con i percorsi sorgenti
restano sotto `tmp/m35_4/`. L’inventario consegnato usa solo percorsi
relativi al bundle. Questo report descrive l’esito verificato e viene
consegnato separatamente dallo snapshot compilato.

## Limiti e collaudo manuale

La candidata è priva di firma e richiede il Microsoft Visual C++
Redistributable x64 v14 di sistema. Il collaudo funzionale della candidata
è stato confermato dall’utente. Il collaudo dell’installazione stabile
e le prove su Windows pulito restano separati. Le verifiche Adobe Acrobat Desktop e InDesign sui
derivati restano NOT RUN. I casi XFA dinamici, firme visibili,
appearance ambigue e correzioni separate dalla motivazione restano
documentati nelle [note della candidata](RELEASE_NOTES_0_20_1.md).

1. Verificare lo SHA-256 dello ZIP, estrarre in una cartella separata e
   controllare il prerequisito VC++ x64. Avviare la candidata da quella
   cartella e controllare la dicitura **fuPDF · v0.20.1**.
2. Aprire due PDF di prova, scorrere e cambiare zoom. Salvare con nome e
   riaprire una copia annotata. Verificare chiusura e annullamento della
   sovrascrittura.
3. Dividere ed estrarre pagine non consecutive da copie locali di PDF
   Enfocus o con tag. Verificare l’avvertenza, l’ordine, il testo, i livelli,
   le annotazioni native e le modifiche ancora da salvare.
4. Aprire **Revisione con IA…**, selezionare entrambi i profili e
   chiudere la finestra senza premere **Avvia revisione**.

L’utente ha autorizzato M35.5 dopo il collaudo.
