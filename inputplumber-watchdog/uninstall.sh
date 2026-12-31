#!/bin/bash
# Usage: sudo ./uninstall.sh
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo $0" >&2; exit 1; }

drop_in=/etc/systemd/system/inputplumber.service.d
systemctl disable --now inputplumber-watchdog.service 2>/dev/null || true
rm -f /usr/local/bin/inputplumber-watchdog /etc/systemd/system/inputplumber-watchdog.service "$drop_in/restart.conf"
[[ ! -d "$drop_in" ]] || rmdir --ignore-fail-on-non-empty "$drop_in"
systemctl daemon-reload
echo "Removed."
