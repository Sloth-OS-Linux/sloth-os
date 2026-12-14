#!/usr/bin/env python3
"""Game clips (sloth_common/game_clips.py, sloth_center/game_clips_service.py): the settings, the recorder's command
line, the socket client against a fake recorder, the clips' names, and the service's decisions (start with a game,
stop after it, the processor's encoder when the graphics card has none, waiting after a refused permission)."""
import json
import os
import socket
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

from sloth_common import game_clips as gc  # noqa: E402

try:
    from sloth_center import game_clips_service as svc  # noqa: E402  (needs PySide6, for the translations)
except ImportError:
    svc = None


class Settings(unittest.TestCase):
    def test_defaults_and_bad_values(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "game-clips.json")
            self.assertEqual(gc.load(path), gc.DEFAULTS)
            path.write_text(json.dumps({"enabled": True, "seconds": 45, "cpu": "yes", "other": 1}))
            data = gc.load(path)
            self.assertTrue(data["enabled"])
            self.assertEqual(data["seconds"], 30)      # not one of the lengths offered
            self.assertFalse(data["cpu"])              # wrong type: the default
            self.assertNotIn("other", data)
            path.write_text("not json")
            self.assertEqual(gc.load(path), gc.DEFAULTS)

    def test_save_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "sub", "game-clips.json")
            gc.save(dict(gc.DEFAULTS, enabled=True, seconds=60, clips="/c", recordings="/r"), path)
            self.assertEqual(gc.load(path), dict(gc.DEFAULTS, enabled=True, seconds=60, clips="/c", recordings="/r"))
            self.assertFalse(Path(d, "sub", "game-clips.json.tmp").exists())

    def test_videos_dir(self):
        with tempfile.TemporaryDirectory() as d:
            home, config = Path(d), Path(d, ".config")
            config.mkdir()
            with mock.patch.object(gc, "HOME", home), mock.patch.object(gc, "CONFIG_HOME", config):
                self.assertEqual(gc.videos_dir(), home / "Videos")
                (config / "user-dirs.dirs").write_text('XDG_VIDEOS_DIR="$HOME/Videók"\n', encoding="utf-8")
                self.assertEqual(gc.videos_dir(), home / "Videók")
                (config / "user-dirs.dirs").write_text('XDG_VIDEOS_DIR="$HOME/"\n', encoding="utf-8")
                self.assertEqual(gc.videos_dir(), home / "Videos")   # the home folder itself: not a Videos folder


class Command(unittest.TestCase):
    def test_replay_mode(self):
        s = dict(gc.DEFAULTS, seconds=60, clips="/v/clips", recordings="/v/rec")
        cmd = gc.command(s)
        self.assertEqual(cmd[:4], ["flatpak", "run", "--command=gpu-screen-recorder", gc.APP])
        pairs = dict(zip(cmd[4::2], cmd[5::2]))
        self.assertEqual(pairs["-w"], "portal")
        self.assertEqual(pairs["-restore-portal-session"], "yes")
        self.assertEqual(pairs["-portal-session-token-filepath"], str(gc.TOKEN))
        self.assertEqual(pairs["-r"], "60")
        self.assertEqual(pairs["-o"], "/v/clips")
        self.assertEqual(pairs["-ro"], "/v/rec")
        self.assertEqual(pairs["-ipc"], str(gc.SOCKET))
        self.assertNotIn("-encoder", cmd)
        cmd = gc.command(dict(s, cpu=True), sock="/tmp/x.sock")
        self.assertEqual(cmd[-2:], ["-encoder", "cpu"])
        self.assertIn("/tmp/x.sock", cmd)

    def test_clip_name(self):
        now = time.mktime((2026, 12, 14, 13, 45, 10, 0, 0, -1))
        self.assertEqual(gc.clip_name("Elden Ring", "Replay_x.mp4", now), "Elden Ring 2026-12-14 13-45-10.mp4")
        self.assertEqual(gc.clip_name('A/B: "C"?', "x.mp4", now), "AB C 2026-12-14 13-45-10.mp4")
        self.assertEqual(gc.clip_name("", "x.mkv", now), "2026-12-14 13-45-10.mkv")
        self.assertEqual(gc.clip_name("...", "x", now), "2026-12-14 13-45-10.mp4")


