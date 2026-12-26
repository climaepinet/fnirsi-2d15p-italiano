# FNIRSI 2D15P in italiano

Traduzione italiana non ufficiale dei menu dell'oscilloscopio FNIRSI 2D15P, per il firmware **V2.7.0.7** (`2D15P_V2.7.0.7_260826.bin`).

## 👉 [Crea il firmware in italiano](https://climaepinet.github.io/fnirsi-2d15p-italiano/)

| Prima | Dopo |
|---|---|
| ![Menu originale in cinese](immagini/menu-originale.png) | ![Menu in italiano](immagini/menu-italiano.png) |

Qui non c'è il firmware: ci sono solo le modifiche da applicare al file originale, che devi procurarti da FNIRSI.

> **Attenzione.** Progetto non collegato a FNIRSI, senza alcuna garanzia. Un aggiornamento non riuscito può bloccare lo strumento e la modifica potrebbe incidere sulla garanzia. Non installarlo su altri modelli.

## Uso dal browser

1. Scarica il firmware originale V2.7.0.7 per il 2D15P dalla [pagina ufficiale FNIRSI](https://www.fnirsi.com/it/pages/manuals-firmwares) e conservane una copia.
2. Apri la [pagina del progetto](https://climaepinet.github.io/fnirsi-2d15p-italiano/), seleziona il file e scarica quello in italiano. Tutto avviene sul tuo computer.

## Installazione

1. Con la batteria carica, collega l'oscilloscopio al computer con un cavo USB dati.
2. Nel menu dello strumento attiva la connessione USB: sul computer compare come un disco.

   ![Scheda USB del menu su ON](immagini/menu-usb.png)

3. Copia il file italiano nella cartella `Upgrade file` di quel disco, senza cambiargli nome. Attendi la fine della copia ed espelli il disco.

   ![Cartella Upgrade file](immagini/cartella-upgrade.png)

4. Spegni e riaccendi lo strumento. L'aggiornamento parte da solo: non spegnerlo finché non ha finito.
5. Nelle impostazioni scegli la lingua **Italiano**, se non è già attiva.

L'installazione della V2.7.0.7 in italiano è stata provata su un 2D15P reale. Per tornare all'originale la procedura è la stessa, usando il firmware originale: anche questo passaggio è stato provato.

## Uso con Python

```
python patch_italiano.py ORIGINALE.bin ITALIANO.bin
```

Il risultato è identico a quello della pagina.

| File | SHA-256 |
|---|---|
| Originale | `f35ff1a06f6b295d22b8982c58bb6fc8a02228ff8927e32790f21219e11433ae` |
| Italiano | `2de74d569ca4e7a48b479422359a0e4d89a2166f66525204e10b29d473e52692` |

## Cosa cambia

- L'italiano sostituisce il cinese; l'inglese resta.
- Cambiano solo i testi e i loro riferimenti, non le istruzioni del programma o la calibrazione.
- Al posto delle lettere accentate c'è l'apostrofo: i caratteri del firmware non le contengono.

## Correggere la traduzione

Modifica i testi in `patch_italiano.py`; se ne aggiungi o cambi uno, aggiorna anche `ORDINE`. Poi crea il file, provalo sullo strumento e aggiorna la pagina:

```
python patch_italiano.py ORIGINALE.bin ITALIANO.bin
python genera_pagina.py ORIGINALE.bin ITALIANO.bin --provato
```

I profili in `versioni/` contengono una copia dei testi: vanno corretti anche lì.

## Aggiungere una nuova versione del firmware

```
python adatta.py VECCHIO_ORIGINALE.bin 2D15P_V2.8.0.1.bin ITALIANO.bin
```

Lo strumento ritrova i testi già tradotti e crea un profilo in `versioni/`. Il nome del nuovo file deve contenere la versione.

- **Testi nuovi:** si ferma e scrive `da_tradurre.json`. Compila i campi `it` (`null` lascia il cinese) e rilancia con `--testi da_tradurre.json`. `max` è la larghezza massima in pixel, `byte_max` la lunghezza massima in byte.
- **Struttura cambiata o caso dubbio:** si ferma senza creare il firmware e spiega il motivo. Serve un'analisi manuale.
- **Poco spazio:** può usare forme brevi, come `Ital.` al posto di `Italiano`, e lo segnala.

I controlli riguardano i testi, non il funzionamento dello strumento. **Prova sempre il file sull'oscilloscopio**, compreso il ritorno all'originale, e solo dopo aggiungilo alla pagina con `genera_pagina.py ... --provato`. Pubblica anche il profilo JSON e aggiorna gli SHA-256 qui sopra.

Lo strumento è stato verificato solo su firmware simulati ricavati dalla V2.7.0.7, non ancora su un'altra versione reale.

## Segnalare un errore

Apri una segnalazione indicando il menu, il testo attuale e quello proposto.
