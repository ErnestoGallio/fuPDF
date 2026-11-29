# fuPDF M30.1 — Candidata v0.19.0 per Windows x64

Collaudo del 29 novembre 2026 su Windows 11 26H2 x64, build 26300.9974.
L'utente conferma il regolare funzionamento della candidata Windows x64
nel proprio collaudo manuale e autorizza la pubblicazione. Il percorso
ordinario di salvataggio è riuscito. Il rifiuto sulla fixture con allegato
e `/PageMode`, riprodotto nella v0.18.0, è un limite noto non bloccante.

## Modifiche

- Versione 0.19.0 in `pyproject.toml` e nelle risorse Windows generate da
  `prepare.py`. README, informativa e avvisi aggiornati alla candidata.
- `CHANGELOG.md` documenta le modifiche effettive da v0.18.0. Include il
  profilo di revisione testuale con IA, l'estrazione strutturata di testo e
  note, il recupero Unicode da font incorporati, l'applicazione delle
  proposte come annotazioni native, i miglioramenti dell'interfaccia e le
  correzioni di stabilità.
- `ROADMAP.md` e `ACCEPTANCE_TESTS.md` registrano il perimetro M30.1,
  AT-RC-01–04, i controlli rinviati e il riferimento a questo report.
- `packaging/windows/source-archives.json`, `SOURCE-OFFER.md` e la
  procedura in `tests/manual/windows_first_release.md` coprono anche
  i sorgenti PyPI di fontTools 4.69.1 e pypdf 7.2.0.

## Origine e procedura di build

Branch `codex/m25-2b1-note-projection`. Prima della build, HEAD e GitHub
coincidevano su `ff381ca8c8ec0f2f1a37d38e3cc0992b339e6a1a`. Il tag
`v0.18.0` puntava a `abe43a996b70652b61a5a0bb0f31cb2601180659`. La
verifica remota è stata fatta in lettura con `git ls-remote`.

La build parte dall'export Git di HEAD con sovrapposti i 12 file M30.1
elencati in `BUILD-SOURCE.json`. L'archivio applicativo contiene 455 file
ed è incluso nello ZIP sorgenti. Il suo SHA-256 è
`964537a4d0d2e5dd5e8755f33f36f810562b98534f41550a49771cfd9bd60b85`.
La ricevuta identifica commit di base, tree di base e snapshot locale.
Il report di collaudo è esterno allo snapshot.

La compilazione è stata eseguita dalla copia estratta in
`tmp/m30_1/candidate/input/app`, con un venv dedicato su CPython
3.14.10 x64. I pacchetti già installati e corrispondenti ai pin sono
stati copiati dal venv del checkout. Il solo pacchetto fuPDF è stato
installato dallo snapshot con pip offline. Il primo tentativo di
installazione si è fermato perché setuptools interpretava le parentesi
graffe della directory temporanea del sandbox. La build riuscita ha
usato una directory temporanea di lavoro sotto il checkout.

La variante è quella portabile della v0.18.0, con il Visual C++
Redistributable x64 v14 di sistema. Il binario è privo di firma digitale.
La verifica dell'installazione stabile e degli ZIP della v0.18.0 ha
confermato i rispettivi SHA-256 di riferimento.

## Artefatti

Directory `dist/windows/v0.19.0-rc` del checkout.

| File | Byte | SHA-256 |
| --- | ---: | --- |
| `fuPDF-0.19.0-windows-x64.zip` | 63.543.744 | `6515cc86f1258dc1f1dc256f14d13db8217dabf2b8412fc9913b115087d56c4c` |
| `fuPDF-0.19.0-windows-x64-sources.zip` | 271.869.729 | `22a0734b983396d32bc52ea69a23c0acb8d4339ea42a91fb18a37e9b421745ba` |
| `fuPDF\fuPDF.exe` | 8.644.158 | `3618c3e6a15276580254064243a162254127a90dcbb99a837ba5ff01b8782f49` |

**Eseguibile collaudato**
`dist/windows/v0.19.0-rc/fuPDF/fuPDF.exe`.
Avviarlo con la cartella `_internal` al suo fianco.

`SHA256SUMS.txt` riporta i due hash degli ZIP. `RELEASE-ASSETS.json`
collega gli ZIP allo snapshot e alla ricevuta. Lo ZIP sorgenti contiene
dieci archivi upstream e i loro checksum.

## Esito dei controlli

