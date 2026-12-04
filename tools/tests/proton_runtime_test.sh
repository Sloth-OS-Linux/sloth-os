#!/usr/bin/bash
# The bundled Windows runner really runs Windows programs: Proton + the Steam Linux Runtime it needs, copied in by
# windows-runtime-seed, started by umu-run as the .exe handler starts it (PROTONPATH set, UMU_RUNTIME_UPDATE=0), with
# the network cut off. In the Sloth OS image (the repository under /repo, a cache under /cache, so downloads happen once):
#   podman run --rm --privileged -v "$PWD":/repo:ro -v sloth-cache:/cache #       ghcr.io/sloth-os-linux/sloth-os:br-test_chunked-oci-44 bash /repo/tools/tests/proton_runtime_test.sh [PROTON RUNTIME]
# With PROTON and RUNTIME (e.g. UMU-Proton-11.0-2e steamrt4) it tries that pair instead of the image's own bundled one,
# built by files/scripts/windows-runtime.sh into /cache. Switches (-e):
#   XVFB=1  a virtual X display, as on the desktop. UMU-Proton 11 needs one to run a program: without a display cmd.exe
#           never finishes (10 is fine without); wineboot --init (windows-prepare) works without one with both
#   PROG=wineboot | winetricks (VERB=vcrun2022, needs NET=1)   NET=1  keep the network   WAIT=seconds (600)
# Results 2026-12-04, UMU-Proton-11.0-2e + steamrt4 4.0.20261110: cmd.exe offline 10 s (XVFB=1), wineboot without a
# display 24 s, vcrun2022 32 s; UMU-Proton-10.0-4 + steamrt3: 23 s, 22 s, 32 s.
set -uo pipefail
SEED_SCRIPT=/repo/files/system/usr/libexec/sloth-os/windows-runtime-seed
pass=0; fail=0
ok() { pass=$((pass+1)); echo "  OK:    $1"; }
bad() { fail=$((fail+1)); echo "  ERROR: $1"; }

SRC=/usr/share/sloth-os/windows-runtime
if [[ $# -ge 2 ]]; then
    # the pair under test, built like files/scripts/windows-runtime.sh builds it (same script, other destination)
    SRC=/cache/runtime-$1
    if ! compgen -G "$SRC/$1*/proton" >/dev/null || [[ ! -f $SRC/$2/VERSIONS.txt ]]; then
        echo "== Downloading $1 and $2 (once, into /cache)"
        rm -rf "$SRC"
        sed 's/\r$//' /repo/files/scripts/windows-runtime.sh | sed "s|^DEST=.*|DEST=$SRC|" | bash >/tmp/dl.log 2>&1 \
            || { echo "download failed"; tail -20 /tmp/dl.log; exit 1; }
    fi
fi
echo "== The runner under test: $(ls "$SRC" | tr '\n' ' ')"
proton=$(ls -d "$SRC"/UMU-Proton-* | head -1)
need=$(grep -o '"require_tool_appid" *"[0-9]*"' "$proton/toolmanifest.vdf" | grep -o '[0-9]*"$' | tr -d '"')
case $need in 1628350) rt=steamrt3 ;; 4183110) rt=steamrt4 ;; *) rt="?$need" ;; esac
[[ -d $SRC/$rt ]] && ok "$(basename "$proton") needs $rt, and it is bundled" || bad "$(basename "$proton") needs $rt, not bundled"

id tester >/dev/null 2>&1 || useradd -m tester
H=/home/tester
mkdir -p /tmp/xdg-tester && chown tester /tmp/xdg-tester && chmod 700 /tmp/xdg-tester
rm -rf "$H/.local/share/umu" "$H/.local/share/Steam" "$H/pfx"
sed 's/\r$//' "$SEED_SCRIPT" > /tmp/seed && chmod 755 /tmp/seed

echo "== Copying it in (windows-runtime-seed)"
runuser -u tester -- env HOME=$H SLOTH_RUNTIME_SRC="$SRC" SLOTH_CMDLINE=/dev/null /tmp/seed
[[ -x $H/.local/share/Steam/compatibilitytools.d/$(basename "$proton")/proton ]] && ok "Proton copied in" || bad "Proton not copied in"
[[ -f $H/.local/share/umu/$rt/.installed.ok ]] && ok "$rt copied in, marked installed" || bad "$rt not copied in: $(ls $H/.local/share/umu 2>&1)"

