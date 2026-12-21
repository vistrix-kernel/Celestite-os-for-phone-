#!/bin/sh
# Costruisce l'immagine di Celestite OS per Raspberry Pi 4 e 5 (arm64), da scrivere su scheda SD.
# Da eseguire come root su Debian o Ubuntu.
# Servono: debootstrap qemu-user-static binfmt-support parted dosfstools e2fsprogs xz-utils python3-pil
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
WORK="$ROOT/work-pi"
IMG="$ROOT/celestite-os-rpi-arm64.img"
MNT="$WORK/mnt"
MIRROR="http://deb.debian.org/debian"
LOOP=""

if [ "$(id -u)" -ne 0 ]; then
    echo "Serve root: esegui con sudo." >&2
    exit 1
fi

cleanup() {
    set +e
    for m in dev/pts dev proc sys boot/firmware ""; do
        mountpoint -q "$MNT/$m" && umount "$MNT/$m"
    done
    [ -n "$LOOP" ] && losetup -d "$LOOP"
}
trap cleanup EXIT

rm -rf "$WORK" "$IMG" "$IMG.xz"
mkdir -p "$MNT"

# disco: 512 MB di avvio (FAT32) e il resto di sistema (ext4); si allarga al primo avvio
truncate -s 5G "$IMG"
parted -s "$IMG" mklabel msdos \
    mkpart primary fat32 4MiB 516MiB \
    mkpart primary ext4 516MiB 100%
LOOP=$(losetup --find --show --partscan "$IMG")
partprobe "$LOOP" 2>/dev/null || true
i=0
while [ ! -e "${LOOP}p1" ] && [ "$i" -lt 20 ]; do
    sleep 0.5
    i=$((i + 1))
done
mkfs.vfat -F32 -n FIRMWARE "${LOOP}p1"
mkfs.ext4 -F -L ROOT "${LOOP}p2"

mount "${LOOP}p2" "$MNT"
mkdir -p "$MNT/boot/firmware"
mount "${LOOP}p1" "$MNT/boot/firmware"

# sistema di base
if [ ! -x /usr/bin/qemu-aarch64-static ]; then
    echo "qemu-aarch64-static non trovato dopo l'installazione degli strumenti." >&2
    exit 1
fi

debootstrap --arch=arm64 --foreign --variant=minbase --include=ca-certificates \
    bookworm "$MNT" "$MIRROR"
cp /usr/bin/qemu-aarch64-static "$MNT/usr/bin/"
chroot "$MNT" /debootstrap/debootstrap --second-stage

# file di Celestite OS
cp -a "$ROOT/overlay/." "$MNT/"
python3 "$ROOT/tools/make_plymouth_assets.py" "$MNT/usr/share/plymouth/themes/celestite"
cp "$ROOT/chroot/celestite-setup.sh" "$MNT/tmp/celestite-setup.sh"
grep -v '^#' "$ROOT/packages/common.list" | grep -v '^$' > "$MNT/tmp/packages.txt"

cat > "$MNT/etc/apt/sources.list" <<'EOF'
deb http://deb.debian.org/debian bookworm main contrib non-free-firmware
deb http://deb.debian.org/debian bookworm-updates main contrib non-free-firmware
deb http://deb.debian.org/debian-security bookworm-security main contrib non-free-firmware
EOF
cp /etc/resolv.conf "$MNT/etc/resolv.conf"

mount -t proc proc "$MNT/proc"
mount -t sysfs sys "$MNT/sys"
mount --bind /dev "$MNT/dev"
mount --bind /dev/pts "$MNT/dev/pts"

# indicazioni per raspi-firmware, prima della sua installazione
cat > "$MNT/etc/default/raspi-firmware" <<'EOF'
ROOTPART=LABEL=ROOT
EOF

cat > "$MNT/etc/fstab" <<'EOF'
LABEL=ROOT      /               ext4  defaults,noatime  0 1
LABEL=FIRMWARE  /boot/firmware  vfat  defaults          0 2
EOF

cat > "$MNT/tmp/install.sh" <<'EOF'
set -e
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
apt-get update
apt-get install -y --no-install-recommends initramfs-tools
xargs -a /tmp/packages.txt apt-get install -y --no-install-recommends
apt-get -o Dpkg::Options::=--force-confold install -y --no-install-recommends \
    linux-image-arm64 raspi-firmware firmware-brcm80211 dosfstools e2fsprogs fdisk
sh /tmp/celestite-setup.sh
apt-get clean
rm -rf /var/lib/apt/lists/* /tmp/*.sh /tmp/packages.txt
EOF
chroot "$MNT" /bin/sh /tmp/install.sh

# primo avvio: allarga la partizione di sistema a tutta la scheda
cat > "$MNT/usr/local/sbin/celestite-growroot" <<'EOF'
#!/bin/sh
set -e
ROOTDEV=$(findmnt -n -o SOURCE /)
DISK="/dev/$(lsblk -no pkname "$ROOTDEV")"
PART=$(echo "$ROOTDEV" | grep -o '[0-9]*$')
printf ',+\n' | sfdisk --no-reread -N "$PART" "$DISK"
partx -u "$DISK" || true
resize2fs "$ROOTDEV"
touch /var/lib/celestite-grown
EOF
chmod +x "$MNT/usr/local/sbin/celestite-growroot"
cat > "$MNT/etc/systemd/system/celestite-growroot.service" <<'EOF'
[Unit]
Description=Allarga la partizione di sistema al primo avvio
ConditionPathExists=!/var/lib/celestite-grown
After=local-fs.target
Before=celestite-session.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/celestite-growroot

[Install]
WantedBy=multi-user.target
EOF
chroot "$MNT" systemctl enable celestite-growroot.service

# avvio del Raspberry
echo "console=tty1 root=LABEL=ROOT rootfstype=ext4 fsck.repair=yes rootwait quiet splash plymouth.ignore-serial-consoles" \
    > "$MNT/boot/firmware/cmdline.txt"
cat >> "$MNT/boot/firmware/config.txt" <<'EOF'

# Celestite OS
dtoverlay=vc4-kms-v3d
max_framebuffers=2
disable_splash=1
EOF

rm -f "$MNT/usr/bin/qemu-aarch64-static"
sync
cleanup
trap - EXIT
LOOP=""

xz -T0 -6 "$IMG"
echo "Fatto: $IMG.xz"
