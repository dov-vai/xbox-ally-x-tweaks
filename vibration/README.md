# Vibration

A small [Decky Loader](https://decky.xyz) plugin that sets how strongly the grips vibrate. By default they run at full strength, and SteamOS has no setting for it.

- A slider for the strength, for both sides together or left and right separately
- Buttons to test the grips and, on the Xbox Ally models, the triggers

The strength is put back after a reboot or sleep.

## Install

Needs Decky Loader, InputPlumber and Node.js.

```bash
./install.sh
```

This restarts Decky Loader.

## Good to know

- The motors in the triggers can be tested but not adjusted, because the controller driver has no setting for them. Their test always runs at full power.
- 100% is the highest value the driver accepts (64), which is lower than the strength after a reboot without this plugin (100).
- Don't use it together with another vibration plugin, as they would overwrite each other.

## Uninstall

```bash
./uninstall.sh
```

## How it works

It writes to the driver's `vibration_intensity` setting. The grip test goes through InputPlumber at full power, like a strong rumble in a game, so what you feel is what the slider does.
