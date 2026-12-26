#!/bin/bash
# Runs as root after the chooser exits. The choice file is user-writable, so it
# is only ever compared, never used as a value. Anything else means gaming mode.
choice_file="${1:-/run/boot-mode-chooser/choice}"
set_session="${2:-/usr/lib/steamos/steam-set-session}"

choice="$(head -c 16 "$choice_file" 2>/dev/null)"
if [[ "$choice" == "desktop" ]]; then
    exec "$set_session" plasma.desktop
fi
exec "$set_session" gamescope-session.desktop
