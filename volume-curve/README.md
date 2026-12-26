# Windows-like volume curve

On Linux the Xbox Ally X is nearly silent for the first 20% of the volume slider, then gets loud quickly. Windows is much gentler: 30% there is about as loud as 50% on Linux. This makes the Linux slider follow the Windows curve.

| Slider | Windows | Linux stock | With this tweak |
|---|---|---|---|
| 2% | -58.2 dB | -102 dB | -58.7 dB |
| 10% | -34.8 dB | -60 dB | -34.5 dB |
| 20% | -24.4 dB | -42 dB | -24.2 dB |
| 30% | -18.2 dB | -31 dB | -18.0 dB |
| 50% | -10.5 dB | -18 dB | -10.7 dB |
| 100% | 0 dB | 0 dB | 0 dB |

Windows was read through its endpoint volume API, and the tweak from the ALSA mixer. Linux stock is PipeWire's cubic formula. None of these are acoustic measurements.

## Install

```bash
./install.sh
```

Add `--kde-step` to also set the Plasma volume keys to 2% steps, like Windows.

Run it as your normal user. WirePlumber restarts, so sound cuts out briefly. The new curve is louder at the same percentage, so the installer lowers the slider to keep the loudness about the same.

## Uninstall

```bash
./install.sh --uninstall
```

If you used `--kde-step`, set the Plasma step back in the volume settings (the default is 5%).

## How it works

PipeWire maps the slider to `60*log10(p)` dB, while Windows measures close to `34.5*log10(p)`. A `DecibelFix` tells PipeWire that the codec's -65.25 to 0 dB `Master` range is 60/34.52 times wider than it is, which turns one curve into the other. No audio processing is added.

It installs two files under `~/.config`:

- `alsa-card-profile/mixer/profile-sets/ally-windows-curve.conf`: your distro's default profile set plus [decibel-fix.conf](decibel-fix.conf)
- `wireplumber/wireplumber.conf.d/51-ally-volume-curve.conf`: applies it to the built-in audio only

## Notes

- `pactl` shows inflated dB values for this output. Read the real level with `amixer -c1 sget Master` (the card number may differ).
- The headphone jack is on the same codec, so its curve probably changes too. Start low.
- Bluetooth and HDMI are not affected.
- Tested on CachyOS with PipeWire 1.6.12 and WirePlumber 0.5.21.
