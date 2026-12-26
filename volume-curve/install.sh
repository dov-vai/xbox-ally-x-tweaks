#!/usr/bin/env bash
# Usage: ./install.sh [--kde-step] | --uninstall
#   --kde-step   also set the Plasma volume keys to 2% steps
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
default_set=/usr/share/alsa-card-profile/mixer/profile-sets/default.conf
profile=$config/alsa-card-profile/mixer/profile-sets/ally-windows-curve.conf
rule=$config/wireplumber/wireplumber.conf.d/51-ally-volume-curve.conf
sink=alsa_output.pci-0000_64_00.6.analog-stereo

die() { echo "error: $*" >&2; exit 1; }

# Current slider position in percent; empty if the sink isn't there.
slider() {
  LC_ALL=C pactl get-sink-volume "$sink" 2>/dev/null | grep -oE '[0-9]+%' | head -n1 | tr -d % || true
}

# Slider position with the same loudness on the other curve: p^exponent.
convert() {
  LC_ALL=C awk -v p="$1" -v e="$2" 'BEGIN { printf "%d", 100 * (p / 100) ^ e + 0.5 }'
}

restart_wireplumber() {
  systemctl --user restart wireplumber
  for _ in {1..20}; do
    [ -n "$(slider)" ] && return
    sleep 0.5
  done
  echo "warning: the built-in speakers haven't come back yet" >&2
}

install_curve() {
  grep -qs RC73XA /sys/class/dmi/id/board_name || die "this is only for the Xbox Ally X (RC73XA)"
  [ -r "$default_set" ] || die "$default_set not found (is alsa-card-profiles installed?)"

  local old=""
  # The new curve is louder at the same percentage, so lower the slider first.
  if [ ! -e "$rule" ]; then
    old=$(slider)
    [ -n "$old" ] || die "built-in speakers not found, so their volume can't be lowered safely"
    pactl set-sink-volume "$sink" "$(convert "$old" 1.738)%"
    sleep 2 # let WirePlumber save the new volume
  fi

  mkdir -p "$(dirname "$profile")" "$(dirname "$rule")"
  cat "$default_set" "$here/decibel-fix.conf" > "$profile"
  cp "$here/51-ally-volume-curve.conf" "$rule"
  restart_wireplumber
  echo "Installed. Volume: ${old:+$old% -> }$(slider)%"
}

uninstall_curve() {
  [ -e "$rule" ] || [ -e "$profile" ] || die "not installed"
  local old
  old=$(slider)
  rm -f "$rule" "$profile"
  restart_wireplumber
  # The stock curve is quieter, so raise the slider to keep the loudness.
  if [ -n "$old" ]; then
    pactl set-sink-volume "$sink" "$(convert "$old" 0.5753)%"
  fi
  echo "Removed. Volume: ${old:+$old% -> }$(slider)%"
}

[ "$(id -u)" -ne 0 ] || die "run this as your normal user, not root"

case "${1:-}" in
  "") install_curve ;;
  --kde-step)
    install_curve
    kwriteconfig6 --notify --file plasmaparc --group General --key VolumeStep 2
    echo "Plasma volume step set to 2%"
    ;;
  --uninstall) uninstall_curve ;;
  *) sed -n '2,3p' "$0" | cut -c3-; exit 1 ;;
esac
