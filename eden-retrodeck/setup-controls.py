#!/usr/bin/env python3
"""Set up Eden for Steam's virtual gamepad, so it works in Gaming Mode.

Usage: ./setup-controls.py [path to qt-config.ini]
Only the settings listed in controls.ini are changed. A backup is kept.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path


def read_wanted(path):
    wanted, section = {}, None
    for line in path.read_text().splitlines():
        if line.startswith("["):
            section = wanted.setdefault(line, {})
        elif line and not line.startswith("#"):
            key, value = line.split("=", 1)
            # Eden ignores a value while its "\default" flag is true.
            section[key + "\\default"] = "false"
            section[key] = value
    return wanted


def apply(text, wanted):
    lines, out, pending = text.splitlines(), [], {}
    missing_sections = [s for s in wanted if s not in lines]

    def flush():
        # Settings the section didn't have yet go at its end, before blank lines.
        end = len(out)
        while end and not out[end - 1].strip():
            end -= 1
        out[end:end] = [f"{k}={v}" for k, v in pending.items()]

    for line in lines:
        if line.startswith("[") and line.endswith("]"):
            flush()
            pending = dict(wanted.get(line, {}))
        else:
            key = line.split("=", 1)[0]
            if key in pending:
                line = f"{key}={pending.pop(key)}"
        out.append(line)
    flush()
    for section in missing_sections:
        out += ["", section] + [f"{k}={v}" for k, v in wanted[section].items()]
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) > 2 or sys.argv[1:2] in (["-h"], ["--help"]):
        sys.exit(__doc__)
    config = Path(sys.argv[1]) if len(sys.argv) == 2 else Path.home() / ".config/eden/qt-config.ini"
    if not config.is_file():
        sys.exit(f"error: {config} not found. Start Eden once, close it, then run this again.")
    # Eden rewrites its settings when it closes, which would undo the change.
    if subprocess.run(["pgrep", "-i", "^eden"], stdout=subprocess.DEVNULL).returncode == 0:
        sys.exit("error: Eden is running. Close it first.")
    old = config.read_text()
    new = apply(old, read_wanted(Path(__file__).resolve().with_name("controls.ini")))
    if new == old:
        print("Already set up, nothing changed.")
        return
    backup = config.with_name(f"{config.name}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
    shutil.copy2(config, backup)
    config.write_text(new)
    print(f"Controls set up. Backup: {backup}")


if __name__ == "__main__":
    main()
