#!/usr/bin/env bash
# Usage: ./install.sh | --uninstall
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
app=net.retrodeck.retrodeck
eden=$HOME/Applications/Eden.AppImage
launcher=$HOME/Applications/eden-retrodeck.sh
retrodeck_conf=$HOME/.var/app/$app/config/retrodeck/retrodeck.json

die() { echo "error: $*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || die "run this as your normal user, not root"
[ -r "$retrodeck_conf" ] || die "RetroDECK's settings weren't found. Start RetroDECK once first."
rd_home=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["paths"]["rd_home_path"])' "$retrodeck_conf")
systems=$rd_home/ES-DE/custom_systems/es_systems.xml

render_systems() {
  local text
  text=$(<"$here/es_systems.xml")
  printf '%s\n' "${text//@LAUNCHER@/"$launcher"}"
}

is_ours() { cmp -s <(render_systems) "$systems"; }

install_eden() {
  [ -x "$eden" ] || die "put the Eden AppImage at $eden and make it executable"
  if [ -e "$systems" ] && ! is_ours; then
    echo "You already have custom systems in $systems" >&2
    echo "Add this <system> block to it yourself, then run this again to check it:" >&2
    render_systems | sed -n '/<system>/,/<\/system>/p' >&2
    grep -qF "$launcher" "$systems" || exit 1
    echo "The launcher is already in there, continuing." >&2
  else
    mkdir -p "$(dirname "$systems")"
    render_systems > "$systems"
  fi
  install -m 755 "$here/eden-retrodeck.sh" "$launcher"
  # Lets RetroDECK start programs outside its sandbox.
  flatpak override --user --talk-name=org.freedesktop.Flatpak "$app"
  echo "Installed. Restart RetroDECK, then start a Switch game."
}

uninstall_eden() {
  if is_ours; then
    rm -f "$systems"
  elif [ -e "$systems" ]; then
    echo "note: $systems has your own changes, so remove the switch system there yourself" >&2
  fi
  rm -f "$launcher"
  echo "Removed. Eden, its data and your games were not touched."
  echo "RetroDECK can still start programs outside its sandbox. To take that away:"
  echo "  flatpak override --user --no-talk-name=org.freedesktop.Flatpak $app"
}

case "${1:-}" in
  "") install_eden ;;
  --uninstall) uninstall_eden ;;
  *) sed -n '2p' "$0" | cut -c3-; exit 1 ;;
esac
