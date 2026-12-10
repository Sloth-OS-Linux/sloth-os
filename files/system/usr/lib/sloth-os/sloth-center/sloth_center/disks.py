"""Disks: drives, usage, health (SMART), deleting unneeded files.

The graphical equivalent of `df`, `smartctl` and `flatpak uninstall --unused`.
The drives' data comes from UDisks2's D-Bus interface (reading needs no password).
"Clean up" first measures what could go (cleanup.py) and shows it item by item; only the ticked ones are deleted.
"""
import logging
import os
import subprocess
import threading
from pathlib import Path

import gi

from sloth_common import windows_import
from sloth_common.apps import library

from . import cleanup as cl
from .health import smart_state
from .i18n import N_, tr
from .rpmostree import RpmOstree, Transaction
from .texts import size_text

gi.require_version("Flatpak", "1.0")
from gi.repository import Flatpak, Gio, GLib  # noqa: E402
from PySide6.QtCore import QObject, Property, Signal, Slot  # noqa: E402

log = logging.getLogger("sloth-center.disks")

UD = "org.freedesktop.UDisks2"


_size_text = size_text


def _main_mount(mounts):
    """A file system's own place among its mount points (UDisks lists them in any order, together with folders of it
    mounted elsewhere, e.g. /boot, or apps moved to this drive): the system's root, or the drive's folder."""
    for m in ("/", "/var", "/sysroot"):
        if m in mounts:
            return m
    for m in sorted(mounts, key=len):
        if m.startswith(("/var/mnt/", "/mnt/", "/run/media/", "/media/")):
            return m
    return min(mounts, key=len)


def list_drives():
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    objs = bus.call_sync(UD, "/org/freedesktop/UDisks2", "org.freedesktop.DBus.ObjectManager",
                         "GetManagedObjects", None, None, Gio.DBusCallFlags.NONE, 10000, None).unpack()[0]
    drives = {}
    for path, ifs in objs.items():
        d = ifs.get(UD + ".Drive")
        if not d or not d.get("Size"):
            continue
        # the same verdict as System health; a worn drive still counts as healthy here
        health = "failing" if smart_state(ifs) == "failing" else "ok"
        temp = (ifs.get(UD + ".NVMe.Controller") or ifs.get(UD + ".Drive.Ata") or {}).get("SmartTemperature", 0)
        kind = "SSD" if d.get("RotationRate") == 0 else tr("Hard disk")
        if d.get("Removable") or d.get("MediaRemovable"):
            kind = tr("Removable drive")
        drives[path] = {"name": (d.get("Vendor", "") + " " + d.get("Model", "")).strip() or tr("Drive"),
                        "kind": kind, "size": d["Size"], "health": health,
                        "temp": round(temp - 273.15) if temp else 0, "mounts": [], "labels": [], "used": 0, "total": 0,
                        "free": 0}

    for path, ifs in objs.items():
        fs, block = ifs.get(UD + ".Filesystem"), ifs.get(UD + ".Block")
        if not fs or not block or block.get("Drive") not in drives:
            continue
        mounts = [bytes(m).rstrip(b"\0").decode(errors="replace") for m in fs.get("MountPoints", [])]
        if not mounts:
            continue
        drive = drives[block["Drive"]]
        main = _main_mount(mounts)
        drive["mounts"].append(main)
        label = str(block.get("IdLabel") or "").strip()
        if label:
            drive["labels"].append(label)
        try:
            st = os.statvfs(main)
            drive["total"] += st.f_blocks * st.f_frsize
            drive["used"] += (st.f_blocks - st.f_bfree) * st.f_frsize
            drive["free"] += st.f_bavail * st.f_frsize   # what can really be used, as the file manager says
        except OSError:
            pass

    out = []
    system_mounts = ("/", "/var", "/sysroot")
    for d in sorted(drives.values(), key=lambda x: (not set(system_mounts) & set(x["mounts"]), x["name"])):
        total = d["total"] or d["size"]
        d["usedPercent"] = round(100 * d["used"] / total) if d["total"] else 0
        d["usageText"] = tr("{used} used / {total}, {free} free", used=_size_text(d["used"]),
                            total=_size_text(d["total"]), free=_size_text(d["free"])) \
            if d["total"] else tr("{size}, not mounted", size=_size_text(d["size"]))
        d["system"] = bool(set(system_mounts) & set(d["mounts"]))
        # the name the user gave it ("Apps", "Games") rather than the maker's model ("Msft Virtual Disk", seen in the
        # VM test 2026-12-10); the model goes under it, as with the system disk
        d["label"] = d["labels"][0] if len(set(d["labels"])) == 1 and not d["system"] else ""
        d["openPath"] = next((m for m in d["mounts"] if m not in ("/", "/var", "/boot", "/boot/efi", "/sysroot")),
                             os.path.expanduser("~") if d["system"] else "")
        out.append(d)
    return out


