"""Games → Mods: Limo (Flathub io.github.limo_app.limo, GPL-3.0), a mod manager for Nexus Mods, installed from the card,
with the steps written out on the card in Limo's own words.

Why Limo: the only general mod manager on Flathub (verified). Nexus Mods' own app has no Flatpak. Limo's upstream has
been quiet since May 2025 (1.2.2, Qt 5), so Sloth OS adds nothing inside Limo: if it stops working, another manager
can take the card's place.

What Sloth OS does around it: installs it from Discover (the user clicks Install there), makes the folder Limo keeps
the mods in (its "staging directory", one per game: Limo can't fill that in by itself, see the card's step 2), makes
sure Nexus Mods' "Mod Manager Download" button (nxm:// links) opens Limo, and opens Limo and the API key page. Limo
finds Steam's Flatpak library by itself ("Import from Steam"). Nothing here needs a password.
"""
import logging
import os
import subprocess
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from .i18n import tr

log = logging.getLogger("sloth-center.mods")
APP = "io.github.limo_app.limo"
DESKTOP = APP + ".desktop"
NXM = "x-scheme-handler/nxm"
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
APP_DIRS = (Path("/var/lib/flatpak/app") / APP, DATA_HOME / "flatpak/app" / APP)
# where a Nexus Mods account's personal API key is (Limo: settings → NexusMods → "Set API key")
API_KEY_PAGE = "https://next.nexusmods.com/settings/api-keys"


def installed():
    return any(p.is_dir() for p in APP_DIRS)


def nxm_handler():
    """The program that opens Nexus Mods' download links now ("" if none)."""
    try:
        r = subprocess.run(["xdg-mime", "query", "default", NXM], capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


class ModsController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._installed = installed()
        self._handler = nxm_handler() if self._installed else ""
        self._busy = ""          # "", "install"
        self._info = ""
        self._error = ""
        self._checks = 0
        self._timer = QTimer(self)
        self._timer.setInterval(2000)
        self._timer.timeout.connect(self._check_install)

    installed = Property(bool, lambda self: self._installed, notify=changed)
    busy = Property(str, lambda self: self._busy, notify=changed)
    infoText = Property(str, lambda self: self._info, notify=changed)
    errorText = Property(str, lambda self: self._error, notify=changed)
    # Nexus Mods' download button opens Limo (False also when another mod manager took the links over)
    linksReady = Property(bool, lambda self: self._handler == DESKTOP, notify=changed)

    @Property(str, constant=True)
    def folder(self):
        """The folder for the mods, in the home folder, named in the user's language ("Mods")."""
        return str(Path.home() / tr("Mods"))

    @Slot()
    def refresh(self):
        self._installed = installed()
        self._handler = nxm_handler() if self._installed else ""
        self.changed.emit()

    @Slot()
    def install(self):
        self._info, self._error = "", ""
        subprocess.Popen(["plasma-discover", f"appstream://{APP}"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._busy = "install"
        self._checks = 0
        self._timer.start()
        self.changed.emit()

    def _check_install(self):
        self._checks += 1
        if installed():
            self._timer.stop()
            self._busy = ""
            self._make_folder()
            self.refresh()
            if not self.linksReady:
                self.useForLinks()
            self._info = tr("Limo is installed. Follow the steps below; the first time takes a few minutes.")
            self.changed.emit()
        elif self._checks > 300:   # 10 minutes: the user did not install it
            self._timer.stop()
            self._busy = ""
            self.changed.emit()

    def _make_folder(self):
        try:
            Path(self.folder).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            log.warning("mods folder: %s", e)

    @Slot()
    def openLimo(self):
        self._make_folder()
        subprocess.Popen(["flatpak", "run", APP], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot()
    def openFolder(self):
        self._make_folder()
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder))

    @Slot()
    def openApiKeyPage(self):
        QDesktopServices.openUrl(QUrl(API_KEY_PAGE))

    @Slot()
    def useForLinks(self):
        """Nexus Mods' "Mod Manager Download" button opens Limo again (another manager may have taken it)."""
        try:
            ok = subprocess.run(["xdg-mime", "default", DESKTOP, NXM], capture_output=True,
                                timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        self._handler = nxm_handler()
        if not ok or not self.linksReady:
            self._error = tr("Couldn't set Limo for Nexus Mods' download button. Try again.")
        self.changed.emit()
