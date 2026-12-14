"""Games → Play on your TV or phone: the switch, the network, pairing a TV or phone and the paired devices
(sloth_common/game_stream.py has the description).

Turning it on: Sunshine from Discover if it is missing (the user clicks Install there), then its settings and account
(game-stream setup); the streaming service starts it, and KDE asks once which screen it may share. Pairing: the code
Moonlight shows on the TV, typed here. Nothing here needs a password.
"""
import logging
import subprocess
import threading

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from sloth_common import game_stream as gs

from .i18n import tr

log = logging.getLogger("sloth-center.game-stream")
SCRIPT = "/usr/libexec/sloth-os/game-stream"


class GameStreamController(QObject):
    changed = Signal()
    _setupDone = Signal(int)
    _paired = Signal(bool, str)
    _lists = Signal("QVariantList", "QVariantList", bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._settings = gs.load()
        self._installed = gs.installed()
        self._status = gs.read_status()
        self._network = gs.network()
        self._pending = []
        self._devices = []
        self._reachable = False
        self._busy = ""          # "", "install", "setup", "pair"
        self._error = ""
        self._info = ""
        self._checks = 0
        self._install_timer = QTimer(self)
        self._install_timer.setInterval(2000)
        self._install_timer.timeout.connect(self._check_install)
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(3000)
        self._poll_timer.timeout.connect(self._poll)
        self._poll_timer.start()
        self._setupDone.connect(self._on_setup)
        self._paired.connect(self._on_paired)
        self._lists.connect(self._on_lists)
        self._fetching = False
        self._poll()

    installed = Property(bool, lambda self: self._installed, notify=changed)
    enabled = Property(bool, lambda self: self._settings["enabled"], notify=changed)
    busy = Property(str, lambda self: self._busy, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    infoText = Property(str, lambda self: self._info, notify=changed)
    computerName = Property(str, lambda self: gs.computer_name(), constant=True)
    # off | network | permission | on | error (the service's state); "" before the service answered
    state = Property(str, lambda self: self._status.get("state", "") if self._settings["enabled"] else "off",
                     notify=changed)
    # home | private | public | unknown | offline
    networkKind = Property(str, lambda self: self._network[0], notify=changed)
    networkName = Property(str, lambda self: self._network[1], notify=changed)
    networkKey = Property(str, lambda self: self._network[2], notify=changed)
    pending = Property("QVariantList", lambda self: self._pending, notify=changed)
    devices = Property("QVariantList", lambda self: self._devices, notify=changed)
    reachable = Property(bool, lambda self: self._reachable, notify=changed)

    @Property(str, notify=changed)
    def statusText(self):
        """What streaming does now, in a sentence ("" when off)."""
        state = self.state
        if state == "off":
            return ""
        if state == "network" and self._network[0] == "offline":
            return tr("Paused: this computer isn't connected to a network.")
        if state == "network":
            return tr("Paused: this network isn't marked as your home network, so no TV or phone can connect.")
        if state == "permission":
            return tr("Starting… If KDE asks whether Sunshine may see the screen, click Allow.")
        if state == "error":
            return tr("Streaming couldn't start. Turn it off and on again; if it still fails, check that the "
                      "graphics driver is installed (Drivers and hardware).")
        if state == "on":
            return tr("Ready. On the TV or phone, open Moonlight and select {name}.", name=gs.computer_name())
        return tr("Starting…")

    def _poll(self):
        before = (self._status, self._network)
        self._status = gs.read_status()
        self._network = gs.network()
        self._settings = gs.load()
        if (self._status, self._network) != before:
            self.changed.emit()
        if self._settings["enabled"] and self._status.get("state") in ("on", "permission") and not self._fetching:
            self._fetching = True
            password = self._settings["password"]

            def work():
                try:
                    waiting = [{"id": p.get("id", ""), "name": p.get("name") or tr("A device")}
                               for p in gs.pending(password)]
                    devices = [{"uuid": c["uuid"], "name": c["name"] or tr("A device")} for c in gs.clients(password)]
                    self._lists.emit(waiting, devices, True)
                except gs.ApiError:
                    self._lists.emit([], self._devices, False)
            threading.Thread(target=work, daemon=True).start()
        elif not self._settings["enabled"] or self._status.get("state") not in ("on", "permission"):
            if self._pending or self._reachable:
                self._pending, self._reachable = [], False
                self.changed.emit()

    def _on_lists(self, waiting, devices, reachable):
        self._fetching = False
        if (waiting, devices, reachable) != (self._pending, self._devices, self._reachable):
            self._pending, self._devices, self._reachable = waiting, devices, reachable
            self.changed.emit()

    @Slot()
    def turnOn(self):
        self._error, self._info = "", ""
        if not gs.installed():
            subprocess.Popen(["plasma-discover", f"appstream://{gs.APP}"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._busy = "install"
            self._checks = 0
            self._install_timer.start()
            self.changed.emit()
            return
        self._installed = True
        self._setup()

    def _check_install(self):
        self._checks += 1
        if gs.installed():
            self._install_timer.stop()
            self._installed = True
            self._setup()
        elif self._checks > 300:   # 10 minutes: the user did not install it
            self._install_timer.stop()
            self._busy = ""
            self.changed.emit()

    def _setup(self):
        self._busy = "setup"
        self.changed.emit()

        def work():
            try:
                code = subprocess.run([SCRIPT, "setup"], capture_output=True, timeout=180).returncode
            except (OSError, subprocess.SubprocessError) as e:
                log.warning("setup: %s", e)
                code = 3
            self._setupDone.emit(code)
        threading.Thread(target=work, daemon=True).start()

    def _on_setup(self, code):
        self._busy = ""
        self._settings = gs.load()
        if code == 0:
            self._info = tr("Streaming is on. While a TV or phone is connected, KDE shows \"Remote Control "
                            "Started\": that is Sunshine showing the screen there.")
        else:
            self._error = tr("Streaming couldn't be set up. Try again; if it still fails, reinstall Sunshine in "
                             "Discover.")
        self.changed.emit()

    @Slot()
    def turnOff(self):
        self._settings = gs.load()
        self._settings["enabled"] = False
        gs.save(self._settings)
        threading.Thread(target=lambda: subprocess.run([SCRIPT, "teardown"], capture_output=True, timeout=60),
                         daemon=True).start()
        self._error = ""
        self._info = tr("Streaming is off. The TVs and phones you paired stay paired for next time.")
        self.changed.emit()

    @Slot(str, str, str)
    def pair(self, pairing_id, pin, name):
        pin = pin.strip()
        if not gs.valid_pin(pin):
            self._error = tr("The code has 4 digits. Type the one Moonlight shows on the TV or phone.")
            self._info = ""
            self.changed.emit()
            return
        self._error, self._info = "", ""
        self._busy = "pair"
        self.changed.emit()
        password = self._settings["password"]

        def work():
            try:
                self._paired.emit(gs.pair(password, pairing_id, pin, name), name)
            except gs.ApiError as e:
                log.warning("pair: %s", e)
                self._paired.emit(False, name)
        threading.Thread(target=work, daemon=True).start()

    def _on_paired(self, ok, name):
        self._busy = ""
        if ok:
            self._info = tr("{device} is connected. Select {name} in Moonlight to start playing.", device=name,
                            name=gs.computer_name())
        else:
            self._error = tr("That code didn't work. Check the 4 digits on {device} and try again. If the code "
                             "disappeared there, select this computer in Moonlight again for a new one.", device=name)
        self.changed.emit()
        self._poll()

    @Slot(str, str)
    def forget(self, uuid, name):
        password = self._settings["password"]
        try:
            gs.unpair(password, uuid)
        except gs.ApiError as e:
            log.warning("unpair: %s", e)
            self._error = tr("Couldn't remove {device}. Try again while streaming is on.", device=name)
            self.changed.emit()
            return
        self._devices = [d for d in self._devices if d["uuid"] != uuid]
        self._error = ""
        self._info = tr("{device} was removed. To play there again, pair it again with a new code.", device=name)
        self.changed.emit()