HOME = Path.home()
# Game libraries in the home folder (native and Flatpak Steam, Heroic's default)
GAME_DIRS = [HOME / ".local/share/Steam/steamapps",
             HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps",
             HOME / ".var/app/com.valvesoftware.Steam/data/Steam/steamapps",
             HOME / "Games"]


def _du(*paths):
    """The space the folders really take on the disk, counted together: a file linked from several places
    (ostree, Flatpak) counts once, and other drives mounted inside are skipped (-x)."""
    existing = [str(p) for p in paths if Path(p).exists()]
    if not existing:
        return 0
    try:
        r = subprocess.run(["du", "-s", "-x", "-c", "-B1", *existing], capture_output=True, text=True, timeout=900)
        return int(r.stdout.strip().splitlines()[-1].split()[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return 0


def _device(path):
    """The partition a folder is really on, also when another drive's folder is mounted in its place (bind mount),
    e.g. "/dev/nvme0n1p3"; "" if it cannot be told."""
    try:
        r = subprocess.run(["findmnt", "-n", "-o", "SOURCE", "-T", str(path)], capture_output=True, text=True,
                           timeout=10)
        return r.stdout.strip().split("[")[0]
    except (OSError, subprocess.SubprocessError):
        return ""


def space_usage():
    """What uses the space on the system disk, in plain categories (largest first).

    "System" is what is left of the used space: the system versions on the computer, logs, and other users'
    files. ostree's own folders are not measured directly: their files are linked between the versions, so a
    folder-by-folder sum would be many times the real size."""
    st = os.statvfs("/var")
    total, used = st.f_blocks * st.f_frsize, (st.f_blocks - st.f_bfree) * st.f_frsize
    system_disk = _device("/var")

    def here(*paths):
        """Only the folders on the system disk: apps or games moved to another drive (and mounted back in their
        place) do not take space here."""
        return [p for p in paths if Path(p).exists() and _device(p) == system_disk]

    games_in_apps = here(*[p for p in GAME_DIRS if ".var/app" in str(p)])
    sizes = {
        "games": _du(*here(*GAME_DIRS)),
        "windows": _du(*here(*library.libraries())),
        "apps": max(0, _du(*here("/var/lib/flatpak", HOME / ".local/share/flatpak", HOME / ".var/app"))
                    - _du(*games_in_apps)),
        "cache": _du(*here(HOME / ".cache")),
    }
    # du -x leaves out what is mounted inside the home folder, so only what is here is taken away again
    sizes["files"] = max(0, _du(HOME) - sum(v for k, v in sizes.items() if k != "apps")
                         - _du(*here(HOME / ".local/share/flatpak", HOME / ".var/app"))
                         + _du(*games_in_apps))
    counted = sum(sizes.values())
    if counted > used:   # compressed files can be counted bigger than they are on the disk
        sizes = {k: v * used // counted for k, v in sizes.items()}
        counted = sum(sizes.values())
    sizes["system"] = used - counted
    names = {"files": tr("Your files"), "games": tr("Games"), "windows": tr("Windows programs"),
             "apps": tr("Apps"), "cache": tr("Temporary files (cache)"),
             "system": tr("System, earlier versions and other")}
    items = [{"id": k, "name": names[k], "bytes": v, "size": _size_text(v),
              "percent": 100 * v / total if total else 0}
             for k, v in sizes.items() if v > 0]
    items.sort(key=lambda i: -i["bytes"])
    return {"items": items, "free": _size_text(st.f_bavail * st.f_frsize), "total": _size_text(total)}


def unused_flatpak_refs():
    refs = []
    for inst in (Flatpak.Installation.new_system(None), Flatpak.Installation.new_user(None)):
        try:
            for r in inst.list_unused_refs(None, None):
                refs.append((inst, r))
        except GLib.Error as e:
            log.warning("unused refs: %s", e.message)
    return refs


LEFTOVER = ".before-sloth-os"      # app-storage: what was under a folder moved by hand, set aside on "back"


def _leftovers_size():
    """The old copies set aside after a move done by hand was taken over and brought back (app-storage adopt,
    back): the ones this account can measure (app-storage deletes every account's)."""
    home = Path.home()
    paths = [p for p in (Path("/var/lib/flatpak" + LEFTOVER), home / (".local/share/flatpak" + LEFTOVER),
                         home / (".var/app" + LEFTOVER)) if p.is_dir()]
    if not paths:
        return 0
    try:
        r = subprocess.run(["du", "-s", "-B1", "-x", *map(str, paths)], capture_output=True, text=True, timeout=120)
        return sum(int(line.split()[0]) for line in r.stdout.splitlines() if line.split()) or 1
    except (OSError, ValueError, subprocess.SubprocessError):
        return 1


def cleanup_items(apps_unused=None):
    """What "Clean up" could delete, measured: [{id, bytes, selected}] (the system's part has no size: it is only
    known after rpm-ostree has cleaned up). The user's own files (used installers) are not ticked by default."""
    refs = unused_flatpak_refs() if apps_unused is None else apps_unused
    installers = cl.used_installers(a.meta.get("installer", "") for a in library.all_apps())
    items = [
        {"id": "cache", "bytes": sum(s for _, s in cl.old_cache_files()), "selected": True},
        {"id": "trash", "bytes": cl.trash_size(), "selected": True},
        {"id": "apps", "bytes": sum(r.get_installed_size() for _, r in refs), "selected": True},
        {"id": "installers", "bytes": sum(s for _, s in installers), "selected": False},
        {"id": "system", "bytes": -1, "selected": True},
        {"id": "leftovers", "bytes": _leftovers_size(), "selected": True},
    ]
    return [i for i in items if i["bytes"] != 0]


class DisksController(QObject):
    changed = Signal()
    _drives_ready = Signal(object)
    _cleanup_ready = Signal(object, str)
    _usage_ready = Signal(object)
    _items_ready = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drives = []
        self._cleanup = ""
        self._cleanup_size = 0
        self._busy = False
        self._usage = {}
        self._usage_busy = False
        self._free_before = 0
        self._ostree = None
        self._txn = None
        self._items = []           # what "Clean up" could delete (cleanup_items), shown for review
        self._scanning = False
        self._chosen = set()       # what is being deleted now
        self._items_ready.connect(self._on_items)
        self._drives_ready.connect(self._on_drives)
        self._usage_ready.connect(self._on_usage)
        self._cleanup_ready.connect(self._on_cleanup)
        # whether the machine has a Windows or another Linux's partition (bringing files over; we look without
        # mounting); the card says "from your other Linux" when there is no Windows
        parts = windows_import.candidates()
        self._windows = bool(parts)
        self._import_kind = "linux" if parts and all(p.get("kind") == "linux" for p in parts) else "windows"
        self.refresh()

    drives = Property("QVariantList", lambda self: list(self._drives), notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    cleanupText = Property(str, lambda self: self._cleanup, notify=changed)
    hasWindows = Property(bool, lambda self: self._windows, constant=True)
    importKind = Property(str, lambda self: self._import_kind, constant=True)
    usage = Property("QVariantMap", lambda self: dict(self._usage), notify=changed)
    usageBusy = Property(bool, lambda self: self._usage_busy, notify=changed)
    scanning = Property(bool, lambda self: self._scanning, notify=changed)

    _ITEM_TEXTS = {
        "cache": (N_("Temporary files not used for a month"),
                  N_("Programs make these again when they need them.")),
        "trash": (N_("Trash"), N_("The files you deleted earlier.")),
        "apps": (N_("Components no app uses anymore"), N_("Left over after removing or updating apps.")),
        "installers": (N_("Windows installers already used"),
                       N_("A program was already installed from these. Only needed to install it again.")),
        "leftovers": (N_("Old copies of the apps"),
                      N_("Left on the system disk when the apps were moved to another drive by hand. The apps don't "
                         "use them. Needs administrator approval.")),
        "system": (N_("Temporary system files and cached update data"),
                   N_("Needs administrator approval. The previous system version and the kept ones stay.")),
    }

    @Property("QVariantList", notify=changed)
    def cleanupItems(self):
        return [{**i, "name": tr(self._ITEM_TEXTS[i["id"]][0]), "description": tr(self._ITEM_TEXTS[i["id"]][1]),
                 "size": _size_text(i["bytes"]) if i["bytes"] > 0 else ""} for i in self._items]

    @Property(str, notify=changed)
    def selectedSize(self):
        total = sum(i["bytes"] for i in self._items if i["selected"] and i["bytes"] > 0)
        return _size_text(total) if total else ""

    @Slot()
    def scanCleanup(self):
        """Measures what could be deleted (in the background: it walks the cache)."""
        if self._scanning or self._busy:
            return
        self._scanning, self._cleanup = True, ""
        self.changed.emit()
        threading.Thread(target=lambda: self._items_ready.emit(cleanup_items()), daemon=True).start()

    def _on_items(self, items):
        self._items, self._scanning = items, False
        if not items:
            self._cleanup = tr("Nothing to clean up, everything's fine.")
        self.changed.emit()

    @Slot()
    def cancelCleanup(self):
        self._items = []
        self.changed.emit()

    @Slot(str, bool)
    def setCleanupSelected(self, item_id, selected):
        for i in self._items:
            if i["id"] == item_id:
                i["selected"] = selected
        self.changed.emit()

    @Slot()
    def measure(self):
        """What uses the space (space_usage); it reads every file, so it runs in the background."""
        if self._usage_busy:
            return
        self._usage_busy = True
        self.changed.emit()

        def work():
            try:
                self._usage_ready.emit(space_usage())
            except OSError as e:
                log.warning("space usage: %s", e)
                self._usage_ready.emit({})
        threading.Thread(target=work, daemon=True).start()

    def _on_usage(self, usage):
        self._usage, self._usage_busy = usage, False
        self.changed.emit()

    @Slot()
    def importFromWindows(self):
        """Bringing files over from Windows: Welcome with this one step (sloth_welcome, --windows-import)."""
        subprocess.Popen(["sloth-welcome", "--windows-import"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot()
    def refresh(self):
        def work():
            try:
                drives = list_drives()
            except GLib.Error as e:
                log.warning("udisks: %s", e.message)
                drives = []
            self._drives_ready.emit(drives)
        threading.Thread(target=work, daemon=True).start()

    def _on_drives(self, drives):
        self._drives = drives
        self.changed.emit()

    @Slot(str)
    def openFolder(self, path):
        if path:
            subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @staticmethod
    def _free_bytes():
        st = os.statvfs("/var")
        return st.f_bavail * st.f_frsize

    @Slot()
    def cleanupSelected(self):
        """Deletes the ticked items: first the system's temporary files and cached update data (rpm-ostree
        cleanup, with administrator approval), then the user's own parts and the apps' unused components. The
        result is the space really freed."""
        if self._busy:
            return
        chosen = {i["id"] for i in self._items if i["selected"]}
        if not chosen:
            return
        self._busy, self._chosen, self._items = True, chosen, []
        self._cleanup = tr("Deleting…")
        self._free_before = self._free_bytes()
        self.changed.emit()
        if "system" not in chosen:
            self._apps_cleanup()
            return
        try:
            self._ostree = self._ostree or RpmOstree()
            self._ostree.cleanup(self._follow_cleanup, lambda raw: self._apps_cleanup(f"rpm-ostree: {raw}"))
        except GLib.Error as e:
            self._apps_cleanup(e.message)

    def _follow_cleanup(self, address):
        if not address:
            self._apps_cleanup()
            return
        self._txn = Transaction(address, lambda _t: None, lambda _p: None, lambda _a, _b: None,
                                lambda ok, raw: self._apps_cleanup("" if ok else raw))

    def _apps_cleanup(self, problem=""):
        """The second step (in the background): the user's own parts and the unused Flatpak components."""
        self._txn = None
        chosen = self._chosen
        if problem:
            # e.g. no administrator approval: the rest still goes on
            log.warning("system cleanup: %s", problem)

        def freed_text():
            # Btrfs gives the space of deleted files back only when it writes its next commit: without this, 500 MB
            # of old copies showed as "40 MB freed" (VM test 2026-12-10)
            os.sync()
            freed = self._free_bytes() - self._free_before
            if freed < 1000 ** 2:
                return tr("Nothing to clean up, everything's fine.")
            return tr("Done! {size} of space freed.", size=_size_text(freed))

        def work():
            if "cache" in chosen:
                cl.delete_files(cl.old_cache_files())
                cl.remove_empty_dirs()
            if "trash" in chosen:
                cl.empty_trash()
            if "installers" in chosen:
                cl.delete_files(cl.used_installers(a.meta.get("installer", "") for a in library.all_apps()))
            if "leftovers" in chosen:          # root's: /var/lib/flatpak's and every account's (administrator)
                try:
                    subprocess.run(["pkexec", "/usr/libexec/sloth-os/sloth-helper", "app-storage", "drop-leftovers"],
                                   capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
                except (OSError, subprocess.SubprocessError) as e:
                    log.warning("leftovers: %s", e)
            refs = unused_flatpak_refs() if "apps" in chosen else []
            if not refs:
                self._cleanup_ready.emit(None, freed_text())
                return
            by_inst = {}
            for inst, r in refs:
                by_inst.setdefault(inst.get_id(), (inst, []))[1].append(r.format_ref())
            try:
                for inst, names in by_inst.values():
                    txn = Flatpak.Transaction.new_for_installation(inst, None)
                    for n in names:
                        txn.add_uninstall(n)
                    txn.run(None)
                self._cleanup_ready.emit(None, freed_text())
            except GLib.Error as e:
                log.warning("cleanup: %s", e.message)
                self._cleanup_ready.emit(None, tr("Couldn't delete everything. Try again later."))

        threading.Thread(target=work, daemon=True).start()

    def _on_cleanup(self, _unused, text):
        self._busy = False
        self._cleanup = text
        self.changed.emit()
        self.refresh()
        if self._usage:
            self.measure()
