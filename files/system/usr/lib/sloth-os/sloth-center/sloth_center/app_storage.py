"""Disks → "Where apps are stored": the apps (Flatpak) on another internal drive, or back on the system disk.

The work is root's (/usr/libexec/sloth-os/app-storage, through sloth-helper; it describes how). Here: where the apps
are now, which drives they can go to, the progress, and the result in plain words.
The state: /etc/sloth-os/app-storage.json (written by app-storage, everyone may read it).
"""
import json
import logging
import os
import pwd
import shutil
import subprocess
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Property, Signal, Slot

from .i18n import N_, tr
from .texts import size_text

log = logging.getLogger("sloth-center.app-storage")

HELPER = "/usr/libexec/sloth-os/sloth-helper"
STATE = Path("/etc/sloth-os/app-storage.json")
HOME = Path.home()
SYSTEM_DIR = "/var/lib/flatpak"
# the folders that move (the same as app-storage's), for the caller's account
OWN_DIRS = (HOME / ".local/share/flatpak", HOME / ".var/app")
SUPPORTED_FS = {"btrfs", "ext4", "ext3", "xfs", "f2fs", "bcachefs"}
MOUNT_ROOTS = ("/var/mnt/", "/run/media/")
MARGIN = 2 * 1024 ** 3        # app-storage keeps this much free

STAGES = {
    "checking": N_("Checking…"),
    "copying": N_("Copying the apps… {percent}%"),
    "waiting": N_("Waiting for an app update to finish…"),
    "switching": N_("Switching over…"),
    "verifying": N_("Checking that every app is there…"),
    "freeing": N_("Freeing up space…"),
    "erasing": N_("Preparing the drive…"),
    "formatting": N_("Preparing the drive…"),
}
ERRORS = {
    "apps-running": N_("Close all apps and Discover first (on other accounts too), then try again."),
    "no-drive": N_("That drive isn't available now. Open it once in the file manager, then try again."),
    "filesystem": N_("Apps can only go on a drive with a Linux file system (e.g. Btrfs or ext4), not NTFS or exFAT."),
    "same-drive": N_("That's the system disk."),
    "removable": N_("Apps can't go on a USB stick or an external drive: they would stop working when it's unplugged."),
    "no-space": N_("There isn't enough free space on that drive."),
    "no-space-home": N_("There isn't enough free space on the system disk to bring the apps back."),
    "elsewhere": N_("The other apps are on another drive already; these go there too."),
    "by-hand": N_("The apps were moved by hand earlier, so Sloth Center leaves that as it is."),
    "drive-missing": N_("The drive with the apps isn't connected."),
    "busy": N_("An app update is still running. Try again a bit later."),
    "not-preparable": N_("That drive can't be prepared: it holds the system, Windows, or something else that has to stay."),
}


