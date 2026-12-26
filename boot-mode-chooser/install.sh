#!/bin/bash
# Usage: sudo ./install.sh
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo $0" >&2; exit 1; }
target_user="${SUDO_USER:-}"
[[ -n "$target_user" && "$target_user" != root ]] || { echo "Run through sudo from your own account." >&2; exit 1; }
source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
lib_dir=/usr/local/lib/boot-mode-chooser

# Only add what is missing. "pacman -S --needed" would also upgrade outdated packages.
missing=()
for package in cage python-pyqt6 qt6-declarative qt6-svg python-evdev; do
    pacman -Q "$package" &>/dev/null || missing+=("$package")
done
if ((${#missing[@]})); then
    pacman -S --needed "${missing[@]}"
fi

install -d "$lib_dir"
install -m 644 "$source_dir/chooser.py" "$source_dir/chooser.qml" "$lib_dir/"
install -m 755 "$source_dir/apply-choice.sh" "$lib_dir/"
install -d "$lib_dir/icons"
install -m 644 "$source_dir"/icons/*.svg "$lib_dir/icons/"
install -m 644 "$source_dir/boot-mode-chooser.pam" /etc/pam.d/boot-mode-chooser
sed "s/@USER@/$target_user/" "$source_dir/boot-mode-chooser.service" \
    > /etc/systemd/system/boot-mode-chooser.service
chmod 644 /etc/systemd/system/boot-mode-chooser.service

systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/boot-mode-chooser.service
systemctl enable boot-mode-chooser.service
echo "Installed. It will appear on the next full power-on or reboot."
echo "To remove it: sudo $source_dir/uninstall.sh"
