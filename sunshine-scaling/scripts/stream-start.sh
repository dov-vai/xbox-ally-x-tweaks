#!/usr/bin/env bash
# Sunshine: runs when a client CONNECTS (new session).
# Switches the Ally X panel (eDP-1) to scale 1 so the remote desktop is a real
# 1920x1080 workspace. stream-stop.sh always restores scale 2.
set -uo pipefail
kscreen-doctor "output.eDP-1.scale.1"
# Let KWin finish reconfiguring the output before capture starts
sleep 1.5
