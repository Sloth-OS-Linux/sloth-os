"""A notification when a drive starts failing, so the files can be backed up while it still works.

The drives' own health reports (SMART), as UDisks collects them (health.smart_state, the same as Sloth Center ->
System status and Disks). A drive is reported once per state: "worn" (bad sectors, worn out), then "failing" (the
drive itself says it may fail soon); never twice for the same state. It is said more strongly for the drive Sloth OS
is on and for the drive with the apps.

It runs in the user's session: sloth-drive-notify.service at sign-in, sloth-drive-notify.timer once a day. Quiet
hours (Sloth Center -> Updates) are respected.
Start: python3 -m sloth_center.drive_notify
"""
import json
import os
import subprocess
from pathlib import Path

from gi.repository import Gio, GLib
from sloth_common import quiet_hours

from . import launch
from .health import smart_state
from .i18n import tr

STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "sloth-os" / "drive-notified.json"
RANK = {"ok": 0, "worn": 1, "failing": 2}


def _disk_of(path):
    """The name of the whole disk a folder is on (e.g. "nvme0n1"), or ""."""
    try:
        src = subprocess.run(["findmnt", "-n", "-o", "SOURCE", "--target", str(path)], capture_output=True,
                             text=True, timeout=10).stdout.strip().split("[", 1)[0]
        if not src.startswith("/dev/"):
            return ""
        out = subprocess.run(["lsblk", "-s", "-n", "-r", "-o", "NAME,TYPE", src], capture_output=True, text=True,
                             timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    for line in out.splitlines():
        name, _, kind = line.partition(" ")
        if kind.strip() == "disk":
            return name
    return ""


def _apps_disk():
    try:
        from . import app_storage
        root = app_storage.load_state().get("root")
    except Exception:  # noqa: BLE001 (no hint about the apps then)
        return ""
    return _disk_of(root) if root else ""


def drives():
    """[{"id", "name", "state", "disk"}] of the drives UDisks knows."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        objects = bus.call_sync("org.freedesktop.UDisks2", "/org/freedesktop/UDisks2",
                                "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None,
                                GLib.VariantType("(a{oa{sa{sv}}})"), Gio.DBusCallFlags.NONE, 10000, None).unpack()[0]
    except GLib.Error:
        return []
    disks = {}                                 # drive object -> its whole-disk device name
    for ifaces in objects.values():
        block = ifaces.get("org.freedesktop.UDisks2.Block")
        if block and "org.freedesktop.UDisks2.Partition" not in ifaces and block.get("Drive", "/") != "/":
            dev = bytes(block.get("Device", b"")).rstrip(b"\0").decode(errors="replace")
            disks.setdefault(block["Drive"], dev.rsplit("/", 1)[-1])
    out = []
    for path, ifaces in objects.items():
        drive = ifaces.get("org.freedesktop.UDisks2.Drive")
        if drive is None:
            continue
        name = " ".join(p for p in (drive.get("Vendor", "").strip(), drive.get("Model", "").strip()) if p) \
            or path.rsplit("/", 1)[-1]
        out.append({"id": drive.get("Id") or path, "name": name, "state": smart_state(ifaces),
                    "disk": disks.get(path, "")})
    return out


def _load():
    try:
        data = json.loads(STATE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def message(drive, system_disk, apps_disk):
    """(title, body, urgency) for a drive in a worse state."""
    if drive["state"] == "failing":
        title = tr("A drive may fail soon")
        body = tr("{names} reports that it may fail soon. Back up your important files as soon as possible, and plan "
                  "to replace the disk.", names=drive["name"])
    else:
        title = tr("A drive is showing signs of wear")
        body = tr("{names} is showing signs of wear. It still works, but back up your important files regularly.",
                  names=drive["name"])
    if drive["disk"] and drive["disk"] == system_disk:
        body += " " + tr("Sloth OS is on this drive: if it fails, the computer won't start.")
    elif drive["disk"] and drive["disk"] == apps_disk:
        body += " " + tr("Your apps are on this drive: if it fails, they can't start.")
    important = drive["state"] == "failing" or (drive["disk"] and drive["disk"] in (system_disk, apps_disk))
    return title, body, "critical" if important else "normal"


def main(found=None):
    found = drives() if found is None else found
    seen = _load()
    worse = [d for d in found if RANK.get(d["state"], 0) > RANK.get(seen.get(d["id"], "ok"), 0)]
    # a drive that is fine again (e.g. replaced, same model) can be reported again later
    changed = {k: v for k, v in seen.items() if not any(d["id"] == k and d["state"] == "ok" for d in found)}
    if not worse:
        if changed != seen:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(changed) + "\n")
        return 0
    if quiet_hours.defer("sloth_center.drive_notify"):
        return 0
    for d in worse:
        changed[d["id"]] = d["state"]
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(changed) + "\n")
    system_disk, apps_disk = _disk_of("/var"), _apps_disk()
    worse.sort(key=lambda d: -RANK[d["state"]])
    for d in worse:
        title, body, urgency = message(d, system_disk, apps_disk)
        try:
            choice = subprocess.run(["notify-send", "--app-name=Sloth OS", "--icon=drive-harddisk",
                                     f"--urgency={urgency}", "--expire-time=0",
                                     "--action=backup=" + tr("Back up now"), "--action=open=" + tr("Show the drives"),
                                     title, body], capture_output=True, text=True).stdout.strip()
        except OSError:
            return 0
        if choice == "backup":
            launch.open_center("backup")
        elif choice == "open":
            launch.open_center("disks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
