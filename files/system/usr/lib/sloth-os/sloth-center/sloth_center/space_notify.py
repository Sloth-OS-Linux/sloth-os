"""A notification when the system disk is getting full (Sloth Center -> Disks shows what takes the space).

It runs in the user's session (sloth-space-notify.service at login, sloth-space-notify.timer every hour). It speaks
up once per level ("low", then "critical"), again only when it gets worse or a week later; with enough room again it
forgets, so it can warn the next time. If the apps could go to another drive with more room, it says so. "Clean up…" opens Disks with what could be
deleted already measured (the first thing to try).
Start: python3 -m sloth_center.space_notify
"""
import os
import subprocess
import time
from pathlib import Path

from sloth_common import quiet_hours

from . import launch
from .i18n import tr
from .texts import size_text

SEEN = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "sloth-os" / "space-notified"
LEVELS = {"low": 1, "critical": 2}
AGAIN_AFTER = 7 * 24 * 3600


def level(free, total):
    """None, "low" (under 10% or 10 GB free) or "critical" (under 5% or 5 GB)."""
    gb, pct = free / 1024 ** 3, 100 * free / total if total else 100
    if pct < 5 or gb < 5:
        return "critical"
    if pct < 10 or gb < 10:
        return "low"
    return None


def other_drive(free):
    """The name of a drive the apps could move to (they are on the system disk, it has more room), or ""."""
    try:
        from . import app_storage
        points = app_storage._mount_points()
        if app_storage.load_state().get("parts") or any(str(d) in points for d in (app_storage.SYSTEM_DIR,
                                                                                    *app_storage.OWN_DIRS)):
            return ""                          # moved already (by Sloth Center or by hand)
        better = [t for t in app_storage.targets() if t["freeBytes"] > free + 10 * 1024 ** 3]
        return max(better, key=lambda t: t["freeBytes"])["name"] if better else ""
    except Exception:  # noqa: BLE001 (the notification comes without the hint)
        return ""


def main():
    try:
        st = os.statvfs("/var")                # where the apps, the files and the system's versions are
    except OSError:
        return 0
    free, total = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
    now = level(free, total)
    try:
        seen, when = SEEN.read_text().split()
        when = float(when)
    except (OSError, ValueError):
        seen, when = "", 0.0
    if now is None:
        if seen:
            SEEN.unlink(missing_ok=True)       # enough room again: the next time it warns again
        return 0
    if LEVELS.get(seen, 0) >= LEVELS[now] and time.time() - when < AGAIN_AFTER:
        return 0
    # quiet hours (Sloth Center -> Updates): not now, it comes again when they end
    if quiet_hours.defer("sloth_center.space_notify"):
        return 0
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text(f"{now} {time.time():.0f}\n")
    drive = other_drive(free)
    if drive:
        body = tr("Only {free} is left on the system disk. The apps can move to {drive}, which has more room: "
                  "Sloth Center does it for you.", free=size_text(free), drive=drive)
    else:
        body = tr("Only {free} is left on the system disk. Updates and new apps need room: Sloth Center shows "
                  "what takes the space and what can go.", free=size_text(free))
    try:
        r = subprocess.run(["notify-send", "--app-name=Sloth OS", "--icon=drive-harddisk",
                            "--urgency=" + ("critical" if now == "critical" else "normal"), "--expire-time=0",
                            "--action=clean=" + tr("Clean up…"), "--action=open=" + tr("Open Sloth Center"),
                            tr("The system disk is getting full"), body],
                           capture_output=True, text=True)
    except OSError:
        return 0
    if r.stdout.strip() == "open":
        launch.open_center("disks")
    elif r.stdout.strip() == "clean":
        launch.open_center("disks:cleanup")     # what could be deleted, measured and shown at once
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
