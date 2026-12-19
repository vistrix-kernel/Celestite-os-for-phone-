#!/bin/sh
# Configurazione di Celestite OS dentro il sistema in costruzione.
# Usato sia dall'ISO per PC (come hook di live-build) sia dall'immagine Raspberry.
set -e

# Utente della sessione grafica (password "celestite" per la console e sudo)
groups=""
for g in audio video input render netdev plugdev sudo cdrom dialout; do
    if getent group "$g" >/dev/null 2>&1; then
        groups="$groups,$g"
    fi
done
if ! getent passwd celestite >/dev/null 2>&1; then
    useradd -m -s /bin/bash -G "${groups#,}" celestite
fi
echo "celestite:celestite" | chpasswd

# Permessi dei file copiati dall'overlay
chmod 0755 /usr/local/bin/celestite-shell /usr/local/lib/celestite/helper.py
chmod 0755 /usr/local/bin/celestite-install-deb
chmod 0440 /etc/sudoers.d/celestite

# Lingua, fuso orario, tastiera
if [ -f /etc/locale.gen ]; then
    sed -i 's/^# *it_IT.UTF-8/it_IT.UTF-8/' /etc/locale.gen
    locale-gen || true
fi
echo "LANG=it_IT.UTF-8" > /etc/default/locale
ln -sf /usr/share/zoneinfo/Europe/Rome /etc/localtime
echo "Europe/Rome" > /etc/timezone
mkdir -p /etc/default
cat > /etc/default/keyboard <<'EOF'
XKBMODEL="pc105"
XKBLAYOUT="it"
XKBVARIANT=""
XKBOPTIONS=""
EOF

# Identità del sistema
rm -f /etc/os-release
cat > /usr/lib/os-release <<'EOF'
PRETTY_NAME="Celestite OS 0.2 (build 8859)"
NAME="Celestite OS"
VERSION_ID="0.2"
VERSION="0.2 (build 8859)"
ID=celestite
ID_LIKE=debian
HOME_URL="https://vistrix.example/"
EOF
ln -s ../usr/lib/os-release /etc/os-release
echo "Celestite OS 0.2 (build 8859) by Vistrix" > /etc/issue
echo "celestite" > /etc/hostname

# Sessione grafica all'avvio
systemctl enable celestite-session.service
systemctl enable NetworkManager.service
systemctl enable bluetooth.service
systemctl set-default graphical.target

# Splash di avvio
plymouth-set-default-theme celestite
update-initramfs -u -k all
