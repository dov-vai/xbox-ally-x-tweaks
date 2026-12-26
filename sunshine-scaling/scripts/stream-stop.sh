#!/usr/bin/env bash
# Restores the handheld default scale (2). Called by Sunshine's undo, by the
# scale watcher on client disconnect, and at Sunshine startup (login).
set -uo pipefail
kscreen-doctor "output.eDP-1.scale.2"
