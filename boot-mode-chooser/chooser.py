#!/usr/bin/env python3
"""Fullscreen touch and gamepad chooser for the session to boot into.

Writes "gaming" or "desktop" to --output and exits. Whatever goes wrong here,
the service treats anything other than "desktop" as gaming mode.
"""
import argparse
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine

try:
    import evdev
    from evdev import ecodes
except ImportError:  # Touch still works without gamepad support.
    evdev = None

MODES = ("gaming", "desktop")
STICK_THRESHOLD = 0.6
DEVICE_SCAN_MS = 1000


class Chooser(QObject):
    selectedChanged = pyqtSignal()
    remainingChanged = pyqtSignal()

    def __init__(self, output, timeout, interaction_timeout):
        super().__init__()
        self._output = output
        self._selected = MODES[0]
        self._remaining = timeout
        self._interaction_timeout = interaction_timeout
        self._done = False
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._tick)
        self._ticker.start()

    @pyqtProperty(str, notify=selectedChanged)
    def selected(self):
        return self._selected

    @pyqtProperty(int, notify=remainingChanged)
    def remaining(self):
        return self._remaining

    @pyqtSlot(str)
    def highlight(self, mode):
        """Move the highlight and give the person more time to decide."""
        if mode in MODES and mode != self._selected:
            self._selected = mode
            self.selectedChanged.emit()
        self._remaining = max(self._remaining, self._interaction_timeout)
        self.remainingChanged.emit()

    @pyqtSlot()
    def confirm(self):
        self.choose(self._selected)

    @pyqtSlot(str)
    def choose(self, mode):
        if self._done or mode not in MODES:
            return
        self._done = True
        self._ticker.stop()
        if self._output:
            Path(self._output).write_text(mode + "\n")
        print(mode, flush=True)
        QGuiApplication.quit()

    def _tick(self):
        self._remaining -= 1
        self.remainingChanged.emit()
        if self._remaining <= 0:
            self.confirm()


class Gamepads(QObject):
    """Reads controllers directly, because Cage does not forward gamepad input."""

    def __init__(self, chooser):
        super().__init__()
        self._chooser = chooser
        self._open = {}
        self._scanner = QTimer(self)
        self._scanner.setInterval(DEVICE_SCAN_MS)
        self._scanner.timeout.connect(self._scan)
        self._scanner.start()
        self._scan()

    def _scan(self):
        for path in evdev.list_devices():
            if path in self._open:
                continue
            try:
                device = evdev.InputDevice(path)
                if ecodes.BTN_SOUTH not in device.capabilities().get(ecodes.EV_KEY, []):
                    device.close()
                    continue
            except OSError:  # No permission, or the device has already gone.
                continue
            notifier = QSocketNotifier(device.fd, QSocketNotifier.Type.Read, self)
            notifier.activated.connect(lambda _fd, p=path: self._read(p))
            self._open[path] = {"device": device, "notifier": notifier, "stick": 0}

    def _read(self, path):
        entry = self._open[path]
        try:
            for event in entry["device"].read():
                self._handle(entry, event)
        except BlockingIOError:
            pass
        except OSError:  # Unplugged.
            entry["notifier"].setEnabled(False)
            del self._open[path]

    def _handle(self, entry, event):
        if event.type == ecodes.EV_KEY and event.value == 1:
            if event.code == ecodes.BTN_SOUTH:
                self._chooser.confirm()
            elif event.code == ecodes.BTN_DPAD_LEFT:
                self._chooser.highlight("gaming")
            elif event.code == ecodes.BTN_DPAD_RIGHT:
                self._chooser.highlight("desktop")
        elif event.type == ecodes.EV_ABS and event.code == ecodes.ABS_HAT0X:
            self._move(event.value)
        elif event.type == ecodes.EV_ABS and event.code == ecodes.ABS_X:
            info = entry["device"].absinfo(ecodes.ABS_X)
            span = (info.max - info.min) / 2 or 1
            position = (event.value - info.min) / span - 1
            direction = (position > STICK_THRESHOLD) - (position < -STICK_THRESHOLD)
            if direction != entry["stick"]:  # Act once per push, not on every sample.
                entry["stick"] = direction
                self._move(direction)

    def _move(self, direction):
        if direction < 0:
            self._chooser.highlight("gaming")
        elif direction > 0:
            self._chooser.highlight("desktop")


def build(args):
    """Create the app objects; returned so they stay alive while the loop runs."""
    chooser = Chooser(args.output, args.timeout, args.interaction_timeout)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("chooser", chooser)
    engine.rootContext().setContextProperty("fullscreen", not args.windowed)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name("chooser.qml"))))
    if not engine.rootObjects():
        raise RuntimeError("chooser.qml failed to load")
    gamepads = Gamepads(chooser) if evdev else None
    return chooser, engine, gamepads


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="file that receives the choice")
    parser.add_argument("--timeout", type=int, default=5, help="seconds before the highlighted mode starts")
    parser.add_argument("--interaction-timeout", type=int, default=15,
                        help="seconds allowed after moving the highlight")
    parser.add_argument("--windowed", action="store_true", help="run in a window, for testing")
    return parser.parse_args(argv)


def main():
    args = parse_args(sys.argv[1:])
    app = QGuiApplication(sys.argv[:1])
    objects = build(args)  # noqa: F841 - must outlive app.exec()
    status = app.exec()
    # Skip Qt teardown: the choice is written, and a crash on exit must not fail the service.
    sys.stdout.flush()
    os._exit(status)


if __name__ == "__main__":
    main()
