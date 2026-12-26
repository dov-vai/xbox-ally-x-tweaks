#!/bin/bash
# Run by RetroDECK (inside its sandbox) to start Eden on the host.
# Gaming Mode needs two things that host programs don't get by default:
#  1. DISPLAY, or Eden opens on Steam's hidden display.
#  2. RetroDECK's Steam AppId, or gamescope never shows Eden's window
#     (sound but black screen). Steam's "reaper" wrapper carries that marker.
EDEN="${EDEN_BIN:-$HOME/Applications/Eden.AppImage}"
REAPER="$HOME/.local/share/Steam/steamrt64/reaper"
args=(--host --watch-bus --env=DISABLE_AUTO_UPDATES=1)
for v in DISPLAY SDL_GAMECONTROLLER_IGNORE_DEVICES SDL_GAMECONTROLLER_ALLOW_STEAM_VIRTUAL_GAMEPAD SteamVirtualGamepadInfo; do
    [ -n "${!v}" ] && args+=("--env=$v=${!v}")
done
cmd=("$EDEN")
appid=$(flatpak-spawn --host pgrep -af 'reaper SteamLaunch AppId=[0-9]+ .*net\.retrodeck' | grep -oE 'AppId=[0-9]+' | tail -1)
if [ -n "$appid" ] && [ -x "$REAPER" ]; then
    cmd=("$REAPER" SteamLaunch "$appid" -- "$EDEN")
fi
echo "$(date '+%F %T') desktop=$XDG_CURRENT_DESKTOP DISPLAY=$DISPLAY ${appid:-no-appid} args: $*" >> "$HOME/Applications/eden-retrodeck.log"
exec flatpak-spawn "${args[@]}" "${cmd[@]}" "$@"
