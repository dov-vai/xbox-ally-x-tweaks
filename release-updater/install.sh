#!/bin/bash
# Usage: ./install.sh (asks for sudo when it needs it)
set -euo pipefail

[[ $EUID -ne 0 ]] || { echo "Run without sudo: $0" >&2; exit 1; }
cd "$(dirname "${BASH_SOURCE[0]}")"
plugins="$HOME/homebrew/plugins"
target="$plugins/release-updater"

[[ -d "$plugins" ]] || { echo "Decky Loader isn't installed." >&2; exit 1; }
command -v npm >/dev/null || { echo "Node.js is needed to build the plugin." >&2; exit 1; }

npm ci --no-audit --no-fund
npm run build

sudo rm -rf "$target"
sudo install -Dm644 -t "$target" main.py plugin.json package.json
sudo install -Dm644 -t "$target/dist" dist/index.js
sudo install -Dm644 -t "$target/py_modules/release_updater" py_modules/release_updater/*.py
sudo systemctl restart plugin_loader.service
echo "Installed. Open Release Updater in the Quick Access Menu."
echo "To remove it: $PWD/uninstall.sh"
