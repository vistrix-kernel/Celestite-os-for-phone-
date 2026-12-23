#!/bin/sh
# Costruisce l'ISO di Celestite OS per PC (amd64, avvio BIOS e UEFI).
# Da eseguire come root su Debian 12 (o in un contenitore debian:bookworm --privileged).
# Servono: live-build python3 python3-pil xorriso
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
WORK="$ROOT/work-pc"

# numero di versione e di build (file overlay/etc/celestite-build)
. "$ROOT/overlay/etc/celestite-build"
OUT="celestite-os-build${CELESTITE_BUILD}-amd64.iso"

if [ "$(id -u)" -ne 0 ]; then
    echo "Serve root: esegui con sudo." >&2
    exit 1
fi

rm -rf "$WORK"
mkdir -p "$WORK/config/package-lists" "$WORK/config/hooks/normal" "$WORK/config/includes.chroot"

# pacchetti
cp "$ROOT/packages/common.list" "$WORK/config/package-lists/celestite.list.chroot"
cat >> "$WORK/config/package-lists/celestite.list.chroot" <<'EOF'

# solo PC: firmware e installazione su disco
firmware-linux-free
grub-common
grub2-common
grub-pc-bin
grub-efi-amd64-bin
efibootmgr
parted
rsync
dosfstools
e2fsprogs
gdisk

# solo PC: documenti Office e programmi Windows
libreoffice-writer
libreoffice-calc
libreoffice-impress
libreoffice-gtk3
libreoffice-l10n-it
hunspell-it
wine
EOF

# file del sistema (shell, servizi, splash)
cp -a "$ROOT/overlay/." "$WORK/config/includes.chroot/"
python3 "$ROOT/tools/make_plymouth_assets.py" \
    "$WORK/config/includes.chroot/usr/share/plymouth/themes/celestite"

# configurazione finale dentro il sistema
cp "$ROOT/chroot/celestite-setup.sh" "$WORK/config/hooks/normal/0100-celestite.hook.chroot"
chmod +x "$WORK/config/hooks/normal/0100-celestite.hook.chroot"
chmod +x "$WORK/config/includes.chroot/usr/local/bin/celestite-shell" \
         "$WORK/config/includes.chroot/usr/local/bin/celestite-deb" \
         "$WORK/config/includes.chroot/usr/local/sbin/celestite-install" \
         "$WORK/config/includes.chroot/usr/local/lib/celestite/helper.py"

# installer originale di Debian, con il nome e i colori di Celestite OS
# (DEBIAN_INSTALLER=0 lo disattiva e lascia solo l'installer grafico di Celestite)
DEBIAN_INSTALLER="${DEBIAN_INSTALLER:-1}"
if [ "$DEBIAN_INSTALLER" = "1" ]; then
    DI_FLAGS="--debian-installer live --debian-installer-gui true --debian-installer-distribution bookworm"
    mkdir -p "$WORK/config/includes.installer"
    cp "$ROOT/installer/preseed.cfg" "$WORK/config/includes.installer/preseed.cfg"
    if [ -d /usr/share/live/build/bootloaders ]; then
        cp -a /usr/share/live/build/bootloaders "$WORK/config/bootloaders"
        # nomi nei menu di avvio
        grep -rlI -e "Debian GNU/Linux" -e "Debian Live" -e "Live system" "$WORK/config/bootloaders" 2>/dev/null |
            xargs -r sed -i -e "s/Debian GNU\/Linux/Celestite OS/g" -e "s/Debian Live/Celestite OS/g" -e "s/Live system/Celestite OS/g"
    fi
    python3 "$ROOT/tools/make_installer_assets.py" \
        "$WORK/config/includes.installer" "$WORK/config/bootloaders"
    # menu di avvio visibile per 15 secondi
    cp "$ROOT/installer/menu-timeout.hook.binary" "$WORK/config/hooks/normal/0900-menu-timeout.hook.binary"
    chmod +x "$WORK/config/hooks/normal/0900-menu-timeout.hook.binary"
else
    DI_FLAGS="--debian-installer none"
fi

cd "$WORK"
lb config \
    --distribution bookworm \
    --architectures amd64 \
    --binary-images iso-hybrid \
    --archive-areas "main contrib non-free-firmware" \
    $DI_FLAGS \
    --apt-recommends false \
    --security true \
    --updates true \
    --memtest none \
    --iso-application "Celestite OS" \
    --iso-publisher "Vistrix" \
    --iso-volume "CELESTITE_OS" \
    --bootappend-live "boot=live components quiet splash username=celestite hostname=celestite locales=it_IT.UTF-8 keyboard-layouts=it timezone=Europe/Rome"

lb build

ISO=$(ls -1 ./*.iso | head -n 1)
mv "$ISO" "$ROOT/$OUT"
echo "Fatto: $ROOT/$OUT"
