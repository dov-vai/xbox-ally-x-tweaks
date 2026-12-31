#!/bin/bash
# Usage: ./uninstall.sh (asks for sudo when it needs it)
set -euo pipefail

[[ $EUID -ne 0 ]] || { echo "Run without sudo: $0" >&2; exit 1; }

sudo rm -rf "$HOME/homebrew/plugins/vibration"
sudo rm -rf "$HOME/homebrew/settings/vibration" "$HOME/homebrew/data/vibration" "$HOME/homebrew/logs/vibration"
sudo systemctl restart plugin_loader.service
echo "Removed. The strength goes back to full after a reboot."