| Controllo | Esito |
| --- | --- |
| **AT-RC-01** Versione, risorse e integrità | **PASS.** PE x64, sottosistema Windows GUI, `FileVersion` e `ProductVersion` 0.19.0 e nome originale `fuPDF.exe`. CRC e hash verificati per entrambi gli ZIP. Tutti i 184 file del bundle sono stati confrontati byte per byte con lo ZIP. Verificati lo snapshot, la ricevuta e i dieci archivi upstream. |
| **AT-RC-01** Dipendenze, licenze e riservatezza | **PASS.** Il codice congelato include fontTools, pypdf e i moduli richiesti dal resolver. Presenti le tre licenze e attribuzioni relative. I controlli di inventario e le scansioni hanno escluso credenziali reali, percorsi personali dell'host, materiali editoriali locali, log, inventari diagnostici e CRT app-local. Lo ZIP sorgenti conserva la fixture pubblica Acrobat Reader e il valore fittizio di un test offline. |
| **AT-RC-02** Avvio, rendering e worker | **PASS.** Avvio dell'EXE estratto dallo ZIP con directory di lavoro `C:\fuPDF`, PATH ristretto alle directory Windows e override Python, Qt e OpenAI rimossi dal processo. Due PDF aperti e renderizzati in schede distinte. Ciascuno ha un worker con le tre librerie native PyMuPDF, assenti dal processo GUI. Dopo la riapertura del PDF salvato, osservato il nuovo worker e nessun validatore residuo. Zero processi della candidata dopo la chiusura. |
| **AT-RC-02** Provenienza nativa | **PASS.** Tutte le 47 DLL/PYD sono x64 e corrispondono ai file di origine. Le 45 già presenti nella v0.18.0 hanno hash identici. Le due aggiunte native di fontTools, `bezierTools` e `iup`, corrispondono al RECORD installato, come gli altri binari provenienti da wheel. Python 3.14.10, Qt 6.11.2 e PyMuPDF 1.28.2 dal bundle. CRT 14.44.35211.0 da System32 su questo host. Il prerequisito resta il Redistributable x64 v14 ufficiale supportato. |
| **AT-RC-03** Salvataggio e riapertura ordinari | **PASS.** Creata una Ink nella seconda fixture e usato **Salva con nome**. Aggiunta una seconda Ink con **Salva** sulla copia. Chiusa e riaperta la copia nella candidata, con entrambi i tratti visibili. L'ispezione in sola lettura ha confermato le due `/Ink` native, il FreeText preesistente, i flussi di contenuto e il testo invariati sulle sei pagine. Entrambi gli originali hanno conservato il loro hash. |
| **AT-RC-03** Fixture aggiuntiva con allegato e modalità di apertura esplicita | **FAIL limitato alla fixture.** **Salva con nome** è stato respinto dal validatore. La riscrittura di PyMuPDF cambia `/PageMode` da `/UseOutlines` a `/UseAttachments`. Lo stesso cambio è riprodotto con il codice e il runtime della v0.18.0. L'originale è rimasto intatto, il file di destinazione è rimasto assente e la modifica era ancora annullabile nella scheda. |
| **AT-RC-04** Profili e prompt | **PASS.** Aperta la finestra **Revisione con IA** nell'EXE. Verificati il profilo multimodale scolastico e la selezione del profilo testuale con la relativa descrizione e l'opzione di archivio locale. Entrambi i prompt del bundle coincidono con lo snapshot. Nessun job avviato e nessuna richiesta reale a OpenAI. |

## Comandi e risultati

I percorsi dei comandi sono relativi al checkout, tranne il comando
`build.ps1` eseguito dallo snapshot estratto.

| Comando | Risultato |
| --- | --- |
| `git ls-remote --exit-code origin refs/heads/codex/m25-2b1-note-projection refs/heads/main 'refs/tags/v0.18.0*'` | PASS. Branch remoto, main remoto e tag letti. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File packaging/windows/build.ps1 -Mode Windowed -DistributionCandidate -SystemVCRuntime` | PASS. Preflight, PyInstaller, provenienza e controlli della cartella portabile. |
| `& tmp/m30_1/candidate/input/app/.venv/Scripts/python.exe -I -B tmp/m30_1/verify_release.py` | PASS. Versione, dipendenze, risorse, archivi, ricevute, ZIP precedenti ed eseguibile stabile. |
| `& .\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m30_1/pytest-final tests/test_packaging_resources.py tests/test_packaging_environment.py tests/test_packaging_bootstrap.py tests/test_windows_source_archives.py tests/test_review_dialog.py::test_profile_descriptions_switch_and_fit_at_supported_widths` | **39 passed** in 3,41 s. |
| `& .\.venv\Scripts\python.exe -B -m pytest -q --basetemp tmp/m30_1/pytest-save tests/test_save_m15.py::test_save_as_source_unchanged_and_following_save` | **1 passed** in 5,97 s. |
| `& tmp/m30_1/window_processes.ps1 -Phase Open`, `-Phase Saved` e `-Phase Closed` | PASS. Isolamento, provenienza a runtime e chiusura. |
| `git diff --check` e `git diff --cached --exit-code` | PASS. Indice vuoto. |

## Verifiche residue

- **NOT RUN** per suite completa e ulteriori controlli M29.2, rinviati come
  richiesto. La suite M29.1 resta evidenza storica.
- **NOT RUN** su macchina Windows 11 pulita, con DPI multipli, Acrobat
  Desktop (AT-ACROBAT-01–09) e InDesign (AT-INDESIGN-01–04) per questa
  build. Il collaudo locale ha verificato il salvataggio nativo, non
  l'importazione o l'esito di `Accept` in InDesign.
- Il rifiuto di **Salva con nome** per la fixture con `/PageMode` e allegato
  resta da risolvere separatamente. La build mantiene il validatore
  conservativo della v0.18.0.
- Al termine di M30.1, Git era sul branch di sviluppo con le modifiche
  nel working tree. Il consolidamento e la pubblicazione rientrano in M30.2.
