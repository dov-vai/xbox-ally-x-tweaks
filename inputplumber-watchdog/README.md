# InputPlumber watchdog

Brings the controller back when it stops working after switching between Gaming Mode and Desktop Mode.

This is a workaround for an InputPlumber bug ([#859](https://github.com/ShadowBlip/InputPlumber/issues/859)), seen on version 0.86.1. Once a fixed version is out, you can uninstall it.

## Do you have this bug?

The controller is dead but touch still works, and this prints a line:

```bash
journalctl -b -u inputplumber | grep "Error polling target device"
```

## Install

```bash
sudo ./install.sh
```

It starts right away and on every boot.

To see when it has stepped in:

```bash
journalctl -u inputplumber-watchdog
```

## Uninstall

```bash
sudo ./uninstall.sh
```

## How it works

InputPlumber's virtual gamepad dies, but InputPlumber itself keeps running, so systemd's automatic restart doesn't notice. The watchdog follows InputPlumber's log and restarts the service about 2 seconds after that error appears.

The controller disconnects briefly during the restart. A game that is already running may need a relaunch to pick it up again.

The installer also sets `Restart=on-failure` for InputPlumber, in case it ever really crashes.
