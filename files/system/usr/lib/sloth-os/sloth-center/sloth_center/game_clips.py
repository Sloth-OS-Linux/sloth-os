"""Games → Game clips: the switch, the clip length and the folder (sloth_common/game_clips.py has the description).

Turning it on: GPU Screen Recorder from Discover if it is missing (the user clicks Install there, as with Ludusavi for
game saves), then KDE's one question about seeing the screen (game-clips setup), asked now so it never interrupts a
game. Nothing here needs a password.
"""
import logging
import subprocess
import threading

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from sloth_common import game_clips as gc

from .i18n import tr

log = logging.getLogger("sloth-center.game-clips")
SCRIPT = "/usr/libexec/sloth-os/game-clips"


class GameClipsController(QObject):
    changed = Signal()
    _setupDone = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._settings = gc.load()
        self._installed = gc.installed()
        self._status = gc.read_status()
        self._busy = ""          # "", "install", "setup"
        self._error = ""
        self._info = ""
        self._checks = 0
        self._install_timer = QTimer(self)
        self._install_timer.setInterval(2000)
        self._install_timer.timeout.connect(self._check_install)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(3000)
        self._status_timer.timeout.connect(self._poll_status)
        self._status_timer.start()
        self._setupDone.connect(self._on_setup)

    installed = Property(bool, lambda self: self._installed, notify=changed)
    enabled = Property(bool, lambda self: self._settings["enabled"], notify=changed)
    seconds = Property(int, lambda self: self._settings["seconds"], notify=changed)
    lengths = Property("QVariantList", lambda self: list(gc.LENGTHS), constant=True)
    busy = Property(str, lambda self: self._busy, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    infoText = Property(str, lambda self: self._info, notify=changed)

    @Property(str, notify=changed)
    def statusText(self):
        """What the recorder does now, in a sentence ("" when off)."""
        if not self._settings["enabled"]:
            return ""
        state = self._status.get("state")
        if state == "on":
            return tr("Ready to save clips from {game}.", game=self._status.get("game", ""))
        if state == "error" and self._status.get("error") == "permission":
            return tr("Game clips can't see the screen. Turn it off and on again to give the permission.")
        if state == "error":
            return tr("The recorder couldn't start with the last game. It tries again with the next one.")
        return tr("Waiting for a game. Clips are kept only while a game runs.")

    def _poll_status(self):
        status = gc.read_status()
        if status != self._status:
            self._status = status
            self.changed.emit()

    def _folders(self):
        """The two folders in Videos, named in the user's language the first time (kept after that)."""
        videos = gc.videos_dir()
        if not self._settings["clips"]:
            self._settings["clips"] = str(videos / tr("Game clips"))
        if not self._settings["recordings"]:
            self._settings["recordings"] = str(videos / tr("Game recordings"))

    @Slot()
    def turnOn(self):
        self._error, self._info = "", ""
        if not gc.installed():
            subprocess.Popen(["plasma-discover", f"appstream://{gc.APP}"], start_new_session=True,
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
        if gc.installed():
            self._install_timer.stop()
            self._installed = True
            self._setup()
        elif self._checks > 300:   # 10 minutes: the user did not install it
            self._install_timer.stop()
            self._busy = ""
            self.changed.emit()

    def _setup(self):
        """KDE asks which screen the recorder may see: now, not in the middle of a game."""
        self._folders()
        gc.save(self._settings)
        self._busy = "setup"
        self.changed.emit()

        def work():
            try:
                code = subprocess.run([SCRIPT, "setup"], capture_output=True, timeout=300).returncode
            except (OSError, subprocess.SubprocessError) as e:
                log.warning("setup: %s", e)
                code = 3
            self._setupDone.emit(code)
        threading.Thread(target=work, daemon=True).start()

    def _on_setup(self, code):
        self._busy = ""
        self._settings = gc.load()   # setup may have switched to the processor's encoder
        if code == 0:
            self._settings["enabled"] = True
            gc.save(self._settings)
            self._info = tr("Game clips are on. In a game, press Meta+Alt+G to save the last moments, and Meta+Alt+R "
                            "to start or stop a recording.")
        elif code == 2:
            self._error = tr("Game clips need to see the screen. Click Turn on again, choose your screen and keep "
                             "\"Allow restoring\" ticked, so it is asked only once.")
        else:
            self._error = tr("The recorder couldn't start on this computer. Check that the graphics driver is "
                             "installed (Drivers and hardware), then try again.")
        self.changed.emit()

    @Slot()
    def turnOff(self):
        self._settings = gc.load()
        self._settings["enabled"] = False
        gc.save(self._settings)
        self._error = ""
        self._info = tr("Game clips are off. The clips saved so far stay in Videos.")
        self.changed.emit()

    @Slot(int)
    def setSeconds(self, seconds):
        if seconds not in gc.LENGTHS:
            return
        self._settings = gc.load()
        self._settings["seconds"] = seconds
        gc.save(self._settings)
        self.changed.emit()

    @Slot()
    def openFolder(self):
        self._folders()
        folder = self._settings["clips"]
        try:
            from pathlib import Path
            Path(folder).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
