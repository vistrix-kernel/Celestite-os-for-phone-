# Celestite OS 0.2 (build 8859)

Sistema operativo vero, basato su Linux (Debian 12). Al posto del desktop usa la shell Celestite: schermata di avvio con "CELESTITE OS / by VISTRIX", home neon con widget, ricerca, icone e dock.

Due versioni dallo stesso codice:

- **PC e macchina virtuale**: ISO amd64, avvio BIOS e UEFI.
- **Raspberry Pi 4 e 5**: immagine arm64 per scheda SD.

> Stato: prima versione, scritta senza poterla compilare e provare. Il primo giro di build probabilmente richiederà qualche correzione. Se un passaggio fallisce, copia l'errore e lo sistemiamo.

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

La shell è una pagina HTML. Il servizio locale avvia le app native (Browser, Terminale, File, Rete, Video, Ufficio, Archivi, Audio e Bluetooth) a schermo intero sopra la shell.

## Compilare con GitHub (senza chiavette USB)

1. Crea un repository su GitHub e carica tutti i file di questa cartella.
2. Vai in **Actions** > **Build Celestite OS** > **Run workflow**.
3. Dopo circa 30-60 minuti scarica gli artefatti:
   - `celestite-os-pc-iso` contiene `celestite-os-build8859-amd64.iso`
   - `celestite-os-raspberry-image` contiene `celestite-os-rpi-arm64.img.xz`

## Provare l'ISO senza chiavetta

**QEMU** (Linux e Mac, anche Windows): `sh tools/run-qemu.sh celestite-os-build8859-amd64.iso`

**VirtualBox**: Nuova macchina > Linux, Debian 64-bit > 3 GB di RAM > nessun disco > Impostazioni > Archiviazione > scegli l'ISO come disco ottico > Schermo: controller grafico VMSVGA, 128 MB di memoria video.

## Raspberry Pi

1. Apri Raspberry Pi Imager > Scegli sistema operativo > Usa personalizzata > seleziona `celestite-os-rpi-arm64.img.xz`.
2. Scrivi la scheda SD e avvia il Raspberry.
3. Al primo avvio la partizione si allarga da sola alla scheda (un riavvio rapido può essere normale).

## Uso

- Nell'immagine live: utente `celestite`, password `celestite` (per console e `sudo`). L'installazione su disco richiede di scegliere una nuova password.
- Le app si aprono a schermo intero. Per tornare alla shell prova **Alt+Esc**, oppure chiudi l'app: Terminale con `exit`, Browser con **Ctrl+Shift+W**, File con **Ctrl+W**.
- Console di emergenza: **Ctrl+Alt+F2**.
- Per spegnere: icona in basso a destra nel dock.

## Cartelle

| Cartella | Contenuto |
|---|---|
| `overlay/` | File copiati nel sistema: shell HTML, servizio locale, servizio systemd, splash di avvio |
| `pc-overlay/` | Installer su disco e associazione Wine, incluse solo nell'immagine PC |
| `chroot/celestite-setup.sh` | Configurazione eseguita dentro il sistema (utente, lingua, servizi, splash) |
| `packages/common.list` | Pacchetti installati |
| `build-pc.sh` | Costruisce l'ISO con live-build |
| `build-pi.sh` | Costruisce l'immagine Raspberry |
| `tools/` | Generatore delle immagini dello splash e script QEMU |

## Funzioni della 0.2

- Dall'immagine live per PC, l'installer si apre automaticamente all'avvio. Prima di apportare modifiche richiede di scegliere un disco e confermare esplicitamente la cancellazione; il supporto USB live viene escluso. Al termine compare una notifica con l'opzione di riavvio e l'indicazione di rimuovere la chiavetta USB.
- Video (VLC), Ufficio (LibreOffice, solo PC), Archivi, Audio e Bluetooth.
- PDF e immagini si aprono con doppio clic; i file `.deb` possono essere installati da File e i `.exe` avviati con Wine (Wine e LibreOffice non sono inclusi nell'immagine Raspberry).
- Impostazioni offre scorciatoie a Wi-Fi/rete, Audio e Bluetooth e informazioni di sistema.
- La versione è visibile in Impostazioni; lo splash mostra “CELESTITE OS / by VISTRIX”.

## Limiti

- Niente schermata di blocco.
- Il PC mostra la shell in formato telefono al centro dello schermo. Un layout desktop è un passo successivo.
- Non è un sistema per telefoni: per quelli serve un porting specifico per ogni modello.
- Il font di sistema è Inter. Orbitron non è incluso.
- Raspberry Pi 5 e alcune schede audio o Wi-Fi potrebbero richiedere pacchetti firmware in più.
- the link is https://github.com/vistrix-kernel/Celestite-os-for-phone-/releases
- la versione raspberry verrà riprodotta tra molti giorni.
