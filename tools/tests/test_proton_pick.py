#!/usr/bin/env python3
"""Which Proton the .exe handler starts a program with (sloth_exe.backend.local_runtime), without downloading.

UMU-Proton 11 needs another Steam Linux Runtime (steamrt4) than 10 (steamrt3). umu downloads a newer Proton in the
background (windows-prepare); if its runtime did not arrive (the download stopped, no internet now), that Proton must
not be picked over one that works, or the program does not start at all offline ("An internet connection is required
to setup umu", tried in a container 2026-12-04: tools/tests/proton_runtime_test.sh)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp(prefix="sloth-proton-pick-"))
os.environ["XDG_DATA_HOME"] = str(TMP / "data")
sys.path.insert(0, str(REPO / "files/system/usr/lib/sloth-os/common"))
sys.path.insert(0, str(REPO / "files/system/usr/lib/sloth-os/sloth-exe"))

from sloth_exe import backend  # noqa: E402

APPIDS = {"steamrt3": "1628350", "steamrt4": "4183110"}


def proton(base, name, runtime):
    d = base / name
    d.mkdir(parents=True)
    (d / "proton").write_text("#!/bin/sh\n")
    (d / "toolmanifest.vdf").write_text(
        f'"manifest"\n{{\n  "version" "2"\n  "commandline" "/proton %verb%"\n'
        f'  "require_tool_appid" "{APPIDS[runtime]}"\n}}\n')
    return d


def runtime(base, name):
    (base / name).mkdir(parents=True)
    (base / name / "VERSIONS.txt").write_text(f"{name}_platform_1\n")


class ProtonPick(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(dir=TMP))
        self.compat = self.root / "compat"
        self.umu = self.root / "umu"
        self.bundled = self.root / "bundled"
        self.compat.mkdir()
        self.umu.mkdir()
        self.bundled.mkdir()
        from sloth_exe import heal
        self._saved = (heal.COMPAT_DIRS, backend.UMU_LOCAL, backend.BUNDLED, backend.PROTON_DIRS)
        heal.COMPAT_DIRS = [self.compat]
        backend.UMU_LOCAL, backend.BUNDLED, backend.PROTON_DIRS = self.umu, self.bundled, [self.compat]

    def tearDown(self):
        from sloth_exe import heal
        heal.COMPAT_DIRS, backend.UMU_LOCAL, backend.BUNDLED, backend.PROTON_DIRS = self._saved

    def test_reads_the_runtime_from_the_manifest(self):
        self.assertEqual(backend.required_runtime(proton(self.compat, "UMU-Proton-11.0-2e-x86_64", "steamrt4")),
                         "steamrt4")
        self.assertEqual(backend.required_runtime(proton(self.compat, "UMU-Proton-10.0-4", "steamrt3")), "steamrt3")
        self.assertIsNone(backend.required_runtime(self.root / "nothing"))

    def test_newest_with_its_runtime(self):
        proton(self.compat, "UMU-Proton-10.0-4", "steamrt3")
        p11 = proton(self.compat, "UMU-Proton-11.0-2e-x86_64", "steamrt4")
        runtime(self.umu, "steamrt3")
        runtime(self.umu, "steamrt4")
        self.assertEqual(backend.local_runtime(), (str(p11), True))
        self.assertTrue(backend.proton_ready())

    def test_proton_11_without_its_runtime_is_skipped(self):
        p10 = proton(self.compat, "UMU-Proton-10.0-4", "steamrt3")
        proton(self.compat, "UMU-Proton-11.0-2e-x86_64", "steamrt4")
        runtime(self.umu, "steamrt3")                   # steamrt4 never arrived
        self.assertEqual(backend.local_runtime(), (str(p10), True))
        self.assertTrue(backend.proton_ready())

    def test_only_proton_11_without_its_runtime(self):
        p11 = proton(self.compat, "UMU-Proton-11.0-2e-x86_64", "steamrt4")
        runtime(self.umu, "steamrt3")
        # nothing that works offline: umu has to fetch the runtime, so no "do not update" (runtime flag False)
        self.assertEqual(backend.local_runtime(), (str(p11), False))
        self.assertFalse(backend.proton_ready())

    def test_the_bundled_pair_before_it_is_copied_in(self):
        proton(self.bundled, "UMU-Proton-11.0-2e-x86_64", "steamrt4")
        runtime(self.bundled, "steamrt4")
        self.assertTrue(backend.bundled())
        # the runner copies it in first (SEED), to the place umu looks
        self.assertEqual(backend.local_runtime(), (str(self.compat / "UMU-Proton-11.0-2e-x86_64"), True))
        self.assertFalse(backend.proton_ready())

    def test_a_bundled_proton_without_its_runtime_is_no_bundle(self):
        proton(self.bundled, "UMU-Proton-11.0-2e-x86_64", "steamrt4")
        runtime(self.bundled, "steamrt3")
        self.assertFalse(backend.bundled())

    def test_10_after_9_sorts_by_number(self):
        proton(self.compat, "UMU-Proton-9.0-4e", "steamrt3")
        p10 = proton(self.compat, "UMU-Proton-10.0-4", "steamrt3")
        runtime(self.umu, "steamrt3")
        self.assertEqual(backend.local_runtime()[0], str(p10))


if __name__ == "__main__":
    unittest.main(verbosity=2)
