#!/bin/bash
# Usage: ./uninstall.sh (asks for sudo when it needs it)
set -euo pipefail

[[ $EUID -ne 0 ]] || { echo "Run without sudo: $0" >&2; exit 1; }

sudo rm -rf "$HOME/homebrew/plugins/release-updater"
rm -rf "$HOME/homebrew/settings/release-updater" "$HOME/homebrew/data/release-updater"
sudo systemctl restart plugin_loader.service
echo "Removed. The themes and plugins it updated stay installed."