@unittest.skipUnless(hasattr(socket, "AF_UNIX") and os.name != "nt", "needs unix sockets")
class Socket(unittest.TestCase):
    def serve(self, path, replies):
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(path))
        srv.listen(5)
        seen = []

        def loop():
            for reply in replies:
                conn, _ = srv.accept()
                with conn:
                    buf = b""
                    while b"\n" not in buf:
                        buf += conn.recv(4096)
                    req = json.loads(buf)
                    seen.append(req)
                    conn.sendall((json.dumps(dict(reply, id=req["id"])) + "\n").encode())
            srv.close()
        threading.Thread(target=loop, daemon=True).start()
        return seen

    def test_request(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "gsr.sock")
            seen = self.serve(path, [{"result": "ok", "data": "/v/clip.mp4"}, {"result": "error", "data": "no"},
                                     {"result": "ok"}])
            self.assertEqual(gc.request("save-replay", path=path), (True, "/v/clip.mp4"))
            self.assertEqual(gc.request("start-replay-recording", path=path), (False, "no"))
            self.assertTrue(gc.running(path=path))
            self.assertEqual([r["name"] for r in seen], ["save-replay", "start-replay-recording", "status"])
            self.assertNotIn("data", seen[0])

    def test_not_running(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gc.request("status", path=Path(d, "none.sock")), (False, None))
            self.assertFalse(gc.running(path=Path(d, "none.sock")))


