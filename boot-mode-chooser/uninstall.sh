#!/bin/bash
# Usage: sudo ./uninstall.sh
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo $0" >&2; exit 1; }

systemctl disable boot-mode-chooser.service 2>/dev/null || true
rm -f /etc/systemd/system/boot-mode-chooser.service /etc/pam.d/boot-mode-chooser
rm -rf /usr/local/lib/boot-mode-chooser
systemctl daemon-reload
echo "Removed. The next boot goes straight to the session CachyOS has configured."
