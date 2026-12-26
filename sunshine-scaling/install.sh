#!/usr/bin/env bash
# Usage: ./install.sh | --uninstall
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
conf=$HOME/.config/sunshine/sunshine.conf
scripts=$HOME/.config/sunshine/scripts
units=$HOME/.config/systemd/user
sunshine=app-dev.lizardbyte.app.Sunshine.service
prep="global_prep_cmd = [{\"do\":\"$scripts/stream-start.sh\",\"undo\":\"$scripts/stream-stop.sh\",\"elevated\":\"false\"}]"

die() { echo "error: $*" >&2; exit 1; }

# Add a setting only if it isn't set yet; never replace someone's own value.
add_setting() {
  local key=${1%% =*}
  grep -qxF -- "$1" "$conf" && return
  if grep -qE "^[[:space:]]*$key[[:space:]]*=" "$conf"; then
    echo "note: $key is already set in $conf, left as is. This tweak uses:" >&2
    echo "  $1" >&2
  else
    [ -z "$(tail -c1 "$conf")" ] || echo >> "$conf"
    echo "$1" >> "$conf"
  fi
}

install_scaling() {
  command -v sunshine >/dev/null || die "Sunshine isn't installed"
  command -v kscreen-doctor >/dev/null || die "kscreen-doctor not found (KDE Plasma is required)"

  mkdir -p "$scripts" "$units/$sunshine.d"
  install -m 755 "$here"/scripts/*.sh "$scripts/"
  install -m 644 "$here/systemd/sunshine-scale-watch.service" "$units/"
  install -m 644 "$here"/systemd/{desktop-only,restore-scale}.conf "$units/$sunshine.d/"

  touch "$conf"
  add_setting "$prep"
  add_setting "capture = kwin"
  add_setting "encoder = vaapi"

  systemctl --user daemon-reload
  systemctl --user enable sunshine-scale-watch.service
  echo "Installed. To apply it, restart Sunshine (this ends any active stream):"
  echo "  systemctl --user restart $sunshine"
}

uninstall_scaling() {
  systemctl --user disable --now sunshine-scale-watch.service 2>/dev/null || true
  rm -f "$units/sunshine-scale-watch.service" "$units/$sunshine.d"/{desktop-only,restore-scale}.conf
  rm -f "$scripts"/{stream-start,stream-stop,scale-watch}.sh
  rmdir --ignore-fail-on-non-empty "$units/$sunshine.d" "$scripts" 2>/dev/null || true
  if [ -f "$conf" ]; then
    local rest
    rest=$(grep -vxF -- "$prep" "$conf" || true)
    printf '%s\n' "$rest" > "$conf"
  fi
  systemctl --user daemon-reload
  echo "Removed. The capture and encoder settings in $conf were kept."
  echo "Restart Sunshine to finish: systemctl --user restart $sunshine"
}

[ "$(id -u)" -ne 0 ] || die "run this as your normal user, not root"

case "${1:-}" in
  "") install_scaling ;;
  --uninstall) uninstall_scaling ;;
  *) sed -n '2p' "$0" | cut -c3-; exit 1 ;;
esac
