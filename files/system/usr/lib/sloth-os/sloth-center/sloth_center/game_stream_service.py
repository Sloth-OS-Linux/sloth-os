"""Playing on the TV or a phone: the service (sloth_common/game_stream.py has the whole description).

  game-stream run     the user service (sloth-game-stream.service): while streaming is on and the computer is on a
                      home or private network, Sunshine runs; on any other network it is stopped. When a TV or phone
                      asks to connect, a notification says where to type its code.
  game-stream setup   turning the feature on in Sloth Center: Sunshine's settings, its account and KDE's permission
                      to see the screen without asking (exit 0, or 3 when one of them failed)
  game-stream teardown  turning it off: Sunshine stops and loses that permission

Start: /usr/libexec/sloth-os/game-stream <command>
"""
import logging
import subprocess
import sys
import threading
import time

from sloth_common import game_stream as gs

from . import launch
from .i18n import tr

log = logging.getLogger("game-stream")
POLL_S = 5
QUICK_S = 20          # Sunshine ending sooner than this after its start did not start
MAX_QUICK = 3         # quick ends in a row before giving up (until the settings change)


def notify(title, body, actions=(), icon="video-television"):
    """-> the chosen action's key, or "" (it waits for the answer: call it in a thread)."""
    cmd = ["notify-send", "--app-name=Sloth OS", f"--icon={icon}"]
    cmd += [f"--action={key}={text}" for key, text in actions]
    try:
        return subprocess.run(cmd + [title, body], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def quiet(cmd, timeout=30):
    """-> True when the command worked (its output is not needed)."""
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def open_page():
    # its own transient unit (launch.py): a child of this service would share its cgroup
    launch.open_center("games")


class Service:
    def __init__(self, start=None):
        self.proc = None
        self.started = 0.0
        self.quick = 0
        self.blocked_mtime = None      # gave up: waits until the settings file changes
        self.asked = set()             # pairing requests already announced
        self._start = start or (lambda: subprocess.Popen(gs.run_command(), stdout=subprocess.DEVNULL,
                                                         stderr=subprocess.DEVNULL, start_new_session=True))

    @staticmethod
    def settings_mtime():
        try:
            return gs.SETTINGS.stat().st_mtime
        except OSError:
            return None

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        quiet(gs.kill_command())      # one left from before (an earlier session, a crash): never two at once
        try:
            gs.write_conf()
        except OSError as e:
            log.warning("sunshine.conf: %s", e)
        self.proc = self._start()
        self.started = time.monotonic()

    def stop(self):
        if self.proc is None:
            return
        # Sunshine runs in Flatpak's own scope: ending `flatpak run` alone would leave it running
        quiet(gs.kill_command())
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc = None

    def tick(self):
        settings = gs.load()
        if not settings["enabled"] or not gs.installed():
            self.stop()
            self.quick, self.blocked_mtime = 0, None
            gs.write_status({"state": "off"})
            return
        kind, name, _ = gs.network()
        if kind not in gs.STREAM_KINDS:
            self.stop()
            gs.write_status({"state": "network", "kind": kind, "network": name})
            return
        if self.blocked_mtime is not None:
            if self.settings_mtime() == self.blocked_mtime:
                return
            self.quick, self.blocked_mtime = 0, None
        if self.proc is not None and not self.alive():
            # ended by itself: quickly means it could not start
            self.quick = self.quick + 1 if time.monotonic() - self.started < QUICK_S else 0
            self.proc = None
            if self.quick >= MAX_QUICK:
                self.blocked_mtime = self.settings_mtime()
                gs.write_status({"state": "error", "network": name})
                return
        if not self.alive():
            self.start()
        state = "on" if gs.permission_given() else "permission"
        gs.write_status({"state": state, "network": name})
        self.announce(settings["password"])

    def announce(self, password):
        """A TV or phone waits for its code: one notification for each request, with a button to the page."""
        try:
            waiting = gs.pending(password)
        except gs.ApiError:
            return
        for request in waiting:
            if request.get("id") in self.asked:
                continue
            self.asked.add(request.get("id"))
            device = request.get("name") or tr("A device")

            def ask(device=device):
                answer = notify(tr("{device} wants to play on this computer", device=device),
                                tr("Moonlight shows a 4-digit code on {device}. Type it in Sloth Center to connect.",
                                   device=device),
                                [("open", tr("Type the code"))])
                if answer == "open":
                    open_page()
            threading.Thread(target=ask, daemon=True).start()


def run():
    service = Service()
    import signal

    def end(*_):
        service.stop()
        gs.write_status({"state": "off"})
        sys.exit(0)
    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    while True:
        try:
            service.tick()
        except Exception:   # noqa: BLE001 - the service must keep running
            log.exception("tick")
        time.sleep(POLL_S)


def setup():
    """Sunshine's settings and its own account (a long random password, kept in the 0600 settings file)."""
    settings = gs.load()
    try:
        gs.write_conf()
    except OSError as e:
        log.warning("sunshine.conf: %s", e)
        return 3
    if not settings["password"]:
        settings["password"] = gs.new_password()
    try:
        r = subprocess.run(gs.creds_command(settings["password"]), capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("creds: %s", e)
        return 3
    if r.returncode != 0:
        log.warning("creds: %s", (r.stderr or r.stdout)[-500:])
        return 3
    if not quiet(gs.permission_command(True)):
        log.warning("KDE permission could not be set")
        return 3
    settings["enabled"] = True
    gs.save(settings)
    return 0


def teardown():
    """Turning streaming off: Sunshine stops, and it is no longer allowed to see the screen without asking."""
    quiet(gs.kill_command())
    quiet(gs.permission_command(False))
    return 0


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    what = argv[1] if len(argv) > 1 else ""
    actions = {"run": run, "setup": setup, "teardown": teardown}
    if what not in actions:
        print(__doc__, file=sys.stderr)
        return 64
    return actions[what]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
