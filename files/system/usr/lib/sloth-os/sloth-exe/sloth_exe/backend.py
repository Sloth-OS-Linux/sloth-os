"""Which runner a Windows program should start with.

Primary: umu-launcher + Proton (the best game compatibility). Proton and its
runtime (Steam Linux Runtime) are in the system from the factory; on first use they are
copied into the user's folder (SEED), and sloth-windows-prepare.timer downloads newer versions.
Fallback: the system's own Wine (wine-core RPM). It starts if Proton is not there yet
and there is no internet, so an .exe always starts, even without Steam and internet.
The user sees nothing of either (neither the word "Wine" nor "Proton").
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
# umu-launcher's locations (umu/umu_consts.py)
UMU_LOCAL = DATA_HOME / "umu"
PROTON_DIRS = [DATA_HOME / "Steam/compatibilitytools.d", DATA_HOME / "umu/compatibilitytools"]


# The bundled Proton and runtime (files/scripts/windows-runtime.sh); on first use this script copies them
# into the user's folder, without downloading
BUNDLED = Path("/usr/share/sloth-os/windows-runtime")
SEED = "/usr/libexec/sloth-os/windows-runtime-seed"


# The Steam Linux Runtime a Proton asks for (its toolmanifest.vdf, "require_tool_appid"), as umu names its folder
# under UMU_LOCAL (umu/umu_runtime.py, RUNTIME_VERSIONS): UMU-Proton 10 needs steamrt3 ("sniper"), 11 needs steamrt4
RUNTIMES = {"1391110": "steamrt2", "1628350": "steamrt3", "4183110": "steamrt4"}


def required_runtime(proton_dir):
    """The runtime folder name the Proton in this folder needs ("steamrt4"); None if it does not say (host)."""
    try:
        text = (Path(proton_dir) / "toolmanifest.vdf").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r'"require_tool_appid"\s+"(\d+)"', text)
    return RUNTIMES.get(m.group(1), "steamrt3") if m else None


def runtime_installed(name):
    """Whether umu has this runtime in the user's folder (a finished copy: its VERSIONS.txt)."""
    return name is None or (UMU_LOCAL / name / "VERSIONS.txt").is_file()


def _bundled_protons():
    return sorted((p for p in BUNDLED.glob("UMU-Proton-*") if (p / "proton").is_file()),
                  key=lambda p: [int(n) for n in re.findall(r"\d+", p.name)], reverse=True)


def bundled():
    """Whether the system has a bundled Proton together with the runtime it needs."""
    return any((BUNDLED / (required_runtime(p) or "")).is_dir() for p in _bundled_protons())


def local_runtime():
    """For a program started in the foreground: (Proton's folder, whether its runtime is there), without downloading.

    By default umu checks on every start whether there is a newer UMU-Proton and runtime, and if so, downloads them first
    (hundreds of MB). After a fresh install the bundled Proton is no longer the latest, so the first .exe was "loading"
    for minutes (2026-10-20, real machine). The user should not wait: we use what is already there (or the bundled one
    about to be copied in), and sloth-windows-prepare does the update in the background.
    The newest installed Proton whose runtime is there too: UMU-Proton 11 needs another runtime (steamrt4) than 10
    (steamrt3), so a Proton 11 downloaded in the background whose runtime did not arrive yet (the download stopped, no
    internet now) must not be picked over a 10 that works."""
    from . import heal
    installed = heal.installed_protons(heal.UMU_LINE)
    for name, path in installed.items():
        need = required_runtime(path)
        if runtime_installed(need):
            return str(path), True
        if need and (BUNDLED / need).is_dir() and (BUNDLED / name).is_dir():
            return str(path), True        # the bundled pair: the runner copies the runtime in first (SEED)
    if bundled():
        # nothing usable yet: the bundled copy, which the runner copies in first (SEED), to the same place
        proton = next(p for p in _bundled_protons() if (BUNDLED / (required_runtime(p) or "")).is_dir())
        return str(PROTON_DIRS[0] / proton.name), True
    newest = next(iter(installed.values()), None)
    return (str(newest) if newest else None), False


def proton_ready():
    """Whether a Proton and the runtime it needs are already downloaded (then it starts without internet too)."""
    from . import heal
    return any(runtime_installed(required_runtime(path)) for path in heal.installed_protons().values())


def online():
    """Whether there is internet according to NetworkManager (without an external request). If we do not know, we assume yes."""
    try:
        out = subprocess.run(["nmcli", "--terse", "--fields", "CONNECTIVITY", "general"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return True
    return out in ("full", "unknown", "")


def use_wine():
    """True if it has to start with the system's Wine (no Proton, no network, but Wine is there)."""
    return not proton_ready() and not bundled() and not online() and shutil.which("wine") is not None
