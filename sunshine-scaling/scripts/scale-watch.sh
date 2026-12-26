#!/usr/bin/env bash
# Follows Sunshine's journal: scale 1 while a client is connected, scale 2
# when it disconnects (covers Moonlight disconnects without "Quit app",
# where Sunshine never runs the undo command).
set -uo pipefail
DIR="$(dirname "$(readlink -f "$0")")"
journalctl --user -f -n0 -o cat -u app-dev.lizardbyte.app.Sunshine.service | while read -r line; do
    case "$line" in
        *"CLIENT DISCONNECTED"*) "$DIR/stream-stop.sh" ;;
        *"CLIENT CONNECTED"*)    kscreen-doctor "output.eDP-1.scale.1" ;;
    esac
done
