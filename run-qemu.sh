#!/bin/sh
# Prova l'ISO di Celestite OS in una macchina virtuale QEMU (nessuna chiavetta USB necessaria).
# Uso: tools/run-qemu.sh [percorso-iso]
ISO="${1:-celestite-os-build8859-amd64.iso}"
[ -f "$ISO" ] || { echo "ISO non trovata: $ISO" >&2; exit 1; }

ACCEL=""
[ -w /dev/kvm ] && ACCEL="-enable-kvm -cpu host"

# shellcheck disable=SC2086
exec qemu-system-x86_64 \
    -m 3G -smp 2 $ACCEL \
    -cdrom "$ISO" -boot d \
    -device virtio-vga \
    -device qemu-xhci -device usb-tablet \
    -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
    -display gtk
