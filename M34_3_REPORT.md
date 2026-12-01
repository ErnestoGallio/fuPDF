# fuPDF M34.3 — Pubblicazione v0.20.0

Pubblicazione e verifica del 1 dicembre 2026.

L'utente ha confermato il superamento del collaudo manuale della candidata
Windows x64 e ha autorizzato la pubblicazione e l'aggiornamento dello stabile.

## Commit e tag

- M33.3 e M34.1a sono nei commit `53563d1` e `6518413`.
- Il commit di release `75c4211277e24472420878071c9c83b830bc4652` consolida
  M34.2 e la documentazione definitiva, compresa la conferma del collaudo.
- Il tag annotato `v0.20.0`, oggetto Git
  `82b823f5ab79bae903c8eb56a8dce82dea7cb178`, punta al commit di release.
  `main` è avanzato in fast-forward da `ac5ca3f`. I due branch e il
  tag sono stati inviati a GitHub con un push atomico.
- A chiusura, `main` e `origin/main` puntano al commit documentale che
  contiene questo report. Il branch `codex/m31-1-multimodal-localization`
  locale e remoto resta sul commit di release, come il tag. Working tree
  e indice sono puliti.
- L'audit dei 111 percorsi modificati, del diff, della cronologia destinata
  a main e delle catture M33 ha escluso documenti privati, corpus, segreti
  e output temporanei. Le immagini documentano l'interfaccia con PDF sintetici.

## Integrità degli artefatti

Lo ZIP binario in `dist/windows/v0.20.0-release/` coincide byte per byte
con la candidata in `dist/windows/v0.20.0-rc/`. L'EXE collaudato è stato
riutilizzato senza ricompilazione. La verifica della candidata ha usato gli
SHA-256 del report M34.2 e i manifest di release.

Come in M30.2, il pacchetto sorgenti definitivo contiene l'export del tag,
la ricevuta `RELEASE-SOURCE.json`, gli archivi upstream verificati e le
istruzioni di distribuzione. Questa volta include anche l'archivio dello
snapshot compilato, byte per byte. Il confronto con il sorgente del tag ha
trovato solo cinque file Markdown aggiornati e il report M34.2 aggiunto.
Codice, risorse, pin, licenze e script di build coincidono. Le licenze AGPLv3
e le attribuzioni delle dipendenze accompagnano la distribuzione.

| Asset di release | Byte | SHA-256 |
| --- | ---: | --- |
| `fuPDF-0.20.0-windows-x64.zip` | 63.646.790 | `f5adf49295b7238f7042baf61636f6391e0c965873268372591a2a451f655668` |
| `fuPDF-0.20.0-windows-x64-sources.zip` | 277.415.418 | `bdd039a7c2d4bf61157ea6c4cd566ba398ad79151648377ecfaa7f7e3b2ebe07` |
| `RELEASE-ASSETS.json` | 490 | `311768a2bf37e08923c3d817053d60ecb8df17e2f2d1489cbabefb519b171fee` |
| `SHA256SUMS.txt` | 200 | `df154249312803b07c3241595f4133a577a3cdae0ebfc2747b1ed97d4436e966` |

## Pubblicazione e verifica pubblica

**PASS.** Pubblicate le note preparate e i quattro asset. L'API pubblica
GitHub espone la v0.20.0 come ultima release stabile, con draft e
prerelease disattivati. Per ciascun asset, il download anonimo ha
restituito il numero di byte e lo SHA-256 indicati in tabella.
[Release GitHub v0.20.0](https://github.com/Juan-DeDiosMartinez/fuPDF/releases/tag/v0.20.0)

## Installazione stabile

- **PASS.** `C:\fuPDF\stable\fuPDF.exe` ha FileVersion e ProductVersion
  `0.20.0` e SHA-256
  `cb2b17b2588a22787f6035a8b8710a90e5555ee14af07ed2897668309d4c8f13`.
  Tutti i 186 file installati corrispondono alla candidata.
- **PASS.** `C:\fuPDF\stable-backup-pre-v0.20.0\` conserva tutti i 184
  file della v0.19.0. SHA-256 dell'EXE
  `3618c3e6a15276580254064243a162254127a90dcbb99a837ba5ff01b8782f49`.
  L'assenza di processi fuPDF è stata verificata prima dello scambio.
  L'operazione ha interessato la sola directory di installazione.
- **PASS.** Avvio diretto e tramite il collegamento esistente `fuPDF.lnk`.
  Entrambi hanno mostrato la versione 0.20.0 nella schermata iniziale.
  Da Esplora file, **Apri con → fuPDF** ha aperto il PDF sintetico di
  quattro pagine e renderizzato la prima. Il comando registrato e il
  collegamento sono invariati. Il ProgID predefinito è rimasto `winupdf`.
  GUI e worker si sono chiusi regolarmente.

## Collaudo e limiti

- Suite completa M34.1 comunicata dall'utente, **1701 passati, 1 fallito
  e 1 skip storico**. La correzione della sola fixture di polling è
  seguita da **31 passati**. I test mirati M34.2 hanno dato **69 passati**.
  M34.3 ha eseguito le verifiche di release e di installazione.
- **PASS**, collaudo manuale della candidata confermato dall'utente.
  **NOT RUN**, nuova suite completa, Windows 11 pulito e interoperabilità
  dei derivati con Adobe Acrobat Desktop e InDesign.
- Restano i limiti PDF di [M34.2](M34_2_REPORT.md) e delle
  [note di release](RELEASE_NOTES_0_20_0.md), incluso il possibile rifiuto
  di **Salva con nome** su alcuni PDF con allegati e `/PageMode` esplicito.
  Il limite di acquisizione dei selettori nativi nello smoke automatizzato
  e l'ellissi sui pulsanti zoom sono documentati in M34.2.

## Comandi di verifica

| Comando | Esito |
| --- | --- |
| `git diff --check` e `git diff --cached --check` | PASS. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_3/audit.py` | PASS per il diff e la cronologia della release. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_3/prepare.py 75c4211277e24472420878071c9c83b830bc4652` | PASS per confronto sorgenti, CRC, SHA-256 e ricevute. |
| `& .venv/Scripts/python.exe -I -B tmp/m34_3/release.py publish` e `verify` | PASS per pubblicazione, stato stabile e download anonimi. |
| `& tmp/m34_3/install.ps1`, `& tmp/m34_3/smoke_stable.ps1 -Empty` | PASS per swap, backup, 370 hash e avvio. Collegamento e menu di Esplora file provati sulla sessione Windows. |