# PROG=wineboot: what windows-prepare runs in the background (wineboot --init, no display) instead of cmd.exe;
# OVR: extra WINEDLLOVERRIDES (e.g. "winex11.drv=;winewayland.drv=": Wine's null display driver)
P=$H/.local/share/Steam/compatibilitytools.d/$(basename "$proton")
cmd=$(find "$P/files/lib" -path '*x86_64-windows/cmd.exe' | head -1)
# NET=1: with the network (to tell a network wait from other hangs); XVFB=1: with a virtual X display, as on a desktop
NETCUT="unshare -n"; [[ ${NET:-0} == 1 ]] && NETCUT=""
DISP=""
if [[ ${XVFB:-0} == 1 ]]; then
    command -v Xvfb >/dev/null || dnf -q -y install xorg-x11-server-Xvfb >/dev/null 2>&1
    Xvfb :9 -screen 0 1280x800x24 >/dev/null 2>&1 &
    sleep 2; DISP="DISPLAY=:9"
fi
OVRENV=""; [[ -n ${OVR:-} ]] && OVRENV="WINEDLLOVERRIDES=$OVR"
if [[ ${PROG:-cmd} == winetricks ]]; then
    # what the .exe handler runs for a missing component (runner.py); needs the network (NET=1)
    echo "== winetricks -q ${VERB:=vcrun2022}${DISP:+, with a display}"
    args=(winetricks -q "$VERB")
elif [[ ${PROG:-cmd} == wineboot ]]; then
    echo "== wineboot --init (as windows-prepare runs it)${DISP:+, with a display}${OVR:+, overrides $OVR}"
    args=(wineboot --init)
else
    echo "== A Windows program (cmd.exe writes a file)${DISP:+, with a display}${OVR:+, overrides $OVR}"
    args=("$cmd" /c 'echo SLOTH-OK> C:\sloth-ok.txt')
fi
start=$(date +%s)
$NETCUT runuser -u tester -- env -i HOME=$H USER=tester PATH=/usr/bin:/bin LANG=C.UTF-8     XDG_RUNTIME_DIR=/tmp/xdg-tester GAMEID=umu-0 WINEPREFIX=$H/pfx PROTONPATH="$P" UMU_RUNTIME_UPDATE=0     UMU_LOG=1 $DISP $OVRENV timeout ${WAIT:-600} umu-run "${args[@]}" >/tmp/umu.log 2>&1
rc=$?
secs=$(( $(date +%s) - start ))
if [[ ${PROG:-cmd} == winetricks ]]; then
    [[ $rc == 0 ]] && ok "winetricks $VERB installed under $(basename "$proton") + $rt (${secs}s)"         || { bad "winetricks $VERB failed (exit $rc, ${secs}s)"; tail -15 /tmp/umu.log; }
elif [[ ${PROG:-cmd} == wineboot ]]; then
    [[ $rc == 0 ]] && ok "wineboot --init finished under $(basename "$proton") + $rt (${secs}s)"         || { bad "wineboot --init did not finish (exit $rc, ${secs}s)"; tail -15 /tmp/umu.log; }
elif grep -q SLOTH-OK "$H/pfx/drive_c/sloth-ok.txt" 2>/dev/null; then
    ok "cmd.exe ran under $(basename "$proton") + $rt (${secs}s, the first start makes the prefix)"
else
    bad "cmd.exe did not run (exit $rc, ${secs}s)"; tail -15 /tmp/umu.log
fi
grep -qi "download\|latest-public-beta\|Network is unreachable" /tmp/umu.log     && echo "  (note: umu tried the network: $(grep -im1 'download\|latest-public-beta\|unreachable' /tmp/umu.log))"
[[ -f $H/pfx/version ]] && echo "  prefix version: $(cat $H/pfx/version)"

echo
echo "Result: $pass OK, $fail errors"
[[ $fail -eq 0 ]]
