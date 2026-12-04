#!/usr/bin/env bash
# The Windows programs' runner in the image from the factory: Proton (UMU-Proton) and the Steam Linux Runtime it needs
# (UMU-Proton 10: steamrt3 "sniper"; UMU-Proton 11: steamrt4, its toolmanifest.vdf says which).
# So the first .exe starts right away, without download or internet: on first use
# /usr/libexec/sloth-os/windows-runtime-seed copies them into the user's folder, where umu-launcher
# looks for them. umu then downloads newer versions by itself in the background (sloth-windows-prepare).
# Pinned versions with checksums. When updating: change the versions and the sums
#   https://github.com/Open-Wine-Components/umu-proton/releases  (from the .sha512sum file; since 11 the archive and
#   the folder in it are named <version>-x86_64, and umu keeps that name when it downloads one itself: the same here,
#   so umu sees the bundled one as the version it already has)
#   https://repo.steampowered.com/steamrt4/images/latest-public-beta.txt  (in the version's folder: SHA256SUMS)
# Tried before every change: tools/tests/proton_runtime_test.sh (a Windows program run offline with exactly these).
set -euo pipefail

PROTON=UMU-Proton-11.0-2e
PROTON_DIR=$PROTON-x86_64             # the folder in the archive (umu uses this name too)
PROTON_ARCHIVE=$PROTON_DIR.tar.gz
PROTON_SHA512=8409c4e85dac9f7c10cbb6b6c3e7544ca9db1ed31c5eedf5c15af1599149595c89d34de18c7e1d09a1882ff6ad3e3ffb9a1d4c02c1ce2128a49d271fb023c424
RUNTIME_NAME=steamrt4                 # the folder umu looks for (~/.local/share/umu/steamrt4)
RUNTIME_ARCHIVE=SteamLinuxRuntime_4   # the archive and the folder inside it
RUNTIME=4.0.20261110.268882
RUNTIME_SHA256=44ac1a893aab6d8b602e08f36e857c1aaae268a7842731683b09db83dc627f24

DEST=/usr/share/sloth-os/windows-runtime
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$DEST"

case $RUNTIME_NAME in steamrt3) APPID=1628350 ;; steamrt4) APPID=4183110 ;; *) echo "unknown runtime" >&2; exit 1 ;; esac

curl -fsSL --retry 3 -o "$TMP/$PROTON_ARCHIVE"   "https://github.com/Open-Wine-Components/umu-proton/releases/download/$PROTON/$PROTON_ARCHIVE"
echo "$PROTON_SHA512  $TMP/$PROTON_ARCHIVE" | sha512sum -c -
tar -xzf "$TMP/$PROTON_ARCHIVE" -C "$DEST"
rm "$TMP/$PROTON_ARCHIVE"
test -x "$DEST/$PROTON_DIR/proton"
# the runtime this Proton asks for must be the one bundled next to it
grep -Eq "\"require_tool_appid\"[[:space:]]+\"$APPID\"" "$DEST/$PROTON_DIR/toolmanifest.vdf"

curl -fsSL --retry 3 -o "$TMP/$RUNTIME_ARCHIVE.tar.xz"   "https://repo.steampowered.com/$RUNTIME_NAME/images/$RUNTIME/$RUNTIME_ARCHIVE.tar.xz"
echo "$RUNTIME_SHA256  $TMP/$RUNTIME_ARCHIVE.tar.xz" | sha256sum -c -
tar -xJf "$TMP/$RUNTIME_ARCHIVE.tar.xz" -C "$TMP"
mv "$TMP/$RUNTIME_ARCHIVE" "$DEST/$RUNTIME_NAME"
test -f "$DEST/$RUNTIME_NAME/VERSIONS.txt"
ls -d "$DEST/$RUNTIME_NAME"/*_platform_* >/dev/null

du -sh "$DEST"/*
