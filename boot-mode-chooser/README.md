# Boot mode chooser

Shows a fullscreen screen at boot where you pick **Gaming Mode** (Steam) or **Desktop Mode** (KDE Plasma) before logging in. If you don't choose, Gaming Mode starts after 5 seconds.

Works with touch, the D-pad or left stick plus A, and a keyboard (arrow keys and Enter). Moving the highlight gives you 15 seconds to decide.

## Requirements

- CachyOS Handheld Edition, or a similar Arch-based setup with `/usr/lib/steamos/steam-set-session`
- Plasma Login Manager (`plasmalogin`) with autologin. The service is ordered before `plasmalogin`, so SDDM would need a change to `boot-mode-chooser.service`

The installer adds any missing packages: `cage`, `python-pyqt6`, `qt6-declarative`, `qt6-svg` and `python-evdev`.

## Install

```bash
sudo ./install.sh
```

It appears on the next full boot.

To preview it in a window first, once the packages are installed:

```bash
python3 chooser.py --windowed
```

## Uninstall

```bash
sudo ./uninstall.sh
```

## How it works

`boot-mode-chooser.service` runs before the login manager and opens `chooser.py` in Cage, a one-app Wayland compositor. `apply-choice.sh` then sets the autologin session with `steam-set-session`.

If the chooser crashes, or is still open after 60 seconds, Gaming Mode is selected and login continues.

To change the 5-second timeout, add `--timeout <seconds>` to the `ExecStart` line in `boot-mode-chooser.service` and install again. Keep it well under the 60-second limit.

## Icons

The icons in `icons/` are adapted from KDE's [Breeze icons](https://invent.kde.org/frameworks/breeze-icons) and stay under the LGPL, not this repo's MIT license.
