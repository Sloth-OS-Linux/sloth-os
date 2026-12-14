"""Game clips: the service and the shortcuts (sloth_common/game_clips.py has the whole description).

  game-clips run      the user service (sloth-game-clips.service): while a game runs and game clips are on, GPU Screen
                      Recorder runs in replay mode; saved clips get the game's name, a message on the screen says so,
                      and when the game ends one notification tells how many were saved, with "Open folder"
  game-clips save     Meta+Alt+G: save the last moments of the game
  game-clips record   Meta+Alt+V: start a recording, or stop and save it
  game-clips setup    turning the feature on in Sloth Center: KDE asks once for the permission to see the screen
                      (while nothing else happens); exit 0 when it was given and kept, 2 when not, 3 when the
                      recorder can't start

Start: /usr/libexec/sloth-os/game-clips <command>
"""
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from sloth_common import game_clips as gc
from sloth_common import game_mode as gm

from .i18n import tr

log = logging.getLogger("game-clips")
POLL_S = 4
GRACE_S = 12          # a launcher handing over to the game, or a game restarting itself: not the end yet
QUICK_S = 15          # the recorder ending sooner than this after its start did not start
SETUP_S = 180         # the time the user has for KDE's question
RECORDING = gc.RUNTIME / "sloth-os" / "game-clips-recording"   # a recording is going on (the record shortcut)


