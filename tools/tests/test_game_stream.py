#!/usr/bin/env python3
"""Playing on the TV or a phone (sloth_common/game_stream.py, sloth_center/game_stream_service.py): the settings and
their file mode, Sunshine's config file, the network check, the API client against a fake Sunshine, and the
service's decisions (runs only on a home or private network, gives up after quick failures, one notification for
each TV waiting for its code)."""
import base64
import http.server
import json
import os
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "files/system/usr/lib/sloth-os/common"))
sys.path.insert(0, str(REPO / "files/system/usr/lib/sloth-os/sloth-center"))

from sloth_common import game_stream as gs  # noqa: E402

try:
    from sloth_center import game_stream_service as svc  # noqa: E402  (needs PySide6, for the translations)
except ImportError:
    svc = None


def network_file(d, *networks):
    path = Path(d, "state.json")
    path.write_text(json.dumps({"enabled": False, "networks": list(networks)}))
    return path


class Settings(unittest.TestCase):
    def test_defaults_bad_values_and_mode(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "game-stream.json")
            self.assertEqual(gs.load(path), gs.DEFAULTS)
            path.write_text(json.dumps({"enabled": "yes", "password": "x", "other": 1}))
            data = gs.load(path)
            self.assertFalse(data["enabled"])           # wrong type: the default
            self.assertEqual(data["password"], "x")
            self.assertNotIn("other", data)
            gs.save({"enabled": True, "password": "secret"}, path)
            self.assertEqual(gs.load(path), {"enabled": True, "password": "secret"})
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)   # holds a password

    def test_passwords_differ(self):
        self.assertNotEqual(gs.new_password(), gs.new_password())
        self.assertGreaterEqual(len(gs.new_password()), 24)

    def test_pin(self):
        self.assertTrue(gs.valid_pin("0123"))
        for bad in ("", "123", "12345", "12a4", " 123"):
            self.assertFalse(gs.valid_pin(bad), bad)


class Conf(unittest.TestCase):
    def test_keeps_other_lines_and_replaces_own(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "sub", "sunshine.conf")
            gs.write_conf(path, {"capture": "portal", "upnp": "disabled"})
            self.assertEqual(path.read_text(), "capture = portal\nupnp = disabled\n")
            path.write_text("fps = [30,60]\ncapture = kms\n# a comment\n")
            gs.write_conf(path, {"capture": "portal", "upnp": "disabled"})
            lines = path.read_text().splitlines()
            self.assertIn("fps = [30,60]", lines)
            self.assertIn("# a comment", lines)
            self.assertIn("capture = portal", lines)
            self.assertNotIn("capture = kms", lines)
            self.assertEqual(sum(line.startswith("capture") for line in lines), 1)

    def test_values(self):
        values = gs.conf_values()
        self.assertEqual(values["capture"], "portal")
        self.assertEqual(values["origin_web_ui_allowed"], "pc")   # the web page from this computer only
        self.assertEqual(values["upnp"], "disabled")              # never opens the router
        self.assertTrue(values["sunshine_name"])

    def test_permission_token(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(gs.permission_given(d))
            Path(d, "portal_token_KDE").write_text("t")
            self.assertTrue(gs.permission_given(d))


class Network(unittest.TestCase):
    def test_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gs.network(Path(d, "missing.json"))[0], "offline")
            home = {"uuid": "u1", "name": "Home Wi-Fi", "kind": "home", "connected": True}
            cafe = {"uuid": "u2", "name": "Café", "kind": "public", "connected": True}
            new = {"uuid": "u3", "name": "New", "kind": "", "connected": True}
            shared = {"uuid": "u4", "name": "Hotel", "kind": "public-shared", "connected": True}
            saved = dict(home, connected=False)
            self.assertEqual(gs.network(network_file(d, home)), ("home", "Home Wi-Fi", "u1"))
            self.assertEqual(gs.network(network_file(d, cafe))[0], "public")
            self.assertEqual(gs.network(network_file(d, new))[0], "unknown")
            self.assertEqual(gs.network(network_file(d, shared))[0], "public")   # sharing allowed, streaming not
            self.assertEqual(gs.network(network_file(d, saved))[0], "offline")
            # cable at home and a public Wi-Fi at once: the home one wins
            self.assertEqual(gs.network(network_file(d, cafe, home))[0], "home")
            self.assertTrue(gs.may_stream(network_file(d, dict(home, kind="private"))))
            self.assertFalse(gs.may_stream(network_file(d, new)))


