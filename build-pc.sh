#!/bin/sh
# Costruisce l'ISO di Celestite OS per PC (amd64, avvio BIOS e UEFI).
# Da eseguire come root su Debian 12 (o in un contenitore debian:bookworm --privileged).
# Servono: live-build python3 python3-pil xorriso
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
WORK="$ROOT/work-pc"

if [ "$(id -u)" -ne 0 ]; then
    echo "Serve root: esegui con sudo." >&2
    exit 1
fi

rm -rf "$WORK"
mkdir -p "$WORK/config/package-lists" "$WORK/config/hooks/normal" "$WORK/config/includes.chroot"

# pacchetti
cp "$ROOT/packages/common.list" "$WORK/config/package-lists/celestite.list.chroot"
cat >> "$WORK/config/package-lists/celestite.list.chroot" <<'EOF'

# solo PC
firmware-linux-free
libreoffice
wine
grub-pc-bin
grub-common
grub-efi-amd64-bin
efibootmgr
parted
dosfstools
e2fsprogs
rsync
util-linux
passwd
EOF

# file del sistema (shell, servizi, splash)
cp -a "$ROOT/overlay/." "$WORK/config/includes.chroot/"
cp -a "$ROOT/pc-overlay/." "$WORK/config/includes.chroot/"
python3 "$ROOT/tools/make_plymouth_assets.py" \
    "$WORK/config/includes.chroot/usr/share/plymouth/themes/celestite"

# configurazione finale dentro il sistema
cp "$ROOT/chroot/celestite-setup.sh" "$WORK/config/hooks/normal/0100-celestite.hook.chroot"
chmod +x "$WORK/config/hooks/normal/0100-celestite.hook.chroot"
chmod +x "$WORK/config/includes.chroot/usr/local/bin/celestite-shell" \
         "$WORK/config/includes.chroot/usr/local/lib/celestite/helper.py"
chmod +x "$WORK/config/includes.chroot/usr/local/sbin/celestite-install" \
         "$WORK/config/includes.chroot/usr/local/bin/celestite-install-deb"

cd "$WORK"
lb config \
    --distribution bookworm \
    --architectures amd64 \
    --binary-images iso-hybrid \
    --archive-areas "main contrib non-free-firmware" \
    --debian-installer none \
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
mv "$ISO" "$ROOT/celestite-os-build8859-amd64.iso"
echo "Fatto: $ROOT/celestite-os-build8859-amd64.iso"
