"""Game clips (Sloth Center → Games → Game clips): like the Windows Game Bar, a shortcut saves the last moments of
the game (Meta+Alt+G), another starts and stops a recording (Meta+Alt+R).

GPU Screen Recorder (Flathub, installed from the Games page) does the work. While a game runs (the same detection as
game mode, sloth_common/game_mode.find_games), the clips service (sloth_center/game_clips_service.py,
sloth-game-clips.service) keeps it running in replay mode: the last N seconds stay in memory, encoded by the graphics
card, and nothing is written until the user asks. It sees the screen through the desktop portal: KDE asks once, when
the feature is turned on, and the permission is kept in a token file (-restore-portal-session), so a game is never
interrupted by a question. The shortcuts talk to it over its unix socket (-ipc, newline-terminated JSON, `man
gpu-screen-recorder`, IPC); the socket is in the app's own runtime folder, which the sandbox and the host share.

This module: the settings, the recorder's command line and the socket client (shared by Sloth Center, the service and
the shortcuts). No Qt here.
"""
import json
import os
import re
import socket
import time
from pathlib import Path

APP = "com.dec05eba.gpu_screen_recorder"
HOME = Path.home()
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SETTINGS = CONFIG_HOME / "sloth-os" / "game-clips.json"
TOKEN = CONFIG_HOME / "sloth-os" / "game-clips-portal-token"   # the screen permission KDE gave (portal restore token)
SOCKET = RUNTIME / "app" / APP / "sloth-game-clips.sock"        # shared by the sandbox and the host
STATUS = RUNTIME / "sloth-os" / "game-clips.json"               # the service's state for Sloth Center
APP_DIRS = (Path("/var/lib/flatpak/app") / APP, DATA_HOME / "flatpak/app" / APP)
LENGTHS = (15, 30, 60, 120)        # the clip lengths offered, in seconds
DEFAULTS = {"enabled": False, "seconds": 30, "clips": "", "recordings": "", "cpu": False}


def installed():
    return any(p.is_dir() for p in APP_DIRS)


def load(path=None):
    data = dict(DEFAULTS)
    try:
        saved = json.loads(Path(path or SETTINGS).read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            data.update({k: v for k, v in saved.items() if k in DEFAULTS and isinstance(v, type(DEFAULTS[k]))})
    except (OSError, ValueError):
        pass
    if data["seconds"] not in LENGTHS:
        data["seconds"] = DEFAULTS["seconds"]
    return data


def save(data, path=None):
    path = Path(path or SETTINGS)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({k: data.get(k, v) for k, v in DEFAULTS.items()}) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def videos_dir():
    """The user's Videos folder (xdg-user-dirs, in the user's language), or ~/Videos."""
    try:
        text = (CONFIG_HOME / "user-dirs.dirs").read_text(encoding="utf-8")
        m = re.search(r'^XDG_VIDEOS_DIR="([^"]+)"', text, re.M)
        if m:
            path = Path(m[1].replace("$HOME", str(HOME)))
            if path != HOME:
                return path
    except OSError:
        pass
    return HOME / "Videos"


def command(settings, sock=None):
    """GPU Screen Recorder's command line (run through flatpak), in replay mode: nothing is written until asked."""
    cmd = ["flatpak", "run", "--command=gpu-screen-recorder", APP,
           "-w", "portal", "-restore-portal-session", "yes", "-portal-session-token-filepath", str(TOKEN),
           "-f", "60", "-c", "mp4", "-a", "default_output", "-q", "high", "-v", "no",
           "-r", str(settings["seconds"]), "-o", settings["clips"], "-ro", settings["recordings"],
           "-ipc", str(sock or SOCKET)]
    if settings.get("cpu"):
        cmd += ["-encoder", "cpu"]           # no hardware video encoder (seen in virtual machines)
    return cmd


def request(name, data=None, timeout=60, path=None):
    """One command to the running recorder -> (ok, data). Not running: (False, None)."""
    msg = {"id": 1, "name": name}
    if data is not None:
        msg["data"] = data
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(path or SOCKET))
            s.sendall((json.dumps(msg) + "\n").encode())
            buf = b""
            while b"\n" not in buf:
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
        reply = json.loads(buf.split(b"\n", 1)[0] or b"{}")
    except (OSError, ValueError):
        return False, None
    return reply.get("result") == "ok", reply.get("data")


def running(path=None):
    return request("status", timeout=3, path=path)[0]


def clip_name(game, saved, now=None):
    """A saved file's new name: "<game> 2026-12-14 13-45-10.mp4" (characters a file name can't have left out)."""
    stamp = time.strftime("%Y-%m-%d %H-%M-%S", time.localtime(now))
    game = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", game or "").strip(" .")[:80]
    suffix = Path(saved).suffix or ".mp4"
    return f"{game} {stamp}{suffix}" if game else f"{stamp}{suffix}"


def write_status(state, path=None):
    path = Path(path or STATUS)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state) + "\n", encoding="utf-8")
    except OSError:
        pass


def read_status(path=None):
    try:
        data = json.loads(Path(path or STATUS).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}
