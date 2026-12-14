"""Playing on the TV or a phone (Sloth Center → Games → Play on your TV or phone): the game runs on this computer,
and a TV, phone, tablet or another computer in the home shows it and takes the controller.

Sunshine (Flathub) streams; the other device runs the free Moonlight app. Sunshine sees the screen and moves the
pointer through the desktop portal (RemoteDesktop). KDE would ask at every connection (Sunshine opens several portal
sessions with one restore token, and the token is single-use), so turning streaming on puts Sunshine on KDE's list of
apps allowed without asking (permission_command), and turning it off takes it off; KDE still shows "Remote Control
Started" while it runs. Controllers come in through uinput and uhid, which the image opens to the signed-in user
(usr/lib/udev/rules.d/60-sloth-game-stream.rules, usr/lib/modules-load.d/sloth-game-stream.conf), so Sunshine's own
pkexec setup script is never needed.

It runs only on a home or private network (the kinds file sharing uses, /usr/libexec/sloth-os/file-sharing writes them
to /run/sloth-os/sharing/state.json): on a public or not yet named network it is stopped, so nobody in a café can even
see it. The streaming service (sloth_center/game_stream_service.py, sloth-game-stream.service) starts and stops it.

Pairing: Moonlight shows a 4-digit code on the TV; the user types it in Sloth Center, which hands it to Sunshine's
local web API (https://localhost:47990, basic authentication with an account Sloth OS makes and keeps in the settings
file; Sunshine's web page is allowed from this computer only). The user never sees Sunshine's own web page.

This module: the settings, Sunshine's config file, the network check and the API client. No Qt here.
"""
import base64
import json
import os
import secrets
import socket
import ssl
import urllib.error
import urllib.request
from pathlib import Path

APP = "dev.lizardbyte.app.Sunshine"
HOME = Path.home()
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SETTINGS = CONFIG_HOME / "sloth-os" / "game-stream.json"      # 0600: holds the password of Sunshine's account
STATUS = RUNTIME / "sloth-os" / "game-stream.json"            # the service's state for Sloth Center
# inside the sandbox XDG_CONFIG_HOME is the app's own config folder (Sunshine's platf::appdata)
SUNSHINE_DIR = HOME / ".var/app" / APP / "config/sunshine"
SUNSHINE_CONF = SUNSHINE_DIR / "sunshine.conf"
NETWORK_STATE = Path("/run/sloth-os/sharing/state.json")
APP_DIRS = (Path("/var/lib/flatpak/app") / APP, DATA_HOME / "flatpak/app" / APP)
USER = "sloth"
API = "https://localhost:47990"
# the network kinds it streams on; "" (not asked yet) and the public ones count as public
STREAM_KINDS = ("home", "private")
DEFAULTS = {"enabled": False, "password": ""}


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
    return data


def save(data, path=None):
    path = Path(path or SETTINGS)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps({k: data.get(k, v) for k, v in DEFAULTS.items()}) + "\n")
    os.replace(tmp, path)


def new_password():
    return secrets.token_urlsafe(24)


def computer_name():
    """The name the TV shows for this computer (Sunshine's sunshine_name, written by write_conf)."""
    return socket.gethostname().split(".")[0] or "Sloth OS"


# Sunshine's settings Sloth OS keeps (the rest stays as the user or Sunshine left it):
# portal capture (the only one a Flatpak can use on Wayland, asked once), the web page from this computer only,
# no opening of the router (UPnP), the computer's name as the TV shows it, and no tray icon of its own (its menu
# opens Sunshine's web page, which Sloth Center replaces).
def conf_values():
    return {"capture": "portal", "origin_web_ui_allowed": "pc", "upnp": "disabled", "sunshine_name": computer_name(),
            "system_tray": "disabled"}


