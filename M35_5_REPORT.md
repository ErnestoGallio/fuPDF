# fuPDF · M35.5 · Pubblicazione v0.20.1

## Commit e tag

- L’utente ha confermato il superamento della suite completa in modalità
  strict e del collaudo manuale della candidata M35.4. Conteggi e durata
  della suite non sono stati comunicati.
- `576034c437a7d8e67134d5a16ff280d6d41d689a` è il commit compilato.
  `c7d3ea9e55daa176da22c2d9f6aeda3eb7d3d971` è il commit di release.
  Il tag annotato `v0.20.1`, oggetto
  `ab2a246dd67a026da4926e349df33406dd95a3f5`, punta al commit di release.
- `main` è avanzato in fast-forward da `9a91775`. Il ramo
  `codex/m35-1-permissive-derivation`, `main` e il tag sono stati
  inviati atomicamente a `origin`.
- L’audit ha controllato i 30 percorsi modificati, la cronologia in
  ingresso a `main` e i sorgenti esportati. Nessun documento privato,
  corpus editoriale, credenziale reale o artefatto diagnostico rilevato.
  La fixture PDF pubblica M10 è rimasta quella già distribuita.

## Artefatti e corrispondenza dei sorgenti

I sei SHA-256 della candidata in `dist/windows/v0.20.1-rc/`
coincidono con [M35.4](M35_4_REPORT.md). Lo ZIP binario in
`dist/windows/v0.20.1-release/` è byte per byte quello collaudato.
L’applicazione non è stata ricompilata.

Tra il commit compilato e il tag cambiano sei file esclusivamente
documentali. Lo ZIP sorgenti conserva l’archivio compilato e la sua
ricevuta originale come `BUILD-SOURCE.json`, l’export del tag con
`RELEASE-SOURCE.json` e i dieci archivi upstream verificati. Codice,
risorse, licenze AGPLv3, attribuzioni delle dipendenze e istruzioni di
packaging coincidono con la candidata.

| Asset di release | Byte | SHA-256 |
| --- | ---: | --- |
| `fuPDF-0.20.1-windows-x64.zip` | 63.663.131 | `adfa11e76ef1ffaac4387e47839bb10c8e2ed66f053db7852e6d68cf4940dc91` |
| `fuPDF-0.20.1-windows-x64-sources.zip` | 277.440.679 | `0731c3f35869b8610aa1e03acb82bfa094d0b430bb18a2a63d12e37f5aba4b65` |
| `BUNDLE-INVENTORY.txt` | 21.229 | `5a32c5d06692b4696137168059cb48a75eed64decafc2238778e0fff9a5c2202` |
| `RELEASE-ASSETS.json` | 682 | `7c83b955fb3dbd14bf19ada022ef6af0af7d2c80b90b414f58e1c57d02d4085c` |
| `SHA256SUMS.txt` | 375 | `9ba1837e1f4b44f19b55ad06137cf4d38e206ef2ef514cb33a6896c2d377659a` |

## Pubblicazione e verifica pubblica

**AT-M35.5-01 PASS.** GitHub espone v0.20.1 come ultima release stabile.
Per tutti e cinque gli asset, il download anonimo ha restituito il
numero di byte e lo SHA-256 attesi.
[Release pubblica v0.20.1](https://github.com/Juan-DeDiosMartinez/fuPDF/releases/tag/v0.20.1)

## Installazione stabile

**AT-M35.5-02 PASS** per le verifiche statiche. Immediatamente prima
dello scambio non risultavano processi fuPDF attivi. L’operazione ha
interessato soltanto i file sotto `C:\fuPDF\`.

- `C:\fuPDF\stable\` contiene 186 file identici all’inventario della
  candidata. FileVersion e ProductVersion sono 0.20.1. SHA-256 dell’EXE
  `5f33b9191a23c04f161659c0049d0af12fdbad001b33cc030a8db7dfa6718160`.
- `C:\fuPDF\stable-backup-pre-v0.20.1\` conserva tutti i 186 file
  originali della v0.20.0. SHA-256 dell’EXE
  `cb2b17b2588a22787f6035a8b8710a90e5555ee14af07ed2897668309d4c8f13`.
- L’hash del collegamento individuato e i valori di integrazione
  Esplora file e associazione PDF visibili alla sessione coincidono
  prima e dopo. Il ProgID specifico dell’utente non era visibile
  a questa sessione. L’operazione ha lasciato intatti registro,
  configurazioni e Gestione credenziali.

## Stato Git e limiti

`main` e `origin/main` puntano al commit documentale che contiene
questo report. Il branch `codex/m35-1-permissive-derivation` locale e
remoto, e il tag `v0.20.1`, restano sul commit di release. Il remote
canonico è `https://github.com/Juan-DeDiosMartinez/fuPDF.git`.
Working tree e indice sono puliti.

La suite completa non è stata rieseguita. Il collaudo runtime dello
stabile resta a carico dell’utente. L’EXE non è stato avviato e non ci
sono state interazioni con finestre o acquisizioni di schermate.
Le prove separate con Adobe Acrobat Desktop e InDesign sui derivati
restano NOT RUN. Il pacchetto è privo di firma e richiede il Visual C++
Redistributable x64 v14 di sistema. I limiti dei PDF derivati e il caso
storico di Salva con nome con allegati e `/PageMode` esplicito sono
descritti nelle [note della release](RELEASE_NOTES_0_20_1.md).
