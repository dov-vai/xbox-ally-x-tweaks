# Sunshine scaling

The Ally X desktop runs at 200% scale, which leaves very little room when you stream it to a bigger screen. This switches the built-in display to 100% while a Moonlight client is connected and back to 200% afterwards.

It also handles the cases Sunshine misses:

- **Disconnecting without "Quit app":** Sunshine doesn't run its undo command then, so a small service watches its log and restores the scale.
- **Shutting down mid-stream:** the scale is restored when Sunshine starts at the next login.

Sunshine is also skipped in Gaming Mode, so it only runs on the desktop.

## Requirements

- KDE Plasma on Wayland
- Sunshine installed as the `app-dev.lizardbyte.app.Sunshine.service` user service

## Install

```bash
./install.sh
systemctl --user restart app-dev.lizardbyte.app.Sunshine.service
```

Run it as your normal user. Restarting Sunshine ends any active stream.

## Sunshine settings

The installer adds these to `~/.config/sunshine/sunshine.conf`. If you already have your own value for one, it's left alone and you get a note.

| Setting | Why |
|---|---|
| `global_prep_cmd` | Runs the scaling scripts when a stream starts and ends |
| `capture = kwin` | The automatic choice (`kms`) made the screen flicker or go black |
| `encoder = vaapi` | The Vulkan encoder gave a black picture on the client |

## Different scale or display

The scripts use `eDP-1` with scale 1 and 2. To change that, edit the `kscreen-doctor` lines in `scripts/` before installing.

## Uninstall

```bash
./install.sh --uninstall
```

The `capture` and `encoder` settings are kept.
