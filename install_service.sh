#!/usr/bin/env bash
# Installiert den ampel.service in systemd und startet ihn.
# Aufruf: sudo bash install_service.sh
set -euo pipefail

SRC="/home/pi/synlux_BR3/ampel.service"
DST="/etc/systemd/system/ampel.service"

if [[ $EUID -ne 0 ]]; then
    echo "Bitte mit sudo aufrufen: sudo bash install_service.sh" >&2
    exit 1
fi

echo ">>> Stoppe ggf. laufende ampel_server.py-Instanzen (nicht-systemd)…"
# Nur Prozesse abschießen, die NICHT vom Service kommen
pkill -INT -f "python3.*ampel_server.py" 2>/dev/null || true
sleep 1

echo ">>> Kopiere Unit-Datei nach $DST"
install -m 0644 "$SRC" "$DST"

echo ">>> daemon-reload"
systemctl daemon-reload

echo ">>> enable + start ampel.service"
systemctl enable ampel.service
systemctl restart ampel.service

sleep 1
echo
echo ">>> Status:"
systemctl --no-pager --full status ampel.service | head -20

echo
echo ">>> Fertig. Erreichbar unter http://$(hostname -I | awk '{print $1}'):8080/"
echo ">>> Logs live verfolgen:  journalctl -u ampel -f"
echo ">>> Service stoppen:      sudo systemctl stop ampel"
echo ">>> Autostart deaktiv:    sudo systemctl disable ampel"
