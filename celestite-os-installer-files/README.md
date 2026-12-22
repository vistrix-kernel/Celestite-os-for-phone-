# Celestite OS 0.3, build 8860 (by Vistrix)

Sistema operativo vero, basato su Linux (Debian 12). Al posto del desktop usa la shell Celestite: splash di avvio "CELESTITE OS / by VISTRIX", home neon con widget, ricerca, icone e dock.

Due versioni dallo stesso codice:

- **PC e macchina virtuale**: ISO amd64, avvio BIOS e UEFI. Si può installare sul disco.
- **Raspberry Pi 4 e 5**: immagine arm64 per scheda SD.

> Stato: scritto senza poterlo compilare e provare qui. Se un passaggio fallisce, copia l'errore e lo sistemiamo.

## Novità della 0.3 (build 8860)

- **Installazione su disco** (solo PC): app "Installa" nella home. Guida passo passo nel Terminale.
- **App**: Video (VLC), Ufficio (LibreOffice, solo PC), Archivi, PDF (Evince), immagini (Eye of GNOME), Audio, Bluetooth.
- **Doppio clic in File**: i file si aprono con il programma giusto. I `.deb` si installano con doppio clic, i `.exe` si provano con Wine (solo PC).
- **Impostazioni**: scorciatoie a Wi-Fi e rete, Audio e Bluetooth, più le informazioni di sistema.
- **Installer grafico** nello stile della home: l'app **Installa** guida in 4 schermate (disco, password, conferma, avanzamento con percentuale) invece del Terminale.
- **Batteria reale** in alto a destra: percentuale, colore rosso sotto il 15% e fulmine quando è in carica. Sui computer senza batteria non compare.
- **Log dell'installazione** in `/var/log/celestite-install.log`: se qualcosa non va, l'installer mostra anche le ultime righe a schermo.
- **Versione e build** visibili in Impostazioni, in alto nella home e nel nome della ISO.

## Come funziona

```
Linux (kernel Debian)
 └─ Plymouth            splash di avvio Celestite
 └─ systemd
     └─ celestite-session.service
         └─ Cage        compositor Wayland a schermo intero
             └─ celestite-shell
                 ├─ helper.py   servizio locale (127.0.0.1:8765)
                 └─ Chromium    mostra la shell HTML (overlay/usr/share/celestite/shell)
```

## Aggiornare il tuo repository su GitHub

Se hai già un repository con una versione precedente:

1. Decomprimi `celestite-os.zip`. Dentro c'è la cartella `celestite-os` con i file nuovi.
2. Nel repository premi **Add file** > **Upload files** e trascina **il contenuto** della cartella `celestite-os` (non la cartella stessa), comprese `.github`, `overlay`, `packages`, `chroot` e `tools`. Se GitHub non mostra le cartelle nascoste, carica `.github/workflows/build.yml` a parte con **Add file** > **Create new file** e incolla il contenuto.
3. In fondo scegli **Create a new branch for this commit** e chiamalo `build-8860`.
4. Vai in **Actions**, scegli il workflow **Build Celestite OS**, premi **Run workflow** e seleziona il ramo `build-8860`.
5. Quando finisce scarichi l'artefatto `celestite-os-pc-iso`. Se funziona, unisci il ramo a `main` da **Pull requests**.

I file vecchi con lo stesso nome vengono sostituiti. Cartelle vecchie con nomi diversi (come `celestite-os-kit`) restano dove sono e puoi cancellarle dopo.

## Provare l'ISO senza chiavetta

**QEMU**: `sh tools/run-qemu.sh celestite-os-build8860-amd64.iso`

**VirtualBox**: Nuova macchina > Linux, Debian 64-bit > 4 GB di RAM > disco virtuale da 25 GB > Impostazioni > Archiviazione > scegli l'ISO come disco ottico > Schermo: controller grafico VMSVGA, 128 MB di memoria video > Sistema: abilita EFI se vuoi provare l'avvio UEFI.

## Installare su disco (solo PC)

1. Avvia la ISO (dalla macchina virtuale o da una chiavetta) e aspetta la home.
2. Apri l'app **Installa** nella home.
3. Premi **Inizia**, scegli il disco, imposta la password (vuota = `celestite`) e scrivi il nome del disco per confermare. Il disco viene **cancellato**.
4. Aspetta la barra di avanzamento (qualche minuto). Alla fine premi **Riavvia**, togli la ISO o la chiavetta: il sistema parte dal disco e salva file e impostazioni.

Se l'installer grafico non parte, c'è anche la versione nel Terminale: apri **Terminale** e scrivi `sudo celestite-install`.

Prima di usarlo su un computer vero, disattiva il **Secure Boot** nel BIOS. In una macchina virtuale, crea prima un disco virtuale, altrimenti non c'è dove installare.

## Raspberry Pi

1. Apri Raspberry Pi Imager > Scegli sistema operativo > Usa personalizzata > seleziona `celestite-os-rpi-arm64.img.xz`.
2. Scrivi la scheda SD (almeno 8 GB) e avvia il Raspberry.
3. Al primo avvio la partizione si allarga da sola alla scheda.

Sul Raspberry non ci sono Ufficio e Wine, e il sistema gira già dalla scheda (niente installazione su disco).

## Uso

- Utente: `celestite`, password: `celestite` (console e `sudo`). Cambiala dopo la prova, o durante l'installazione su disco.
- Le app si aprono a schermo intero. Per tornare alla shell prova **Alt+Esc**, oppure chiudi l'app: Terminale con `exit`, Browser con **Ctrl+Shift+W**, File con **Ctrl+W**.
- Console di emergenza: **Ctrl+Alt+F2**.
- Per spegnere: icona in basso a destra nel dock.
- Pacchetti `.deb`: doppio clic in File (chiede la password dell'utente). Programmi dai repository: `sudo apt update && sudo apt install nomepacchetto`.

## Cartelle

| Cartella | Contenuto |
|---|---|
| `overlay/` | File copiati nel sistema: shell HTML, servizio locale, installer, associazioni file, splash di avvio |
| `chroot/celestite-setup.sh` | Configurazione eseguita dentro il sistema (utente, lingua, servizi, splash, versione) |
| `packages/common.list` | Pacchetti comuni a PC e Raspberry |
| `build-pc.sh` | Costruisce l'ISO con live-build (aggiunge installer, Ufficio e Wine) |
| `build-pi.sh` | Costruisce l'immagine Raspberry |
| `overlay/etc/celestite-build` | Numero di versione e di build |
| `tools/` | Generatore delle immagini dello splash e script QEMU |

## Limiti attuali

- L'ISO per PC pesa circa 3 GB per via di LibreOffice e Wine.
- Su PC la shell appare in formato telefono al centro dello schermo. Un layout desktop è un passo successivo.
- Manca la schermata di blocco, e non c'è un'interfaccia grafica per gli aggiornamenti.
- Wine esegue solo una parte dei programmi Windows.
- Non è un sistema per telefoni: per quelli serve un porting specifico per ogni modello.