@unittest.skipIf(svc is None, "needs PySide6")
class Service(unittest.TestCase):
    def test_problems(self):
        self.assertTrue(svc.encoder_problem("gsr error: failed to find a vaapi device"))
        self.assertTrue(svc.encoder_problem("Error: no h264 encoder"))
        self.assertFalse(svc.encoder_problem("all fine"))
        self.assertFalse(svc.encoder_problem(
            "gsr error: your opengl environment is not properly setup. It's using llvmpipe (software rendering) "
            "for opengl instead of your graphics card.\ngsr error: failed to load opengl"))
        self.assertTrue(svc.portal_problem("gsr error: desktop portal capture failed: request was cancelled"))
        self.assertFalse(svc.portal_problem("portal session started"))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.settings_path = d / "game-clips.json"
        self.status_path = d / "status.json"
        gc.save(dict(gc.DEFAULTS, enabled=True, clips=str(d / "c"), recordings=str(d / "r")), self.settings_path)
        self.patches = [
            mock.patch.object(gc, "SETTINGS", self.settings_path),
            mock.patch.object(gc, "STATUS", self.status_path),
            mock.patch.object(gc, "TOKEN", d / "token"),
            mock.patch.object(gc, "installed", lambda: True),
            mock.patch.object(svc, "RECORDING", d / "recording"),
            mock.patch.object(svc, "notify", mock.Mock(return_value="")),
            mock.patch.object(svc, "osd", mock.Mock()),
        ]
        for p in self.patches:
            p.start()
        self.games = {}
        self.find = mock.patch.object(svc.gm, "find_games", lambda: self.games)
        self.find.start()
        self.recorders = []
        test = self

        class FakeRecorder:
            def __init__(self, settings, game, on_saved):
                self.settings, self.game, self.on_saved = settings, game, on_saved
                self.started = time.monotonic()
                self.errors, self.stopped, self.dead = [], False, False
                test.recorders.append(self)

            def alive(self):
                return not self.dead

            def stop(self):
                self.stopped = True
        self.rec_patch = mock.patch.object(svc, "Recorder", FakeRecorder)
        self.rec_patch.start()

    def tearDown(self):
        for p in self.patches + [self.find, self.rec_patch]:
            p.stop()
        self.tmp.cleanup()

    def status(self):
        return json.loads(self.status_path.read_text())

    def test_starts_with_a_game_and_stops_after_it(self):
        s = svc.Service()
        s.tick()
        self.assertEqual(self.recorders, [])
        self.assertEqual(self.status()["state"], "waiting")
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        self.assertEqual(len(self.recorders), 1)
        self.assertEqual(self.recorders[0].game, "Hades")
        self.assertEqual(self.status(), {"state": "on", "game": "Hades", "error": ""})
        self.games = {}
        s.tick()                                   # within the grace time: still on
        self.assertFalse(self.recorders[0].stopped)
        s.last_seen -= svc.GRACE_S + 1
        s.tick()
        self.assertTrue(self.recorders[0].stopped)
        self.assertEqual(self.status()["state"], "waiting")
        svc.notify.assert_not_called()             # nothing saved: no notification

    def test_saved_files_are_named_and_counted(self):
        s = svc.Service()
        self.games = {("umu", "x"): {"pids": [5], "name": "Diablo IV"}}
        s.tick()
        rec = self.recorders[0]
        clip = Path(rec.settings["clips"], "Replay_1.mp4")
        clip.parent.mkdir(parents=True)
        clip.write_text("v")
        rec.on_saved(rec, str(clip))
        self.assertFalse(clip.exists())
        renamed = list(clip.parent.iterdir())
        self.assertEqual(len(renamed), 1)
        self.assertTrue(renamed[0].name.startswith("Diablo IV "))
        svc.osd.assert_called_with("Clip saved", "media-record")
        Path(rec.settings["recordings"]).mkdir(parents=True)
        video = Path(rec.settings["recordings"], "Video_1.mp4")
        video.write_text("v")
        rec.on_saved(rec, str(video))
        svc.osd.assert_called_with("Recording saved", "media-record")
        self.assertEqual(s.saved, {"clips": 1, "recordings": 1})

    def test_turned_off_stops(self):
        s = svc.Service()
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        gc.save(dict(gc.load(), enabled=False))
        s.tick()
        self.assertTrue(self.recorders[0].stopped)
        self.assertEqual(self.status()["state"], "off")

    def test_no_hardware_encoder_switches_to_the_processor(self):
        s = svc.Service()
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        rec = self.recorders[0]
        rec.dead, rec.errors = True, ["gsr error: no vaapi device found for the h264 encoder"]
        s.tick()
        self.assertTrue(gc.load()["cpu"])
        self.assertIsNone(s.blocked)
        s.tick()                                    # the next look starts it again, on the processor
        self.assertEqual(len(self.recorders), 2)
        self.assertTrue(self.recorders[1].settings["cpu"])

    def test_refused_permission_waits_for_the_user(self):
        s = svc.Service()
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        rec = self.recorders[0]
        rec.dead, rec.errors = True, ["gsr error: desktop portal capture failed: request was cancelled"]
        s.tick()
        self.assertEqual(self.status()["error"], "permission")
        s.tick()
        s.tick()
        self.assertEqual(len(self.recorders), 1)      # no new start until the user does something
        time.sleep(0.01)
        gc.save(dict(gc.load(), seconds=60))         # turned on again in Sloth Center: the settings change
        os.utime(self.settings_path, (time.time() + 5, time.time() + 5))
        s.tick()
        self.assertEqual(len(self.recorders), 2)

    def test_no_graphics_driver_is_not_a_permission_problem(self):
        s = svc.Service()
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        rec = self.recorders[0]
        rec.dead, rec.errors = True, ["gsr error: It's using llvmpipe (software rendering)", "gsr error: failed to load opengl"]
        s.tick()
        self.assertFalse(gc.load()["cpu"])
        self.assertEqual(self.status()["error"], "start")
        svc.notify.assert_not_called()

    def test_length_change_restarts(self):
        s = svc.Service()
        self.games = {("steam", "1"): {"pids": [5], "name": "Hades"}}
        s.tick()
        gc.save(dict(gc.load(), seconds=120))
        s.tick()
        self.assertTrue(self.recorders[0].stopped)
        s.tick()
        self.assertEqual(self.recorders[1].settings["seconds"], 120)


if __name__ == "__main__":
    unittest.main()
