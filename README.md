# Token Ring bancario — Matteo Mumoli
Università Telematica San Raffaele — LM-32 — 0322509INGINF05I

Python 3.10+; nessuna dipendenza esterna, nessuna compilazione. Aprire quattro terminali nella directory del progetto. Avviare nell'ordine indicato:

```sh
python atm.py 2 --delay 1
python atm.py 3 --delay 1
python atm.py 4 --delay 1
python atm.py 1 --delay 1
```
Ogni comando va in un terminale distinto, non nello stesso terminale. Su Windows usare `py -3` se `python` non è disponibile. Le porte TCP 9101–9104 devono essere libere. Saldo in centesimi. Il token continua a circolare; interrompere tutti i processi con Ctrl+C prima di riavviare. Non avviare due copie dello stesso ATM. Senza `--delay` non viene introdotta latenza artificiale. Per il caso di fondi insufficienti aggiungere `--scenario reject` a tutti i comandi.

## Test automatici

A ring spento, eseguire dalla root:

```sh
python verify.py
```

In VS Code: `Ctrl+Shift+P` → **Tasks: Run Test Task** (Esegui attività di test), oppure **Terminal → Run Task → Token Ring: tutti i test**. Il task è definito in [.vscode/tasks.json](.vscode/tasks.json).

La suite verifica 19 casi sulle transazioni, 7 invocazioni CLI non valide e i due scenari `demo` e `reject`, ciascuno con quattro processi TCP reali. Controlla avvio dei nodi, ordine ATM1 → ATM2 → ATM3 → ATM4, almeno tre giri completi del token, trasferimento del saldo, sequenza delle transazioni e rifiuto del prelievo con fondi insufficienti. Il saldo finale atteso è **400,00 EUR** in entrambi gli scenari.

Il verificatore non partecipa al protocollo e arresta i processi creati al termine. Le porte occupate producono un errore esplicito senza arrestare eventuali processi già presenti. Un test fallito restituisce un codice di uscita diverso da zero. Risultati: [evidence/results.txt](evidence/results.txt); log JSON separati per nodo in `evidence/demo/` e `evidence/reject/`.

## Video dimostrativo

[Apri il video dimostrativo (MP4)](video_dimostrativo.mp4), salvato nella root del progetto. La registrazione di circa 30 secondi mostra quattro console Windows reali, una per nodo, con PID distinti. ATM1 parte per ultimo e crea il token; i log live mostrano `TOKEN_RECEIVED`, `TOKEN_FORWARD`, `TX_BEGIN` e `TX_END`.

Le transazioni sono: ATM2 preleva 200 EUR (saldo 800 EUR), ATM3 deposita 100 EUR (saldo 900 EUR), ATM4 preleva 500 EUR (saldo 400 EUR). Il token continua a circolare nei giri successivi con il saldo aggiornato. Ogni console conserva a video l'esito della propria transazione; i log JSON originali di `atm.py` sono salvati in `evidence/video/atm1.jsonl` … `atm4.jsonl`. [Risultato della verifica del run registrato](evidence/video/results.txt); [metadati e PID](evidence/video/recording.json).

Per registrare nuovamente su Windows, con **FFmpeg disponibile nel PATH** e le porte 9101–9104 libere:

```sh
python tools/record_demo.py
```

È disponibile anche il task VS Code **Token Ring: registra video demo (Windows + FFmpeg)**. La registrazione dispone le proprie quattro finestre sul monitor principale, acquisisce l'area delle console, salva `video_dimostrativo.mp4` e i log, verifica il run e chiude i processi creati. Sovrascrive il video e i log della registrazione precedente. Durante la registrazione lasciare visibili le console. FFmpeg serve solo per il video; software e test richiedono soltanto Python.

## Pubblicazione

Non è stato pubblicato alcun repository. Per la consegna, caricare codice, README, log e video nel repository personale GitHub (oppure allegare il video a una release). Sostituire il segnaposto nella relazione con il collegamento prima di esportare il PDF definitivo.
