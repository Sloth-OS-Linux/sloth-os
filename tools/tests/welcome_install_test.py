#!/usr/bin/env python3
"""Installs a Sloth Welcome category for real, with Sloth Welcome's own installer (sloth_welcome.installer, the code
the app pages use), then starts each app for a few seconds (no display: Qt's offscreen platform) to see it opens.
In the Sloth OS image, as root (the system Flatpak installation), with the network. The image's /var is empty until
it boots, so /var/tmp is made first (Flatpak downloads through it: "open(O_TMPFILE): No such file or directory"
otherwise), and the apps need a session bus and a runtime folder, as on the desktop:
  podman run --rm --privileged -v "$PWD":/repo:ro ghcr.io/sloth-os-linux/sloth-os:br-test_chunked-oci-44 sh -c \
      'mkdir -p -m 1777 /var/tmp; mkdir -p -m 700 /run/user/0; export XDG_RUNTIME_DIR=/run/user/0;
       dbus-run-session -- python3 /repo/tools/tests/welcome_install_test.py [category, default: everyday]'
2026-12-04, "everyday": all 11 installed in 77 s, seen as installed by Sloth Welcome, all 11 start.
"""
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

R = "/repo/files/system/usr/lib/sloth-os"
sys.path[:0] = [R + "/common", R + "/sloth-welcome"]
from sloth_welcome import catalog, installer, welcome  # noqa: E402

category = sys.argv[1] if len(sys.argv) > 1 else "everyday"
apps = [a["id"] for c in catalog.CATEGORIES if c["id"] == category for a in c["apps"]]
assert apps, f"no category {category}"
print(f"== Installing {len(apps)} apps of '{category}' with Sloth Welcome's installer", flush=True)

done = threading.Event()
result = {}
last = [""]


def status(text, details, overall):
    line = f"{text} {overall}%" if overall >= 0 else text
    if line != last[0]:
        last[0] = line
        print("  status:", line, flush=True)


def state(app_id, st, err):
    print(f"  {app_id}: {st} {err}".rstrip(), flush=True)


def finished(ok, failed):
    result.update(ok=ok, failed=failed)
    done.set()


start = time.monotonic()
installer.Installer(status, state, finished).start(apps)
done.wait(3600)
print(f"== Finished in {time.monotonic() - start:.0f} s: {len(result.get('ok', []))} installed, "
      f"failed: {result.get('failed')}", flush=True)

fail = 0
print("== Sloth Welcome sees them as installed (a tick when it is opened again)")
seen = set(welcome.installed_apps())
for a in apps:
    if a not in seen:
        fail += 1
        print("  ERROR: not seen as installed:", a)
print(f"  {len(seen & set(apps))} of {len(apps)}")

print("== Each app starts (offscreen, 8 s)")
for a in apps:
    # the output into a file and the app in its own process group: killing only "flatpak run" leaves the app
    # (bwrap's child) running with the pipe open, and reading the pipe would wait for ever
    with tempfile.TemporaryFile("w+") as log:
        p = subprocess.Popen(["flatpak", "run", "--env=QT_QPA_PLATFORM=offscreen", "--env=GDK_BACKEND=offscreen", a],
                             stdout=log, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            p.wait(timeout=8)
            alive = False
        except subprocess.TimeoutExpired:
            alive = True
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        log.seek(0)
        out = log.read()
    if alive:
        print(f"  OK:    {a} is running")
    else:
        fail += 1
        print(f"  ERROR: {a} exited ({p.returncode}): {out.strip().splitlines()[-3:] if out.strip() else ''}")

fail += len(result.get("failed") or {})
print("\nResult:", "OK" if not fail else f"{fail} errors")
sys.exit(1 if fail else 0)
