#!/usr/bin/env bash
# Usage: sudo ./install.sh [GiB] | --uninstall
#   GiB   how much RAM the GPU may borrow (default: 13)
set -euo pipefail

conf=/etc/modprobe.d/ttm-gtt.conf
min_left=2 # GiB of RAM that must stay out of the GPU's reach

die() { echo "error: $*" >&2; exit 1; }

# The graphics driver loads from the boot image, so its settings have to be in there too.
rebuild_boot_image() {
  if command -v limine-mkinitcpio >/dev/null; then
    limine-mkinitcpio
  elif command -v mkinitcpio >/dev/null; then
    mkinitcpio -P
  else
    echo "note: mkinitcpio not found, rebuild your initramfs yourself" >&2
  fi
}

install_limit() {
  local gib=$1 total pages
  [[ "$gib" =~ ^[1-9][0-9]{0,2}$ ]] || die "the size must be a whole number of GiB, like 13"
  total=$(awk '/^MemTotal:/ { print int($2 / 1048576) }' /proc/meminfo)
  ((gib <= total - min_left)) || die "Linux has about $total GiB of RAM, so use $((total - min_left)) GiB or less"
  pages=$((gib * 1024 * 1024 * 1024 / $(getconf PAGESIZE)))
  echo "options ttm pages_limit=$pages page_pool_size=$pages" > "$conf"
  rebuild_boot_image
  echo "The GPU may borrow up to $gib GiB of RAM after a reboot."
}

uninstall_limit() {
  [ -e "$conf" ] || die "not installed"
  rm -f "$conf"
  rebuild_boot_image
  echo "Removed. The default limit is back after a reboot."
}

case "${1:-}" in
  -h | --help) sed -n '2,3p' "$0" | cut -c3-; exit ;;
esac
[ "$(id -u)" -eq 0 ] || die "run this with sudo"
case "${1:-}" in
  --uninstall) uninstall_limit ;;
  *) install_limit "${1:-13}" ;;
esac