def _run(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return subprocess.CompletedProcess(cmd, 1, "", "")


def _device(path):
    """The partition a folder is really on (also behind a bind mount); "" if unknown."""
    return _run(["findmnt", "-n", "-o", "SOURCE", "-T", str(path)]).stdout.strip().split("[")[0]


def _mount_points():
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as f:
            return {line.split()[4].replace(r"\040", " ") for line in f}
    except OSError:
        return set()


def _du(paths):
    existing = [str(p) for p in paths if os.path.isdir(p)]
    if not existing:
        return 0
    r = _run(["du", "-s", "-c", "-B1", *existing], timeout=900)
    try:
        return int(r.stdout.strip().splitlines()[-1].split()[0])
    except (ValueError, IndexError):
        return 0


def _drive_name(mount_point):
    """A drive's name for the user: its label, or its folder's name."""
    r = _run(["findmnt", "-n", "-o", "LABEL", "--mountpoint", str(mount_point)])
    return r.stdout.strip() or Path(mount_point).name


def load_state():
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and isinstance(data.get("parts"), list) else {}


def _accounts():
    """The accounts whose apps move (app-storage.accounts, without the guest account): their names."""
    try:
        guest = json.loads(Path("/etc/sloth-os/guest.json").read_text(encoding="utf-8")).get("user")
    except (OSError, ValueError, AttributeError):
        guest = None
    return sorted(pw.pw_name for pw in pwd.getpwall()
                  if 1000 <= pw.pw_uid < 60000 and pw.pw_name != guest
                  and os.path.realpath(pw.pw_dir).startswith("/var/home/") and os.path.isdir(pw.pw_dir))


def _full_name(user):
    """An account's name as the user sees it (Accounts page, login screen): the full name, or the login name."""
    try:
        return pwd.getpwnam(user).pw_gecos.split(",")[0].strip() or user
    except KeyError:
        return user


def targets():
    """The drives the apps can go to: internal, Linux file system, not the system disk, one entry per drive
    (the /var/mnt mount point before the file manager's). [{"path", "name", "free", "freeBytes"}]"""
    r = _run(["findmnt", "--json", "--real", "-o", "TARGET,SOURCE,FSTYPE,LABEL"])
    try:
        found = json.loads(r.stdout or "{}").get("filesystems", [])
    except ValueError:
        return []
    system = _device("/var")
    stack, by_source = list(found), {}
    while stack:
        fs = stack.pop(0)
        stack.extend(fs.get("children") or [])
        target = os.path.realpath(fs.get("target") or "")
        source = (fs.get("source") or "").split("[")[0]
        if not target.startswith(MOUNT_ROOTS) or fs.get("fstype") not in SUPPORTED_FS or not source \
                or source == system:
            continue
        if "1" in _run(["lsblk", "-s", "-n", "-o", "HOTPLUG", source]).stdout.split():
            continue
        if source in by_source and by_source[source]["path"].startswith("/var/mnt/"):
            continue
        try:
            free = shutil.disk_usage(target).free
        except OSError:
            continue
        by_source[source] = {"path": target, "name": fs.get("label") or Path(target).name,
                             "free": tr("{size} free", size=size_text(free)), "freeBytes": free}
    return sorted(by_source.values(), key=lambda t: t["name"].lower())


# the same rules as app-storage's check_erasable() (which checks again, as root, before erasing)
KEEP_PARTTYPES = {"c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "e3c9e316-0b5c-4db8-817d-f92df00215ae",
                  "de94bba4-06d1-4d40-a16a-bfd50179d6ac", "21686148-6449-6e6f-744e-656564454649", "0xef", "0x27"}
ERASABLE_FS = {"", "ntfs", "exfat", "vfat"}
MIN_PREPARE = 16 * 1024 ** 3


def erasable():
    """Internal drives that could hold the apps once erased: empty, or only NTFS/exFAT/FAT on them (no system,
    no Windows, no Linux file system). [{"device", "name", "size", "hasData"}]"""
    # NAME: lsblk makes a tree only with it
    r = _run(["lsblk", "--json", "-b", "-o", "NAME,PATH,TYPE,SIZE,FSTYPE,PARTTYPE,HOTPLUG,RM,MOUNTPOINTS,MODEL,LABEL"])
    try:
        disks = json.loads(r.stdout or "{}").get("blockdevices", [])
    except ValueError:
        return []
    system = _device("/var")
    # the drives the system is on, from the other side (through encryption, LVM, RAID too)
    below = _run(["lsblk", "-s", "-n", "-r", "-o", "PATH,TYPE", system]).stdout.split("\n") if system else []
    system_disks = {line.split()[0] for line in below if line.split()[1:2] == ["disk"]}
    if not system_disks:
        return []                  # not known which drive the system is on: nothing is offered
    out = []
    for d in disks:
        if d.get("path") in system_disks:
            continue
        if d.get("type") != "disk" or d.get("hotplug") or d.get("rm") or int(d.get("size") or 0) < MIN_PREPARE \
                or not str(d.get("path", "")).startswith(("/dev/sd", "/dev/vd", "/dev/nvme", "/dev/mmcblk")):
            continue
        nodes, stack = [], [d]
        while stack:
            n = stack.pop()
            nodes.append(n)
            stack.extend(n.get("children") or [])
        if any(n.get("path") == system or (n.get("parttype") or "").lower() in KEEP_PARTTYPES
               or (n.get("fstype") or "") not in ERASABLE_FS
               or any(p and not p.startswith("/run/media/") for p in (n.get("mountpoints") or []))
               for n in nodes):
            continue
        label = next((n.get("label") for n in nodes if n.get("label")), "")
        name = " · ".join(t for t in ((d.get("model") or "").strip(), label) if t) or Path(d["path"]).name
        out.append({"device": d["path"], "name": name, "size": size_text(int(d["size"])),
                    "hasData": any(n.get("fstype") for n in nodes)})
    return out


def status():
    """Where the apps are now. {"mode": "system" | "moved" | "missing" | "manual", "drive", "target", "pending",
    "pendingNames", "size", "sizeBytes", "targets"}; pending: accounts whose apps are still on the system disk (moved
    mode), pendingNames: their full names."""
    state = load_state()
    points = _mount_points()
    result = {"drive": "", "target": "", "pending": [], "targets": []}
    if state.get("parts"):
        target = state.get("target", "")
        result["target"] = target
        result["drive"] = (_drive_name(target) if target in points
                           else state.get("name") or Path(target).name)
        # an account's folders are mounted only while it is signed in: the system's and this account's count
        me = pwd.getpwuid(os.getuid()).pw_name
        mounted = all(p.get("where") in points for p in state["parts"] if p.get("user") in ("", me))
        result["mode"] = "moved" if mounted and target in points else "missing"
        moved_users = {p.get("user") for p in state["parts"]}
        result["pending"] = [u for u in _accounts() if u not in moved_users]
        result["pendingNames"] = [_full_name(u) for u in result["pending"]]
        result["sizeBytes"] = 0          # not shown: the system disk is what this card is about
    elif any(str(p) in points for p in (SYSTEM_DIR, *OWN_DIRS)):
        # moved by hand earlier (e.g. bind mounts in /etc/fstab): shown, left as it is
        where = next(str(p) for p in (SYSTEM_DIR, *OWN_DIRS) if str(p) in points)
        r = _run(["findmnt", "-n", "-o", "SOURCE", "--mountpoint", where])
        dev = r.stdout.strip().split("[")[0]
        top = _run(["findmnt", "-n", "-o", "TARGET", "--first-only", "--source", dev]).stdout.strip()
        result.update(mode="manual", drive=_drive_name(top) if top else dev, adoptable=_bound_in_fstab())
        result["sizeBytes"] = 0
    else:
        result["mode"] = "system"
        result["sizeBytes"] = _du([SYSTEM_DIR, *OWN_DIRS])
        result["targets"] = targets()
        result["erasable"] = erasable() if not result["targets"] else []
    result["size"] = size_text(result["sizeBytes"]) if result["sizeBytes"] else ""
    for t in result["targets"]:
        t["enough"] = t["freeBytes"] >= result["sizeBytes"] + MARGIN
    return result


def _bound_in_fstab():
    """Whether the hand-made move is bind mounts in /etc/fstab (app-storage adopt can take those over)."""
    mine = {os.path.realpath(p) for p in (SYSTEM_DIR, *OWN_DIRS)}
    try:
        lines = Path("/etc/fstab").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    for line in lines:
        f = line.split()
        if len(f) >= 4 and not f[0].startswith("#") and "bind" in f[3].split(",") \
                and os.path.realpath(f[1].replace("\\040", " ")) in mine:
            return True
    return False


def running_apps():
    """The open apps of this account (their names), and Discover."""
    names = []
    r = _run(["flatpak", "ps", "--columns=application"])
    for app_id in dict.fromkeys(r.stdout.split()):
        names.append(_app_name(app_id))
    if _run(["pgrep", "-x", "plasma-discover"]).returncode == 0:
        names.append("Discover")
    return names


def _app_name(app_id):
    for base in (Path(SYSTEM_DIR), HOME / ".local/share/flatpak"):
        desktop = base / "exports/share/applications" / f"{app_id}.desktop"
        try:
            for line in desktop.read_text(encoding="utf-8").splitlines():
                if line.startswith("Name="):
                    return line[5:].strip()
        except OSError:
            continue
    return app_id.rsplit(".", 1)[-1]


class AppStorageController(QObject):
    changed = Signal()
    finished = Signal()                  # a move ended (the Disks page measures the space again)
    _status_ready = Signal(object)
    _stage = Signal(str, int)
    _done = Signal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status = {}
        self._loading = False
        self._busy = False
        self._progress = -1
        self._stage_text = ""
        self._message = ""
        self._problem = False
        self._running = []
        self._status_ready.connect(self._on_status)
        self._stage.connect(self._on_stage)
        self._done.connect(self._on_done)

    info = Property("QVariantMap", lambda self: dict(self._status), notify=changed)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    progress = Property(int, lambda self: self._progress, notify=changed)
    stageText = Property(str, lambda self: self._stage_text, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    problem = Property(bool, lambda self: self._problem, notify=changed)
    runningApps = Property("QVariantList", lambda self: list(self._running), notify=changed)

    @Slot()
    def refresh(self):
        if self._loading or self._busy:
            return
        self._loading = True
        self.changed.emit()

        def work():
            try:
                self._status_ready.emit(status())
            except Exception as e:  # noqa: BLE001 (the card must not stay empty)
                log.warning("status: %s", e)
                self._status_ready.emit({"mode": "system", "targets": []})
        threading.Thread(target=work, daemon=True).start()

    def _on_status(self, info):
        self._status, self._loading = info, False
        self.changed.emit()

    @Slot(result=bool)
    def checkRunning(self):
        """Whether something is open that must be closed first (runningApps lists them)."""
        self._running = running_apps()
        self.changed.emit()
        return bool(self._running)

    @Slot()
    def closeRunning(self):
        """Closes the open apps of this account and Discover (the page warns that unsaved work is lost)."""
        r = _run(["flatpak", "ps", "--columns=application"])
        for app_id in dict.fromkeys(r.stdout.split()):
            _run(["flatpak", "kill", app_id], timeout=30)
        _run(["pkill", "-x", "plasma-discover"])
        for _ in range(20):                  # they need a moment to exit
            if not running_apps():
                break
            time.sleep(0.5)
        self.checkRunning()

    @Slot(str)
    def moveTo(self, path):
        self._start(["move", path])

    @Slot()
    def moveRest(self):
        """The apps of accounts made since the move go to the same drive."""
        if self._status.get("target"):
            self._start(["move", self._status["target"]])

    @Slot()
    def moveBack(self):
        self._start(["back"])

    @Slot()
    def forget(self):
        self._start(["forget"])

    @Slot(str)
    def prepareAndMove(self, device):
        """The drive is erased for the apps, then they move there."""
        self._start(["prepare", device])

    @Property(bool, notify=changed)
    def canRetry(self):
        return self._problem and not self._busy and bool(getattr(self, "_last_args", None))

    @Slot()
    def retry(self):
        if getattr(self, "_last_args", None):
            self._start(self._last_args)

    @Slot()
    def adopt(self):
        """A move done by hand is taken over (nothing is copied)."""
        self._start(["adopt"])

    def _start(self, args):
        if self._busy:
            return
        self._busy, self._progress, self._message, self._problem = True, 0, "", False
        self._last_args = None if args[0] == "prepare" else list(args)
        self._stage_text = tr(STAGES["checking"])
        self.changed.emit()
        op = args[0]

        def work():
            result = {"ok": False, "error": "no-result"}
            try:
                p = subprocess.Popen(["pkexec", HELPER, "app-storage", *args], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for line in p.stdout:
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        continue
                    if "stage" in msg:
                        self._stage.emit(msg["stage"], int(msg.get("percent", -1)))
                    else:
                        result = msg
                err = p.stderr.read()
                p.wait()
                if err.strip():
                    log.info("app-storage %s: %s", op, err.strip()[-2000:])
            except OSError as e:
                result = {"ok": False, "error": str(e)}
            self._done.emit(result, op)

        threading.Thread(target=work, daemon=True).start()

    def _on_stage(self, stage, percent):
        if percent >= 0:
            self._progress = percent
        text = STAGES.get(stage, STAGES["checking"])
        self._stage_text = tr(text, percent=self._progress) if "{percent}" in text else tr(text)
        self.changed.emit()

    def _on_done(self, result, op):
        self._busy, self._progress, self._stage_text = False, -1, ""
        error = result.get("error", "")
        if result.get("ok") and op == "prepare" and result.get("target"):
            self._busy = False
            self._start(["move", result["target"]])    # the drive is ready: the apps go there now
            return
        if result.get("ok"):
            self._problem = False
            if op == "move":
                self._message = tr("Done. The apps are on {drive} now, and new apps go there too.",
                                   drive=self._target_name())
            elif op == "back":
                self._message = tr("Done. The apps are back on the system disk.")
            elif op == "adopt":
                self._message = tr("Done. Sloth Center looks after the apps on {drive} now.", drive=self._target_name())
            else:
                self._message = tr("Done. Apps can be installed again on the system disk.")
        else:
            self._problem = True
            log.warning("app-storage %s: %s %s", op, error, result.get("detail", ""))
            if error == "no-result":
                self._message = tr("That didn't work. This needs administrator approval.")
            elif error in ERRORS:
                self._message = tr(ERRORS[error])
            elif op == "adopt":
                self._message = tr("Sloth Center couldn't take it over, so everything stayed as it was.")
            else:
                self._message = tr("Moving the apps didn't work, so everything stayed as it was.")
        self.refresh()
        self.finished.emit()

    def _target_name(self):
        state = load_state()
        return _drive_name(state["target"]) if state.get("target") else ""
