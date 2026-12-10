#!/usr/bin/env python3
"""The README's download link: SourceForge right after a release, codecrafters.dk once that mirror has the ISO.

The website's mirror check (.github/scripts/mirror.py in Sloth-OS-Linux/sloth-os-linux.github.io) downloads the ISO
from codecrafters.dk and publishes what it found in mirror.json. This script trusts that check: when mirror.json
says the README's current ISO is on the mirror with the same SHA-256, the README's main link goes there; when the
mirror stops having it, the link goes back to SourceForge. Prints "changed" when README.md was rewritten.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

README = Path(__file__).resolve().parents[2] / "README.md"
STATUS = "https://sloth-os-linux.github.io/mirror.json"
SF = "https://sourceforge.net/projects/sloth-os/files"
MIRROR = "https://codecrafters.dk/download/sloth-os/"
BLOCK = re.compile(r"\*\*Current release: Sloth OS .*?(?=\n## What Sloth OS can do)", re.S)


def block(version, date, name, size, sha, mirrored):
    """The README's "Current release" paragraph; release-finish.py writes the SourceForge form."""
    base = f"{SF}/{version}/{name}"
    if mirrored:
        download = (f"Download: [{name}]({MIRROR}{name}) ({size},\n"
                    f"a fast mirror kindly hosted by [codecrafters.dk](https://codecrafters.dk/), thank you!), or from\n"
                    f"[SourceForge]({base}/download) (also as a\n")
    else:
        download = f"Download: [{name}]({base}/download) ({size}, from SourceForge; also as a\n"
    return (f"**Current release: Sloth OS {version}** ({date}). Machines already running Sloth OS get it as a normal\n"
            f"update. {download}"
            f"[torrent]({base}.torrent/download)), SHA-256 `{sha}`. What changed:\n"
            f"[release notes](#release-notes) below (also in [docs/releases/{version}.md](docs/releases/{version}.md)).\n")


def main():
    text = README.read_text()
    m = BLOCK.search(text)
    if not m:
        sys.exit("README.md: no \"Current release\" paragraph")
    old = m.group(0)
    head = re.match(r"\*\*Current release: Sloth OS ([0-9.]+)\*\* \(([^)]*)\)", old)
    name = re.search(r"\[(sloth-os-[0-9.]+-x86_64\.iso)\]", old)
    size = re.search(r"\]\([^)]*\) \(([0-9.]+ [GM]B)", old)
    sha = re.search(r"SHA-256 `([0-9a-f]{64})`", old)
    if not (head and name and size and sha):
        sys.exit("README.md: the \"Current release\" paragraph is not in the expected form")
    try:
        with urllib.request.urlopen(STATUS, timeout=60) as r:
            status = json.load(r)
    except (OSError, ValueError) as e:
        print(f"mirror.json not readable ({e}); README left as it is")
        return
    mirrored = (status.get("file") == name.group(1) and status.get("ok") is True
                and status.get("got") == sha.group(1) == status.get("sha256"))
    if status.get("file") != name.group(1) and MIRROR not in old:
        print(f"mirror.json is about {status.get('file')}, not {name.group(1)} yet")
        return
    new = block(head.group(1), head.group(2), name.group(1), size.group(1), sha.group(1), mirrored)
    if new != old:
        README.write_text(text.replace(old, new))
        print("changed")
    print(f"{name.group(1)}: {'codecrafters.dk' if mirrored else 'SourceForge'}")


if __name__ == "__main__":
    main()
