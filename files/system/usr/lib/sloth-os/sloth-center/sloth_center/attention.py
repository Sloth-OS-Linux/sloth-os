"""What needs the user: a bar at the top of Sloth Center, on every page, while the problem lasts.

The same checks as the notifications (apps_notify, space_notify, drive_notify), so a notification closed without
reading it is not the only place it was said. Each item: {"id", "type" ("warning"/"error"), "text", "action",
"page"} ("page": a module id, "disks:cleanup" style with an action). "Later" hides an item until Sloth Center starts
again; it comes back then if the problem is still there.
"""
import os
import threading
import time

from PySide6.QtCore import QObject, Property, Signal, Slot

from .i18n import tr
from .texts import size_text


def _apps_drive():
    try:
        from . import app_storage
        info = app_storage.status()
    except Exception:  # noqa: BLE001 (nothing to say about it then)
        return []
    if info.get("mode") != "missing":
        return []
    return [{"id": "apps-drive", "type": "error", "page": "disks", "action": tr("Show the drives"),
             "text": tr("The apps are on {drive}, so they can't start now. Connect it and restart the computer.",
                        drive=info.get("drive") or "")}]


def _space():
    from . import space_notify
    try:
        st = os.statvfs("/var")
    except OSError:
        return []
    free, total = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
    now = space_notify.level(free, total)
    if now is None:
        return []
    return [{"id": "space", "type": "error" if now == "critical" else "warning", "page": "disks:cleanup",
             "action": tr("Clean up…"),
             "text": tr("Only {free} is left on the system disk. Updates and new apps need room: Sloth Center shows "
                        "what takes the space and what can go.", free=size_text(free))}]


def _drives():
    from . import drive_notify
    try:
        found = [d for d in drive_notify.drives() if d["state"] in ("worn", "failing")]
    except Exception:  # noqa: BLE001
        return []
    if not found:
        return []
    system_disk, apps_disk = drive_notify._disk_of("/var"), drive_notify._apps_disk()
    out = []
    for d in found:
        _title, body, urgency = drive_notify.message(d, system_disk, apps_disk)
        out.append({"id": "drive-" + d["id"], "type": "error" if urgency == "critical" else "warning",
                    "page": "backup", "action": tr("Back up now"), "text": body})
    return out


def _apps():
    from . import installed_apps
    try:
        broken = [a for a in installed_apps.list_apps() if a.get("missing")]
    except Exception:  # noqa: BLE001
        return []
    if not broken:
        return []
    names = ", ".join(dict.fromkeys(a["name"] for a in broken))
    return [{"id": "apps", "type": "warning", "page": "apps", "action": tr("Repair"),
             "text": tr("These apps can't start, because a part they need is missing: {names}", names=names)}]


def glance():
    """The System status page's tiles: {"storage": {"state", "free"}, "drives": {"state", "names"},
    "apps": {"state", "names"}}; state: "ok", "warning" or "error"."""
    out = {}
    try:
        from . import space_notify
        st = os.statvfs("/var")
        free, total = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
        level = space_notify.level(free, total)
        out["storage"] = {"state": {"low": "warning", "critical": "error"}.get(level, "ok"), "free": size_text(free)}
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import drive_notify
        bad = [d for d in drive_notify.drives() if d["state"] in ("worn", "failing")]
        out["drives"] = {"state": "error" if any(d["state"] == "failing" for d in bad) else "warning" if bad else "ok",
                         "names": ", ".join(d["name"] for d in bad)}
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import installed_apps
        broken = [a for a in installed_apps.list_apps() if a.get("missing")]
        out["apps"] = {"state": "warning" if broken else "ok",
                       "names": ", ".join(dict.fromkeys(a["name"] for a in broken))}
    except Exception:  # noqa: BLE001
        pass
    return out


def collect():
    out = []
    for check in (_apps_drive, _drives, _space, _apps):
        try:
            out += check()
        except Exception:  # noqa: BLE001 (one check going wrong does not hide the others)
            pass
    return sorted(out, key=lambda i: i["type"] != "error")      # the serious ones first


class AttentionController(QObject):
    changed = Signal()
    _ready = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items, self._hidden, self._busy, self._when = [], set(), False, -60.0
        self._glance = {}
        self._ready.connect(self._on_ready)

    @Property("QVariantList", notify=changed)
    def items(self):
        return [i for i in self._items if i["id"] not in self._hidden]

    @Property("QVariantMap", notify=changed)
    def glance(self):
        return self._glance

    @Slot()
    def refresh(self):
        if self._busy or time.monotonic() - self._when < 20:     # the window got the focus again right away
            return
        self._busy, self._when = True, time.monotonic()
        threading.Thread(target=lambda: self._ready.emit((collect(), glance())), daemon=True).start()

    def _on_ready(self, found):
        self._busy = False
        self._items, self._glance = found
        self.changed.emit()

    @Slot(str)
    def hide(self, item_id):
        self._hidden.add(item_id)
        self.changed.emit()