def write_conf(path=None, values=None):
    """Sets Sloth OS's keys in sunshine.conf ("key = value" lines), keeps every other line."""
    path = Path(path or SUNSHINE_CONF)
    values = values or conf_values()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    kept = [line for line in lines if line.split("=", 1)[0].strip() not in values]
    kept += [f"{key} = {value}" for key, value in values.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(kept) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def permission_given(directory=None):
    """KDE's answer to "may Sunshine see the screen" is kept (the portal restore token; its file name may end in
    the desktop's name)."""
    try:
        return any(Path(directory or SUNSHINE_DIR).glob("portal_token*"))
    except OSError:
        return False


def creds_command(password):
    """Sunshine's own command that sets its web account (it saves it and exits)."""
    return ["flatpak", "run", APP, "--creds", USER, password]


def run_command():
    return ["flatpak", "run", APP]


def kill_command():
    """Ends every running Sunshine: Flatpak moves the app into a systemd scope of its own, so stopping
    `flatpak run` (or the service) would leave Sunshine itself running."""
    return ["flatpak", "kill", APP]


def permission_command(allow):
    """KDE's own list of apps allowed to see the screen and move the pointer without asking (the portal looks it up
    in the "kde-authorized" table, "remote-desktop" row). Without it KDE asks again at every connection, also when
    "without asking next time" was ticked, and nobody can answer while sitting at the TV. Turning streaming on is
    the user's answer, said in plain words on the card; turning it off takes it back."""
    if allow:
        return ["flatpak", "permission-set", "kde-authorized", "remote-desktop", APP, "yes"]
    return ["flatpak", "permission-remove", "kde-authorized", "remote-desktop", APP]


def network(path=None):
    """The connected network as streaming sees it: ("home"|"private"|"public"|"unknown"|"offline", name, key).
    "unknown": connected, but its kind was not chosen yet (counts as public)."""
    try:
        state = json.loads(Path(path or NETWORK_STATE).read_text(encoding="utf-8"))
        networks = [n for n in state.get("networks", []) if isinstance(n, dict) and n.get("connected")]
    except (OSError, ValueError, AttributeError):
        networks = []
    if not networks:
        return "offline", "", ""
    # with two networks at once (cable and Wi-Fi), the one it may stream on wins
    networks.sort(key=lambda n: n.get("kind") not in STREAM_KINDS)
    first = networks[0]
    kind = first.get("kind") or "unknown"
    if kind == "public-shared":
        kind = "public"
    name = first.get("name") or ""
    return kind, name, first.get("uuid", "")


def may_stream(path=None):
    return network(path)[0] in STREAM_KINDS


class ApiError(Exception):
    pass


def api(method, path, password, body=None, timeout=5):
    """One call to Sunshine's local web API -> the JSON answer. Raises ApiError (not running, refused)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{USER}:{password}".encode()).decode())
    if data is not None:
        req.add_header("Content-Type", "application/json")
    # Sunshine's certificate is its own (self-signed), and the call never leaves this computer
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        e.close()
        raise ApiError(f"http {e.code}") from e
    except (OSError, ValueError) as e:
        raise ApiError(str(e)) from e


def pending(password):
    """The devices waiting for their code: [{"id", "name", "address"}]."""
    return [p for p in api("GET", "/api/pin", password).get("pairings", []) if isinstance(p, dict)]


def pair(password, pairing_id, pin, name):
    """Hands the code the TV shows to Sunshine -> True if it was right."""
    return bool(api("POST", "/api/pin", password, {"pairing_id": pairing_id, "pin": pin, "name": name},
                    timeout=20).get("status"))


def clients(password):
    """The paired devices: [{"uuid", "name"}]."""
    return [{"uuid": c.get("uuid", ""), "name": c.get("name", "")}
            for c in api("GET", "/api/clients/list", password).get("named_certs", []) if isinstance(c, dict)]


def unpair(password, uuid):
    api("POST", "/api/clients/unpair", password, {"uuid": uuid})


def valid_pin(pin):
    return len(pin) == 4 and pin.isdigit()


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
