# fuPDF — M26.6b, revisione testuale con provider

## Consolidamento

Il branch corrente è `codex/m25-2b1-note-projection`. La consegna validata
M26.6a corrispondeva ai 17 file del working tree con HEAD `028623b` e indice
vuoto. Il commit locale `ac5f850` consolida quei file. È stata rimossa una
riga vuota finale segnalata da `git diff --cached --check`. Fixture e PDF
diagnostici M26.6a restano in `tmp/m26_6a/`.

## Finestra, profili e prompt

Il selettore della finestra **Revisione con IA** offre **Revisione
multimodale (scolastica)**, con identificativo e default `schoolbook`, e
**Revisione testuale**, con identificativo `textual`. Modello IA, Pagine,
Opera, Destinatari, Indicazioni aggiuntive e Chiave API usano i controlli
esistenti. Il testo informativo segue il profilo attivo. Entrambe le risorse
del prompt sono incluse nella configurazione della distribuzione.

Le istruzioni approvate sono in
[`textual_prompt.txt`](src/pdf_annotator/services/review_contract/textual_prompt.txt).
Le istruzioni e il contratto di risposta occupano il campo `instructions`.
I campi editoriali non vuoti sono in un messaggio distinto. Il JSON
M26.4b è il contenuto di un altro messaggio ed è trattato come testo
dell'opera. Le indicazioni editoriali dell'utente sono subordinate alle
istruzioni e al contratto di risposta.

## Provider, contratto e limiti

Il percorso testuale usa la Responses API di OpenAI, i modelli, le
credenziali e il trasporto HTTPS già configurabili. La richiesta contiene
istruzioni, eventuale contesto e payload JSON. Il worker conserva
localmente snapshot, manifest, ledger e geometria. Il client associa a
ogni risposta documento, generazione, snapshot, estrazione, numero del
batch e SHA-256 del payload JSON. L'identificativo della singola proposta
è generato in locale. Il provider restituisce l'ID del blocco o nota e i
campi della proposta.

Il contratto usa lo schema Responses `text.format` per un oggetto
`{"proposals":[]}`. La modalità non rigida consente i campi facoltativi
del contratto M26.5. L'integrazione valida l'involucro e il worker valida
i singoli elementi, compresi quelli malformati in un array valido.
Mantiene spazi, segni e caratteri Unicode. I controlli M26.5 continuano
a rifiutare bersagli ambigui, U+FFFD irrisolti, provenienza non verificabile
e geometria insufficiente. [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) · [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)

Il packing M26.4b mantiene l'obiettivo di 12.000 caratteri contando
le note inviate, e il limite di 64 KiB di JSON UTF-8. Terra e Sol
supportano Structured Outputs, 1.050.000 token di contesto e fino a
128.000 token di output. Il profilo testuale riserva fino a 16.384
token di risposta per richiesta e verifica anche prompt, contesto e
payload prima dell'invio. La preparazione viene riusata per tutto il job.
[GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) · [GPT-6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol)

I tetti sono 512 proposte e 512 KiB di JSON della risposta per batch,
più 2.048 proposte e 16 MiB di proposte raccolte per sessione.
Il batch che supera un limite ha un esito esplicito e rimane fuori dal
piano. Anche una risposta troncata o un JSON malformato lasciano
il batch senza esito. Il report conserva tutti i conteggi disponibili.
La suddivisione automatica dei batch troncati resta fuori da questa
consegna. Si può avviare una revisione su un intervallo più piccolo.

## Pagine selezionate e applicazione

Il worker usa l'intero snapshot per la ricostruzione e la normalizzazione
locali. Prima del packing seleziona le letture complete che intersecano
le pagine fisiche richieste, le note presenti in quelle pagine e le note
richiamate dalle letture selezionate. Un blocco o una nota possono quindi
includere testo da altre pagine. La selezione preserva gli interi elementi,
che possono essere suddivisi dai limiti di packing già esistenti.
La pagina nativa risolta determina l'eleggibilità della proposta ed è
verificata anche prima dell'emissione del comando. Una nota esterna può
essere inviata come contesto. I suoi bersagli esterni ricevono l'esito
`outside_selection`.

Il piano completo precede la prima mutazione. Replace, Delete, Insert e
Comment usano i servizi nativi M19–M20 e il canale Qt M26.6a.
L'autore è `Revisione IA`. Le motivazioni restano collegate alle
correzioni. I commenti liberi arrivano dalle sole proposte `comment`.
Duplicati, conflitti, bersagli non supportati e rifiuti hanno esiti
distinti. Le annotazioni applicate seguono undo/redo, cancellazione
coordinata e il salvataggio esplicito. I test confrontano gli stream
delle pagine e i gruppi nativi dopo **Salva con nome**.

## Scheduler, avanzamento e costi

Lo scheduler riusa i limiti di frequenza e gli slot condivisi con la
revisione multimodale. I batch sono letti in sequenza dal worker PDF,
che resta disponibile durante l'attesa HTTPS. Il profilo testuale
ammette fino a tre tentativi per batch per limiti di frequenza e
problemi temporanei ammessi. Per una richiesta dall'esito remoto
incerto è ammesso al più un nuovo invio. Quel tentativo può produrre
un addebito aggiuntivo. Per ogni batch entra nel piano al massimo
una risposta.

La finestra mostra preparazione e generazione dei batch, revisione,
localizzazione e applicazione. I batch completi contribuiscono al piano
anche se altri falliscono. L'interruzione ferma nuove richieste e mutazioni
e attende gli scambi già ammessi. Il riepilogo conserva i batch completati,
le proposte ricevute e le annotazioni confermate. **Apri archivio** espone
`textual_report.json` con esiti, tempi e consumo dei singoli tentativi.

