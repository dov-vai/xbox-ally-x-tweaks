# More GPU memory for AI models

Lets the GPU borrow up to 13 GiB of normal RAM, so larger AI models fit. Meant for tools like KoboldCpp and ComfyUI. You don't need it for gaming.

## Why

The Ally X has 24 GB of memory shared by the CPU and GPU. Part of it is reserved for the GPU in the BIOS, and Linux gets the rest. The GPU can also borrow from Linux's share. That borrowed part is called GTT, and the kernel limits how big it can get.

AMD's ROCm uses GTT rather than the reserved part on this chip, so the limit decides how big a model fits.

## Install

```bash
sudo ./install.sh
```

Or choose your own size in GiB:

```bash
sudo ./install.sh 10
```

It rebuilds the boot image, so **reboot** afterwards. Then check the limit, in bytes:

```bash
cat /sys/class/drm/card*/device/mem_info_gtt_total
```

13 GiB shows as `13958643712`.

## Choosing a size

13 GiB was picked for 8 GB reserved in the BIOS, which leaves Linux about 15 GiB.

- **It's a limit, not a reservation.** Nothing is taken until a program uses it.
- **Leave room for everything else.** If a model fills all 13 GiB, only about 2 GiB is left and the system may start swapping. The installer refuses sizes that would leave less than that.
- **Reserving less in the BIOS can help more.** That gives Linux more RAM, which ROCm can then use through GTT. You can raise the limit afterwards, for example to 18 with about 22 GiB available.
- **ComfyUI may keep a second copy of the model in RAM** on this GPU, so leave extra room for it ([ComfyUI #14274](https://github.com/Comfy-Org/ComfyUI/issues/14274)).

## Uninstall

```bash
sudo ./install.sh --uninstall
```

Then reboot.

## How it works

It writes `/etc/modprobe.d/ttm-gtt.conf`, which sets `pages_limit` and `page_pool_size` for `ttm`, the kernel's GPU memory manager. Both are counted in 4 KiB pages: 13 GiB is 3407872.
