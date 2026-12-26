# Eden in RetroDECK

Runs the [Eden](https://git.eden-emu.dev/eden-emu/eden) Switch emulator from RetroDECK, including in Gaming Mode, and sets up the controller.

Eden isn't bundled with RetroDECK, so it has to run outside RetroDECK's sandbox. In Gaming Mode that gives you sound but a black screen. The launcher here fixes that.

## Before you start

1. Start RetroDECK once, so its folders exist.
2. Put the Eden AppImage at `~/Applications/Eden.AppImage` and make it executable:
   ```bash
   chmod +x ~/Applications/Eden.AppImage
   ```
3. Open Eden once, then add the keys and firmware dumped from your own Switch. They go into Eden itself, not RetroDECK's BIOS folder.

## Install

```bash
./install.sh
```

Restart RetroDECK. Switch shows up once there are games in RetroDECK's `roms/switch` folder.

If you already have your own `es_systems.xml`, the installer leaves it alone and prints the block to add.

## Controller

Eden doesn't pick up a controller by itself: player 1 starts on the keyboard. Close Eden, then run:

```bash
./setup-controls.py
```

This sets player 1 to Steam's virtual gamepad and keeps a backup of Eden's settings. The two controls to know:

| Buttons | Action |
|---|---|
| LB + RB + View | Close Eden and go back to RetroDECK |
| Right face button (B) | Switch A. Buttons are mapped by position, not by letter |

**If you'd rather do it by hand**, start Eden from desktop mode with the virtual gamepad visible:

```bash
SDL_GAMECONTROLLER_ALLOW_STEAM_VIRTUAL_GAMEPAD=1 ~/Applications/Eden.AppImage
```

Then pick **Steam Virtual Gamepad** as the input device for player 1.

- **It doesn't react to buttons in desktop mode.** That's normal, because Steam uses the controls as a mouse and keyboard there. It works in Gaming Mode.
- **Don't pick the controller that does react.** That's the real one, which Gaming Mode hides from games.
- **Change the exit shortcut too.** The default, Home + Minus, uses the Xbox button, which opens Steam's menu.

## Good to know

- **Game updates:** install them in Eden with **File > Install Files to NAND**, and keep them out of `roms/switch`.
- **Saves** are in `~/.local/share/eden`, not in RetroDECK's folder, so back that up too.
- **Updating Eden:** replace the AppImage, keeping the same name. Eden's own update check is off when started from RetroDECK, because its pop-up crashed.
- **Leaving a game:** avoid Steam's "Exit game", which closes RetroDECK as well.

## How it works

- **Display:** programs started outside the sandbox don't know which screen Gaming Mode uses for games. `eden-retrodeck.sh` passes `DISPLAY` along.
- **Steam ID:** Gaming Mode only shows windows that belong to the running game. The launcher starts Eden through Steam's `reaper` with RetroDECK's ID, so it counts as the same game.

If Eden is still black, look in `~/Applications/eden-retrodeck.log`. `no-appid` means RetroDECK wasn't started from Steam, or its ID wasn't found.

## Uninstall

```bash
./install.sh --uninstall
```

Eden, its settings and your games are kept.