def osd(text, icon="media-record"):
    """A short message on the screen (KDE's on-screen display: it shows over a game, unlike notifications)."""
    try:
        subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.plasmashell", "--object-path",
                        "/org/kde/osdService", "--method", "org.kde.osdService.showText", icon, text],
                       capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def notify(title, body, actions=(), icon="media-record"):
    """-> the chosen action's key, or "" (it waits for the answer: call it in a thread)."""
    cmd = ["notify-send", "--app-name=Sloth OS", f"--icon={icon}"]
    cmd += [f"--action={key}={text}" for key, text in actions]
    try:
        return subprocess.run(cmd + [title, body], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def open_folder(path):
    subprocess.Popen(["xdg-open", str(path)], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def encoder_problem(text):
    """The recorder's error output says it has no video encoder it can use (no graphics card driver for it). Not
    when it has no graphics driver at all: it needs OpenGL on the graphics card to capture, the processor's encoder
    does not help then ("using llvmpipe (software rendering) for opengl", seen in a virtual machine)."""
    text = text.lower()
    if "llvmpipe" in text or "failed to load opengl" in text:
        return False
    return any(w in text for w in ("encoder", "vaapi", "nvenc", "vulkan video", "codec"))


def portal_problem(text):
    text = text.lower()
    return "portal" in text and any(w in text for w in ("cancel", "denied", "failed", "rejected", "error"))


class Recorder:
    """One GPU Screen Recorder in replay mode, started for a game."""

    def __init__(self, settings, game, on_saved):
        self.settings, self.game, self.on_saved = settings, game, on_saved
        self.started = time.monotonic()
        self.errors = []
        for folder in (settings["clips"], settings["recordings"]):
            Path(folder).mkdir(parents=True, exist_ok=True)
        gc.SOCKET.parent.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(gc.command(settings), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, start_new_session=True)
        threading.Thread(target=self._read_out, daemon=True).start()
        threading.Thread(target=self._read_err, daemon=True).start()

    def _read_out(self):
        for line in self.proc.stdout:   # the path of every saved file (the recorder's other output goes to stderr)
            path = line.strip()
            if path.startswith("/"):
                self.on_saved(self, path)

    def _read_err(self):
        for line in self.proc.stderr:
            self.errors = (self.errors + [line.rstrip()])[-40:]

    def alive(self):
        return self.proc.poll() is None

    def stop(self):
        """A recording going on is saved first; then the recorder ends (the replay in memory is let go)."""
        if RECORDING.exists():
            gc.request("stop-replay-recording", timeout=30)
            RECORDING.unlink(missing_ok=True)
        gc.request("stop", timeout=10)
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class Service:
    def __init__(self):
        self.rec = None
        self.last_seen = 0.0
        self.saved = {"clips": 0, "recordings": 0}
        self.blocked = None        # the settings' mtime when a problem stopped the recorder: wait for a change
        self.lock = threading.Lock()

    def settings_mtime(self):
        try:
            return gc.SETTINGS.stat().st_mtime
        except OSError:
            return 0

    def status(self, state, game="", error=""):
        gc.write_status({"state": state, "game": game, "error": error})

    def on_saved(self, rec, path):
        """A saved file: named after the game, a message on the screen."""
        src = Path(path)
        dest = src.with_name(gc.clip_name(rec.game, src.name))
        try:
            if src.exists() and not dest.exists():
                src.rename(dest)
        except OSError as e:
            log.warning("rename %s: %s", src, e)
        is_clip = Path(rec.settings["clips"]) in src.parents or src.parent == Path(rec.settings["clips"])
        with self.lock:
            self.saved["clips" if is_clip else "recordings"] += 1
        osd(tr("Clip saved") if is_clip else tr("Recording saved"), "media-record")

    def start(self, settings, games):
        game = sorted(g["name"] for g in games.values())[0]
        log.info("start for %s", game)
        self.saved = {"clips": 0, "recordings": 0}
        RECORDING.unlink(missing_ok=True)
        self.rec = Recorder(settings, game, self.on_saved)
        self.status("on", game)

    def finish(self):
        """The game ended: the recorder stops; one notification about what was saved."""
        rec, self.rec = self.rec, None
        rec.stop()
        self.status("waiting")
        with self.lock:
            clips, recordings = self.saved["clips"], self.saved["recordings"]
        if clips or recordings:
            parts = []
            if clips:
                parts.append(tr("{n} clips", n=clips) if clips > 1 else tr("1 clip"))
            if recordings:
                parts.append(tr("{n} recordings", n=recordings) if recordings > 1 else tr("1 recording"))
            folder = rec.settings["clips"] if clips else rec.settings["recordings"]

            def ask():
                if notify(tr("Saved from {game}: {what}", game=rec.game, what=", ".join(parts)),
                          tr("They are in your Videos folder."), [("open", tr("Open folder"))]) == "open":
                    open_folder(folder)
            threading.Thread(target=ask, daemon=True).start()

    def failed(self, settings):
        """The recorder ended by itself: a missing hardware encoder gets the processor's; anything else waits."""
        rec, self.rec = self.rec, None
        text = "\n".join(rec.errors)
        quick = time.monotonic() - rec.started < QUICK_S
        log.warning("the recorder ended: %s", text[-500:])
        if quick and not settings["cpu"] and encoder_problem(text) and not portal_problem(text):
            settings["cpu"] = True
            gc.save(settings)        # the next game (and this one, at the next look) uses the processor
            return
        self.blocked = self.settings_mtime()
        if portal_problem(text):
            self.status("error", rec.game, "permission")
            threading.Thread(target=notify, daemon=True, args=(
                tr("Game clips can't see the screen"),
                tr("Open Sloth Center → Games → Game clips and turn it on again to give the permission."),
                (), "dialog-warning")).start()
        else:
            self.status("error", rec.game, "start")

    def tick(self):
        settings = gc.load()
        if self.blocked is not None and self.blocked != self.settings_mtime():
            self.blocked = None      # the user changed something (turned it on again): try again
        on = settings["enabled"] and gc.installed() and settings["clips"] and self.blocked is None
        if self.rec and not self.rec.alive():
            self.failed(settings)
            return
        if not on:
            if self.rec:
                self.finish()
            if self.blocked is None:
                self.status("off" if not settings["enabled"] else "waiting")
            return
        games = gm.find_games()
        now = time.monotonic()
        if games:
            self.last_seen = now
            if not self.rec:
                self.start(settings, games)
            elif settings["seconds"] != self.rec.settings["seconds"] or settings["cpu"] != self.rec.settings["cpu"]:
                self.finish()        # the length changed in Sloth Center: started again at the next look
        elif self.rec and now - self.last_seen > GRACE_S:
            self.finish()
        elif not self.rec:
            self.status("waiting")


def run():
    gc.write_status({"state": "off"})
    service = Service()
    stop = threading.Event()

    def end(*_):
        stop.set()
    import signal
    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    while not stop.is_set():
        try:
            service.tick()
        except Exception:    # one bad look must not end the service
            log.exception("tick")
        stop.wait(POLL_S)
    if service.rec:
        service.finish()
    return 0


def save_clip():
    if not gc.running():
        osd(tr("Clips can be saved while a game runs"), "dialog-information")
        return 1
    ok, data = gc.request("save-replay", timeout=60)
    if not ok:
        log.warning("save-replay: %s", data)
        osd(tr("Couldn't save the clip"), "dialog-warning")
        return 1
    return 0    # the service names the file and shows "Clip saved"


def toggle_recording():
    if not gc.running():
        osd(tr("Recording works while a game runs"), "dialog-information")
        return 1
    if not RECORDING.exists():
        ok, data = gc.request("start-replay-recording", timeout=30)
        if ok:
            RECORDING.parent.mkdir(parents=True, exist_ok=True)
            RECORDING.touch()
            osd(tr("Recording… Press Meta+Alt+V again to stop"), "media-record")
            return 0
        log.info("start-replay-recording: %s (stopping instead)", data)
    ok, data = gc.request("stop-replay-recording", timeout=60)
    RECORDING.unlink(missing_ok=True)
    if not ok:
        log.warning("stop-replay-recording: %s", data)
        osd(tr("Couldn't save the recording"), "dialog-warning")
        return 1
    return 0


def setup():
    """KDE's question about seeing the screen, now, while nothing else happens. The recorder runs in replay mode for
    a moment (nothing is written) and its socket answering means it sees the screen; the permission it got is kept
    in the token file. A recorder that can't encode on the graphics card is tried on the processor."""
    settings = gc.load()
    tmp = gc.RUNTIME / "sloth-os" / "game-clips-setup"
    tmp.mkdir(parents=True, exist_ok=True)
    check = dict(settings, clips=str(tmp), recordings=str(tmp))
    sock = gc.SOCKET.with_name("sloth-game-clips-setup.sock")
    sock.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        token_before = gc.TOKEN.stat().st_mtime if gc.TOKEN.exists() else 0
        proc = subprocess.Popen(gc.command(check, sock=sock), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True, start_new_session=True)
        started = time.monotonic()
        works = False
        while time.monotonic() - started < SETUP_S and proc.poll() is None:
            if gc.running(path=sock):
                works = True
                break
            time.sleep(1)
        if works:
            gc.request("stop", timeout=10, path=sock)
        try:
            _, err = proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            _, err = proc.communicate()
        if works:
            kept = gc.TOKEN.exists() and gc.TOKEN.stat().st_mtime >= token_before
            return 0 if kept else 2
        log.warning("setup: %s", (err or "")[-500:])
        if portal_problem(err or "") or time.monotonic() - started >= SETUP_S:
            return 2
        if attempt == 0 and not check["cpu"] and encoder_problem(err or ""):
            check["cpu"] = settings["cpu"] = True
            gc.save(settings)
            continue
        return 3
    return 3


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    what = argv[1] if len(argv) > 1 else ""
    actions = {"run": run, "save": save_clip, "record": toggle_recording, "setup": setup}
    if what not in actions:
        print(__doc__, file=sys.stderr)
        return 64
    return actions[what]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
