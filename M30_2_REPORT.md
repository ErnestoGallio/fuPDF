# fuPDF M30.2 — Pubblicazione v0.19.0

Pubblicazione del 29 novembre 2026. L'utente ha confermato il collaudo manuale
della candidata Windows x64 di M30.1.

## Commit e release

- Commit di release su main `9ceb9195b4e0f7dad505054b910df22bb16e6929`.
- Tag annotato `v0.19.0`, oggetto Git `273e001f08c38f0f9e98ded09115f434d4a0dd6a`.
- Release stabile pubblica confermata come più recente tramite l'API GitHub.
  [fuPDF v0.19.0](https://github.com/Juan-DeDiosMartinez/fuPDF/releases/tag/v0.19.0)
- Il branch di sviluppo è stato consolidato e pubblicato allo stesso commit.
  Main è avanzato in fast-forward dal commit `1518c9d`, preservando i commit
  delle milestone. Questo report e la chiusura della roadmap fanno parte di
  un successivo commit documentale su main. Il tag resta sul commit di release.
- Push ordinari ai soli riferimenti autorizzati. Il tag v0.18.0 è rimasto su
  `abe43a996b70652b61a5a0bb0f31cb2601180659`.
- A chiusura, main locale e remoto puntano al commit documentale. Il branch
  di sviluppo locale e remoto punta al commit di release. Working tree e
  indice sono puliti.

## Asset e integrità

| Asset | Byte | SHA-256 |
| --- | ---: | --- |
| fuPDF-0.19.0-windows-x64-sources.zip | 271.855.952 | `b0a5dcdaa21de13197e20cbb3411e4825a4b597080eff8d47ffeeb6c9e3b2ba6` |
| fuPDF-0.19.0-windows-x64.zip | 63.543.744 | `6515cc86f1258dc1f1dc256f14d13db8217dabf2b8412fc9913b115087d56c4c` |
| RELEASE-ASSETS.json | 490 | `4b193ec890f8a2122611ca0a0b89885cdc958bbdade0e0b3c78950ba0e99d1b4` |
| SHA256SUMS.txt | 200 | `48c158c84b17c7179e1b29c96f22cfe36e27af3fc1bb97ae247cb966f0168383` |

Lo ZIP binario è identico byte per byte alla candidata collaudata. Il
confronto con il commit definitivo ha verificato l'identità di codice
produttivo, dipendenze, risorse, licenze e script di build. Le differenze
riguardano changelog, README, roadmap, piano di accettazione e il report
M30.1. L'archivio applicativo nello ZIP sorgenti è il `git archive` del
commit definitivo. La ricevuta lega commit e tree al sorgente esatto e
mantiene il riferimento allo snapshot compilato in M30.1. Verificati CRC,
SHA-256, ricevute e tutti i dieci archivi upstream. L'eseguibile è privo di
firma digitale.

Per ciascun asset pubblicato sono stati verificati la disponibilità con un
download anonimo, la dimensione e lo SHA-256. Lo SHA-256 è stato calcolato
sui byte scaricati. Il repository di rilascio riporta la v0.19.0 su
`/releases/latest`.

## Installazione stabile

- Installazione `C:\fuPDF\stable\fuPDF.exe`, versione file e prodotto
  **0.19.0**. SHA-256 `3618c3e6a15276580254064243a162254127a90dcbb99a837ba5ff01b8782f49`.
- Backup recuperabile `C:\fuPDF\stable-backup-pre-v0.19.0`, versione **0.18.0**.
  SHA-256 del suo eseguibile `ef8b877bb47d4b950ded22ce544d4bbcd1d51f9ba7d63f3450c36a47849444e0`.
- Prima della sostituzione è stata verificata l'assenza di processi fuPDF.
  La cartella precedente è stata rinominata integralmente. Tutti i 184
  file installati corrispondono al pacchetto collaudato. Configurazioni,
  dati utente, credenziali e registro di Windows sono stati preservati.
- Il comando registrato **Apri con fuPDF** punta al percorso stabile.
  Lo stesso comando, eseguito su un PDF sintetico, ha aperto sei pagine
  e renderizzato la prima. La GUI e il worker si sono chiusi regolarmente.
  Il ProgID predefinito di sistema `winupdf` è rimasto invariato.

## Verifiche e limiti

- **PASS** `git diff --check`, anche sull'indice prima dei commit.
- **PASS** `tmp/m30_2/prepare.py` sul working tree e poi sul commit di release.
- **PASS** `tmp/m30_2/release.py verify` sui download pubblici.
- **PASS** `tmp/m30_2/install.ps1` e `tmp/m30_2/smoke_stable.ps1`, con
  verifica visuale del rendering ed esito dell'arresto.
- **Limite noto non bloccante.** Con allegati e `/PageMode` impostato su
  `/UseOutlines`, la riscrittura può impostarlo su `/UseAttachments`.
  Il validatore può quindi rifiutare **Salva con nome** mantenendo
  l'originale intatto. Il caso è stato riprodotto anche nella v0.18.0.
- **NOT RUN** suite completa, M29.2, Windows 11 pulito e configurazioni DPI
  aggiuntive, Acrobat (AT-ACROBAT-01–09) e InDesign (AT-INDESIGN-01–04).
  Nessun job e nessuna chiamata reale alle API OpenAI.
