"""Notifications about the apps themselves, so nobody has to open Sloth Center to find out:
  - an app that can't start, because a runtime it needs is missing: "Repair" installs it right from the notification
    (the same check and repair as Sloth Center -> Apps, installed_apps.py);
  - the drive with the apps is missing (Sloth Center -> Disks shows the same as a red card): once per start.

It runs in the user's session: sloth-apps-notify.service at sign-in, and sloth-apps-notify.path when the apps change
(Flatpak touches .changed in its folders after every install, update or removal). A broken app is reported once; it
is reported again only after it was fine in between. Quiet hours (Sloth Center -> Updates) are respected.
Start: python3 -m sloth_center.apps_notify
"""
import json
import os
import subprocess
from pathlib import Path

from sloth_common import quiet_hours

from . import launch
from .i18n import tr

STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "sloth-os" / "apps-notified.json"
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")


def _load():
    try:
        data = json.loads(STATE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(data) + "\n")


def _notify(title, body, actions=(), icon="dialog-warning", urgency="normal", replace="", stays=True):
    """-> the chosen action's key, or "". replace: the id of a notification this one takes the place of; stays:
    it waits on the screen until it is closed (a good news goes away by itself)."""
    cmd = ["notify-send", "--app-name=Sloth OS", f"--icon={icon}", f"--urgency={urgency}"]
    cmd += ["--expire-time=0"] if stays else []
    cmd += [f"--replace-id={replace}"] if replace else []
    cmd += [f"--action={key}={text}" for key, text in actions]
    try:
        return subprocess.run(cmd + [title, body], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def _busy():
    """A flatpak command is running (e.g. the automatic app update): what is missing may be on its way. The check
    runs again a bit later then. (Discover and Sloth Welcome install the runtime before the app, so an app is never
    there without its runtime while they work.)"""
    if subprocess.run(["pgrep", "-x", "flatpak"], capture_output=True).returncode != 0:
        return False
    try:
        subprocess.run(["systemd-run", "--user", "--collect", "--unit=sloth-apps-notify-again", "--on-active=90",
                        "--setenv=PYTHONPATH=/usr/lib/sloth-os/sloth-center:/usr/lib/sloth-os/common",
                        "/usr/bin/python3", "-m", "sloth_center.apps_notify"], capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        pass
    return True


def drive_missing(state):
    """The drive with the apps is missing: once per start."""
    try:
        from . import app_storage
        info = app_storage.status()
    except Exception:  # noqa: BLE001
        return False
    if info.get("mode") != "missing":
        return False
    boot = BOOT_ID.read_text().strip() if BOOT_ID.exists() else ""
    if state.get("missing_boot") == boot:
        return False
    if quiet_hours.defer("sloth_center.apps_notify"):
        return True
    state["missing_boot"] = boot
    _save(state)
    choice = _notify(tr("The drive with the apps isn't connected"),
                     tr("The apps are on {drive}, so they can't start now. Connect it and restart the computer.",
                        drive=info.get("drive") or ""),
                     [("open", tr("Open Sloth Center"))], icon="drive-harddisk", urgency="critical")
    if choice == "open":
        launch.open_center("disks")
    return True


def broken_apps(state):
    """Apps that can't start (a runtime is missing): reported once, "Repair" right here."""
    from . import installed_apps
    try:
        broken = [a for a in installed_apps.list_apps() if a.get("missing")]
    except Exception:  # noqa: BLE001 (no libflatpak: nothing to say)
        return
    refs = sorted(a["ref"] for a in broken)
    known = set(state.get("broken", []))
    if set(refs) != known:
        state["broken"] = [r for r in refs if r in known]     # the fixed ones are forgotten
    new = [a for a in broken if a["ref"] not in known]
    if not new:
        _save(state)
        return
    if quiet_hours.defer("sloth_center.apps_notify"):
        return
    state["broken"] = refs
    _save(state)
    names = ", ".join(dict.fromkeys(a["name"] for a in broken))
    choice = _notify(tr("Some apps can't start"),
                     tr("A part they need is missing: {names}. Sloth OS can repair them (it downloads what they "
                        "need).", names=names),
                     [("repair", tr("Repair")), ("open", tr("Open Sloth Center"))])
    if choice == "open":
        launch.open_center("apps")
    elif choice == "repair":
        # the download can take minutes: something on the screen meanwhile (the result takes its place)
        try:
            working = subprocess.run(["notify-send", "--app-name=Sloth OS", "--icon=system-software-update",
                                      "--expire-time=0", "--print-id", tr("Repairing the apps…"),
                                      tr("Downloading what they need. It can take a few minutes.")],
                                     capture_output=True, text=True).stdout.strip()
        except OSError:
            working = ""
        if installed_apps.repair(broken):
            state["broken"] = []               # fine again: the next time one breaks it is reported again
            _save(state)
            _notify(tr("Repaired. The apps can start again."), names, icon="dialog-positive", replace=working,
                    stays=False)
        else:
            again = _notify(tr("Couldn't repair them. Check the internet connection, then try again."), names,
                            [("open", tr("Open Sloth Center"))], replace=working)
            if again == "open":
                launch.open_center("apps")


def main():
    state = _load()
    if drive_missing(state):
        return 0                               # the apps aren't there: nothing else to say about them
    if not _busy():
        broken_apps(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