class FakeSunshine(http.server.BaseHTTPRequestHandler):
    """Sunshine's web API: basic authentication, the waiting pairings, the code and the paired devices."""
    password = "pw"
    pairings = [{"id": "a" * 32, "name": "Living room TV", "address": "192.168.1.20"}]
    clients = [{"uuid": "c1", "name": "Phone", "enabled": True}]
    received = []

    def log_message(self, *args):
        pass

    def _auth(self):
        expected = "Basic " + base64.b64encode(f"{gs.USER}:{self.password}".encode()).decode()
        if self.headers.get("Authorization") != expected:
            self.send_response(401)
            self.end_headers()
            return False
        return True

    def _send(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._auth():
            return
        if self.path == "/api/pin":
            self._send({"pairings": self.pairings})
        elif self.path == "/api/clients/list":
            self._send({"named_certs": self.clients, "status": True})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if not self._auth():
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        FakeSunshine.received.append((self.path, body, self.headers.get("Content-Type")))
        if self.path == "/api/pin":
            self._send({"status": body.get("pin") == "1234"})
        else:
            self._send({"status": True})


@unittest.skipUnless(subprocess.run(["which", "openssl"], capture_output=True).returncode == 0
                     if os.name == "posix" else False, "needs openssl")
class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cert, key = Path(cls.dir.name, "c.pem"), Path(cls.dir.name, "k.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key), "-out",
                        str(cert), "-days", "1", "-subj", "/CN=localhost"], capture_output=True, check=True)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeSunshine)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.patch = mock.patch.object(gs, "API", f"https://127.0.0.1:{cls.server.server_address[1]}")
        cls.patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.patch.stop()
        cls.server.shutdown()
        cls.dir.cleanup()

    def test_calls(self):
        self.assertEqual(gs.pending("pw")[0]["name"], "Living room TV")
        self.assertEqual(gs.clients("pw"), [{"uuid": "c1", "name": "Phone"}])
        self.assertTrue(gs.pair("pw", "a" * 32, "1234", "Living room TV"))
        self.assertFalse(gs.pair("pw", "a" * 32, "9999", "Living room TV"))
        path, body, kind = FakeSunshine.received[0]
        self.assertEqual((path, kind), ("/api/pin", "application/json"))
        self.assertEqual(body, {"pairing_id": "a" * 32, "pin": "1234", "name": "Living room TV"})
        gs.unpair("pw", "c1")
        self.assertEqual(FakeSunshine.received[-1][:2], ("/api/clients/unpair", {"uuid": "c1"}))

    def test_wrong_password_and_not_running(self):
        with self.assertRaises(gs.ApiError):
            gs.pending("wrong")
        with mock.patch.object(gs, "API", "https://127.0.0.1:1"), self.assertRaises(gs.ApiError):
            gs.pending("pw")


class FakeProc:
    def __init__(self, ends_after=None):
        self.code = None
        self.ends_after = ends_after
        self.born = time.monotonic()
        self.terminated = False

    def poll(self):
        if self.code is None and self.ends_after is not None and time.monotonic() - self.born >= self.ends_after:
            self.code = 1
        return self.code

    def terminate(self):
        self.terminated = True
        self.code = 0

    def kill(self):
        self.code = -9

    def wait(self, timeout=None):
        return self.code


