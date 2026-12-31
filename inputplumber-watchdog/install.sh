#!/bin/bash
# Usage: sudo ./install.sh
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo $0" >&2; exit 1; }
source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

systemctl cat inputplumber.service &>/dev/null || { echo "InputPlumber isn't installed." >&2; exit 1; }

install -Dm755 "$source_dir/inputplumber-watchdog" /usr/local/bin/inputplumber-watchdog
install -Dm644 "$source_dir/inputplumber-watchdog.service" /etc/systemd/system/inputplumber-watchdog.service
install -Dm644 "$source_dir/restart.conf" /etc/systemd/system/inputplumber.service.d/restart.conf

systemctl daemon-reload
systemctl enable inputplumber-watchdog.service
systemctl restart inputplumber-watchdog.service
echo "Installed and running."
echo "To remove it: sudo $source_dir/uninstall.sh"
