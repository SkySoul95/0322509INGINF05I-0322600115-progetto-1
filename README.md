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

Test automatico (a ring spento): `python verify.py`. I log sono separati per processo e scenario in evidence/. Il verificatore non partecipa al protocollo.

## Pubblicazione e video
Creare un repository personale GitHub, caricare il codice, README e log. Registrare lo schermo con quattro terminali visibili, avviando ATM1 per ultimo; mostrare i saldi 100000, 80000, 90000, 40000 e un secondo giro. Arrestare i processi. Caricare il video nel repository o in una release e indicarne il collegamento nel README. Sostituire il segnaposto nella relazione prima di esportare il PDF definitivo. Non è stato pubblicato alcun repository né registrato un video di terminali reali.
