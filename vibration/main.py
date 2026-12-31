import asyncio
import glob
import json
import os
import subprocess
import time

import decky

DRIVER = "/sys/bus/hid/drivers/asus_rog_ally"
SETTING = f"{DRIVER}/*/vibration_intensity"
DRIVER_MAX = 64  # the driver rejects anything higher
CONFIG = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")
CHECK_SECONDS = 3
TEST_SECONDS = 0.5
BOARD = "/sys/class/dmi/id/board_name"
BOARDS_WITH_TRIGGER_MOTORS = ("RC73XA", "RC74XA")


def path():
    found = glob.glob(SETTING)
    if not found:
        raise FileNotFoundError("the controller's vibration setting wasn't found")
    return found[0]


def read():
    with open(path()) as f:
        left, right = f.read().split()
    return [int(left), int(right)]


def write(levels):
    with open(path(), "w") as f:
        f.write(f"{levels[0]} {levels[1]}")


def to_levels(percents):
    return [round(p * DRIVER_MAX / 100) for p in percents]


def clamp(percent):
    return max(0, min(100, int(percent)))


def time_asleep():
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)


def has_trigger_motors():
    try:
        with open(BOARD) as f:
            return f.read().strip() in BOARDS_WITH_TRIGGER_MOTORS
    except OSError:
        return False


def trigger_rumble(power):
    """Rumble the triggers. InputPlumber can't be asked to, so this sends what it sends."""
    for node in glob.glob(f"{DRIVER}/*/hidraw/hidraw*"):
        interface = os.path.join(os.path.realpath(os.path.join(node, "device")), "../bInterfaceNumber")
        with open(interface) as f:
            if f.read().strip() != "05":  # the gamepad
                continue
        # Report, motors to set, both triggers, both grips, duration, delay, repeats
        report = bytes([0x0D, 0x0F, power, power, 0, 0, 0xFF, 0, 0xEB])
        with open(f"/dev/{os.path.basename(node)}", "wb", buffering=0) as f:
            f.write(report)
        return
    raise FileNotFoundError("the gamepad wasn't found")


def rumble(method, *args):
    """Rumble through InputPlumber, the same way games do."""
    # Decky's own libraries would break system programs.
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    subprocess.run(
        ["busctl", "call", "org.shadowblip.InputPlumber", "/org/shadowblip/InputPlumber/CompositeDevice0",
         "org.shadowblip.Output.ForceFeedback", method, *args],
        env=env, check=True, capture_output=True, text=True, timeout=5,
    )


class Plugin:
    async def _main(self):
        self.lock = asyncio.Lock()
        self.strength = None  # [left, right] in percent; nothing chosen yet: leave the controller alone
        try:
            with open(CONFIG) as f:
                saved = json.load(f)
            self.strength = [clamp(saved["left"]), clamp(saved["right"])]
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError) as e:
            decky.logger.warning(f"Ignoring unreadable settings: {e}")
        self.keeper = asyncio.create_task(self._keep())

    async def _unload(self):
        self.keeper.cancel()

    async def _keep(self):
        """Put the strength back after a reboot or sleep, which reset it."""
        asleep, due, last_error = time_asleep(), True, None
        while True:
            try:
                now = time_asleep()
                due = due or now - asleep > 1
                asleep = now
                async with self.lock:
                    if self.strength:
                        levels = to_levels(self.strength)
                        if due or await asyncio.to_thread(read) != levels:
                            await asyncio.to_thread(write, levels)
                            decky.logger.info(f"Set to {self.strength}")
                due, last_error = False, None
            except (OSError, ValueError) as e:
                # Normal for a moment after waking up. Tried again next time.
                if str(e) != last_error:
                    last_error = str(e)
                    decky.logger.warning(f"Couldn't set the strength: {e}")
            await asyncio.sleep(CHECK_SECONDS)

    async def get_strength(self):
        """[left, right] in percent, or None if there's no controller to set."""
        try:
            levels = await asyncio.to_thread(read)
        except (OSError, ValueError):
            return None
        return self.strength or [clamp(round(level * 100 / DRIVER_MAX)) for level in levels]

    async def set_strength(self, left, right):
        async with self.lock:
            self.strength = [clamp(left), clamp(right)]
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG, "w") as f:
                json.dump({"left": self.strength[0], "right": self.strength[1]}, f)
            await asyncio.to_thread(write, to_levels(self.strength))

    async def has_trigger_motors(self):
        return has_trigger_motors()

    async def test_triggers(self):
        try:
            await asyncio.to_thread(trigger_rumble, 100)
            await asyncio.sleep(TEST_SECONDS)
        finally:
            await asyncio.to_thread(trigger_rumble, 0)

    async def test(self):
        try:
            await asyncio.to_thread(rumble, "Rumble", "d", "1.0")
            await asyncio.sleep(TEST_SECONDS)
        finally:
            await asyncio.to_thread(rumble, "Stop")