@unittest.skipIf(svc is None, "needs PySide6")
class Service(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = Path(self.dir.name)
        self.patches = [mock.patch.object(gs, "SETTINGS", d / "game-stream.json"),
                        mock.patch.object(gs, "STATUS", d / "status.json"),
                        mock.patch.object(gs, "SUNSHINE_DIR", d / "sunshine"),
                        mock.patch.object(gs, "SUNSHINE_CONF", d / "sunshine/sunshine.conf"),
                        mock.patch.object(gs, "NETWORK_STATE", d / "state.json"),
                        mock.patch.object(gs, "installed", lambda: True),
                        mock.patch.object(gs, "pending", lambda pw: []),
                        mock.patch.object(svc, "quiet", self._quiet)]
        self.commands = []
        for p in self.patches:
            p.start()
        self.procs = []
        self.ends_after = None
        self.service = svc.Service(start=self._start)
        gs.save({"enabled": True, "password": "pw"})
        self.set_network("home")

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.dir.cleanup()

    def _quiet(self, cmd, timeout=30):
        self.commands.append(cmd)
        return True

    def _start(self):
        self.procs.append(FakeProc(self.ends_after))
        return self.procs[-1]

    def set_network(self, kind):
        network_file(self.dir.name, {"uuid": "u1", "name": "Net", "kind": kind, "connected": True})

    def test_runs_only_on_home_or_private(self):
        self.service.tick()
        self.assertEqual(len(self.procs), 1)
        self.assertEqual(gs.read_status()["state"], "permission")   # KDE's question not answered yet
        self.assertIn("capture = portal", gs.SUNSHINE_CONF.read_text())
        Path(gs.SUNSHINE_DIR, "portal_token").write_text("t")
        self.service.tick()
        self.assertEqual(len(self.procs), 1)                        # still the same one
        self.assertEqual(gs.read_status()["state"], "on")
        self.assertEqual(self.commands, [gs.kill_command()])          # a leftover one ended before the start
        self.set_network("public")
        self.service.tick()
        self.assertTrue(self.procs[0].terminated)
        self.assertEqual(self.commands[-1], gs.kill_command())       # Sunshine itself, not only `flatpak run`
        self.assertEqual(gs.read_status(), {"state": "network", "kind": "public", "network": "Net"})
        self.set_network("")
        self.service.tick()
        self.assertEqual(gs.read_status()["kind"], "unknown")
        self.set_network("private")
        self.service.tick()
        self.assertEqual(len(self.procs), 2)

    def test_turned_off(self):
        self.service.tick()
        gs.save({"enabled": False, "password": "pw"})
        self.service.tick()
        self.assertTrue(self.procs[0].terminated)
        self.assertEqual(gs.read_status(), {"state": "off"})

    def test_gives_up_after_quick_failures(self):
        self.ends_after = 0
        for _ in range(svc.MAX_QUICK + 3):
            self.service.tick()
        self.assertEqual(len(self.procs), svc.MAX_QUICK)
        self.assertEqual(gs.read_status()["state"], "error")
        # turning it off and on again (the settings file changes): tries again
        time.sleep(0.05)
        gs.save({"enabled": True, "password": "pw2"})
        os.utime(gs.SETTINGS, (time.time() + 5, time.time() + 5))
        self.service.tick()
        self.assertEqual(len(self.procs), svc.MAX_QUICK + 1)

    def test_one_notification_per_request(self):
        waiting = [{"id": "a" * 32, "name": "TV"}]
        with mock.patch.object(gs, "pending", lambda pw: waiting), \
                mock.patch.object(svc, "notify", return_value="") as notify:
            self.service.tick()
            self.service.tick()
            time.sleep(0.2)
        self.assertEqual(notify.call_count, 1)
        self.assertIn("TV", notify.call_args[0][0])


@unittest.skipIf(svc is None, "needs PySide6")
class SetupTeardown(unittest.TestCase):
    def test_setup_allows_and_teardown_takes_back(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            runs, quiet = [], []
            done = mock.Mock(returncode=0, stdout="", stderr="")
            with mock.patch.object(gs, "SETTINGS", d / "s.json"), \
                    mock.patch.object(gs, "SUNSHINE_CONF", d / "sunshine.conf"), \
                    mock.patch.object(svc.subprocess, "run", lambda cmd, **kw: runs.append(cmd) or done), \
                    mock.patch.object(svc, "quiet", lambda cmd, timeout=30: quiet.append(cmd) or True):
                self.assertEqual(svc.setup(), 0)
                settings = gs.load()
                self.assertTrue(settings["enabled"])
                self.assertEqual(runs, [gs.creds_command(settings["password"])])
                self.assertIn(gs.permission_command(True), quiet)
                self.assertEqual(svc.teardown(), 0)
                self.assertEqual(quiet[-2:], [gs.kill_command(), gs.permission_command(False)])
            with mock.patch.object(gs, "SETTINGS", d / "s2.json"), \
                    mock.patch.object(gs, "SUNSHINE_CONF", d / "sunshine.conf"), \
                    mock.patch.object(svc.subprocess, "run", lambda cmd, **kw: done), \
                    mock.patch.object(svc, "quiet", lambda cmd, timeout=30: False):
                self.assertEqual(svc.setup(), 3)                      # KDE's permission could not be set
                self.assertFalse(gs.load()["enabled"])


if __name__ == "__main__":
    unittest.main()