La stima prudenziale somma, per ogni batch, prompt, dati editoriali,
schema, JSON effettivo con le eventuali note ripetute e il budget
massimo di risposta. In assenza di un tokenizer bundled, stima i token di
input con un token ogni due byte UTF-8 e margine per la struttura dei
messaggi. L'ammissione usa un conteggio più conservativo. La tariffa
iniziale considera la scrittura in cache e le tariffe del modello
selezionato. Il **Costo da consumo API** usa i token restituiti e le
stesse tariffe. Se alcuni tentativi hanno un costo non calcolabile,
il totale disponibile viene indicato come parziale. La stima iniziale
copre un tentativo per batch. Il profilo multimodale conserva il
proprio calcolo precedente.

## Prova offline sui due campioni

Il trasporto locale ha restituito array vuoti con il formato Responses.
Le misure includono il pacing reale dello scheduler e la preparazione
locale. La colonna totale arriva al rilascio dello snapshot. Le
impronte dei PDF coincidono con le impronte di M26.6a.

| Campione | Pagine fisiche | Batch | Note inviate nei batch | Preparazione e packing | Totale | Stima Terra |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `prova.pdf` | 1–12 | 4 | 0 | 0,27 s | 3,77 s | 0,36835 USD |
| `prova con note.pdf` | 101–102 | 1 | 3 | 7,46 s | 7,92 s | 0,08844 USD |

La durata della preparazione del secondo campione comprende l'analisi
locale del documento intero per ricostruire il contesto.
[Misure JSON](tmp/m26_6b/offline-samples.json) · [Screenshot](tmp/m26_6b/revisione-testuale.png) · [Fixture con note a fine capitolo](tmp/m26_6b/fixtures/chapter_endnotes.pdf)

## Test e accettazione

I controlli GUI sono stati eseguiti con PyMuPDF nei processi PDF proprietari.
Su Windows i test che avviano i worker sono stati verificati fuori dal
sandbox, con `TEMP` e `TMP` in `tmp/m26_6b` e trasporto simulato.
I controlli PDF e di contratto hanno usato un processo pytest distinto.

| Comando | Esito |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_textual_review_provider.py tests/test_textual_review_application.py tests/test_review_dialog.py --basetemp tmp/m26_6b/gui-final` | 38 passati |
| `.venv/Scripts/python.exe -m pytest -q tests/test_textual_review_provider.py::test_out_of_order_provider_answers_wait_for_complete_plan tests/test_review_jobs.py tests/test_review_transport.py --basetemp tmp/m26_6b/scheduler-verified` | 30 passati |
| `.venv/Scripts/python.exe -m pytest -q tests/test_editorial_batches.py tests/test_editorial_localization.py tests/test_review_model_cost.py tests/test_packaging_resources.py --basetemp tmp/m26_6b/pdf-contracts` | 45 passati |
| `.venv/Scripts/python.exe -B tmp/m26_6b/capture_and_probe.py` | Screenshot e due simulazioni sui campioni reali con `PYTHONPATH=src;.` |
| `git diff --check` e `git diff --cached --exit-code` | Diff verificato e indice vuoto |

AT-TEXTPROD-01–03 **PASS** per profili, contratto, annotazioni, pagine e note
esterne, risultati parziali, rilancio dopo timeout, limiti e conteggi.
AT-TEXTPROD-04 resta aperto per la validazione manuale completa. Le prove
AT-ACROBAT-06–09 e AT-INDESIGN-01–04 sulla nuova rotta sono **NOT RUN**.
Non è stata eseguita la full suite.

## Prime revisioni con il modello

Il 29 novembre 2026 due revisioni su `testoa.pdf`, pagine fisiche 1–2,
sono terminate con stato `completed` e un batch riuscito ciascuna. I due
archivi locali `textual_report.json` confermano il modello `gpt-6.1-terra`
e gli esiti seguenti.

| Esecuzione | Proposte | Annotazioni confermate | Rifiuti `unresolved_unicode` | Conflitti |
| --- | ---: | ---: | ---: | ---: |
| 10:40 | 41 | 27 | 13 | 1 |
| 10:49 | 40 | 25 | 14 | 1 |

Gli archivi non riportano altri rifiuti di localizzazione o geometria.
Il riscontro conferma il percorso provider e applicazione in fuPDF. I gate
Adobe e l'esame editoriale completo restano aperti.

### Procedura per ulteriori verifiche

1. Apri [`prova.pdf`](../prova.pdf) e scegli **File → Revisione con IA**.
   Seleziona **Revisione testuale**, **GPT-6.1 Terra** e **Intero documento**.
   Configura le credenziali da **Chiave API…** e avvia la revisione.
2. Ripeti sul campione di saggistica
   [`prova con note.pdf`](tmp/m25_2a/real/prova%20con%20note.pdf),
   limitando la selezione alle pagine fisiche 101–102. Una fixture compatta
   per verificare il confine delle note è `chapter_endnotes.pdf`. Con
   la sola p. 1 selezionata, include le note collegate di p. 2 come contesto.
3. Controlla i batch riusciti, la forma delle risposte, le annotazioni e i
   bersagli rifiutati. Valuta separatamente l'efficacia editoriale del
   modello, i refusi mancati, i falsi positivi, le riscritture e la
   pertinenza delle motivazioni. Registra tempi e consumo dal report.
   Usa **Salva con nome** per una copia separata da riaprire.
4. Per i gate Adobe usa il PDF annotato della rotta di produzione e la
   coppia editoriale sorgente/export invariata. Verifica riconoscimento
   e round-trip in Acrobat. In InDesign controlla tipo, bersaglio,
   disponibilità di **Accetta** e testo risultante esatto.
