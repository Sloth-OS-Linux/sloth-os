# Sloth OS – plan

Principle: **if the user has to open a terminal, that is our fault.** Konsole stays, but everything that can be done
from a terminal must also work from a GUI.

## Where we are

### Apps on another drive (the user, 2026-12-08: "vedd fel a roadmapbe és csináld"; test branch)
Discover can't choose where apps go (KDE decided against custom install paths: bugs.kde.org 505100, 485189), and a
second Flatpak installation shows up in Discover as a second, confusing Flathub. The user moved theirs by hand
(rsync + bind mounts in /etc/fstab) because the 119 GB system disk was 95% full; that has to work from the GUI.
Sloth Center → Disks → "Where apps are stored":
- [x] `/usr/libexec/sloth-os/app-storage` (root, through `sloth-helper app-storage move <mount point>|back|forget`):
      /var/lib/flatpak and every account's ~/.local/share/flatpak and ~/.var/app go to `<drive>/sloth-os-apps/`, and
      each copy is bind-mounted in the original's place by a systemd .mount unit (RequiresMountsFor the drive), so
      Discover, the Start menu and the apps see nothing new and new apps go there too. Two rsync passes (the big one
      while nothing waits, a short one right before each switch), the originals deleted only after the mount is up
      and the same apps and runtimes are listed as before; any error puts everything back. The empty folder under a
      mount point is immutable (chattr +i), so with the drive missing nothing gets installed into the hidden place.
      Only an internal drive with a Linux file system; one the file manager mounted gets an /etc/fstab line under
      /var/mnt first. The flatpak services and the automatic app updates are held back meanwhile. The guest account
      stays out (emptied at sign-out); accounts made later: "Move them too"
- [x] The card: where the apps are and how much they take, the drives with enough room, progress in plain words, open
      apps named (and closed on request), "Move back to the system disk", a missing drive ("Forget that drive"), a
      move done by hand is recognised and left alone (the user's machine). Translated into 49 languages
- [x] factory-reset: "keep" keeps the setup (its units and state stay in /etc), "all" puts the folders back to normal
      and deletes the copies (`app-storage reset`); home-snapshots' layout leaves folders on another drive alone
- [x] Found on the way: Disks counted apps on another drive as the system disk's (fixed: only what is really on it),
      free space as btrfs' free blocks instead of what can be used, and a drive's main mount point was UDisks' first
      one (/boot on the system disk: no "System disk" heading; the apps' folder on the data drive: "Open" went there)
- [x] VM test (2026-12-09, out/vm2, `run_data.sh` with a second disk, `NODATA=1` starts it without): move to btrfs
      (Data, in fstab) and to ext4 (Games, opened in the file manager: fstab line added), reboot (mounts up), the apps
      run from there, Discover installs onto it (KWeather), drive missing at startup (red card, the drive's name),
      move back, an account made later ("Move them too"). Fixed on the way:
      - the automatic app update (ublue's flatpak-system-update: `uninstall --unused` first) deleted the runtimes of an
        app being installed: skipped while a flatpak command or Discover runs (55-sloth-installing.conf)
      - a missing drive held up the start 45 s (bind mounts before local-fs.target): `Options=bind,nofail`
      - system-flatpak-setup / flatpak-add-fedora-repos failed with the drive missing: they wait for the mount and are
        skipped without it (45-sloth-app-storage.conf)
      - dialogs as wide as their sentence, no padding; a drive opened meanwhile not in the list; the missing drive
        named by its folder; accounts by login name
      - deleting an account whose apps moved (KDE Users page, AccountsService): userdel failed (code 12), the home
        folder with the mounts stayed. Now an account's folders are mounted only while it is signed in (units
        `Before=`/`PartOf=user@<uid>.service`, the folder under them root-owned 0555 instead of chattr +i), and
        `sloth-app-storage-prune.path` (watches /etc/passwd) runs `app-storage prune`: a deleted account's units and
        copy go. Prune tested (it cleaned up the account deleted before); the rest below is not tested yet
- [x] VM test of the session-bound account mounts (2026-12-09 evening): move back and again (units
      `WantedBy=user@<uid>.service`, signed-out accounts' folders unmounted, root:root 0555 under them), sign-in mounts
      them before user@ starts, sign-out unmounts them, deleting a signed-out account through AccountsService (as
      KDE's Users page) works with no error and the .path unit's prune removes its units and copy, prune also cleans
      up an account deleted while it did not watch, factory-reset "keep" keeps the user@<uid>.service.wants links,
      drive missing at sign-in: the session starts after 20 s, Sloth Center says "missing", nothing can be written
      into the folder; "Forget that drive" from that card (units and state gone, nothing listed as failed, the
      folders the account's own and writable again). home-snapshots' fix checked (the old one failed on the apps' caches on the ext4 drive).
      Added: `systemctl reset-failed` for removed units (not listed as failed). Test hint: run app-storage as a
      service (a oneshot unit in /run), not from the VM's serial debug shell (initrc_t: SELinux denies rsync there)
- [x] The CI image of the last commit (61bbc972) in the VM (Hyper-V, 2026-12-10): install, Welcome, apps moved to
  an empty second drive (prepare), reboot, KCalc from the drive, move back and again, a start without the drive
  (notification, red card, "Forget that drive" asked), the drive back. Fixed: no progress while copying (rsync 3.4's
  "B"), the empty Sloth Center list after "Skip guide", GB 1000 vs 1024, fastfetch names and drives, the disk
  notifications in the live installer, game-launcher-drives failing without the drive, 20 s on the logo at sign-in
  without the drive (5 s now). Then: the low space notification and "Clean up…", old copies of the apps deleted,
  an app without its runtime (notification, Repair), a new app (Steam) onto the drive, Games -> "Use it for
  games" (Steam sees the library, not the apps' data). Fixed too: the drive's own name on Disks, the language's
  decimal sign, the space freed (Btrfs: after a sync), a note while repairing, Steam's own folder stays library 0
- [x] The CI image with these fixes (4c71162, VM test of 2026-12-10: live system, Welcome with Camera, fastfetch, Skip guide, moving the apps with a percent, the drive's own name); the test branch can go to main with the user's OK

### Follow-ups of "apps on another drive" (the user, 2026-12-09: "mehet mind"; test branch, in this order)
- [x] Low space notification: the system disk over ~90% (or under 10 GB) -> a notification once (again when it
      gets worse, or after a week), with the other drive named if the apps could go there; the button opens Disks.
      Tested in the VM (disk filled with fallocate; the drive cards refresh when the page comes back)
- [x] A games drive for Steam: the Steam Flatpak can't see other drives, so it can't add a library there. Sloth
      Center -> Games -> "Drives for games": pick a drive, it gets a SteamLibrary folder (root, mounted for good),
      Steam lists it and gets access (flatpak override --filesystem), in a click. Tested in the VM (fake Steam
      folder: folder, libraryfolders.vdf, override, "Steam uses it"; the root account is refused)
- [x] Taking over a move done by hand (the user's machine: /etc/fstab binds, "manual" mode): "Take it over" turns
      it into app-storage's own setup (units, state), so move back, a missing drive and deleted accounts work there.
      Nothing is copied or unmounted; /etc/fstab.before-sloth-os keeps the old file; a folder left non-empty under a
      mount is not locked, and "back" sets it aside as <name>.before-sloth-os. Tested in the VM: take over, reboot,
      sign-in mounts, move back
- [x] Repairing broken apps: an app whose runtime is missing (as KCalc after the update race) shows up in Sloth
      Center -> Apps with "Repair" (installs the missing runtime from the app's remote, into its installation).
      Tested in the VM (Extreme Tux Racer with its runtime removed: marked, repaired, starts)
- [x] Preparing an empty drive for the apps: when only an NTFS/exFAT or empty drive is there, offer to prepare it
      (Linux file system, everything on it erased, a clear warning, the drive named), then the move offers it.
      Disks -> "Prepare it for apps…": a dialog (drive, size, "there are files on it", a tick box), then app-storage
      prepare (GPT, one Btrfs partition "Apps", /etc/fstab) and the move right after. Only whole internal drives;
      never the system disk (checked from both sides, through LUKS/LVM too) or a drive with an EFI, Microsoft
      reserved, recovery or BIOS boot partition, a Linux file system, RAID/LVM/LUKS, or something mounted outside
      /run/media. Tested in the VM: system disk, zram, CD and a "Windows" drive refused; an NTFS drive with a file
      erased and the apps moved there, the app starts. (Found while testing: lsblk --json makes no tree without
      the NAME column, so the first version saw no partitions; nothing was harmed, sfdisk refused the busy disk)

### More follow-ups (the user, 2026-12-09: "write them all down, then one by one, tested"; test branch, in this order)
- [x] Notification for broken apps: at sign-in and after app updates, an app that can't start (its runtime is
      missing) gives a notification with "Repair" (the Apps page's check, quiet hours respected). sloth_center/apps_notify.py
      (sloth-apps-notify.service at sign-in, .path on Flatpak's .changed files); "Repair" repairs right there.
      Tested in the VM: runtime removed -> notification -> Repair -> "Repaired", the app starts
- [x] Notification when the drive with the apps is missing: at sign-in, instead of only the red card in Disks;
      the button opens Disks. Once per start, the same apps_notify.py. Tested in
      the VM (started without the drive: the notification at sign-in, the button opens Disks, not twice)
- [x] "Free up space" in Disks: unused runtimes (flatpak uninstall --unused), old system versions (rpm-ostree
      cleanup), caches that are safe to delete, the .before-sloth-os folders left by a takeover; the size of each
      shown first, then one click. The low space notification offers it before moving the apps. Most of it was there
      already (Disks -> "Delete unneeded files": caches, Trash, unused components, used installers, rpm-ostree
      cleanup); new: "Old copies of the apps" (app-storage drop-leftovers) and the notification's "Clean up…",
      which opens Disks with the list measured (sloth-center --page disks:cleanup, also into an open window).
      The previous system version stays on purpose (it is the way back). Tested in the VM
- [x] Move all games to a games drive: "Move them all" next to the drive in Games, one progress bar
      (steam_library.move_game one after the other; Steam closed). VM-tested with two fake games in a library on
      the system disk: both moved to the Apps drive with their manifests, libraryfolders.vdf updated, the button gone
      afterwards. The Refresh button now re-reads the drives too
- [x] A warning when a drive starts failing: SMART turns bad (or gets worse) -> a notification to back up the
      files, said more strongly for the drive with the apps or the system; never twice for the same state.
      sloth_center/drive_notify.py (sign-in + daily timer). VM-tested with faked SMART states (the VM has no real
      SMART): the system disk "failing" and the apps drive "worn" gave two notifications with the right extra
      sentence, "Back up now" opened File backup, "Show the drives" opened Disks, the same states again stayed
      quiet, worn -> failing spoke again, a drive fine again was forgotten; the real service ran clean (all ok)

- [x] The game launchers see every drive (the user, 2026-12-10: "no Flatpak sandbox misery, if it's safe"): Steam,
      Heroic, Lutris and Bottles get /run/media and every drive under /var/mnt in a system-wide override
      (libexec/sloth-os/game-launcher-drives, at every start and after app-storage changes). The apps' own data on
      a drive (sloth-os-apps, or a folder bound by hand) stays closed: it holds every app's private data. Other apps
      only through the Open/Save windows; Games -> "Drives for games" says so. VM-tested: USB and drive visible,
      sloth-os-apps hidden, after moving the apps back the whole drive opened and the old entry went away; on the
      user's machine (manual binds) the flatpak folder is left out

### Kernel tweaks for games, no own kernel (the user, 2026-12-21: "varjunk vele ujevig"; after New Year, test branch)
An own kernel stays out: the prebuilt NVIDIA kmods follow Universal Blue's kernel, Secure Boot would need our own key
enrolled on a MOK screen, and every security fix would be ours to build. These work on the stock Fedora kernel:
- [ ] `ntsync`: check that the Fedora kernel has it (`CONFIG_NTSYNC`, 6.14+), that `/dev/ntsync` exists for the
      user and Proton uses it; if not, load it with a `modules-load.d` file. Proton gets faster Windows sync for free.
- [ ] `kernel.split_lock_mitigate=0` in a `sysctl.d` file: some games stutter because the kernel slows down a
      program that does split locks; off, the worst case is a short slowdown, no risk to data (SteamOS does the same).
- [ ] sched_ext with `scx_lavd`: fewer hitches in games under load; if it fails the kernel goes back to its own
      scheduler by itself. First check that the package (`scx-scheds`) is in the Fedora repositories, then a switch in
      Sloth Center → Games, or on by itself in game mode.
- `vm.max_map_count`: nothing to do, Fedora has used 1048576 since Fedora 39.

### Sloth OS 2.4 (the user, 2026-12-16: "majd ha kesz a build akkor mehet egy ilyen 2.4-nek")
Game clips, mods, the bar and the overview in Sloth Center, quieter updates; TV streaming stays hidden (Sunshine).
- [ ] Release: the test branch build green, then main (the version, What's new in 50 languages, docs/releases/2.4.md,
      README), main's build, the ISO from :latest, SourceForge 2.4/, website, wiki, GitHub release, Discussions post
  - **STOPPED HERE (2026-12-17 ~02:30): SourceForge.** Done: main 9c6cb377 (build green), the ISO built from :latest
    and GUI-tested (ISO workflow run 49934485270, artifact `sloth-os-iso`, kept until 2026-12-23), SHA-256
    `b4f284c6b08892955d3194a9403539ba100119cc0817c15bda21ea5a9d05b9c2`. Then frs.sourceforge.net closed every SFTP
    connection before login (for hours; the website itself worked), so nothing went out: the website, the README and
    the download still say 2.3 (no broken links). Installed systems already get 2.4 as an update.
  - **2026-12-17 morning, the work PC (not the home PC):** frs.sourceforge.net still closes every connection before
    the SSH banner, from a second network and with the WSL client too, so it is SourceForge's side (deleting old
    releases there did not help). The web uploader takes at most 500 MB, so the ISO cannot go up in the browser.
    The user uploads it tomorrow. Ready on the work PC: `out/release-2.4/` (ISO renamed, checksum checked, .sha256,
    .torrent, README.txt), README.md and docs/releases/2.4.md written by release-finish.py (not committed), the
    website changes with the pill (not committed, `../sloth-os-linux.github.io`), the wiki commit 81166fb in
    `out/wiki-2.4` (not pushed). On another computer: redo step 1, the pill and the wiki.
  - **NEXT (start here):**
    1. Get the ISO: on the home PC it is in `out/release-2.4/` with the .sha256, .torrent, README.txt (and NEXT.md,
       disc24.md: the Discussions post draft). Elsewhere: download the artifact of run 49934485270, unzip, compare the
       checksum, then `python3 tools/release-finish.py 2.4 <sloth-os.iso> --site <website clone>`.
    2. Upload the ISO (as .part, then rename), .sha256, .torrent and README.txt to SourceForge `2.4/` by SFTP
       (`slothos@frs.sourceforge.net`, key `~/.ssh/sloth-os-sourceforge-rsa`, home PC only) or in the browser
       (sourceforge.net/projects/sloth-os → Files → new folder 2.4 → Add File).
    3. When `https://sourceforge.net/projects/sloth-os/files/2.4/sloth-os-2.4-x86_64.iso/download` works: commit and
       push README.md + docs/releases/2.4.md (written by release-finish.py) to main and test/chunked-oci.
    4. Website: release-finish.py's changes plus the pill in index.html: "Sloth OS 2.4: game clips, mods, what needs
       you at a glance"; push, then run the website's mirror.yml (codecrafters.dk follows by itself).
    5. Wiki: Release-history (2.4 above 2.3), Home (current release 2.4), Games-and-TV-mode (Game clips, Mods),
       Sloth-Center (opens on System status at a glance, the bar on top). On the home PC: `out/wiki-2.4`, commit
       8c60589, just push it.
    6. `gh release create v2.4 --target main --title "Sloth OS 2.4" --notes-file docs/releases/2.4.md --latest`,
       then the Discussions post (Announcements), like the 2.3 one (#36).
    7. The user sets the SourceForge default download to 2.4.

### UX touches (the user, 2026-12-16: "mehet a 3-as es a 4-es"; test branch)
- [x] A bar on top of Sloth Center for what needs the user (attention.py): the apps' drive missing, a worn or failing
      drive, the system disk getting full, apps that can't start; the button leads to the fix, "Later" hides it until
      the next start, not shown on the page it leads to. Tested in the VM (a full disk, a broken app, Clean up…,
      Later, the bar's width with the sidebar)
- [x] Helpful empty pages: Games ("Get Steam and other game stores"), Apps (nothing is preinstalled), Windows
      programs (Install a program…, and the message below the cards, not over them). Tested in the VM
- [x] At a glance (idea 1, 2026-12-16: "mehet az 1-es es a 2-es"): tiles on top of System status (the start page):
      Updates, Storage, Drives, File backup, Apps, each with its state (a frame when it needs attention) and a click
      to its page. Tested in the VM (all fine; a full disk: a red frame; the tile opens Disks)
- [x] The same ending everywhere (idea 2): "Try again" on a failed update check or update and on a failed move of
      the apps (not after erasing a drive: that is asked again). Tested in the VM (offline check: the error with Try
      again; online again: Try again finds the update)
- [x] Updates don't show an error at the first network hiccup (the user: "zavaro neha, hogy a frissiteseknel ezt
      csinalja"): a check or an update tries again quietly twice (after 5 and 20 s) when the server can't be reached
      or the version isn't signed yet; the error only after that. Tested in the VM (network off, check, network on:
      no error, the update found)
- [ ] Later, if wanted: a UX walk-through of every page in the VM (idea 5)

### Sloth OS 2.3 (the user, 2026-12-10: "mehet a main-re, majd a release")
- [x] Released 2026-12-10: main 10226748 (CI green: both images, install test, GUI install test), the ISO from
      :latest (run 48616799232, its GUI install test green; sha256 d860e4dd…), SourceForge 2.3/, website (the button
      on SourceForge until the mirror check moves it to codecrafters.dk), wiki (release history, games on any drive,
      Disks, troubleshooting), GitHub release, Discussions post

### Sloth OS 2.2 (the user, 2026-12-04: "let it be 2.2"; after the HP tests, no date yet)
On the test branch, CI green (run 47288274230: both images, install test, GUI install test). Goes out when the HP
tests below pass (the user tests when they feel like it):
- [x] UMU-Proton 11 + steamrt4 (below, "UMU-Proton 11 bundled"): a Windows program, Battle.net, an .exe offline (the HP, the user, by 2026-12-05)
- [x] The Everyday tools page in Sloth Welcome (below): install KCalc, it opens (the HP, the user, by 2026-12-05)
- [x] The installer's hardware check (below): on the HP from a new ISO (2026-12-05): all six parts named right and
      working (Intel UHD Graphics, Intel AX201 CNVi Wi-Fi and Bluetooth, Intel HD Audio, Samsung 980 NVMe, HP HD
      Camera), and the on-battery warning. In a VM QEMU's graphics card had no name ("Graphics:"), fixed (a6f3873a)
- [x] Released 2026-12-06: main 2b0db80c (CI green), the ISO from :latest (its GUI install test green; sha256
      616befe5…, image.conf :latest, MBR), SourceForge 2.2/, website, wiki (release history, installer, Everyday tools,
      Proton 11), GitHub release, Discussions post

### Sloth OS 2.1 (planned 2026-11-27): the test branch's features since 2.0, after a test on the HP
- [x] The HP back on the test branch (`rpm-ostree rebase ostree-image-signed:docker://ghcr.io/sloth-os-linux/sloth-os:br-test_chunked-oci-44`, restart)
- [x] Found on the HP (2026-11-27): the PIN worked on the lock screen but not on the sign-in screen ("wrong
      password"): SELinux refused plasmalogin (xdm_t) writing to /run/sloth-os/pin.sock (var_run_t sock_file), so the
      PIN went to pam_unix as a password. polkit's dialog (policykit_auth_t) had the same gap. Fixed with a small
      SELinux module (files/system/usr/share/sloth-os/selinux/sloth_pin.te, loaded in pam-sloth-pin.sh); checked in a
      Fedora 44 container: it compiles, loads, and sesearch shows the two rules. The VM tests had no SELinux
      (containers), that is why they missed it. On the HP after the update: `semodule -l | grep sloth_pin`, then sign
      out and in with the PIN; an administrator action (Sloth Center) with the PIN
- [x] **PIN in the TPM:** Sloth Center → Account and security → set a PIN: it says the TPM keeps it; lock (Win+L) and
      unlock with the PIN; a wrong PIN once, then the right one works; sign out and in with the PIN
- [x] **The PIN opens KWallet:** the PIN form's "Your account password" filled in; sign in with the PIN; a saved
      password (a network folder, Wi-Fi) opens without KWallet asking. An old PIN (set before): the one-time notice
- [x] **Restore points:** Appearance → change the taskbar layout twice; Updates → Restore points: a point is there;
      Go back works after a restart
- [x] **Updates page:** a Windows program (Battle.net) shows among the updates
- [x] **Driver options** (Advanced settings) open and list this computer's known fixes; **community game fixes**: a
      Steam game's page shows players and month; the two sharing switches
- [x] Released 2026-11-27: main dfd4794d (CI: builds, install test and GUI install test green), the ISO from :latest
      (its own GUI install test green; sha256 423b0c8c…, image.conf :latest, MBR), SourceForge 2.1/, website (+ guides:
      restore points, the PIN, Driver options), GitHub release, Discussions post. The HP tested the PIN on the sign-in
      screen, the lock screen and pkexec, and the rest of the list (the user)
- ~~The developer panel: a "follow the test branch" choice (now only one build or the latest can be picked; the
      test branch needed a terminal command)~~: not wanted (the user, 2026-11-30: the one rpm-ostree rebase command is enough)

### New gaming features (chosen by the user, 2026-12-14: all four; game saves turned out to exist)
All four from Flathub apps (checked on Flathub's API, 2026-12-14), each behind our own plain GUI, with nothing
preinstalled: the app is offered or installed when the user turns the feature on. Order: smallest first.
- [x] ~~**Game saves kept safe**~~: already there (c325ab4d): Games → Game saves, an hourly backup of every
  game's saves with Ludusavi and a restore per game (game_saves.py, /usr/libexec/sloth-os/game-saves). Listed
  here by mistake on 2026-12-14; nothing to do.
- [ ] **Game clips and recording** (medium; like the Windows Game Bar): a shortcut saves the last 30 seconds of the
  game, another starts and stops a recording; the files go to Videos with a notification. GPU Screen Recorder
  (com.dec05eba.gpu_screen_recorder, GPL-3.0, 7.0.1; low load, AMD/Intel/NVIDIA hardware encoding). Settings on the
  Games page (on/off, length, quality, the shortcuts); the replay buffer only runs while a game runs (game mode's
  hook knows when).
  Code done 2026-12-14 (test branch), not tried live yet: sloth_common/game_clips.py (settings, the command
  line, the socket client), sloth_center/game_clips_service.py (/usr/libexec/sloth-os/game-clips run|save|record|
  setup; sloth-game-clips.service watches for games itself, since game mode's state exists only with game mode on),
  the card on the Games page (game_clips.py), the shortcuts Meta+Alt+G / Meta+Alt+V in
  share/kglobalaccel/org.slothos.game-clips.desktop (kglobalacceld registers an action's X-KDE-Shortcuts from there;
  NoDisplay would make it skip the file). Portal capture (-w portal) with a restore token asked once when turning it
  on, KDE's on-screen display for "Clip saved" (notifications wait during a game), the clips named after the game,
  one notification when the game ends. The processor's encoder when the graphics card has none. Checked: the
  Flathub build (r1570) has -ipc, gsr-cli and -restore-portal-session. Tests: tools/tests/test_game_clips.py (14,
  in the image); the Games page loads without QML errors (offscreen, QT_FORCE_STDERR_LOGGING=1).
  - [x] In the VM (2026-12-14): the card, "Turn on" opens Discover, GPU Screen Recorder installs and the setup
        runs by itself; both shortcuts reach game-clips and KDE's on-screen message shows over the desktop; a game
        (GAMEID) starts the recorder. Found: Meta+Alt+R is Spectacle's screen recording, so the recording key is
        Meta+Alt+V (free in kglobalshortcutsrc and every share/kglobalaccel file). GPU Screen Recorder does not run at
        all without a graphics driver ("using llvmpipe (software rendering) for opengl … failed to load opengl"), the
        processor's encoder does not help there: not taken as an encoder problem now, and not reported as a missing
        screen permission either (it said so before the fix); the card says to check the graphics driver
  - [ ] On the HP (real graphics card): KDE's screen question and its "remember" choice, a clip and a recording
        during a game, the names, the on-screen message over a full-screen game, the notification after the game
  - [x] The texts in 50 languages (together with streaming and mods)
- [ ] **Playing on the TV or a phone** (medium; streaming inside the home): Sunshine on this computer
  (dev.lizardbyte.app.Sunshine, GPL-3.0), Moonlight on the other device (com.moonlight_stream.Moonlight on another
  Sloth OS / Linux machine; the app stores on phones and TVs).
  - [x] Code (2026-12-14): Sloth Center → Games → "Play on your TV or phone": one switch (Sunshine from Discover),
    the steps written out on the card (Moonlight, the computer's name, the code, "Desktop" or "Steam Big Picture"),
    the 4-digit code typed in our page and a notification when a TV waits for it, the paired devices with Remove.
    Sunshine's web page is never shown: Sloth OS makes its account (`--creds`, a random password in the 0600
    settings file) and calls its local API. It runs only on a home or private network (the sharing network kinds;
    a warning with "This is my home network" otherwise), so the firewall needs no change: Fedora's zone already
    lets 1025-65535 in, and on a public network Sunshine is simply stopped. Portal capture (the only one a Flatpak
    has on Wayland) with Sunshine's restore token: KDE asks once. Sunshine's udev rules and `uhid` come with the
    image instead of its pkexec script. Service: sloth-game-stream.service; 14 tests (tools/tests/test_game_stream.py).
  - [x] VM test (2026-12-14, Sunshine 2026.914 from Flathub, Moonlight in the same VM): Discover install, setup,
    the public network warning and "This is my home network", Moonlight finding "sloth", the notification and the
    code box, pairing ("roth is connected", Paired devices). Fixed on the way: stopping `flatpak run` left Sunshine
    running (three at once after restarts; now `flatpak kill`), KDE asked again at every connection although
    "without asking next time" was ticked (now Sunshine is put on KDE's kde-authorized list when turned on, taken
    off when turned off), the card's texts now match KDE's and Moonlight's own words.
  - [x] Hidden for now (the user, 2026-12-16: "rejtsd el a tevest"): the Games card has `visible: false`, so the
    test branch can go to main. When a Sunshine stable with #6044 is on Flathub: take that line out, test again.
  - [ ] **Blocked upstream**: with Sunshine 2026.914 (Flathub's current stable) the stream itself hangs when a
    device connects ("Loaded portal restore token", ports stop answering, Moonlight: "sloth is now offline"):
    Sunshine issue #5750, fixed by #6044 (KDE confirmed), only in the prereleases (v2026.1213, v2026.1214).
    Before this reaches main: a Sunshine stable with #6044 on Flathub, then the VM test of a real stream again.
    Checked with the prerelease bundle (v2026.1214.917, installed by hand in the VM only): the stream starts
    ("New streaming session started", "CLIENT CONNECTED"), no KDE question, a second connection after
    disconnecting works too, one Sunshine running. So nothing on our side has to change, only Flathub's version.
  - [ ] HP test: a real TV or phone, a controller, sound.
  - [x] The new texts in the 49 other languages (after the tests, with the game clips texts).
- [ ] **Mods made easy** (chosen 2026-12-14: Limo with the steps written out). Limo (io.github.limo_app.limo,
  GPL-3.0, 1.2.2, Flathub verified) is the only general mod manager on Flathub; upstream quiet since May 2025 (Qt 5,
  a bad import bug #278), Nexus Mods' own app has no Flatpak. So Sloth OS adds nothing inside Limo and keeps it
  replaceable.
  - [x] Code (2026-12-14): Sloth Center → Games → "Mods" (sloth_center/mods.py): "Install Limo" (Discover), then
    Open Limo, "Get your Nexus Mods API key", "Open the Mods folder", and five steps in Limo's own words (Import
    from Steam, the staging directory in ~/Mods, the API key, "Mod Manager Download", Deploy). Makes sure nxm://
    links open Limo ("Use Limo for it" when another program took them).
  - [x] VM test: the card, Limo's first start ("New Application", "Import from Steam", the + next to
    "Application"), an nxm:// link opening Limo.
  - [ ] HP test with a real game: Import from Steam, a mod from Nexus Mods (free account), Deploy, the game
    starts with it; a game on the second drive (Limo deploys with hard links: staging folder and game on
    different drives may fail).
  - [x] The new texts in the 49 other languages (with the game clips and streaming texts).

### Ideas for later (listed 2026-11-25; the user: "write them down, later"; decided 2026-11-26)
- [x] **A test install after every build** (the user: yes, if it is free): a virtual machine in CI installs the fresh
  ISO every night, starts it, and checks that the sign-in screen and Sloth Center come up (the NVIDIA image's stock
  sign-in screen on 2026-11-25 was only seen in the log). The HP then only has to test real hardware. Free on
  GitHub-hosted Linux runners for a public repository (KVM works there). **No unattended mode in the installer**
  (the user, 2026-11-26: not wanted). Chosen (2026-11-26): the CI clicks through the real installer like a person.
  `tools/tests/gui_install_test.py`: QEMU + KVM starts the ISO, the script reads the screen with tesseract and
  clicks the buttons by their text (Install, Next, the account typed in, Empty disk, the checkbox, Start installing,
  Restart), starts the installed disk, signs in and waits for Sloth Welcome; screenshots of every step as an
  artifact. Runs in iso.yml (job "GUI install test"), which build.yml now calls after every image build with that
  exact image, and by itself when the installer or the test changes. (The existing "Install test" in build.yml
  installs with bootc and only waits for the text login prompt, so it never saw the graphical sign-in.)
  - [x] The first CI run goes through (2026-11-26, run 45792233974: live system to installer in 28 s, installed in
        14 min, the sign-in screen showed "Sloth Tester", Sloth Welcome open 15 s after signing in; 19 min in all)
  - [x] After "Restart" in the installer the live system did not switch off within 3 minutes. The pictures every
        30 s (run 45798951678) showed the done page unchanged: the test's own fault. "Restart" is also in the text
        above the button, and the first OCR reading only saw that one, so it clicked the text. Now every reading's
        hits count (the lowest wins). Run 45805425140: the live system switched off at once after the click, the
        whole test took 15 min
- [x] **A hardware compatibility check** (the user: yes, but in what form? Like the "Can you run it" checkers for
  games: a scan of this computer that says whether Sloth OS will run on it; not sure users want it). Which Wi-Fi
  card, graphics card, fingerprint reader works; later also from users' reports (with permission) through the
  knowledge service. Form chosen (the user, 2026-12-04): in the installer. Done 2026-12-04 (test branch): the
  installer's first page says whether everything on this computer will work (system.hardware). The live system has
  the installed one's kernel, drivers and firmware, so a part with a driver there works after installing: graphics,
  Wi-Fi (also needs its wireless interface: a driver without firmware is no Wi-Fi), wired network, sound, disk
  controller (PCI), Bluetooth and camera (USB), named from pci.ids / usb.ids. A green line when all work, a yellow
  one naming the parts without a driver; "Details" lists every part. An NVIDIA card waiting for the Secure Boot key
  counts as working (check.secureboot_nvidia says the step). Tests: tools/tests/test_machine_check.py (14), offscreen
  pictures in English and Hungarian. 13 texts, 50 languages
  - [ ] Later, if wanted: the fingerprint reader (needs libfprint's device list), and users' reports (knowledge
        service) for parts that have a driver but still misbehave
  - [ ] On the HP / a real machine: the line on the installer's first page and its details
- [x] **Everyday programs in Sloth Welcome** (the user, 2026-12-04: a calculator was missing; a page saying that
  everything the system does not need was left out, with the same tiles as the other app pages). Done 2026-12-04
  (test branch): the "Everyday tools" category, right after the browsers: KCalc, Gwenview, Okular, KolourPaint,
  KClock, KWeather, Kamoso, KRecorder, Foliate, KPatience, KMines (KDE's own, from Flathub; icons from Flathub's
  metadata, NOTICE). Its text says the system ships only what it needs and that these can be put back from here;
  Sloth Welcome can be opened again any time from the Start menu. 13 texts, 50 languages. Tried for real
  (tools/tests/welcome_install_test.py, in the image): Sloth Welcome's own installer put all 11 on in 77 s, it sees
  them as installed, and all 11 start
  - [x] Kamoso -> Camera (GNOME Snapshot, 2026-12-10): on the user's computer Kamoso found no camera while the
    browser's video call used it. Kamoso goes to PipeWire directly, and a Flatpak app sees no camera there;
    Snapshot asks through the camera portal (KDE's "Allow … to use the camera?"). In the VM: installs,
    asks, starts. To check on a computer with a camera
  - [ ] On the HP: Sloth Welcome from the Start menu, the page, install KCalc, it opens
- [x] **UMU-Proton 11 bundled** (the user, 2026-12-04: "check first that it works well"). umu-launcher 1.4.4 is still
  the newest (its next release brings the Fedora 45 package, #739, and resumed Proton downloads, #745). UMU-Proton
  11.0-2e (2026-11-18) needs another runtime than 10: steamrt4 (toolmanifest require_tool_appid 4183110), not
  steamrt3; its archive and folder are named <version>-x86_64 (umu keeps that name too). Tried in the image with
  tools/tests/proton_runtime_test.sh before the change: a Windows program offline 10 s (Proton 10: 23 s), wineboot
  --init without a display as windows-prepare runs it 24 s (22 s), vcrun2022 through winetricks 32 s (32 s). One
  difference: without any display Proton 11 does not finish a program (10 did); on the desktop there is always one,
  and the only display-less run (windows-prepare's wineboot) works. Done (test branch): windows-runtime.sh bundles
  UMU-Proton-11.0-2e + steamrt4 4.0.20261110 (it checks the manifest asks for the bundled runtime);
  windows-runtime-seed copies in every bundled runtime; the .exe handler (sloth_exe/backend.py) picks the newest
  Proton whose runtime is there. That was a bug already: a Proton 11 umu downloaded in the background whose steamrt4
  did not arrive stopped every .exe offline ("An internet connection is required to setup umu", seen in the test).
  Tests: test_proton_pick.py (7), test_runtime_seed.py, test_apps.py
  - [ ] On the HP: a Windows program (and Battle.net) after the update; an .exe with the network off
- [x] **Website guides for the new things:** the PIN in the TPM, Driver options, the two sharing switches (only if
  there is a 2.1 release; not sure yet, 2026-11-26)
- ~~Early access for users (a Sloth Center switch for the test branch)~~: not wanted (the user, 2026-11-26)

The postponed ideas (updates without the restart feeling, file sharing on the local network, a factory template
environment) stay postponed (the user, 2026-11-26). The "On the HP" checks below: when the user feels like it.

### Computers in legacy (BIOS) mode (2026-11-15, test branch)
- [x] Found first: the installed system already started with BIOS (its GPT has a BIOS boot partition, and bootupd
  puts GRUB for BIOS there next to the EFI one); only the ISO (UEFI only) and the installer's refusal stood in the way
- [x] iso/build_iso.sh: Titanoboa's ISO builder (Apache-2.0) in the repository, with GRUB's El Torito image for BIOS
  and its hybrid MBR next to the EFI boot (as Fedora's own ISOs); the CI and tools/build-iso.sh use it
- [x] The installer installs a whole disk in BIOS mode; next to Windows and the advanced way still need UEFI (they
  work with EFI partitions and boot entries); the first page no longer stops it
- [x] Tried in a VM with SeaBIOS: the ISO starts as a DVD and as a USB stick, the install goes through, the installed
  system starts (no GRUB menu); the same ISO with UEFI: installed and started as before
- [x] On real hardware (2026-11-16, Sony VAIO PCG-81313M, Insyde BIOS): the CI ISO's USB stick did not start, the
  BIOS skipped it and started Windows (GPT layout: protective MBR 0xee, no active partition; setting 0x80 by hand did
  not help). The same ISO remastered to a plain MBR layout (`xorriso -indev … -boot_image any replay -boot_image any
  appended_part_as=mbr -boot_image any mbr_force_bootable=on`: partition 1 ISO 0x83 active, partition 2 EFI 0xef)
  started, in the VM with BIOS and UEFI too, and the install went through on the VAIO (see below)
- [x] On real hardware (2026-11-16, the user's Sony VAIO PCG-81913M): the ISO started and the install went through,
  but after the restart the BIOS said "No operating system found". Its BIOS (like many older ones; SeaBIOS doesn't
  ask) starts only a disk with an active partition in its MBR. Now the installer marks the protective MBR's entry
  active in BIOS mode (`bios_bootable`, `sfdisk --activate <disk> 1`, parted's pmbr_boot; never in UEFI mode, which
  forbids it). Tests: `BiosBootableTest` in tools/tests/test_install_helper.py (a real disk image)
- [x] The VAIO with that ISO (2026-11-16 evening, remastered to plain MBR): the install stopped at 20% on every
  machine, UEFI too: the fix above put `bios_bootable` between `@contextlib.contextmanager` and
  `firmware_untouched`, so the decorator went to the wrong function ("'generator' object does not support the
  context manager protocol"; `bios_bootable` itself did nothing). Fixed, with a test (`FirmwareUntouchedTest`);
  `sfdisk --activate` runs with `--no-reread` like the other sfdisk calls. Before the next ISO, a check of the whole
  repository: no other misplaced decorator, pyflakes clean (invalid escapes in apps/winreg.py, unused imports), every
  test passes (test_snapshots needs a loop device: not run)
- [x] The plain MBR layout in `iso/build_iso.sh` (no `-appended_part_as_gpt`; `-append_partition 2 0xef`,
  `-iso_mbr_part_type 0x83`, `--mbr-force-bootable`), so the CI ISO needs no remastering
- [x] The new CI ISO in the VM (2026-11-16, run 43909877381, test-branch image): BIOS DVD, BIOS USB and UEFI USB start
  the installer; installed in BIOS mode (protective MBR 0x80) and in UEFI mode (0x00), both start from the disk.
  Written to the USB stick for the VAIO
- [x] The VAIO with the new ISO (2026-11-16 evening): installed, then again "Operating system not found". The
  active protective MBR is not enough for its BIOS: it starts no GPT disk at all (the GPT stick with 0x80 set by hand
  was skipped the day before too). Now a whole-disk install in legacy (BIOS) mode gets a plain MBR partition table
  (`use_mbr`, `whole_disk_layout`): EFI (0xef), (with encryption /boot,) system and the work partition, all primary
  (with encryption exactly 4), the partition with /boot active; no BIOS boot partition (GRUB for BIOS goes into the
  first MiB). Over 2 TiB (MBR's limit) and in UEFI mode a GPT as before. bootupd leaves the EFI partition empty on an
  MBR disk, so the installer makes EFI/fedora for the boot menu's state; boot-env finds the EFI partition by type
  0xef too. Tests: `BiosBootableTest`, `UseMbrTest` (real disk images)
- [x] The CI ISO with it (2026-11-16, run 43950858052, test-branch image with the new boot-env) in the VM: BIOS DVD,
  BIOS USB and UEFI USB start the installer; BIOS install: plain MBR, partition 2 active, starts from the disk; UEFI
  install: GPT, no active flag, starts. Written to the USB stick for the VAIO
- [x] The VAIO with that stick (2026-11-16 night): the live system started, then at the boot animation the screen
  flashed twice and the machine switched off completely (the stick before, v2, started and installed there; the same
  kernel 7.3.3 in both images). Not looked into: overheating after a day of installs, the stick or the USB port
  (writing it here once stopped: "Cannot enable. Maybe the USB cable is bad?"), the graphics driver (the menu's
  "safe graphics" entry was not tried)
- **Paused (2026-11-16, the user's decision):** legacy BIOS support is set aside, to come back to later. Before a
  release from the test branch, decide whether the installer should refuse BIOS mode again (the code stays; whole-disk
  installs in BIOS mode are allowed on the test branch since 2026-11-15)
- [x] (Not needed: the current ISO installs and runs on the VAIO, the user, 2026-11-25) When it is picked up again: the VAIO with the "safe graphics" entry and after cooling down; v2 against v3 on
  the same machine (run 43909877381's artifact)
- [x] The same plain-MBR stick on the HP (UEFI, 2026-11-16 night): chosen in the boot menu, the HP went straight back
  to its menu. The VM's OVMF started it, the HP did not (but see below: the stick itself was bad). So `iso/build_iso.sh` is back to release 1.6's ISO:
  Titanoboa's script unchanged except the hidden menu (a GPT with the EFI partition appended, UEFI only). The
  installer's BIOS code (plain MBR install) stays, out of reach: the ISO does not start in BIOS mode
- [x] **The cause was the USB stick (2026-11-17 night).** The restored ISO (v4, run 43965322056) did not start on
  the HP from the same Sony stick (14.4 GB "Storage Media") either, and neither did the released 1.6 ISO written
  to it and read back bit for bit (sha256 37a874af…). The same v4 ISO on another stick with Ventoy started the HP
  perfectly. v4's EFI files are bit for bit release 1.6's (shim signed with Microsoft's 2011 and 2023 CAs), its
  layout the same; in the VM it started from USB with UEFI, installed and started from the disk. Writing that stick
  here also went through a flaky USB 2.0 port (usb 1-3: "Cannot enable. Maybe the USB cable is bad?", one write
  broke off); the USB 3.0 port (usb 2-3) was fine. So the plain-MBR ISO's failure on the HP was probably the stick
  too, not the layout, and the VAIO's power-off may need a second look with a good stick
- [x] (Not needed: BIOS mode works with the current ISO, the user, 2026-11-25) When BIOS is picked up again: with a good stick (not the Sony one) and the USB 3.0 port: the plain-MBR ISO
  (commit 29cd106's iso/build_iso.sh) on the HP and on the VAIO; if real UEFI firmware does take it, it can come back.
  Otherwise a layout both accept (Fedora's lorax hybrid GPT/MBR, or Debian's isohybrid with -isohybrid-gpt-basdat)
- [x] **The VAIO installed and runs (2026-11-18).** The plain-MBR ISO of run 43950858052 (CI, test-branch image of
  2026-11-16; sha256 b7d5ac2c…) written to a good stick ("Generic Flash Disk" 14.6 GB, not the Sony one; read back:
  only Windows' disk signature in the MBR and its System Volume Information on the EFI partition differed): the live
  system started in legacy BIOS mode, the whole-disk install (plain MBR) went through, and the installed system
  starts from the disk and runs ("a little slow, but it works"). So the earlier power-off was the bad stick, as
  suspected
- [x] The VAIO updates (2026-11-18): Sloth Center → Updates found the new test-branch image, and after the restart
  the BIOS/MBR install started the new version
- [x] The same plain-MBR stick on the HP in UEFI mode (2026-11-18): the installer started. So iso/build_iso.sh is back
  to the plain MBR layout (commit 29cd106's, the script of the tested ISO) for every ISO, and the installer's BIOS
  mode stays allowed. The installed disk stays MBR in BIOS mode: the VAIO's BIOS starts no GPT disk
  at all (2026-11-16), so converting it to GPT would make it unbootable
- [x] 2026-11-17: the test ISO (v4, test-branch image) tried at school (superseded: the 2.0 ISO went out 2026-11-18)
- [x] Ship it as **Sloth OS 2.0** (released 2026-11-18, see below): a new ISO, README / website requirements (they still say "UEFI only").
  2026-11-18: the release commit is on the test branch (SLOTH_VERSION 2.0, What's new in 2.0 in 50 languages,
  docs/releases/2.0.md, README: 2.0 notes and BIOS in the requirements). Still to do: test → main, the ISO from
  main's image, the HP reinstalled from it (the install test), SourceForge, the website (requirements, download)
  2026-11-18 afternoon: main fast-forwarded to the test branch (PR #30 merged), main's build makes "latest", so the
  installed 1.6 machines update to 2.0 (they follow :latest). The ISO MUST be built with image_tag=latest
  (iso.yml's default is the test branch's tag, br-test_chunked-oci-44, from the test ISOs): the installer writes the
  ISO's image as the update source (iso/build.sh: TARGET_IMGREF), so a default build would make every 2.0 install
  follow the test branch. Check the ISO's /usr/share/sloth-os/installer/image.conf before publishing
- **Where the 2.0 release stands (2026-11-18, 15:20; to be continued from another computer):**
  - [x] main = test branch (PR #30 merged by fast-forward); main's build made `:latest` = Sloth OS 2.0
        (44.20261118.3, digest sha256:80500780…, signed: the .sig tag is there). Installed machines update to it.
  - [x] Website and README say "2.0 is rolling out as an update, the ISO follows" (website main 343a0a7)
  - [x] The ISO: Actions → iso, run 44322294170 (from main, image_tag=latest), downloaded on the main computer
        (sha256 676f7275…, matches the run's .sha256)
  - [x] Before publishing (2026-11-18, all good; Sloth OS 2.0 in its os-release): in the ISO, /usr/share/sloth-os/installer/image.conf must say
        TARGET_IMGREF=ghcr.io/sloth-os-linux/sloth-os:latest (not the test tag); the MBR: partition 1 0x83 active,
        partition 2 0xef; a VM: BIOS and UEFI start the installer
  - [x] Written to the "BIOS" stick (checked back byte for byte); the HP (UEFI, GPT) and the VAIO (BIOS) both
        installed from it (2026-11-18). The HP follows :latest (main) now; move it back to the test branch later (one
        rpm-ostree rebase command)
  - [x] The HP's screen came up at 125 % (KDE's own choice for its panel), and the installer's and Sloth Welcome's
        centered steps were taller than the 864 pixels left: the heading and the buttons were off the screen, with no
        way to reach them. Fixed on the test branch: those steps scroll when they don't fit (CenteredPage in both
        Main.qml files; checked offscreen at 800 x 800). 125 % stays KDE's choice (Windows picks the same on such a
        screen). The installer's part needs a new ISO (in the 2.0 ISO: iso run 44389197613, below)
  - [x] The 7 layouts' shots, made in a VM from the 2.0 ISO at 1920 x 1080 instead of on the HP
        (out/layouts-2.0: one PNG each and layouts.webp, the animation)
  - [x] Battle.net from Sloth Welcome in the VM: its setup quit after 5 s (code 1). Only the VM (no 3D): on the HP
        it installed from Sloth Welcome, started and signed in (2026-11-18)
  - [x] After that failed setup, Battle.net still showed in Sloth Center's Games with Play (sloth-exe recorded
        "launchers: []"). Fixed: a Windows program with nothing to start is left off the Games page (TV mode's list
        already left it off); checked in the VM
  - [x] Into 2.0 before the ISO went out (the user, 2026-11-18): both fixes on main (6ab80008), main's build, the ISO
        again from :latest (iso run 44389197613, sha256 393633e9…): image.conf, MBR, BIOS and UEFI start, the installer's
        pages at 125 % on 1360 x 768 with a disk, and a full install in a VM that starts to the sign-in screen. No stick
        this time (the user)
  - [x] New Sloth Center shots from the 2.0 VM (out/center-2.0, 1010 x 684): Updates (2.0's news), Apps, Games, TV mode,
        Appearance, Disks, Disks with "Bring files over from Windows", Feedback; and the Windows import window
        before and after (a 60 GB NTFS test disk with a Users folder; 52 files came over)
  - [x] Release (2026-11-18 evening): release-finish, SourceForge 2.0/ (ISO, .sha256, .torrent, README.txt), README,
        website download page; the requirements branch merged into the website's main. The website's new home page
        (branch website-2.0) waits for the user's look
- [x] **The website for 2.0** (done 2026-11-18 evening, website main 3f82e3b): the rolling-out notice, then the
  download, checksum and release notes; BIOS-mode PCs in the requirements; the new home page (branch website-2.0
  merged) with the 7 layouts made in a VM (out/layouts-2.0, layouts.webp) and new Sloth Center shots (assets/shots/v2)
- [x] The HP back to the test branch (it followed :latest after its 2.0 reinstall): one rpm-ostree rebase command (done)
  Still on Fedora 44: no Fedora 45 base until umu-launcher supports it. BIOS support paused (see above): 2.0 may go
  out without it

### What's wrong with the game? Steam games that don't start (2026-11-16, test branch, not pushed yet)
- [x] The game-mode service notes how long each game ran (with game mode off too): a Steam game that closes within
  30 s of starting goes to `sloth_common/steam_doctor.py`, and once notifications speak again a notification says
  "<game> closed right after it started" with "Look into it" (`sloth-center --page games --game steam:<id>`).
  Windows programs are left to their own self-healing (sloth-exe)
- [x] The game's settings dialog shows "What's wrong with the game?": how many times and after how many seconds,
  what is being tried, and the buttons: Try a fix / Try the next fix / Undo the fixes / It was me who closed it. A
  fix closes Steam (its files are only written while it's closed), writes the next step, and starts the game again:
  without fsync/esync → WineD3D → Proton Experimental → the newest GE-Proton installed (skipped if none) → Proton 9.
  Launch options keep the user's own words and our per-game settings; the compatibility tool is set for that game
  only; Undo takes our part out and puts the earlier tool back. A run of 2 minutes or more marks the fix as working.
  Nothing helped: it says where to look (Will it run?, Help and feedback). A Linux version (no compatdata): it says
  so, and points to Steam's Verify integrity of game files. The library's tile says "Didn't start". 50 languages,
  no "Proton" or "Wine" in the texts ("the Windows runtime")
- [x] Tried: `tools/tests/test_steam_doctor.py` (6: the ladder, Undo, GE-Proton, the user's own tool, a Linux
  version); end to end in a container: a fake Steam game closing after 5 s noted by the service, Sloth Center opened
  as the notification's button opens it, Try a fix written into Steam's files
- [x] On the HP (2026-11-16): two games said "didn't start" though they were played. Fixed: Steam's shader
  preparation (fossilize_replay under the same reaper and AppId) is not counted as the game; a quick close counts only
  if the game does not come back within 90 s (a launcher handing over, a restart); a later run of 2 minutes or more
  without a fix of ours forgets the game (the old marks go by themselves, or with "It was me who closed it")
- Not done: reading Proton's log to pick the fix (it is only written with PROTON_LOG=1, which slows games)
- [x] On the HP: a game that really doesn't start (or one made to: e.g. a wrong launch option), the notification,
  Try a fix with Steam open (it closes and the game starts again), Undo

### Steam games and the shared knowledge (2026-11-25, test branch)
- [x] What's wrong with the game? tries the shared knowledge's setting first (`steam_doctor` step "shared"): other
  Sloth OS machines' reports for the game, then ProtonDB's summary (knowledge.json, `umu-<appid>`), for this GPU
  vendor first. Given to Steam as it can take it: the profile and the allowed switches in the launch options, a
  GE-Proton line as the newest installed GE-Proton (none installed: the step is skipped); components (winetricks
  verbs) cannot be given to a Steam game and are left out. Nothing beyond Steam's default: skipped. A later fix
  that is the same as the shared setting is not tried again. Text: "the setting that made this game start on other
  computers" (50 languages)
- [x] Reporting back, with its own yes: Sloth Center → Games → "Share what fixed a game" (off by default; 2 texts,
  50 languages). The Windows programs' switch is not enough, because a Steam game is known by its public Steam
  number (`knowledge.steam_key`), which can be traced back, unlike the promise for Windows programs ("the name
  cannot be recovered"). Its reports wait in their own queue (`community-games-queue.jsonl`), turning it off
  deletes them, `sloth-exe --maintenance` sends each queue only while its switch is on. Reported: a fix the
  knowledge can describe (the shared setting, without fsync, WineD3D with Steam's own Proton, GE-Proton), when the
  game then runs 2 minutes (worked) or closes at once (failed); Proton Experimental and Proton 9 are not
  (no word for them). The shared parts moved to `sloth_common/knowledge.py` (GPU vendor, machine ID, queue,
  allowed switches; sloth-exe's community.py uses them). services/knowledge/README.md says what a Steam report holds
- [x] Made clear in one place (the user, 2026-11-25: the Welcome question looked unnecessary next to the Steam switch).
  Sloth Welcome's sharing step: one question for both ("Help games and programs start on the first try for
  everyone"), and under "Yes" two ticks, both ticked: "Windows programs and games not from Steam" (only a
  fingerprint) and "Steam games" (the public Steam number); a yes needs one of them. Sloth Center: one card with both
  switches (SharingCard.qml, `winprograms.sharing` / `gamesSharing`), the same on the Windows programs and the Games
  page. A yes from before keeps Steam games off until the user turns it on. The ambiguous "Windows program or game"
  and the Games page's own card are gone (5 + 5 texts, 50 languages; checked in the image: the QML compiles, the
  Welcome choices save as they should)
- [x] Found on the way: Undo gave old-style options back as "%command% -skipintro" instead of "-skipintro"; now exactly
  as they were when nothing else changed. A saved state from before the new step is counted one step on
- [x] Tests: `tools/tests/test_steam_doctor.py` (13: the knowledge first, a repeated fix skipped, Sloth machines before
  ProtonDB, GE only when installed, the reports only with the games switch, the old state)
- [x] On the HP: a Steam game with a ProtonDB setting that does not start (or made not to): "Try a fix" puts the
  shared setting in its launch options first; with "Share what fixed a game" on, the report goes out
  (`journalctl --user -u sloth-windows-prepare`: "Reports sent")

### The game library (2026-11-16, test branch, not pushed yet)
- [x] Sloth Center → Games starts with every game as a cover (2:3), a Play button and a click to start; under it the
  name, the store and "Will it run?". The gear (Steam and Windows games) opens the settings they had before as
  cards (FPS, performance mode, upscaling, moving to another drive), now in a dialog; Game mode, Will it run? and
  Game saves follow under the library (`sloth_common/game_library.py`, games.py, GamesPage.qml)
- [x] The games: Steam's (as before), the Windows games (as before; started through Windows programs), Heroic's Epic,
  GOG and Amazon games (Epic: legendary's installed.json and metadata, verified in Heroic's source; GOG and Amazon:
  their installed.json read leniently, the name from the install folder if needed), and the Flatpak apps in the
  "Game" category (launchers and tools left out)
- [x] Covers: Steam's library cache in both layouts (the old flat <appid>_library_600x900.jpg, and since 2026 a folder
  per game with hashed names: "library_600x900" first, then the portrait image there); otherwise Steam's image
  server (two addresses) into ~/.cache/sloth-os/covers, in the background, once; Epic's tall box art; a recognized
  Windows game with a Steam id (umu-<number>) gets Steam's cover; the rest show their icon and name
- [x] Starting: steam://rungameid/<id>, heroic://launch?appName=…&runner=… (Heroic's protocol.ts), flatpak run
- [x] Tried in a container with the real Sloth Center: Steam games with a local cover in the new layout and without
  one (downloaded), an Epic and a GOG game from Heroic's files, the settings dialog; `tools/tests/test_game_library.py`
  (6), 50 languages
- [x] On the HP: real Steam and Heroic libraries; Play starts a Steam game, a Heroic game and a Windows game; a Flatpak
  game (e.g. SuperTuxKart) shows with its icon; GOG and Amazon names (their files were not seen for real)

### Game mode (2026-11-16, test branch, not pushed yet)
- [x] `sloth-game-mode.service` (user, `/usr/libexec/sloth-os/game-mode`, `sloth_common/game_mode.py`): every 4 s it
  looks at the user's own processes; a game is a Steam game (Steam's reaper with "SteamLaunch AppId=<n>", the
  Flatpak Steam's too) or a recognized Windows game (umu's GAMEID, not "umu-default": the .exe handler, Heroic,
  Lutris); an ordinary Windows program does not count. While one runs: GameMode serves it even without the
  per-game setting (RegisterGameByPID), notifications wait (org.freedesktop.Notifications.Inhibit, KDE), plugged
  in the "performance" power mode is held (tuned-ppd's HoldProfile: only performance or power-saver can be held,
  no password for the active user, released by itself if we go away; never on battery). 12 s after the last game
  everything goes back
- [x] Background work waits: `ExecCondition=game-mode playing` on rpm-ostreed-automatic and flatpak-system-update
  (they run next time), and on flatpak-user-update, sloth-game-saves, sloth-windows-prepare and
  sloth-github-bundle-update (noted, they run right after the game). Any fault in the check lets the job run (exit
  0), so game mode can never stop updates. "Back up now" in Sloth Center is not affected
- [x] Sloth Center → Games → Game mode: a switch (on by default), what it does, "Game mode is on now: <game>".
  50 languages
- [x] Tried: `tools/tests/test_game_mode.py` (11); end to end in a container with a real gamemoded and a fake game:
  found, GameMode serving it (QueryStatus 2), a backup waiting, then everything back and the backup running. Found
  and fixed on the way: a crash in the check would have stopped the jobs; no system bus made the service stop; the
  state now comes first, before the slower calls
- [x] On the HP: a Steam game: Do Not Disturb (a test notification stays in the history), the power mode in the
  quick settings shows best performance plugged in and not on battery, everything back after quitting; a Windows
  game from Windows programs the same; Notepad++ or another program: nothing

### Ideas for the next ISO (listed 2026-11-16; nothing chosen yet)
Fedora 45 waits: umu-launcher (the heart of Windows programs) has no Fedora 45 package yet (1.4.4: fc43, fc44 only;
checked 2026-11-16). Until then the test branch stays on Fedora 44. Sizes: small ≈ a day, medium ≈ a few days,
large ≈ a week or more. "(listed)" = already in this plan further down.
- Games:
  1. [x] **Game mode** (medium, listed: "an optional gaming mode"): while a game runs, Do Not Disturb and the best
     performance by themselves, updates and backups wait; all back afterwards. Done 2026-11-16, see "Game mode"
     below
  2. [x] **One library for every game** (medium–large, new): Steam, Heroic, GOG and Windows games in one place with
     their covers and a Play button. Done 2026-11-16, see "The game library" below
  3. [x] **What's wrong with the game?** (large, listed: "when a game fails or crashes…"): a readable summary, and
     the system tries fixes by itself (Windows programs have it, Steam games not yet). Done 2026-11-16 for Steam games,
     see "What's wrong with the game?" below
  4. **TV mode** (medium, new): a controller-first, big-screen session chosen at sign-in, like a console (Steam Big
     Picture full screen). PROTOTYPE 2026-11-16 (test branch, not pushed): "Sloth OS TV mode" on the sign-in screen
     (`/usr/share/wayland-sessions/sloth-tv.desktop`, `/usr/libexec/sloth-os/tv-session`): gamescope (Fedora's) with
     the Flatpak Steam's big-screen interface (-gamepadui); without Steam or when gamescope fails at once, the
     normal Plasma desktop starts instead (tried in a container: without Steam, Plasma). Found first: the Steam
     Deck's Game Mode interface is Steam itself; the session glue exists as ChimeraOS's gamescope-session (MIT, not
     Bazzite) with "Switch to desktop" calling an OS hook (/usr/lib/os-session-select); nobody reported the Flatpak
     Steam in such a session (ChimeraOS gamescope-session-steam issue #5, unanswered)
     - [x] Leaving Steam (power menu → Exit Steam) starts the normal desktop in the same session, without signing in
       again (the simple "Switch to desktop"); automatic sign-in stays on Plasma (sloth-helper: Session=plasma.desktop)
     - [x] On the HP: choose "Sloth OS TV mode" at sign-in: Steam fills the screen, a controller works, a game starts
       and plays; Exit Steam brings the desktop. Also see what Steam's own "Exit Big Picture", Sleep and Shut Down do
       there (unknown with the Flatpak Steam)
     - [x] On the HP (2026-11-18), TV mode at sign-in: Switch to Desktop works; Shut Down and Restart left Steam
       halfway (its screen stayed, Ctrl+Alt+F1 showed its menu): Steam, as on SteamOS, only writes the file named in
       STEAMOS_STEAM_SHUTDOWN_SENTINEL / STEAMOS_STEAM_REBOOT_SENTINEL and exits, and the session powers off or
       restarts (ChimeraOS's gamescope-session-plus and sessions.d/steam, DroidDeck PR #629). tv-session now sets
       them (in $XDG_RUNTIME_DIR/sloth-tv, shared with the sandbox) and runs `systemctl poweroff` / `reboot` after
       Steam; refused (polkit), the desktop starts. Sleep froze the HP (only a hard reset helped): cause not known yet
       - [x] On the HP: Shut Down and Restart from TV mode's power menu; Sleep (with the logs) (OK 2026-11-18)
     - [x] Desktop Big Picture (Sloth Center's button, steam://open/bigpicture), on the HP 2026-11-18: Suspend left a
       screen with only the mouse (Alt opened the window menu), then Big Picture stuck at its loading screen; Shut
       Down / Restart did nothing until Steam was killed from a text console; Exit Big Picture and Exit Steam worked
     - [x] So Sloth Center's TV mode button (Games) now starts the same TV mode over the desktop (the user's choice,
       2026-11-18; on the HP the games that are not Steam's showed from the sign-in screen but not from the button):
       `tv-session --on-desktop` closes the desktop's Steam, runs gamescope as a full-screen window at the main
       screen's size (kscreen-doctor's JSON; a window is 1280 x 720 otherwise), with the same Steam, games and power
       menu; leaving it closes only the window (open programs stay) and the desktop's Steam comes back in the tray.
       One TV mode at a time (flock). Signing out into the TV session instead was dropped: whether Plasma Login
       Manager re-reads a one-time Relogin is not documented. Tried with stand-ins for flatpak, gamescope,
       kscreen-doctor and systemctl: both ways in, twice at once, Restart / Shut Down, the lock free afterwards
       - [x] On the HP: the button: TV mode on the whole screen with the games that are not Steam's; Switch to Desktop
         back to the open desktop; the desktop's Steam back in the tray
     - [x] TV mode only from the desktop (the user's choice, 2026-11-18): "Sloth OS TV mode" is off the sign-in screen
       (sloth-tv.desktop removed; tv-session's session way stays for later). It starts from the Start menu's "TV mode"
       (org.slothos.tv-mode.desktop, now `tv-session --on-desktop`), Sloth Center → Games, and a button next to the
       power buttons in our own menus (the Mac-like system menu, the quick settings; shown only with Steam installed;
       "TV mode" in their 50 languages from Sloth Center's translations). KDE's Start menu's power row is a fixed list
       (Kickoff, Kicker): no button there without forking it. Without Steam, the Start menu entry opens Sloth Center's
       Games page. Sloth Center's TV mode text rewritten in 49 languages. Both menus' QML load in the image
     - [x] Sleep in TV mode (2026-11-18): Steam's systemmanager log shows "Issuing Suspend Command" and nothing after,
       and nothing reached our steamos-manager stand-in: Steam asks logind (SteamOS issue #2619), which the Flatpak
       can't reach (Flathub's finish-args have no org.freedesktop.login1), so Steam went dark and waited for ever.
       TV mode's Steam now gets --system-talk-name=org.freedesktop.login1 (polkit still decides)
       - [x] On the HP: Sleep from TV mode: the computer sleeps, wakes with the power button, Steam comes back (OK 2026-11-18)
     - [x] On the HP (2026-11-18): the Start menu's TV mode starts; the system menu's and the quick settings' button did
       not: tv-session's log said "gamescope ended (exit code 141)" at once, SIGPIPE. Plasmashell's command runner
       reads the output through a pipe and closes it when the command returns (setsid -f returns at once); gamescope's
       first line then killed it. tv-session --on-desktop now sends its output to the journal (logger -t
       sloth-tv-output) whoever started it (reproduced in the image with a closed pipe: 141 before, 0 after), and the
       buttons start it through the Start menu entry like the Start menu: `kstart --application org.slothos.tv-mode`
       - [x] On the HP: the TV mode button in the Mac-like system menu and in the ChromeOS-like quick settings (OK 2026-11-18)
     - [x] On the HP (2026-11-16): TV mode works from the sign-in screen and Exit Steam brings the desktop ("works
       great, I like it a lot"), but Steam's power menu → Switch to Desktop froze: Steam calls steamos-session-select
       (made for SteamOS), missing in the Flatpak. Now ours (/usr/libexec/sloth-os/tv-shim, first on the Flatpak's PATH,
       the host's /usr seen read-only under /run/host) closes Steam, and the desktop starts as after Exit Steam
     - [x] On the HP again (2026-11-16): "Switching to desktop…" for ever: our shim was called, but Steam did not take
       `steam -shutdown` while it waited for the shim. Now the shim only leaves a note ($XDG_RUNTIME_DIR/sloth-tv, shared
       with the sandbox: --filesystem=xdg-run/sloth-tv:create) and returns; tv-session gives Steam 10 s, then closes it
       from outside, and the desktop starts. Tried in a container with a stuck fake Steam: the desktop after 14 s
     - [x] Still "Switching to desktop…" on the HP: our script logged nothing (the shim was never called), and Steam's
       console-linux.txt said org.freedesktop.DBus.Error.ServiceUnknown at each press: newer Steam asks steamos-manager
       over D-Bus. Now /usr/libexec/sloth-os/tv-steamos-manager stands in during the TV session: the session bus name
       com.steampowered.SteamOSManager1, /com/steampowered/SteamOSManager1, SessionManagement1 with
       SwitchToDesktopMode() and SwitchToGameMode() (as polaris' steamos_session.h checks the real one); it leaves the
       same note, and tv-session closes Steam. The Flatpak gets --talk-name for it. Tried with a real D-Bus call
     - [x] Still waiting on the HP with the stand-in: Steam's log had no ServiceUnknown any more (it found the service), but
       no note came: Steam asks something else first. The interface also has a DefaultLoginMode property (framemate's
       steamos.rs reads it): added (a string, "game"; set to "desktop" counts as asking for the desktop), and every
       message Steam sends to the service is logged to ~/.cache/sloth-os/tv-dbus.log (busctl monitor), to see it
     - [x] On the HP: Switch to Desktop brings the desktop (2026-11-16: "it's fixed!"). The real cause: the service's
       own log showed Steam never called it, nor the shim. Steam asks for the desktop only when it runs as on SteamOS
       (-steamos3, as gamescope-session setups start it); without it the button did nothing. Now -steamos3 -gamepadui
     - [x] The sign-in screen tells the sessions apart: "🎮 Sloth OS TV mode" and "🖥️ Sloth OS desktop" in place of
       "Plasma" (files/scripts/session-names.sh rewrites only the Name lines of KDE's plasma.desktop during the build;
       the file name stays, automatic sign-in asks for it). The greeter's layout is compiled into plasma-login-greeter,
       so a bigger chooser or an icon between the name and the password would mean rebuilding it: not done (risky)
     - [x] Steam's start-up video: ours instead of Valve's SteamOS logo (-steamos3 plays it): the Sloth OS logo breaks
       into points of light that fly into a controller (tools/make_tv_intro.py, /usr/share/sloth-os/tv/startup.webm).
       tv-session puts it in Steam's config/uioverrides/movies/deck_startup.webm, never over a video put there by hand
       (replaced on 2026-11-17, see below)
     - [x] The desktop's loading screen after sign-in (KSplash, Splash.qml) in the same style: "Sloth OS" sprayed on
       like graffiti (Rubik Spray Paint, OFL; only the rendered picture is in the image) turns into the logo, which then
       pulses until the desktop is ready (tools/make_splash_intro.py, images/intro.webp; offscreen render checked)
     - [x] On the HP (2026-11-16): TV mode still played Valve's SteamOS start-up video, not ours (newer Steam picks
       the start-up movie in Settings → Customization → Startup Movie; a deck_startup.webm alone may no longer win).
       The loading screen was too small and plain
     - [x] The start-up video picked in Steam's settings (2026-11-17): on the HP, Customization → Startup Movie was at
       Default, which is Valve's video; a file in the folder alone is not played. /usr/libexec/sloth-os/tv-startup-movie
       (run by tv-session before Steam starts) puts ours there as sloth-os-startup.webm and, once, while Steam is at
       Default, points config.vdf's StartupMovie (MovieID "0", LocalPath) at it; a video the user picked stays. The
       format follows DroidDeck's code (no Valve documentation). Also re-encoded as VP8 + Vorbis (steam-for-linux#11655)
       - [x] On the HP (2026-11-17): after the script, Customization showed nothing picked; picked by hand once, it
         plays well, and Steam wrote the same StartupMovie values as the script (cause not looked into further)
     - [x] The loading screen redone (2026-11-16, the user's design): 1920 x 1080 (1:1 on a 1080p screen), the logo
       faint and bigger in the background, "Sloth OS" written on the wall as a tag in silver, stroke by stroke along
       the letters' skeleton (Sedgwick Ave Display, OFL), mist at the nozzle, drips; the tag fades and the logo comes
       forward, shrinking to its place; then Splash.qml's pulse. A preview video: tools/make_splash_intro.py with a
       folder. (A chrome throw-up with popping letters was tried first and dropped)
     - [x] The loading screen simpler (2026-11-18, the user found the tag too busy): a point of silver light runs once
       around the middle, clockwise from the top, and the logo appears behind it like under a clock hand; the ring of
       light fades and the logo stays, then Splash.qml's pulse (tools/make_splash_intro.py, numpy + Pillow only,
       2.2 s, 211 KB; the same file made on Windows and in Fedora). TV mode's start-up video stays as it is
     - [x] On the HP: the new loading screen after signing in
     - [x] On the HP (2026-11-17): our start-up video plays in TV mode (after the fix for a pick pointing at a gone
       file, af963bed); a small jump in its middle where it gets too big (the user: maybe the HP's playback)
     - [x] The games that are not Steam's in TV mode (2026-11-17, the user's idea): Heroic's (Epic, GOG, Amazon),
       the Flatpak games and the Windows games (game_library.other_games) go into Steam's list as non-Steam games
       while TV mode runs (tv-shortcuts add/remove: every account's shortcuts.vdf, binary VDF writer in
       apps/steam.py, cover and icon in its grid folder; the user's own non-Steam games stay). Steam starts our
       launcher (tv-shim/sloth-tv-launch, inside the sandbox), which hands the game's id to tv-launch outside it
       (flatpak-spawn --host; only TV mode's Steam gets org.freedesktop.Flatpak) with the screen's address; tv-launch
       stays until the game ends (Heroic's games: until nothing runs from their folder; Heroic starts with --no-gui,
       as its own "Add to Steam" does). Whether a game is a game: the store it comes from, freedesktop's
       Categories=Game for Flatpak apps (Flathub's checked data), umu-database for Windows programs (no online lookup
       of what is installed). Tests: tools/tests/test_tv_shortcuts.py (8)
     - [x] On the HP, with 2-3 games from Discover: they show in TV mode with their picture, start on TV mode's
       screen, the controller and Steam's overlay work, Steam counts them as running and comes back when they end;
       the desktop's Steam does not show them afterwards
     - [x] The session's name in 50 languages (tools/gen_desktop_entries.py writes sloth-tv.desktop now); Games → TV
       mode explains it, with "Open it on the whole screen now" (Steam's Big Picture on the desktop:
       steam://open/bigpicture), and a "TV mode" Start menu entry does the same (org.slothos.tv-mode.desktop)
     - [x] Then, if it works: straight into the TV session from the desktop, sleep / power off from Steam's menu,
       parental controls in TV mode (the warning banners are Plasma's), the TV's resolution / HDR / HDMI sound, NVIDIA
- Old computers (after BIOS mode):
  5. **Next to Windows 7 on old BIOS machines** (large, new): old laptops often have Windows 7 on an MBR disk; in BIOS
     mode only a whole disk can be installed now
     Surveyed 2026-11-19, parked (the user's decision) until a Windows 7 test machine is at hand (e.g. the VAIO with a
     Windows 7 installer or its recovery): probe()/partition_beside() take only UEFI + GPT now; on an MBR disk
     Windows 7 uses 2 (sometimes 3) primary partitions and Sloth OS needs 3 (EFI, system, the work partition; /boot
     too with encryption), so an extended partition with logical ones; the boot menu's Windows entry would be GRUB's
     `ntldr /bootmgr` from the System Reserved (or C:) partition instead of the EFI chainload; finish_partitions'
     joining of the work partition would have to handle logical partitions. The partitioning can be tested on disk
     images with made-up Windows partitions, but not that Windows really starts again: never shipped without that
  6. ~~**A lighter mode on weak computers**~~ DONE 2026-11-17 (test branch): with about 4 GB of memory or less, at
     most 2 processor threads, or no graphics driver that can draw (no /dev/dri/renderD*), the first sign-in turns on
     "Lighter desktop" by itself, once, with a notification (sloth-light-mode.service, sloth_center/light_mode_auto.py):
     animations off (kdeglobals [KDE] AnimationDurationFactor=0), KWin's blur off (kwinrc [Plugins] blurEnabled=false),
     Baloo indexes names only (balooctl6 config set contentIndexing no). The keys checked in the image's own files
     (kwin.kcfg, baloosettings.kcfg) and KWin's source (the built-in effect "blur"). Sloth Center → Appearance →
     "Lighter desktop" switches it, with the reason shown; turning it off puts the earlier values back (a key that
     was not there is deleted). Tried: tools/tests/test_light_mode.py with the real kwriteconfig6 / balooctl6 in the
     image (on, off, twice on, the automatic once only and never over the user's choice), the switch in an
     offscreen Sloth Center (screenshot, the files read back)
     - [x] On a weak machine (the VAIO, or a VM with 4 GB): the notification at the first sign-in, menus open without
       animation at once (KWin takes AnimationDurationFactor through --notify without signing out?), no blur behind
       the Start menu; the switch off brings them back
       (the VAIO, 2026-11-18: turned on, "much faster"; the switch: Appearance → Lighter desktop)
- For people coming from Windows:
  7. ~~**"I can't open this file" helper**~~ DONE 2026-11-17 (test branch): nothing is preinstalled, so on a new
     install a photo, a PDF, a Word document or a video had no app at all (checked in the image: only Ark, for zip
     and 7z). org.slothos.open.desktop (NoDisplay) is registered for 62 types; `sloth-open <file>`
     (sloth_center/open_helper.py) hands the file at once to any app that supports exactly that type (GIO's
     "recommended" apps: a .docx is a zip underneath and Ark must not get it), otherwise a small window names the
     app (Word/Excel/PowerPoint → LibreOffice, PDF → Okular, photos → Gwenview, video and music → VLC, .psd →
     GIMP, e-books → Foliate…) and "Install X and open the file" installs it from Flathub with Sloth Welcome's
     installer (progress bar) and opens the file in it; an unknown type offers Discover's search
     (plasma-discover --mime). Tried in the image: a PDF with a fake viewer opens there with no window; the .docx
     window, the unknown type's window, and a stand-in installer whose "installed" Writer then opened the file
     (screenshots); tools/tests/test_open_helper.py. 20 texts in 49 languages
     - [x] On the HP (2026-11-18): the .docx works; a .jpg opened in Chrome (a web browser lists photos too, and
       the helper handed it on as "an app that opens it"). Now web browsers don't count unless the user chose one
       for the type (their mimeapps.list), and /etc/xdg/kde-mimeapps.list (written by tools/gen_desktop_entries.py)
       makes the suggested app (when installed) and then the helper KDE's default for these types. Tried in the image
       with kde-open and a fake Chrome: the helper opens, an installed Gwenview opens at once, the user's own pick of
       Chrome stays. The child account's password: still to see
     - [x] On the HP (2026-11-18): the .jpg now goes to the helper, which offers Gwenview; but the install "failed"
       after "The connection dropped, trying again…": Sloth Welcome's installer only installed apps of its own catalog
       (catalog.find_app), and Gwenview, Okular, Foliate, qBittorrent and KWrite are not in it, so nothing ran and
       it was retried as a network error. Installer.start now takes extra_apps (the helper gives its app), and an id
       it doesn't know fails at once. Tried in the image with a stand-in transaction (Gwenview goes in, an unknown id
       fails without retries, VLC from the catalog as before)
     - [x] On the HP: a .jpg → Gwenview installs and the photo opens; then the next .jpg opens straight in Gwenview
     - [x] Found in the HP's log (2026-11-18): the sign-in screen's own user (plasmalogin) had umu's Steam runtime in
       its home: our global user units ran for it too. All sloth-* user units now have ConditionUser=!@system
       (checked in the image: false for root and plasmalogin, true for uid 1000), and tmpfiles.d/
       sloth-plasmalogin-cleanup.conf removes what was downloaded there (tried with systemd-tmpfiles --remove)
  8. ~~**Moving over from another Linux**~~ DONE 2026-11-18 (test branch): the "Bring your files over" step (Sloth
     Welcome, and Sloth Center → Disks) also finds another Linux on the computer (sloth_common/windows_import.py):
     an ext4, btrfs or xfs partition that is not this system's own (lsblk's mount points; one the user mounted under
     /run/media counts), another Linux's encrypted disk said to be locked. Read-only, a btrfs at its top
     (subvolid=5; allowed by the image's udisks), so the layouts are all found: Ubuntu's ext4, Fedora's root/home
     subvolumes, Ubuntu's @/@home, openSUSE's @/home, a separate /home, Fedora Atomic's ostree. Each account's
     folders by its own user-dirs.dirs ("Asztal", "Dokumentumok"…); the bookmarks of the Linux browsers, also their
     Flatpak and Snap copies; the apps from its Flatpaks (by id) and its Start menu entries (system, Snap, the
     user's own); its Steam libraries (native, Flatpak, Snap, and those its libraryfolders.vdf names) with each
     game's Proton environment (compatdata: a Windows game's saves are in it), and Proton forced here only for the
     games that had it there. A name already taken gets "(Linux)". The step's texts say "your other Linux" (linux.*,
     11 texts in 50 languages; the Disks card's 2 in 49). Tried: tools/tests/test_linux_import.py (16: the layouts,
     the partitions from a made-up lsblk, the bookmarks, the games, the copying), real btrfs and ext4 images mounted
     read-only in the image, and the wizard's step itself offscreen on that btrfs (screenshots: the step, then
     "Done: 3 files…, 1 Steam game"). A bug found that way and fixed: only the first chosen folder used its
     localised name
     - [ ] On real hardware: a computer with another Linux next to Sloth OS (or a second disk with one) (no such machine at hand yet, 2026-11-18)
  9. ~~**Sending files to a phone or another computer on the home network**~~ small version DONE 2026-11-18 (test
     branch): LocalSend (org.localsend.localsend_app, Flathub, Apache-2.0; checked on Flathub's API) in Sloth
     Welcome's catalog, Chat, after KDE Connect, with its icon (Flathub's 128 px) and its description in 50
     languages ("Files to your phone or another computer at home, without a cable"); the moving-over step knows it
     too. No firewall change needed: the default zone (FedoraWorkstation, checked in the image) leaves 1025-65535
     open, and LocalSend uses 53317. Tried: every catalog app has its icon and English text (59), the Chat page
     offscreen (screenshot). The large version (our own consent-based sharing) stays listed
     - [x] On the HP: install LocalSend from Welcome, send a photo to a phone with LocalSend and back (OK 2026-11-18)
- Safety and help:
  10. ~~**A restore point**~~ DONE 2026-11-19 (test branch): before a bigger change Sloth OS keeps the system
      version and the settings (the user's choice: on the Updates page, and before a layout change too). A point =
      the booted ostree deployment pinned (a version the user kept stays kept) + a snapshot of the home folders
      (home-snapshots take --now) that the hourly pruning keeps (snapshots.protected()); 30 days, at most 5
      (/usr/libexec/sloth-os/restore-points, list in /var/lib/sloth-os/restore-points.json; through
      sloth-helper-backup, without a password, like "Back up now"). Made by itself before an NVIDIA edition switch
      (drivers.py and nvidia-auto), a kernel parameter or a system package (advanced.py), loading a settings file and a
      taskbar layout change (restore_points.before_change: in the background, then the change), and by hand. Going
      back (Updates → Restore points, restore_ui.py): an earlier system version as the default (sloth-helper-versions
      set-default, with the password), and the settings (~/.config and KDE's data in ~/.local/share) at the next
      sign-in before Plasma starts (sloth-restore-settings.service, Before kwin/plasmashell/ksplash), the ones in use
      put aside first (~/.local/share/sloth-os/before-restore, the newest 2), files never touched. 25 texts in 49
      languages. Tried: tools/tests/test_restore_points.py (11: pinning, one point per minute, 5 / 30 days, a kept
      version and a shared one stay, the hourly pruning keeps them, the settings back with the current ones aside, a
      failed copy undone), test_snapshots.py on real Btrfs (the point's snapshot kept by pruning, its settings back by
      reflink, a later file untouched), the Updates page offscreen with two points (screenshot)
      - [x] On the HP: change the taskbar layout (a point appears), change it again, Updates → Restore points → Go back
            to the first, restart: the earlier layout is back, files untouched
  11. ~~**A diagnostic bundle for Feedback**~~ DONE 2026-11-18 (test branch): Sloth Center → Feedback's "Attach
      computer information and log" now sends sloth_center/diagnostics.py's bundle: "Save log"'s summary and journal
      plus the computer (processor, memory, graphics), the errors of this start and the end of the previous start
      (what a freeze needs; the TV mode's sleep was found that way by hand), with personal details replaced by
      placeholders: <user> (accounts, also in home paths), <name> (full names), <computer> (the host name, unless a
      common one like "sloth"), <network> (saved connections' names), <mac>, <ip> (not 127.0.0.1/0.0.0.0/::1),
      <email> (not systemd's unit@instance.service), <serial> (serial numbers, WWN, machine and boot ids). Kept:
      times, versions (also four-part ones like a kernel's), C++ names that look like IPv6 (Bad::Add), Sloth OS's
      own names (sloth-tv-session stays when the user is "sloth"). "Show what is sent" opens the exact text, and
      sending sends that text (not collected again). 5 texts in 49 languages (the old "It may contain your user
      name…" sentence replaced). Tried: tools/tests/test_diagnostics.py (8: journal-like lines, the placeholders,
      what stays, sending the text shown, nothing collected without the box), the page offscreen in the image with
      a made-up account (screenshot; everything personal hidden). The whole test suite in the image: the same 9
      failures before and after (test_apps, test_snapshots, test_steam_move: the container, not these changes)
      - [x] On the HP: Feedback → Show what is sent: the real journal, nothing personal left in it (OK 2026-11-18)
  12. **File backup → "Find deleted files…"** did not work in the VM (medium, listed)
- Small:
  13. ~~**Sloth Center in one window only**~~ DONE 2026-11-17 (see "One settings app"): opening it again brings the
      open window forward
- Suggested first: 13, 1 and 7; for old computers 5 and 6

### Next: release 1.6 (status on 2026-11-14 evening)
The test branch (test/chunked-oci) is 17 commits past v1.5: the parental controls fixes found in the VM, and the
new Sloth Center (the sidebar in groups, the search, More settings in the sidebar, the Wi-Fi page, the Apps page,
System status with the check-up, Help and feedback). It goes out as **1.6** (new features, not a fix release).
- [x] On the HP, on the test branch's latest build (2026-11-15): the sidebar and the search; the Wi-Fi page with
  real Wi-Fi; Apps → Remove (with and without the data). Drivers and hardware → Bluetooth: no Back button needed,
  Wi-Fi and Bluetooth have rows of their own in the sidebar
- [x] Dolphin no longer offers the system partition under Devices (udev, 90-sloth-udisks.rules): it showed ostree's
  own folders, and its Properties said 657 GB on a 119 GB disk (13 hourly home snapshots and ostree's hard links
  counted as full copies). Tried in the VM
- [x] Released 2026-11-15 (the installer tried three times in the VM after a fix: the last mount now waits for the
  partition's device). Then the release: SLOTH_VERSION 1.6 in `files/scripts/branding.sh`, test branch into main, ISO, and everywhere
  as usual (SourceForge, torrent, website "New in 1.6", README, tag, GitHub release)

### Sloth Center, the next steps of the one settings app (planned 2026-11-14, in this order)
- [x] 1. A search at the top of the sidebar (Ctrl+F), for both lists: Sloth Center's pages first (by their name,
  then by the short texts on them: titles, labels, buttons, in English and in the user's language; search.py, no
  keyword lists to translate), then KDE's pages under their topics. "wifi" finds "Wi-Fi", "nightlight" "Night
  Light". Tried in the VM: password, wifi, mouse, printer each gave a short, fitting list (with the long explanations
  too, "wifi" found eight pages: they are left out); a result opens on the right and stays lit.
  `tools/tests/test_search.py`
- [x] 2. A Wi-Fi page of our own instead of KDE's network window (WifiPage.qml, network.py): Wi-Fi on and off, the
  networks around (connected, saved, secured, open; the strongest access point of each name), connect with a
  password, disconnect, forget, the wired connection; More settings opens KDE's window (VPN, fixed address, company
  networks). A new network's password goes to NetworkManager over D-Bus, not on a command line; a wrong one is
  said on the page (NetworkManager asking for it again counts as wrong) and the network is not kept, so KDE's own
  password window does not pop up. Tried in the VM with two virtual access points (mac80211_hwsim and hostapd, a
  WPA2 and an open one): a wrong password, the right one, disconnect, connect again without the password, forget,
  the open network, Wi-Fi off and on. `tools/tests/test_network.py`
- [x] 3. A shorter sidebar (two rows and a button fewer): System status has the check-up now (its summary at the
  top with Check again and Save log, its points in one card, the network and the storage once); Help and feedback is
  one row: the help page with Open guide and Feedback at its top (the form keeps that row lit). Tried in the VM.
  Found on the way: mcelog failed at every start in a VM on a newer AMD processor ("CPU is unsupported"), so System
  status warned about it; it no longer starts in a virtual machine (a drop-in), on real AMD hardware edac_mce_amd
  keeps it off already
- [x] 4. A new Apps page (AppsPage.qml, installed_apps.py): every installed app (Flatpaks, for everyone and for the
  account; libflatpak, as Sloth Welcome installs) with its icon, name in the user's language, version and size, a
  search, Open and Remove (with "Also delete its settings and saved data": ~/.var/app/<ID>, only for a real app
  ID); Get more apps opens Sloth Welcome. The old Programs row is called Windows programs now. Tried: the list on
  the development machine (32 apps, read only), the empty page in the VM. `tools/tests/test_installed_apps.py`
- [x] On the HP: Remove an app (an app for everyone asks for the password where polkit wants it), with and without
  its data

### More settings as a list in the sidebar (2026-11-14, test branch)
- [x] After the HP test: the grouped sidebar was good, but More settings (topic tiles, then a topic's icons) was still
  crowded and took a click more than the rest. Now a click on More settings turns the sidebar into its list: Back at
  the top, a search, then every KDE settings page under KDE's own topic titles (Input & Output, Connected Devices,
  Appearance & Style…) and Sloth OS's advanced pages last, the same rows and titles as the everyday list. A row opens
  its page on the right like Display or Sound; Back returns to the everyday list at its top. The page on the right
  is only a short introduction now. `systemsettings <page>` opens the page with the list on the left. Tried in the
  VM: opening Keyboard and Fonts, the search ("font"), the narrowed sidebar, Back
- [x] On the HP: the same, and a KDE page reached from a Sloth Center button (Drivers and hardware → Bluetooth) still
  has its Back button

### Parental controls tried end to end in a VM (2026-11-14, test branch, image of cdee1d4)
- [x] A child account with a 16-minute daily limit, signed in on the real sign-in screen: the 15-, 10-, 5- and
  1-minute banners came on time above a full-screen window and went after 10 seconds; "Time's up", then signed out a
  minute later; signing in again was refused. The web filter: an adult site's name has no answer for the child
  (direct DNS), the parent gets it
- [x] Fixed: "Ask for more time" never reached a parent. malcontent's extension agent asks polkit with user
  interaction only when the child's call allows interactive authorization (busctl's call did not carry it there), and
  the request waits for the answer on the bus. Now it is a call through GIO with that flag, in a process of its own
  (the next banner no longer ends it) that waits for the ExtensionResponse signal; tried in the VM: the parent's
  password window ("Anna has requested … 30 minutes"), then the "You got more time" banner
- [x] Fixed: programs that are not Flatpaks (anything run from Konsole, too) looked names up through
  systemd-resolved's socket, past the web filter. family-web now denies a child that socket (an ACL entry), so glibc
  falls back to the filtered port 53; a drop-in of systemd-resolved sets it again whenever the socket is made anew.
  Tried in the VM, plus three checks in `tools/tests/family_web_test.sh` (16 OK)
- [x] Fixed: under pam_exec the screen time check's log line went to the sign-in screen as a message too; it goes to
  the journal now
- [x] Known: the sign-in screen (plasma-login-manager 6.8) shows only "Login Failed" when a child is refused: our
  reason arrives as an information message and the greeter overwrites it with "Login Failed" (its Main.qml). Needs a
  change upstream (or our own greeter theme).
  Done 2026-11-25 (the user: say what is going on): the refusal now says why, "Your allowed hours haven't started
  yet." / "Your allowed hours are over for today." / "You've used up today's screen time." plus when the computer
  can be used (screen-time's `decide` gives a `why`; 4 new texts in 50 languages). The greeter's QML is compiled
  into its binary, so `files/scripts/greeter-reason.sh` rebuilds plasma-login-greeter from Fedora's own source
  package of the installed version with a small Main.qml change: a message starting with U+2063 (the screen time
  check's mark) is kept and shown instead of "Login Failed" until the next try; every other failure looks as
  before. Anything unexpected (no source package, Main.qml changed, the build or its `--test` start failing) keeps
  the stock greeter, with a warning in the build log
- [x] The first CI build (2026-11-25, run 45578560508): rebuilt in the normal image (6.8.3); the NVIDIA image's base
  still had 6.8.2, whose source package is no longer in the repositories, so it kept the stock greeter (until its
  base catches up). Found with it: the build tools upgraded poppler to the release's newer update (the base a day
  behind); now a dry run first: a downgrade, removal or replacement stops the rebuild, an upgrade is logged
- [x] Tested in the image (2026-11-25, the user: test everything that can be tested without the HP):
  - `tools/tests/parental_controls_test.sh` (Fedora 44, real PAM, AccountsService, malcontent): 51 OK; new: the
    reason "not yet" with its time, the mark first, and "used up today's screen time" with a daily limit
  - `tools/tests/greeter_reason_test.sh`: the greeter rebuilt with the same change, its --test mode answering like the
    daemon (a refused child, a wrong password), screenshots: the reason shows and stays, a wrong password says
    "Login Failed" and it goes after 3 s, the reason comes back on the next refused try
  - `tools/tests/wallet_notify_test.sh`: the real kwalletd6/ksecretd on a session bus: silent without a wallet,
    the notification with both buttons for a locked one, "Don't remind me" remembered, silent with the store off.
    Not covered: "Unlock now" opens KDE's own password window (needs a screen)
  - `tools/tests/steam_knowledge_test.sh`: Sloth Center's real "Try a fix" on a fake Steam library: the shared
    setting in the launch options, the game started again, reports only with the games switch, sent to a local
    stand-in and accepted by the service's own validate() (16 OK)
  - Offscreen screenshots of Sloth Welcome (sharing step; browser, media and chat on a BIOS machine, English and
    Hungarian) and Sloth Center (Windows programs, Games). Found: the Chromium label was cut off on the card; now
    a few words in every language ("May not work here")
  - The Hungarian "{time}-tól" only fit some times: "{time} órától"
- [x] On the HP / in a VM: a child outside the allowed hours, and with the daily limit used up: the sign-in screen
  shows the reason and the time; a wrong password still says "Login Failed"; the CI log says the greeter was rebuilt

### Sloth Center's sidebar in groups (2026-11-14, test branch)
- [x] After trying the one-settings-app build: the sidebar was a long, unordered list, and More settings had four
  views to switch between, which confused more than it helped. Now the sidebar starts with what people use every day
  (Wi-Fi and network, Bluetooth, Display, Sound: KDE's own pages, the network one in its own window; then Power and
  battery, Appearance, Updates), then groups with a small title: Apps and games, Accounts and family, System, Help
  and feedback, and More settings last. More settings shows only the topics view. Sloth Center still opens on
  System status
- [x] In the VM (image of 45ea259): the four everyday rows open their pages (the network one in its own window), the
  row stays lit, the group titles in the narrowed sidebar turn into lines; Accessibility (high contrast on and off)
  and Power and battery work
- [x] Fixed after the VM: on a short screen (800 pixels) the list opened scrolled down to System status (and stayed
  where the guide left it), so the everyday rows were out of sight; it starts at the top now

### One settings app: KDE's settings pages inside Sloth Center (2026-11-13, test branch)
- [x] Looked at first (a container with the 1.5 image): KDE's public loader (KCMUtils' `KQuickConfigModuleLoader`, the
  one Plasma Mobile's settings use) puts a page into an existing QML scene. Every one of the 63 QML pages of
  Plasma 6.8 loaded inside a PySide6 window (keyboard, mouse, fonts, region and language, displays, sound, users,
  shortcuts, login screen…). The 19 older QWidget pages (network/VPN, date and time, KWallet, proxy, file types…)
  can't be embedded this way
- [x] `org.slothos.kcmhost` (C++, `files/system/usr/src/sloth-os/kcmhost`): KcmView (the page in a Kirigami page row
  as System Settings shows it: its header and actions, its sub-pages, Apply / Reset / Defaults through save(),
  load(), defaults()) and KcmCatalog (every desktop page with its name in the user's language). Built during the
  image build by `files/scripts/kcmhost.sh` against the image's own Qt and KDE Frameworks; the build tools are
  removed again; the build stops if the module does not load with PySide6's Qt
- [x] Sloth Center → **More settings** (`KdeSettingsPage.qml`, `kde_settings.py`): every KDE page in KDE's own groups
  (System Settings' translated category files), with a search; a page opens inside Sloth Center (`KcmPage.qml`),
  an older one in its own small window (kcmshell6). Leaving a page with changes not applied asks first
- [x] Sloth Center's own "more options" buttons (accessibility, accounts, appearance, Bluetooth, displays,
  autostart, controllers, power, printers, app permissions, Wi-Fi) open the KDE page inside Sloth Center. The app
  permissions button now opens `kcm_app-permissions` (Plasma 6 merged the old kcm_flatpak into it)
- [x] `systemsettings` → Sloth Center (`/usr/libexec/sloth-os/systemsettings-wrapper`, the real one at
  `/usr/libexec/sloth-os/systemsettings.real`): Plasma's own "Configure…" entries, KRunner's settings results and
  Sloth Welcome's links land in Sloth Center; an older page in kcmshell6; options it doesn't know and anything
  else go to the real System Settings unchanged. System Settings' own menu entry is hidden (NoDisplay)
- [x] Tried: the image build step in a fresh container (77 pages; the 64 build packages removed again); the real
  Sloth Center with `--page kde` and `--kcm kcm_keyboard` in Hungarian; saving through the embedded Notifications
  page wrote the KDE config file; `tools/tests/test_kde_settings.py` (categories, groups, where `systemsettings`
  goes)
- [x] On the HP (2026-11-13): a mouse setting changed at once, without signing out ("almost everything is good")
- [x] On the HP: a page with a password (Login Screen, Users) asks for it; Fonts and Shortcuts stick after signing
  in again
- [x] On the HP: right-click the desktop → Configure Display Settings, the tray's sound/network "Configure…",
  KRunner "mouse": all open in Sloth Center; Wi-Fi & Internet (an older page) in its own window
- [x] The structure (the user's decision, 2026-11-13): the list on the left holds the everyday settings (System
  health and Reset this PC stay there too); Services, Create installation media, Developer environments, Advanced
  settings and the Developer panel moved under More settings (a "Sloth OS" group first, `more: true` in Main.qml).
  No setting twice: a KDE page that a Sloth Center page covers (`COVERED` in kde_settings.py: Bluetooth, sound,
  displays, controllers, users, app permissions, screen lock, accessibility, global theme and colors, printers,
  power, autostart) is not in the list but opens from that page's button (new: More sound settings, More screen
  lock settings), and a search still finds it
- [x] Checked that nothing of System Settings is missing (2026-11-13, the image's Plasma 6.8): it shows 78 desktop
  pages (63 QML, 14 more QWidget, and "About this System", kcm_about-distro, one folder up, now in the catalog and
  the loader too). In Sloth Center: 63 in More settings, 14 through a Sloth Center page's button (each button
  checked in the code; new: More update settings, More color settings), 1 left out (kcm_landingpage, System
  Settings' start page of links). Every QML page loads. Three pages without a group in their metadata (Background
  Services, Plasma Renderer, Web Search Keywords; System Settings only finds them by search) are under Other. The
  search uses KDE's own search words in the user's language too. Not part of System Settings, so not here: Info
  Center (its own app, the Mac menu's About This Computer), KRunner's and the Trash's settings
- [x] After the first try on the HP (2026-11-13: "almost everything is good"): a KDE page has a Back button (to More
  settings with the same search and topic, or to the Sloth Center page whose button opened it); the list on the
  left can be narrowed to icons and back (a button at its top, kept); More settings has four views to choose from
  (kept): Topics (tiles per topic, like Windows' Control Panel; the default), Icons (every setting as an icon, like
  the Mac's old System Preferences), Sidebar (topics on the left, like KDE's System Settings) and List; a search
  always shows a list. Every KDE page went through load → Defaults → Apply → Reset in the container without a
  crash (three printed KDE's own QML warnings there: no colord, no accounts, no running desktop)
- [x] Clicked through in the container with the real Sloth Center (14 steps, all passed): Topics → a topic → a KDE
  page embedded → Back to the same topic; switching to Icons; narrowing and widening the sidebar; the choices
  saved; Drivers and hardware → More sound settings → Back to Drivers and hardware
- [x] One window only (2026-11-17, idea 13): a second start (the Start menu, a notification, `systemsettings
  <page>`) hands its request to the open window and quits (sloth_center/single_instance.py, the session bus name
  org.slothos.Center, Open(page, kcm, kcm_args, game, activation token)); the window shows that page and comes
  forward (Wayland: the Start menu's XDG_ACTIVATION_TOKEN is handed over, Qt's requestActivate uses it). If the open
  one does not answer in 10 s, or there is no session bus, a window of its own opens as before. Tried in a container:
  five later starts (none, --page drivers, --kcm kcm_mouse, --page games --game steam:440 with a fake Steam game,
  an unknown page) each quit in 0.2 s and the open window showed the right page (screenshots), the game's settings
  dialog included; tools/tests/test_single_instance.py
- [x] On the HP: Sloth Center open, then the Start menu entry again, a tray "Configure…", Drivers from a
  notification: no second window, the open one comes to the front (not only a flashing taskbar entry)
- Not done: the left list's own pages are not in More settings' search

### Sloth OS 1.5 (released 2026-11-12): firmware, what's new, remote help, printers
- [x] **BIOS/firmware updates** (`sloth_center/firmware.py`, Updates page): fwupd's fwupdmgr in JSON mode; only
  signed (`trusted-payload`) upgrades (`is-upgrade`) from the stable LVFS (lvfs-testing stays off, as Fedora ships
  it); never by themselves; a laptop must be plugged in and at 30% or more, fwupd's device problems (lid closed,
  power too low, update pending…) block it in plain words; with BitLocker on the machine (lsblk) or an update that
  affects disk encryption the user confirms having the recovery key; a BIOS update offers the restart. No password
  for signed updates (fwupd's polkit: update-internal-trusted is "yes" for the active user). Checked end to end with
  fwupd 2.1.9's fake test device (fwupd-tests) in a container; tests: `tools/tests/test_firmware.py`
- [x] **What's new** (`sloth_center/whats_new.py`, `sloth-whats-new.service`): after an update to a new version a
  notification lists what it brings (once; never on a fresh install), and a card on the Updates page; the notes
  are Sloth Center texts (`NOTES`, 1.5's written); tests: `tools/tests/test_whats_new.py`
- [x] **Remote help** (Help page, `sloth_center/remote_help.py`): RustDesk from Discover (com.rustdesk.RustDesk,
  verified on Flathub), with a plain warning about "support call" scams first. Not tried: whether RustDesk's
  incoming control works under Plasma 6.8 Wayland as a Flatpak (forum reports are mixed)
- [x] **Printers and scanners** page (`sloth_center/printers.py`): the printers CUPS finds by itself (driverless,
  ipp-usb), test page, default printer (lpoptions, per user), print queue, adding by hand (KDE's printer settings);
  scanners (SANE, sane-airscan added), Skanpage; tests: `tools/tests/test_printers.py`
- [x] All of it in 50 languages
- [x] On the HP (OK 2026-11-12): Updates → Computer firmware (BIOS) → Check: what HP offers through the LVFS; if there is an
  update, the BitLocker question shows (the HP has Windows), and only plugged in
- [x] On the HP: Help → Install RustDesk → a phone or another computer connects; the screen shows and the mouse and
  keyboard work (Wayland asks to allow it)
- [x] On the HP: Printers and scanners with a real printer (Wi-Fi or USB): it shows by itself, the test page prints
- [x] After the 1.5 update on the HP (OK 2026-11-12): the "Sloth OS 1.5 is here" notification once, and its button
  opens the Updates page

### Moving over from Windows: programs and Steam games (2026-11-10, test branch)
The first two parts of the large item "migrate from Windows" (Updates, backup… → Installation and storage); the
Welcome step and the Disks page's "Bring over from Windows" got them (`sloth_common/windows_import.py`,
tests: `tools/tests/test_windows_import.py`, 50 languages).
- [x] **"Programs you used on Windows":** the Start menu (all users' and the account's own) and the Microsoft Store
  apps' package folders are matched to the wizard's apps (`PROGRAMS`: e.g. Spotify, Discord, Steam, Battle.net), or
  to their counterparts with "instead of …" (Word/Excel → LibreOffice, Epic Games → Heroic, WhatsApp → ZapZap,
  Photoshop → GIMP). Nothing is ticked; ticking one is the same as ticking it in its category, so it is installed at
  the end of the wizard. From Sloth Center (the step on its own) each Flathub app has an "Install" button that opens
  Discover. Edge is left out (on every Windows)
- [x] **Steam games without a new download:** the fully installed games (StateFlags 4) of Windows' Steam and of every
  library its libraryfolders.vdf names (the drive letter is dropped and every Windows drive is looked at, so a
  D:\SteamLibrary on a data disk is found too; such a disk stays mounted read-only until the end) are copied into
  Sloth OS's Steam library (the one in use, or the Flatpak Steam's own: Steam finds them at its first start). A game's
  manifest is written only when all its files are there (an interruption shows no broken game; the next try
  continues), with the space check of the files. Steamworks Common Redistributables are skipped
- [x] **A game with a Linux version** would make Steam download that build instead of using the Windows files: the
  store (store.steampowered.com/api/appdetails, platforms) says which ones have it, and those get Steam's "Force a
  compatibility tool" (config.vdf CompatToolMapping: the tool set for every game, else Proton Experimental; a choice
  the user already made stays). Steam must be closed (it rewrites config.vdf when it exits): the step asks for it.
  A Windows-only game needs nothing: Steam runs those with Proton by default since 2025-06. Offline: Steam decides
- [x] **Saves kept on the computer:** where each game saves (Ludusavi's manifest, PCGamingWiki's data, downloaded
  when needed and kept for a week) is looked up by Steam ID; the saves found on Windows (AppData, Documents also in
  OneDrive, Saved Games; NTFS's case-blindness imitated) go into the game's Proton environment
  (compatdata/<appid>/pfx/drive_c/users/steamuser/…), where Proton keeps them at the first start (its copy_pfx only
  adds; Steam drops cloud files there the same way). Steam Cloud games are left to Steam (no conflict question);
  nothing already there is overwritten; over 4 GB per game is left out
- [x] On the HP (OK 2026-11-10; Sloth Center → Disks → "Bring files over from Windows"): the programs list matches
  what is installed on Windows; a copied Windows-only Steam game (Bloons TD Battles 2) shows as installed in Steam
  and starts without a download
- [x] On the HP (OK 2026-11-10): a game with a Linux version (Muck) starts with Proton instead of downloading the
  Linux version; a game without Steam Cloud (Doki Doki Literature Club!) finds its save
- [x] Bookmarks straight into the browsers (2026-11-10, `sloth_common/browser_bookmarks.py`): from Chrome, Edge, Brave,
  Vivaldi, Opera and Firefox on Windows, as one "From Windows" folder on the bookmarks toolbar of every browser from
  the wizard installed as a Flatpak; each browser once, never while it runs, nothing there changed. Chromium-based:
  the profile's Bookmarks JSON without its checksum (Chromium's reader never checks it); a browser never started gets
  the file in advance. Firefox-based: places.sqlite written the way Firefox writes a bookmark (url_hash ported from
  Helpers.cpp and checked against a real profile; moz_origins and foreign_count as its triggers do); Firefox only
  makes its profile at its first start, so it gets them at the next sign-in (`/usr/libexec/sloth-os/bookmarks-import`).
  Checked in a container with real Firefox 159 (it shows them; its own checkAndFixDatabase: "coherent") and Chromium
  156 (a profile made in advance is loaded and kept). The HTML file on the Desktop stays as well
- [x] Saved Games: Steam games' saves there come over with the rest (the Ludusavi paths under `<home>/Saved Games`)
- [x] Steam library choice: with more than one library set in Steam (e.g. on a second disk), "Copy them to:" picks
  where the games go; their Proton environments and saves go next to them, the space check is per disk
- [x] An honest note about passwords: browsers' saved passwords can't come over (locked to the Windows account); turn
  on sync or export them on Windows
- [x] On the HP (OK 2026-11-12): bookmarks from Windows show up in a browser installed in the wizard (Chrome/Brave at once, Firefox
  after its first start and a new sign-in); with a second Steam library the choice shows and the game starts from it
- Next parts (not started): a preview to pick subfolders. Not planned: the Windows wallpaper (Sloth OS keeps its own);
  fonts (the user decides)

### Windows programs: the log of a start (2026-11-09, test branch)
- [x] Sloth Center → Programs → ⋯ → "Show the last start's log": the newest log of the program's starts
  (~/.cache/sloth-os/apps/<program>/naplo/) opens in the text editor. Finding it meant a hidden folder; asking for help
  with a Windows program (Winamp, 2026-11-09) needed it. 50 languages
- [x] On the HP: the menu item shows only for a program that was started, and opens its newest log

### Game saves (2026-11-07, test branch)
- [x] The hourly file backup leaves out Steam's whole `steamapps` folder (the games are big and can be downloaded
  again), and with it `steamapps/compatdata`, where the saves of Windows games under Proton are: those saves were in
  no backup at all. Games → **Game saves**: "Turn on" installs Ludusavi from Discover (Flathub, MIT, 43 MB; it knows
  where about 20 000 games keep their saves, Proton included), then `game-saves` (sloth-game-saves.timer, hourly)
  backs up the changed saves into ~/.local/share/sloth-os/game-saves (inside home: the file backup keeps earlier
  versions of them, a backup to an external drive takes them along); one full and up to 10 differential backups per
  game. The card lists the games with their last backup, "Back up now", "Restore" per game (after a confirmation).
  Ludusavi's settings are written into a config folder of our own every run (roots: Steam, also Flatpak; Heroic;
  Lutris; the Windows programs' environments ~/Applications/*/windows), the user's own Ludusavi settings stay
- Not tried with the real Ludusavi here (running a downloaded program was not allowed in this session): built on its
  documented command line and JSON output (0.31), with tools/tests/test_game_saves.py on those shapes
- [x] On the HP: turn it on (Discover installs Ludusavi), a Steam game's save shows up after "Back up now"; change the
  save in the game, "Restore", the old one is back; turning it off keeps the backups
- Medium, later: restore an older backup than the newest (Ludusavi's `--backup <id>`)

### Accessibility, Power and battery, Guest account (2026-11-07, test branch)
- [x] Sloth Center → **Accessibility**: text size (100–200%, the desktop's fonts in kdeglobals), mouse pointer size,
  high contrast (the new SlothHighContrast scheme; the scheme before comes back), less motion (no animations), the
  magnifier (KWin's zoom), the screen reader (Orca, through kaccess), sticky keys; "More settings" opens KDE's own.
  Everything in KDE's own files, no password
- [x] Sloth Center → **Power and battery**: the battery (charge, time left, health against when it was new), the power
  mode (power-profiles-daemon: power saver / balanced / best performance), when the screen turns off and when the
  computer sleeps (plugged in and on battery; "As KDE sets it" until chosen), the lid and the power button
  (powerdevilrc, PowerDevil reads it again at once). Without a battery or a lid those parts are hidden
- [x] Account and security → **Guest account**: one switch (sloth-helper-family guest-on / guest-off). The guest
  signs in without a password, is never an administrator, and everything it leaves goes when its last session ends
  (guest-reset as ExecStopPost of its user@ service) and at every start (sloth-guest-reset.service); a fresh home
  from /etc/skel. No Sloth Welcome for it, not listed as a child. guest-reset only touches the marked account if it
  has the same user ID and no password (someone's own "guest" account, made later, could get the same free ID)
- Tried: tools/tests/guest_test.sh (22 checks with real accounts), tools/tests/test_access_power.py (6), the pages
  opened on the desktop PC (no battery: the battery and lid parts hidden), every text in 50 languages
- [x] On the HP (a laptop): the battery card, the lid setting, a power mode change shows in the quick settings too
- [x] (2026-11-09) Text size: right after signing in again (seen on the HP); the page says so now, with "Sign out
  now" when the text or pointer size was changed. Pointer size: never saved, even after signing in again:
  plasma-apply-cursortheme with the theme already in use succeeds without saving the size, and the page wrote the
  size itself only when it failed. Now kcminputrc's cursorSize is always written. The magnifier's text names Meta+0
  and the three-finger pinch. test_access_power.py (7); the page loads offscreen
- From the HP test (2026-11-09): high contrast works; the text size and the pointer size did not change (to see
  whether they apply after signing in again, or are not written at all). The magnifier works, but its shortcuts
  (Meta+= / Meta+-) are awkward on a Hungarian layout without a number pad; what worked: Meta+0 back to normal, and
  a three-finger pinch on the touchpad (one finger still, two moving). To do: the page shows the zoom shortcuts and
  the touchpad gesture, with a way to change them, and Meta+0
- [x] On the HP (OK 2026-11-10): text size 150% and back, a large pointer, high contrast on and off (the old scheme comes back),
  the magnifier with Meta and +, Orca starts and stops
- [x] From the HP test (2026-11-09): nothing was emptied, and KDE's password store asked for a wallet when the
  browser opened (closing it let the browser go online). The ExecStopPost drop-in ran guest-reset as the guest
  (user@.service runs as the user), who could not check the account, so it left everything alone. Now one drop-in for
  every user@ service (/usr/lib/systemd/system/user@.service.d/50-sloth-guest.conf: ExecStopPost=-+… --uid %i, as
  root; guest-reset acts only for the guest's user ID), the old per-user drop-in goes at start, and the guest's
  password store is off (kwalletrc Enabled=false, written with every fresh home). guest_test.sh: 28 checks
- [x] On the HP (OK 2026-11-10): the guest account: sign in without a password, leave a file and a browser bookmark, sign out, sign
  in again: everything is gone; the owner's files can't be opened from the guest

### Installer: firmware that refuses boot entries (GitHub issue #23, 2026-11-06, Sloth OS 1.4.2)
- [x] An ASUS VivoBook (whole disk) failed at 80% every time: bootupd deletes every "Fedora" boot entry before making
  its own, the firmware answered "Cannot allocate memory" (its variable store full) and bootc stopped the install.
  Now efivars is read-only while bootc runs (bootupd then skips the firmware), the installer removes the kernel's
  crash records and our own entries of vanished partitions, makes the "Sloth OS" entry itself (a refusal is only
  logged), and puts GRUB on the fallback path (EFI/BOOT: grubx64.efi, mmx64.efi, grub.cfg, bootuuid.cfg) so the
  system starts without an entry too. Unit tests: tools/tests/test_install_helper.py (FirmwareTest)
- [x] On the HP with the test ISO: a whole-disk install went through and starts (2026-11-06)
- [x] Reproduced in a VM (2026-11-07): OVMF with its variable store filled (room for its own variables, not for a
  boot entry); the 1.4.1 ISO stopped at 80% with the same "Cannot allocate memory" as the ASUS, the 1.4.2 ISO
  finished (the firmware refused the entry, only logged) and the installed system started from the fallback path
  to the sign-in screen
- [x] The reporter's ASUS VivoBook with the 1.4.2 ISO: the install went through (2026-11-07)
- [x] On the HP: without its boot entry (deleted in the BIOS) it still starts from the disk (the fallback path)

### Parental controls (2026-11-06, test branch, to try on the HP)
- [x] Sloth Center → Parental controls (it was "Coming soon"): child accounts (an ordinary account, never an
  administrator), a daily limit (30 minutes to 6 hours) and allowed hours, and which installed apps a child may open.
  malcontent 0.14 (Fedora 44) keeps the settings in AccountsService, Flatpak refuses a blocked app by itself (it checks
  the exact installed ref, so the filter holds the real refs), and a child cannot install apps by itself (per-user
  installs are off; system-wide ones need a parent's password). KDE has no screen time enforcement (on GNOME the
  shell does it), so `screen-time` (sloth-screen-time.service, root) records the time a child's session is in use
  (active, not locked) with malcontent-timerd's RecordUsage in the child's name, asks timerd how long is left, and
  signs the child out a minute after the time is up; the child cannot stop it. In the child's session
  `family_session` shows the warnings (10, 5, 1 minutes, time's up) with "Ask for more time" (timerd's extension
  agent: a parent types their password on the child's screen) and hides the blocked apps from the menus.
  sloth-helper-family (org.slothos.helper.family, in the "users" topic) does the changes: child-add, child-limits,
  child-apps, child-remove; it refuses administrators, the caller's own account and system accounts. 50 languages.
  Tried: tools/tests/test_parental_controls.py (16 tests) and tools/tests/parental_controls_test.sh (32 checks with
  the real AccountsService and malcontent-timerd in a container; it found that timerd 0.14 mishandles an empty usage
  span, so none is sent); the page loads offscreen with Kirigami for a parent and for a child
- [x] On the HP (OK 2026-11-10): make a child account, sign in with it, set a 30-minute limit; the warnings come, "Ask for more time"
  brings up the password window (malcontent's extension agent with KDE's polkit agent), the child is signed out at
  the end and can't sign back in until the next day / the allowed hours (signed out again within a minute)
- [x] On the HP (OK 2026-11-10): a blocked app does not start and is not in the child's Start menu; after allowing it again it is back
- [x] On the HP (OK 2026-11-10): nothing changes for the parent's own account (every app starts, no screen time)
- [x] Websites (2026-11-06): "Block adult websites and use safe search" per child, on for a new child account.
  malcontent's own web filter (malcontent-webd, an NSS module) was left out: every browser here is a Flatpak, which
  looks names up with its runtime's libraries and would never ask it. `family-web` (sloth-family-web.service) works
  below the apps instead: nftables redirects a child's lookups (matched on the socket's owner, so Flatpaks too) to
  sloth-family-dns.service, a dnsmasq on 127.0.0.2 that asks CleanBrowsing's family filter (no adult sites, proxies
  or VPNs; Google, Bing and YouTube in their safe mode) and tells Firefox to keep its own encrypted lookups off; DNS
  over TLS, DNS over HTTPS to the public resolvers and IPv6 name servers are closed for the child. Parents are not
  touched. Tried: tools/tests/family_web_test.sh (13 checks with real dnsmasq and nftables)
- [x] "Windows programs and downloaded apps" per child (2026-11-06): sloth-exe (.exe, .msi, AppImages) started
  anything a child downloaded, past the app list. Off: their content types go into the child's malcontent app filter
  and sloth-exe says a parent turned it off. Tried: parental_controls_test.sh (now 38 checks). Not covered: a child
  who makes a downloaded file executable by hand in a terminal (noexec on the home folder would break Steam games)
- [x] After trying it on the HP (2026-11-06): no warnings came before the end of the allowed hours, a full-screen
  window hid the notifications, and logind's TerminateUser left the sign-in screen unusable (only the text consoles
  answered). Now screen-time works out the end of the hours itself from malcontent's settings (the warnings 10, 5
  and 1 minutes before it), the warnings also come as a banner on the overlay layer above full-screen windows
  (layer-shell, Fusion style: Kirigami's import hung there), the child is signed out with Plasma's own sign-out
  (org.kde.Shutdown.logout, back to the sign-in screen) and TerminateUser only 45 seconds later if that did not
  work, and "Ask for more time" is offered only for the daily limit inside the hours
- [x] Outside the allowed hours (or with the day's time used up) the sign-in screen refuses a child, telling them
  when they can use the computer again: pam_exec runs `screen-time --may-sign-in` in plasmalogin's account part
  (files/scripts/screen-time-pam.sh); administrators skip it (pam_succeed_if), and anything unexpected in the check
  lets a child in. Tried: parental_controls_test.sh with pamtester (now 46 checks)
- [x] From the HP test (2026-11-07): the allowed hours went only in whole hours (22:30 was not possible), and only
  the 10-minute banner came, not the 5- and 1-minute ones (the child session reacted to the state file changing,
  a path unit, which stopped working after the first time). Now: half-hour steps; the child session runs all
  through (`family_session watch`) and works out the warnings from the end time every 5 seconds: a banner on the
  overlay layer at 15, 10, 5 and 1 minutes, 10 seconds each, whichever ends first (the daily limit or the allowed
  hours); signing in late shows only the nearest; no notifications any more (the banner was the one that worked);
  "Time's up" stays until the sign-out. Tried: test_parental_controls.py (28), the real watcher on the desktop
- [x] The banner over full-screen windows, tried on the desktop PC (two screens): a Wayland window, an XWayland one,
  glxgears full screen (OpenGL) and vkcube in gamescope (Vulkan): above all four, on the screen in use
  (wantsToBeOnActiveScreen)
- [x] On the HP again: allowed hours ending in 15 minutes: the warnings at 10, 5 and 1 minutes, also over a full-screen
  video; no "Ask for more time"; signed out to the sign-in screen, which works; signing in again is refused with
  the time it can be used again
- [x] On the HP: with the web filter on, an adult site doesn't open in Firefox / Brave for the child, Google search
  is SafeSearch; the parent's account is unchanged; after turning it off the child's sites open again
- [x] On the HP: "Windows programs and downloaded apps" off: double-clicking an .exe as the child gives the
  notification and starts nothing

### Sloth OS 1.4.1 (released 2026-11-04)
- [x] Released: `main` = `v1.4.1` (`2ba775e`), ISO `sloth-os-1.4.1-x86_64.iso` (5.3 GB, SHA-256
  `aeb60acdac2ff2910f0106edad8cf231ac5f9190ed5062f52b3d5ace0a666b3f`, the CI artifact of the `iso` run on `51ff368`)
  with its `.torrent` on SourceForge, the website, README and the GitHub release (`v1.4.1`, Latest)
- [x] SourceForge default download set to the 1.4.1 ISO (needs the user)

### Sloth OS 1.4 (released 2026-11-03)
- [x] Released: `main` = `v1.4` (`4cada88`), ISO `sloth-os-1.4-x86_64.iso` (5.3 GB, SHA-256
  `0e90742cbd680ee553395fa5c94b66af8abf09938686824253d9d663db5df7cc`) with its `.torrent` on SourceForge, the
  website and README updated. Tried before release: whole disk with encryption (the hint at boot in Hungarian), the
  advanced way, the ChromeOS-like tray. Next to Windows still kept asking for a disk check on the test PC: the
  release notes give the way around it (free the space in Windows' Disk Management)
- [x] GitHub release for `v1.4` (2026-11-03 22:12)
- [x] SourceForge default download: replaced by 1.4.1

### From the VM test of 2026-11-03 (test ISO of 16:29)
- [x] ChromeOS-like: the tray showed the network, sound, Bluetooth, battery and brightness next to the quick
  settings. Plasma 6.8's tray keeps its items in its own [General] group (no inner containment any more, so the
  first fix found nothing); now `appearance.hide_tray_icons` puts network, sound, Bluetooth, brightness and screens
  behind the arrow (the battery stays), also run by the quick settings widget at start
  (`/usr/libexec/sloth-os/quicksettings-tray`), so earlier desktops are fixed too. The quick settings' toggles were uneven and the bubble ran off
  the screen: equal widths, the bubble as wide as four; a checked toggle's icon was invisible on a light highlight
- [x] macOS-like: the Start menu at the top left is a small system menu now, as the Apple menu
  (`org.slothos.systemmenu`: About This Computer, System Settings, App Store, Force Quit, Sleep, Restart, Shut Down,
  Lock Screen, Log Out; 50 languages); without the Launchpad the Start menu stays. 2026-11-04 (test branch): Switch
  User in it too, existing macOS-like desktops get it by themselves at the next sign-in (`app-grid-update`, once),
  and the ChromeOS-like quick settings have Restart and Log out next to Lock and Shut down (the user missed them)

### Next to Windows: "a disk check is due" that never goes away (2026-11-03, set aside for now)
- [x] An unclean journal (Windows not shut down completely) was taken for a due disk check: told apart now
  (`35bcb89`, "unclean"), with Shift + Shut down in the text
- [x] (Gone, the user 2026-11-25: Sloth OS installs next to Windows without it now) On the gaming-PC test the disk check message stayed even after starting Windows to the desktop and Shift +
  Shut down (ISO of 2026-11-03 16:29, before `35bcb89`). Suspect: ntfsresize's own check finds the volume
  "inconsistent" ("Run chkdsk /f"), which Windows does not check by itself. Next time: read `ntfsresize --info` in
  /tmp/sloth-install.log; if so, its own text (Windows: This PC → C: → Properties → Tools → Check, let Windows
  restart to finish); a "Save log" button on the disk page; one text for hibernated/unclean/dirty so one trip to
  Windows is enough

### GitHub issue #17 (2026-11-03, KiLLeR-Tech-Rek: i3-9100F, GeForce GTS 450, Lite-On 802.11n PCIe Wi-Fi)
- [x] **Old NVIDIA cards got the NVIDIA version** (test branch, to try): `nvidia-auto` switched on any NVIDIA card, but
  the NVIDIA version's driver (NVIDIA's open kernel module) needs Turing or newer, and nouveau is off there: a GTS 450
  (and a GTX 900/1000) had no driver at all (low resolution, Brave/Chrome/Spotify did not open). Now only PCI device
  0x1e00 and up switches; an old card stays on the AMD/Intel version with nouveau, and a machine switched before goes
  back once by itself (state "back", a notification, `nvidia-auto-legacy-done`; the units run while either marker is
  missing). Sloth Center → Drivers explains it. Tried with fake PCI devices (GTS 450, GTX 1060, GTX 1650, RTX 4060).
- [x] **Going back to an older version did not stick:** the automatic update downloaded 1.3 again and made it the
  next start. Now going back (rollback) or "Start this one next time" pauses the automatic update
  (`/etc/sloth-os/updates-paused`, an ExecCondition on rpm-ostreed-automatic.service; `sloth-helper updates-pause`);
  Sloth Center → Updates says so with "Resume automatic updates", and installing an update by hand resumes it. The
  "An update is ready" notification closes when that version no longer starts next; two versions with the same name
  show their build time. Tried: the notification closing (fake notify-send / rpm-ostree), the helper's gate.
- [x] Wi-Fi: Lite-On 802.11n PCIe card crashes on Linux; waiting for the chip's name (Realtek rtl8188ee/rtl8192ce
  usually need `ips=0 fwlps=0`-like options). Closed 2026-11-25: the reporter never wrote back in Discussions; reopen if it comes up again
- [x] A desktop shortcut to a web address is hard to find (dragging a Firefox bookmark to the desktop did nothing):
  right-click on the desktop (or in Dolphin) → Create New → **Website shortcut…** (2026-11-10, test branch): asks
  for a name and an address and makes a link icon. Plasma's empty-desktop menu cannot take new top-level items
  (service menus only act on files), so it is a template (`/usr/share/templates/org.slothos.weblink.desktop`,
  generated by `tools/gen_desktop_entries.py`, 50 languages), above KIO's own "Link to Location (URL)…"
- [x] On the HP (OK 2026-11-10): Create New → Website shortcut… on the desktop, type a name and `sloth-os-linux.github.io`; the icon
  opens the site in the default browser. Also try dragging the address from Firefox's address bar to the desktop
- [x] Issue #12 (fluffynuts): a link to the GitHub issues on Sloth Center's Feedback page (no Discord: one person,
  one place)

### Older NVIDIA cards on nouveau (2026-11-04, GitHub issue #17 again: GTS 450 on VGA, Sloth OS 1.4)
- [x] (Fixed on his machine with 1.4.1, 2026-11-04) The screen went black with only the pointer when nothing moved and flashed while
  something did (fine on 1.2.1; since then kernel 7.2.12 -> 7.2.14 and the KWin/Mesa updates). NOT
  `KWIN_DRM_NO_AMS=1`: tried in the VM through a user environment generator, KWin 6.8 crashes with it at once
  (assertion in its output layers, plasma-login-kwin_wayland core dump: no login screen at all), so it was taken
  out again. The cause is KDE bug 527421 (Plasma 6.8, legacy mode setting, nearly only on nouveau; 1.2.1 still had
  6.7): its 6.8.2 fix (MR 10173, in the image) does not stop it, per the reports after it, and NO_AMS forces exactly
  the broken path. Fix: nouveau with atomic modesetting, what the kernel turns on by default for NV50+ later ("drm/
  nouveau: Enable atomic modesetting by default"). `nouveau-modprobe` (an `install` line in
  /usr/lib/modprobe.d/sloth-nouveau.conf, in the initramfs too) adds `atomic=1` only on an NVIDIA card before Turing.
  Tried in the VM with the real modprobe and fake PCI trees: GTS 450 / GTX 1060 -> 1, RTX 4060, AMD, NVIDIA audio
  -> 0, `atomic=0` by hand wins; in the built image it is in the initramfs, and a blacklisted nouveau (the NVIDIA
  version) still does not load through it. Still to see on his machine (KWin's log must not say "Using legacy mode"). The
  community workaround if not: `KWIN_FORCE_SW_CURSOR=1`, `KWIN_USE_BUFFER_AGE=0`,
  `KWIN_DRM_FORCE_GL_FINISH_PRESENT=1` and the shake cursor effect off. Brave, Chrome, Spotify crashed in the GPU process (SIGSEGV in Flatpak Mesa's libgallium on
  nouveau): `old-nvidia-apps` (sloth-old-nvidia-apps.service, every start) writes Flatpak overrides with
  `LIBGL_ALWAYS_SOFTWARE=1` for Chromium-based apps (browsers, Electron, CEF, Qt WebEngine), only files it owns,
  and removes them when the card is gone. Tried with fake sysfs trees (GTS 450, GTX 1060, RTX 4060, the NVIDIA
  driver, AMD), and in the VM that Flatpak takes the override (`flatpak override --show`). Still to see on his
  machine.
- [x] KWallet on a password-free login (autologin), when and why it asks (2026-11-25, the user: it must not be a
  problem, and say when and why it asks for the password): on an automatic sign-in with the store still locked
  30 s after the desktop came up (no encrypted disk), a notification says it beforehand: why it is locked, that
  the account password is asked once, and it then stays open until the restart; "Unlock now" asks right away
  (KDE's window), "Don't remind me" stops it for the account (`sloth_center/wallet_notify.py`,
  `sloth-wallet-notify.service`; tests: `tools/tests/test_wallet_notify.py`). `/etc/xdg/kwalletrc` writes out
  KWallet's defaults that keep it open once unlocked (Leave Open, no closing when idle or on the screen saver),
  so it really asks once per session. To check on the HP: autologin without an encrypted disk
- [x] KWallet on a password-free login (autologin): every network password asks for the wallet's password (his
  Windows shares); see "Opening the password store (KWallet) on a password-free login" below. On an encrypted
  disk the boot password opens it now (`kwallet-autologin.sh`: pam_systemd_loadkey + pam_kwallet in the auth part of
  plasmalogin-autologin, `KeyringMode=inherit` for plasmalogin.service; the man page's recipe). NOT an empty wallet
  password: the saved passwords would be readable on the disk. Tried in the VM with real reboots, the boot password
  put in root's keyring by a test service: the same password -> the wallet open; none -> locked, as before; a
  different one -> locked, the session fine; no crash. Again on the built image (44.20261104.3): a password
  sign-in opens it as before, autologin with / without the boot password -> open / locked. The automatic sign-in switch says it in Welcome
  (`security.autologin_note`, shown when ticked) and in Sloth Center (50 languages). Still to check: that the
  wallet really asks only once per session (his screenshots showed the network folder's sign-in again and again)
- [x] His SMB errors (2026-11-04, "Access denied" opening `-  MOVIES/…-%5BYTS.LT%5D.mp4` through KIOExec, "does not
  exist" copying `-  App's/-= OS =-/LINUX OS's/Sloth Oct 2026`) are not a name problem: rebuilt the same shares
  and names on a Windows 11 host, used from the VM with autologin and the wallet refused. Dolphin lists them,
  KIOExec opens the file, the folder copies, and the wallet asked once only. So it is on his side: the file's NTFS
  rights for his account, a file open on Windows, or the Wi-Fi dropping (he was going to try a cable)

### Next to Windows, tried in a Windows 11 25H2 VM on Hyper-V (2026-11-04)
- [x] The real cause of "we couldn't check the Windows drive": the disk survey crashed (EBUSY on rmdir after the
  live KDE desktop opened the freshly mounted EFI partition); `mounted_ro` retries, unmounts lazily at last
  (`34507f7`). A BitLocker C: (Windows 11's own device encryption) with the Recovery partition said "unknown"
  instead of "bitlocker" (`ac7d1e3`).
- [x] Three rounds, all fine: next to Windows (shrinking a 254 GB C:), Windows started from the boot menu and shut
  down from the Start menu (fast startup), installed again encrypted (the earlier one replaced, its firmware entry
  gone, the boot prompt "Type your disk password", Windows starts), and again unencrypted from the fixed ISO
  (`18f9580c…`, no hand patching). Small things seen: the boot menu lists "UEFI Firmware Settings" before Windows
  and has "Reset this PC"; the live session shows the "saved networks count as home networks" notification; the
  dual-boot clock (Windows keeps local time in the RTC): the installer writes `LOCAL` to /etc/adjtime next to
  Windows since 2026-10-15 (checked in the VM)

### Test plan for 2026-11-03 (test branch, after the evening builds of 2026-11-02)
Setup: a VM program on the gaming PC (GNOME Boxes as a Flatpak was suggested) and a test ISO built from the
`test/chunked-oci` image (CI `iso` workflow). The HP follows the test branch, so the desktop items can be tried there
too.

Installer (new ISO needed):
- [x] The search field in the language, keyboard and time zone lists ("buda" → Europe / Budapest)
- [x] English language with a Hungarian keyboard (the keyboard list on the 2nd step)
- [x] Encrypted install: at boot, below the password line, "Írd be a lemez jelszavát, majd nyomj Entert" (in the
      installer's language); without encryption nothing changes
- [x] Windows + Sloth OS next to it, then install again: "Next to Windows" is offered, the notice says the earlier
      Sloth OS is replaced, Windows still starts, and the firmware boot list has one "Sloth OS"
- [x] Advanced: "Advanced: choose the partitions yourself…" → open KDE Partition Manager from the page, make a
      partition, back in the installer the list refreshes; choose system + EFI partition, install, it starts; the
      other partitions (and a Windows on the disk) are untouched
- [x] The installer stays alive to the end in all three ways (the old /var/tmp crash must not come back)

Desktop (Sloth Center → Appearance, each layout once):
- [x] Ubuntu-like: Show Apps with the small live picture of the desktop (live window pictures, not only icons);
      a click on a window goes back to it
- [x] Mac-like: Launchpad grows out of the dock button and shrinks back
- [x] An existing Mac-/Ubuntu-like desktop gets the app grid by itself at the next sign-in
- [x] "Full-screen app grid in the dock" off and on again (Ubuntu-like: the Start menu with large icons comes back)
- [x] Windows 7, ChromeOS-like and Floating layouts look right; the right card is highlighted after reopening
      Sloth Center
- [x] ChromeOS-like: the launcher bubble (search, recent apps, all apps); the quick settings pill and its bubble
      (Wi-Fi, Bluetooth, do not disturb, airplane mode, power saver, volume, brightness, Settings, Screenshot,
      Lock, Shut down); the tray does not show the network and sound icons twice
- [x] The six new color schemes (Ocean Blue, Forest Green, Sunset Orange, Grape Purple, Rose, Amber)

Sharing:
- [x] The computer shows up by name (not an IPv6 address) in another computer's Network view
- [x] Tab in the sharing password (Disks → Share a folder) and the domain password goes to the next field, not
      to the show-password button

### GitHub issue #17 (2026-11-03, an older PC: GTS 450, Ralink RT2790 Wi-Fi)
- [x] Old NVIDIA cards stay on the standard version; going back to an older version pauses the automatic update
  (`53b1c3d`, on `main` with PR #18)
- [x] The Wi-Fi card drops off after a while: RT28xx/RT30xx (rt2800pci/usb) without hardware encryption
  (`modprobe.d/sloth-rt2800.conf`) and without Wi-Fi power saving (NetworkManager `conf.d/sloth-rt2800-powersave.conf`,
  only these drivers). To confirm with the reporter
- [x] (Closed, the user, 2026-11-25: older machines don't run every Chromium-based app fully; Sloth Welcome says so on BIOS machines) Brave, Chrome, Spotify (Chromium/Electron) crash at start on the GTS 450: check again once the machine is
  back on the standard version with nouveau; if they still crash, their GPU acceleration is the suspect 2026-11-04 (1.4.1, his machine): no crash any more, but it opens, shows no page and takes no
  typing; suspects: a KDE Wallet prompt hidden behind it (asked him), or the `LIBGL_ALWAYS_SOFTWARE` override
  2026-11-25 (the user): on BIOS/legacy machines it is said up front instead. Sloth Welcome, on a computer that
  started in the old BIOS mode (no /sys/firmware/efi): a warning on the categories with Chromium-based apps (they
  may not start or only partly work: they draw everything with the graphics chip and are made for newer graphics
  hardware than older computers usually have; Firefox works well instead), and "May not work on this computer" on
  each such app (`catalog.CHROMIUM`, the same list as old-nvidia-apps; 2 texts in 50 languages)

### Sloth OS 1.3
- [x] Folder sharing on the home network (Dolphin → Share, Sloth Center → Disks), AD groups, the highlight color on
  the title bars, Chinese/Japanese/Korean typing; tried in a VM 2026-11-01, SMB works
- [x] The computer showed up under an IPv6 address instead of its name in the Network view: wsdd announces over IPv4
  only (`wsdd.service.d/sloth-ipv4.conf`)
- [x] `main` fast-forwarded to `test/chunked-oci`, the version is 1.3 (`files/scripts/branding.sh`)
- [x] Folder sharing, safer (2026-11-02, to try on the HP): stopping a share in Dolphin was never noticed
  (`sloth-file-sharing.path` had `DirectoryNotEmpty=`, which restarted the service until it hit its start limit and
  the watch stopped: the firewall stayed open, wsdd kept announcing; reproduced in a systemd container). Home,
  private and public networks as in Windows: a new network is asked about (`sloth_center.network_notify`, no
  password). Home: the folders open and the computer is announced (wsdd, Avahi; Samba's own mDNS is off); private
  (a workplace): they open, not announced; public: hidden, unless the user allows sharing on it (asked once, it
  says it is remembered and where to change it). The networks saved before became home networks once, with a
  notification. Sloth Center → Disks: a switch for folder sharing (off: Samba stops and stays stopped), the
  networks with their kind. Over a cable a network is its router (its MAC address), as in Windows: NetworkManager
  uses one wired connection for every cable, so the cable at home and in a hotel were one network before.
  Every share needs the password, also one made in Dolphin (the usershares group let Dolphin share without asking
  after the first share): `file-sharing` moves a share file nobody allowed aside at once, a notification asks
  ("Allow" asks for the password), and Sloth Center → Disks lists it as waiting; allowed shares are remembered by
  the file's content, so a change made in Dolphin needs permission again. Allowing sharing on a public network
  needs the password too; Account and security says that both always ask, whatever is chosen there. Tried with
  real Samba in a Fedora 44 container.
  A share without a password inside the home folder could not be opened (the home folder is 0700, the guest was
  `nobody`: access denied, tried with smbclient). The guest is its own account now (`sloth-guest`,
  sysusers.d/sloth-os-guest.conf; no other program runs as it), which may pass through the folders above the shared
  folder (x only, it cannot list them) and read (or write) the shared folder, with ACLs that go away when the
  share stops. Samba keeps it inside the share (links out of it do not open). Tried with smbclient.
  Windows never asked for the password (2026-11-02, two computers could not get in, only the one with saved
  credentials): with `map to guest = Bad User` Windows' own unknown user name came in as the guest and the password
  share refused it (ACCESS_DENIED, no prompt). Now Bad User only while a folder is shared without a password
  (`/etc/samba/sloth-guest.conf`, written by `file-sharing`), otherwise Never: LOGON_FAILURE, and Windows asks.
  Sloth Center warns when both kinds are shared, and that newer Windows 11 refuses guest shares. Tried with smbclient.
  An open connection kept its rights (2026-11-02: a share made read-only stayed writable for a computer already
  connected; closing the firewall does not end a connection either): `file-sharing` closes the connections of a
  changed or stopped share, and all of them when the folders close on this network (smbcontrol close-share).
  Windows connects again by itself. Tried with smbclient. After the 1.3 ISO: comes as an update.
  Still open: a share made in Dolphin is reachable for a moment (until the path unit runs, under a second) if the
  firewall is already open for another share

### Next: Sloth OS 1.2.1 (to do, in order)
1. [x] **An official torrent next to the ISO** (Reddit, 2026-10-29: SourceForge is slow), made at home with the
   1.2.1 ISO: the SourceForge link as a web seed, the `.torrent` next to the ISO, a "Torrent" link on the website
   (details: Phase 4)
2. [x] Release what the test branch has since 1.2: the official Roblox Studio in Sloth Welcome, browser logins for
   Windows programs, WebView2 not counted as the program (try Welcome → Roblox Studio on the HP first); then the PR
   to `main`, the ISO, SourceForge, the website (2026-10-29: `sloth-os-1.2.1-x86_64.iso`, 5.2 GB, SHA-256
   `17e24d611fda24bba8fbf7c247f282c6cff1f2be974462e57ecd32a14c84ac14`, with its `.torrent`)
3. [x] Reddit, 2026-10-29 (ThinkPad, 1.2): the first restart after the install needed a hard reboot (probably
   the USB stick was pulled too early); the encrypted disk's password prompt at boot does not make clear that it
   waits for typing. Done 2026-11-02 (test branch, to try in a VM with encryption): below the input line a smaller
   "Type your disk password, then press Enter" in the installer's language (`sloth.lang=` kernel argument, the
   initramfs service `sloth-plymouth-lang`, pictures `hint-<language>.png` from `tools/branding/plymouth_hints.py`)
4. [x] Installer (2026-11-02): a search field in the language, keyboard and time zone lists (`SearchCombo.qml`);
   installing next to Windows a second time replaces the earlier Sloth OS (it was not offered: its partitions
   counted as used and Windows was already shrunk). To try in a VM: Windows + Sloth OS, then reinstall
5. [x] Installer, advanced (agreed and done 2026-11-02, to try in a VM): "Advanced: choose the partitions
   yourself…" on the disk page opens its own page: KDE Partition Manager can be opened from it, then a system
   partition (at least 56 GB, erased) and an EFI partition on the same disk are chosen (kept if it is FAT, so the
   other systems' boot files stay; formatted only if empty). Partitions in use are not offered; no encryption here.
   The install splits a work area off the end of the system partition and joins it back afterwards
   (`partition_manual`), so the borders stay where the user put them; a Windows on the disk gets its boot menu
   line. 50 languages
7. [x] ChromeOS-like quick settings (2026-11-02, `org.slothos.quicksettings`): a pill in the shelf's corner with
   the network, the sound and the clock; its bubble: the date, Wi-Fi, Bluetooth, do not disturb, airplane mode,
   power saver, volume and brightness, Settings, Screenshot, Lock, Shut down. Built on KDE's own parts; the
   tray's network/sound/Bluetooth/battery/brightness icons go behind its arrow in this layout. 50 languages
6. [x] New taskbar layouts (agreed 2026-11-02, done the same day on the test branch, to look at on the HP):
   **Windows 7** (Kicker's classic menu, task buttons with names, show desktop), **ChromeOS-like** (a shelf: the
   round launcher in the corner opens the app grid as a bubble, style "chromeos": search, the recently used apps,
   every app scrolling; the apps in the center, tray and clock on the right), **Floating** (a short bar in the
   middle that dodges windows). Recognized from Plasma's settings (`appearance.current_layout`, the floating one
   by `panelLengthMode` in plasmashellrc); previews in `LayoutPreview.qml`. And six schemes with real color:
   Ocean Blue, Forest Green, Sunset Orange, Grape Purple (dark), Rose, Amber (light); text at least 4.5 : 1.
   The quick settings bubble: item 7

### Ideas from Reddit (2026-10-30)
- [x] (First version 2026-11-02, test branch, to look at on the HP) Mac-like and Ubuntu-like: a workspace switcher
  (pager) in the top bar and 4 workspaces (`appearance._workspaces`, kwinrc, only raised). Our own app grid widget
  (`org.slothos.appgrid`, built on Kicker's Application Dashboard window, app list and search; tried on the gaming
  PC 2026-11-02, liked): all apps in pages of up to 8×4, search on top, page dots, wheel/drag/arrow keys.
  Mac-like: first in the dock, it grows out of its button and shrinks back (Launchpad). Ubuntu-like: last in the
  dock, the desktop shrinks to a small live picture above the grid (wallpaper from
  `/usr/libexec/sloth-os/desktop-wallpaper`, live windows as the taskbar previews; a click on a window goes back to
  it), as GNOME's Show Apps. Existing Mac-/Ubuntu-like users get it at the next sign-in, once
  (`/usr/libexec/sloth-os/app-grid-update` applies their layout again; the pinned apps stay). On by default; Sloth
  Center → Appearance → "Full-screen app grid in the dock" turns it off (Mac-like: no Launchpad, the Start menu in
  the top bar stays; Ubuntu-like: the Start menu with large icons in its place; `~/.config/sloth-os/appearance.json`,
  kept in the settings file too).
- [x] **Medium** — An app launcher like the Mac's Launchpad (all apps as a full-screen grid of icons), above all for
  the macOS-like layout; KDE has one to start from (the Application Dashboard widget). And workspaces (virtual
  desktops) set up and easy to reach: "a must" for the commenter (someone coming from Puppy Linux who liked the
  Mac-like and Ubuntu-like layouts and the settings approach). Answered: probably next week. Done 2026-11-02 on the
  test branch (`org.slothos.appgrid`, see the entry above); still to look at in the VM and on the HP

### From a Reddit test in a VM (2026-10-30)
- [x] **Quick** — Sloth Center among the Start menu favorites too: new users do not know it exists. (It is on the
  taskbar by default for a new user, but for an existing user only after changing the layout.) Done: the default
  layout writes Kickoff's `favorites` (Sloth Center, Dolphin, Discover), which Kickoff takes over at its first start
  while there are no favorites yet, so only for new users. Check on a real machine with a new account
- [x] **Medium** — Windows programs: say up front that not every Windows program runs (someone double-clicks the
  Adobe Reader installer and wonders why nothing works). A short note in Sloth Welcome, and a note when an .exe is
  opened (with a native alternative where one is known). Done (2026-10-30): Welcome's last page
  (`done.windows_tip`) and the .exe handler's first window (`choose.windows_note`, only for a Windows file without a
  Linux version recommended above it; the native alternatives were already there: `sloth_common/apps/native.py`).
  50 languages. Adobe Reader is not in the native list: there is no Linux version, and "also available in
  Discover" would be wrong for another PDF reader
- [x] **Medium** — Games page bugs: a removed Windows program stays on the list, and every Windows program shows up
  as a game (e.g. Notepad++). Keep only games there (the rest belongs under Programs). Done (2026-10-30): the page
  loads its list again whenever it opens (it was loaded once, when Sloth Center started); only games are listed:
  `library.is_game` (a game recognized on its first start, a Welcome game launcher by its installer's name, or the
  user's own word), the same rule as the Start menu's Games category. Programs → More → "It's a game" lets the
  user say it either way, and the .exe handler no longer overrides that. Tests: `tools/tests/test_apps.py`. Check
  on a real machine
- [x] (Works, the user 2026-11-25) **Medium** — File backup → "Find deleted files…" did not work in the VM (restoring through the saved states
  did). It worked on a real machine on 2026-10-26, so find out what differs
  2026-11-19: the folder's path end to end on a real btrfs with real snapshots (tools/tests/test_snapshots.py,
  test_find_deleted_files_in_a_folder): the window of the chosen folder (VersionsController, as sloth-versions
  opens it) counts a deleted file and a deleted subfolder (2), "deleted items only" brings both back, also when the
  folder comes as /home/… (a link to /var/home, as a folder dialog may give it). So the restoring works; what differed
  in the VM is not known (no notes were kept). Likely: the home folder's backup only becomes ready at the first
  restart after installing ("pending"), or the folder dialog in a VM without 3D
  - [x] On the HP: make a file in Documents, wait for (or "Back up now") a saved state, delete the file (and empty
        the Trash), then File backup → "Find deleted files…" → Documents: "1 item deleted since then" and it comes
        back
- [x] **Large** — (DONE 2026-11-18 in 2.0: idea 8 above, sloth_common/windows_import.py) Bring files and apps over from another Linux (2026-10-30, a Reddit question: "does it work from
  CachyOS?"; today only from a Windows on the same computer). Most of `windows_import.py` (read-only mounting,
  folder choice, space check, progress) and "Other disks → Use it" can be reused. Parts and rough sizes:
  - Files (1–2 days): find the other system's `/home/<user>` and its folders (their names from `user-dirs.dirs`,
    they differ by language). Pitfalls: btrfs subvolumes (`@home` on CachyOS), an encrypted disk (ask for its
    password), LVM
  - Flatpak apps (half a day): read the other system's Flatpak list and open Sloth Welcome with them ticked (the
    same path as loading a settings file)
  - Native apps (pacman, apt; 1–2 days): guess the Flathub ID from the other system's `.desktop` files (often the
    same for KDE and GNOME apps, e.g. `org.kde.krita`; a small table for the rest, e.g. `firefox` →
    `org.mozilla.firefox`); list what could not be brought over
  - Steam games (about a day): add the other system's Steam library to Steam here, so hundreds of GB need no new
    download (the drive mounted for good, as "Use it" does)
  - Not brought over: settings files (dotfiles) and whole browser profiles (other versions and paths, they can
    break things); from browsers only the bookmarks, as from Windows
  About 4–6 days, every part needs a VM with another Linux next to Sloth OS. Order: files + Flatpak apps first,
  then Steam and native apps
- [x] **Medium** — Chinese, Japanese and Korean typing (2026-10-30, a Reddit comment: "KDE Plasma is not good for
  Korean input"). Our own bug: removing `ibus` in `slim-image.sh` took its engines too (ibus-hangul, ibus-libpinyin,
  ibus-anthy…, 23 packages; the CI log), and fcitx5 was not in the image. Now fcitx5 with its Korean (hangul),
  Chinese (pinyin, chewing) and Japanese (mozc) engines is in `branding.yml` (about 150 MB), and at sign-in
  `/usr/libexec/sloth-os/input-method` makes it Plasma's input method for those whose language is zh/ja/ko (once per
  language; turning it off in System Settings is kept). fcitx5 picks the language's engine by itself (tried in a
  container: ko → hangul, zh_CN → pinyin, zh_TW → chewing, ja → mozc). Check in a VM with Korean: typing Hangul in
  Firefox, Dolphin and a Flatpak app; switching with Ctrl+Space. The live ISO is not covered yet

### Sloth OS 1.0.2 (2026-10-22)
The current 1.0.2 ISO is published on SourceForge and is working in current testing. Sorry to anyone who ran
into trouble installing with the earlier 1.0.2 ISO: the installer issue has been fixed, and the current ISO
is available for reinstalling. Please send bug reports, ideas, and feature requests through **Sloth Center →
Feedback**. I will review them as time allows.

Effort labels are rough implementation sizes: **Quick** (small, focused change), **Medium** (several components or
careful testing), and **Large** (broad work or significant safety and compatibility testing).

- [x] Replace the incorrect 1.0.2 ISO on SourceForge with the current build and publish its SHA-256 checksum.
- [x] Publish the installer fix and reinstall notice on GitHub and the website.

### Sloth OS 1.1 (release planned for 2026-10-27; tested as 1.0.5)
The `codex/1.0.5-test` branch, tested on a real machine (laptop) on 2026-10-26. Updates finish again (the rpm-ostree
crash, under 1.0.4 below); Sloth Center got a spotlight guide, Appearance (with an Ubuntu-like layout), Displays,
Sound, Bluetooth, a Wi-Fi check, programs that start at sign-in, app permissions, file restore and backup check;
the installer asks for the main screen and lets partitions be chosen; disc images open with a double-click. The
user-facing list is in `README.md`. Each item is under its topic (phases and the groups of 1.0.4 below).

Release:
- [x] The "Turn on Bluetooth" button on a real machine (2026-10-26: the rfkill block is lifted first, then Powered is
  set again while the adapter wakes up; checked on the laptop with the `cb41505` build)
- [x] Decide the number: 1.1 (2026-10-27; `files/scripts/branding.sh`, the README header; the SourceForge folder is
  `1.1`)
- [x] Finish the install when the installer starts the program at its end (the IrfanView bug, below)
- [x] Merge `codex/1.0.5-test` into `main` (2026-10-27; the `test/chunked-oci` branch stays out, see "Smaller system
  updates")
- [x] Build the ISO from `main`, install it once, upload it to SourceForge with its SHA-256 checksum (2026-10-27:
  `sloth-os-1.1-x86_64.iso`, 7.05 GB, SHA-256 `cccae10e7cb195563a0f73facf25a25da4829a038309d2b93170e53c5b91a735`;
  written to a USB stick, verified, and installed on a real machine without problems)
- [x] Website: the 1.1 news and download link (2026-10-27; the release notes fold out on the download page, as in
  the README)
- NVIDIA (2026-10-27): the gaming machine (RTX 5060) runs 1.0.4 without problems, with Secure Boot turned off.
  Secure Boot on (MOK enrollment) is still untested

Not checked on a real machine yet: the FPS display's temperatures, the metered-connection question (a phone
hotspot), disc images (eject, sign-out), the main-screen question and partition choice in the installer, the
self-healing installers, and IrfanView's installer with "Open IrfanView" ticked.

- [x] Choose the main screen in the installer (first page, only with more than one screen); the installer moves
  there at once, and the installed system makes it the main one at the first sign-in
  (`/usr/libexec/sloth-os/display-setup`). The login screen itself is not set yet. Check on a real machine
- [x] Other disks, "Use it": the Linux partitions can be chosen one by one, also on a disk with Windows (the
  Windows partitions are never mounted or changed). Check on a real machine
- [x] Disc images (.iso) open with a double-click: mounted read-only through UDisks (Dolphin shows it with an
  eject button); with an installer on it (autorun.inf, setup.exe) the .exe handler offers "Install from it" or
  "Open folder", and can remember the choice. Ejecting clears the loop device (autoclear), and images still open
  are ejected at sign-out (`sloth-disc-images.service`). Check on a real machine (a Windows program's ISO)

- [x] The Sloth Center first-run guide lights up what it talks about (2026-10-26): each step darkens the window
  except its pages in the list on the left (a pulsing frame around them), a bubble next to them explains, and the
  light slides to the next step's pages. A new step shows Appearance. Check on a real machine (also with a
  small window, and "Open guide" at the bottom of the list). Checked on a real machine (2026-10-26)
- [x] Appearance in Sloth Center (2026-10-26): the color schemes and taskbar layouts of the welcome wizard can be
  changed any time later. Both tools use the same code (`sloth_common/appearance.py`) and the same drawings
  (`sloth_common/qml/SlothCommon/LayoutPreview.qml`), so a layout looks the same whichever set it. New layout:
  Ubuntu-like (top bar with the date and time in the middle, a floating dock on the left that does not run into
  the top bar; the app grid slides out from the dock as the Start menu with large icons in a grid); GNOME
  itself is not added, KDE Plasma draws this look. Clicking the current layout in Sloth Center builds it again. Tests: `tools/tests/test_appearance.py`.
  Checked on a real machine (2026-10-26): every layout, switching back and forth, the pinned apps stay
- [x] **Medium** — More colors (done: own highlight color in 1.3, six more schemes in 1.4), and your own (idea 2026-10-28, for the update after 1.2; on `test/chunked-oci` first,
  tried on the HP before it goes to `main`). In Appearance (Sloth Center and the welcome wizard, the same code):
  - More ready-made color schemes next to the seven calm ones, a few with real color: e.g. ocean blue, forest
    green, sunset orange, rose, grape purple, amber; each in dark and light, with readable contrast (the same
    check as the Breeze schemes: text on background at least 4.5 : 1).
  - "Your own color": a color scale (a hue slider or a color wheel, plus a few suggested swatches) that sets the
    accent color on top of any scheme: KDE has it built in (`AccentColor` in kdeglobals,
    `plasma-apply-colorscheme --accent-color`), so the highlights, the selected items, the buttons and the
    sliders follow it at once. "Take the color from the wallpaper" too (KDE can do that as well), and "Back to the
    scheme's own color". A live preview in the layout drawing before applying; the choice goes into the settings
    file like the scheme.
    **Done (2026-10-30, a Reddit question):** "Highlight color" under the schemes in Sloth Welcome and Sloth Center
    (`SlothCommon/AccentPicker.qml`): the scheme's own, 8 suggested colors, "Other color…" (Qt's color picker). It
    is kept in kdeglobals `[General] AccentColor` (where KDE's own color settings keep it) and set again after every
    scheme change, because `plasma-apply-colorscheme --accent-color` does not remember it (tried in a container);
    it goes into the settings file too. Tests: `tools/tests/test_appearance.py`. Still open: the color from the
    wallpaper, the preview in the layout drawing, more ready-made schemes. Check on a real machine
- [x] **Small, important** — "No updates" although there is one, on a machine with layered packages (found
  2026-10-28 on the gaming PC: `nmap` layered, the 1.2 `latest` in the registry, still "No updates available"). With
  layered packages `rpm-ostree upgrade --check` cannot read the base image ("failed to query container image base
  metadata: Missing ostree.manifest-digest metadata on merge commit") and only looks at the Fedora repos; Sloth
  Center's check uses the same mode, and Advanced settings → packages can layer one, so users can hit it. Fix:
  when CachedUpdate has no manifest-diff, compare the registry's digest of the image (`skopeo inspect`, signed
  ref) with the booted deployment's base digest, and offer the update by that. The real upgrade (button, the
  04:00 timer) works; only the check is blind. Test on the gaming PC (nmap layered) and on the HP (nothing layered).
  Done 2026-10-28: `sloth_center/registry_check.py`: when the check is blind (layered packages and no
  manifest-diff), `skopeo inspect --raw` reads the image's index and the running digest is looked for among this
  architecture's manifests; a newer one is offered with its date ("Sloth OS · October 28, 2026", no size), asked
  once per running image and again on "Check for updates", in the background. A registry that does not answer
  claims nothing. Tests: `tools/tests/test_registry_check.py`. Checked on the gaming PC: the 1.2 image shows as
  "A new update is available"
- [x] **Small** — The boot logo slid to the bottom right corner at shutdown and restart with more than one monitor
  (reported 2026-10-28). The Plymouth script placed it once; a second monitor (or its real mode) often reaches
  Plymouth later, and the shared area (Window.GetX/GetWidth without an index: what every screen shows) moves.
  Now `layout()` runs again whenever that area changes (refresh_callback), the password field too. Check on the
  gaming PC with two monitors (shutdown, restart, boot)
- [ ] (Idea, 2026-10-28; decide later) **Updates without the restart feeling.** A truly reboot-free update is not
  possible on an atomic system (by design: the running system is never changed, the new one waits beside it),
  but it can feel like one:
  - **Small:** the "update ready" notification says it takes effect the next time the computer is turned on, so
    there is nothing to do now (the staged deployment is finalized at shutdown anyway), instead of asking for a
    restart.
  - **Small:** "Update and shut down" / "Update and restart" in the power menu, as on Windows.
  - **Larger:** a soft reboot when the update does not change the kernel (`systemctl soft-reboot`; bootc can do it
    with `--soft-reboot=auto` in newer versions, ostree has `admin prepare-soft-reboot`): the new version starts in
    seconds, without the firmware and the boot screen; programs still close, KDE's session restore opens them
    again. First check what rpm-ostree on Fedora 44 supports.
- [x] **Important** — The update 1.1 → 1.2 was refused on the gaming PC (2026-10-29 00:21): "Upgrade target revision
  … with timestamp 2026-10-28 04:14:50 UTC is chronologically older than current revision … 11:53:12 UTC; use
  --allow-downgrade". rpm-ostree takes an image's time from the manifest annotation
  `org.opencontainers.image.created`, and with chunkah that annotation (with `org.opencontainers.image.version`,
  `ostree.commit`) is the **base image's** (Universal Blue's kinoite, built daily around 02:00–04:00 UTC):
  BlueBuild hands chunkah `podman inspect` of our image, and buildah inherited the base's annotations. The 1.1 images
  (no chunkah) carried their own build time, so a machine on the last 1.1 build (2026-10-28 11:53) refused every
  chunked image built on the 2026-10-28 base. It heals by itself with the first build on a newer base (the daily
  build at 06:00 UTC on 2026-10-29): the base's time moves past every 1.1 build. Since then every build's time is
  its base's: always moving forward, two builds on the same base have the same time (rpm-ostree accepts equal).
  Still to do: (1) check on the gaming PC that the update goes through after that build; (2) set the annotation to
  our build time: chunkah has `--annotation KEY=VALUE`, BlueBuild does not pass it (ask upstream / a PR to
  blue-build/cli); (3) Sloth Center says "Something went wrong" for this: a plain text ("The new version isn't
  ready for this computer yet. It will be offered again later.") would be better.
  2026-11-02 (test branch): (2) is fine by now: the images carry our own build time
  (`org.opencontainers.image.created` 13:22:05 UTC on the main build started 13:17, the config's `created` the same;
  checked through the registry), so nothing to change in BlueBuild. (3) done: `texts.py` maps "chronologically
  older" / "allow-downgrade" to that sentence, in all 50 languages. (1) is the gaming PC's next update.
- [x] **Small** — The screen locks after 5 minutes although every power setting is off (reported 2026-10-28 on the
  HP): that is KDE's own screen locker default (`kscreenlockerrc` Autolock after 5 min, separate from Power
  Management; Sloth OS sets nothing there). Coming from Windows it looks like being signed out. Plan (test branch
  first): a calmer default in `/etc/xdg/kscreenlockerrc` (lock when the screen turns off, or after 15 minutes), and
  in Sloth Center → Account and security a plain "Lock the screen after: Never / 5 / 15 / 30 minutes" with "this is
  not signing out: your programs keep running", plus "Lock after sleep" on/off. In all 50 languages.
  Done 2026-11-02 (test branch): `/etc/xdg/kscreenlockerrc` locks after 15 minutes; Sloth Center → Account and
  security → Screen lock: Never / 5 / 15 / 30 minutes and "Also lock after sleep" (the user's own kscreenlockerrc
  through kwriteconfig6, the running locker reloads over D-Bus, no password). Tried with the real
  kreadconfig6/kwriteconfig6; on the HP: whether the locker picks the change up without signing out.
- [x] **Medium** — More taskbar layouts (done in 1.4: Windows 7, ChromeOS-like, Floating) (same idea, same test path): candidates that look good and that people
  coming from elsewhere know: **Classic** (Windows 7 style: task buttons with names, the clock and the tray on the
  right, a classic two-column Start menu), **ChromeOS-like** (a centered shelf, a launcher that opens a search
  first, the clock and status in a corner bubble), **Floating** (a short floating panel in the middle that hides
  when a window touches it, for small laptop screens and games). Each with its own drawing in `LayoutPreview.qml`
  and in all 50 languages.
- [x] Installers heal themselves and are remembered too (2026-10-26): what installed an installer before (here,
  or from the shared knowledge) goes first; if the installer crashes or its log shows a known missing component
  and nothing got installed, it is tried again with the fix or the next setting (another Proton version only into
  a new, emptied environment). A cancelled installer is not reopened (an error code alone does not count). What
  worked is kept in `~/.local/share/sloth-os/installers.json` and shared like the programs' settings. Tests:
  `tools/tests/test_install_heal.py`. Check on a real machine

### Sloth OS 1.0.4 (2026-10-26, replaces the unreleased 1.0.3)
Network, security and drive health on the System status and System health pages; what uses the space on the
Disks page and a deeper cleanup; the installer asks about the other disks; the .exe handler asks which drive a
program goes to; layer-by-layer update progress; every text in 50 languages.

- [x] **Critical** — Resolve the Fedora 44 `rpm-ostree` crash during OCI image updates (`2026.3-2.fc44` aborts
  with `JoinHandle polled after completion` while importing layers), then verify a full update stages and boots.
  (2026-10-26, real machine on 1.0.4: no crash this time; systemd stopped `rpm-ostreed` halfway when the
  `/boot` automount of systemd-gpt-auto-generator expired. 1.0.5: the automount no longer expires; a machine
  gets this with its first finished update, until then retrying continues from the layers already fetched.
  2026-10-26 evening, real machine on 1.0.5: a 2.3 GB update (23 new layers) went through, staged and booted.)
- [x] **Low** — `sloth-login-repair` failed at every boot on Fedora 44 (`Unknown profile feature
  [with-altfiles]`): it now only turns the feature on if the authselect profile still has it.
- [x] **Medium** — Show OCI layer progress in Sloth Center, stop the spinner and explain the failure if the
  transaction connection closes, and reconnect to `rpm-ostreed` after a daemon restart. Verify the flow without
  requiring a terminal. (2026-10-26: the Updates page shows "layer 3/29 · size" and the bar moves forward with the
  finished layers when rpm-ostree sends no percentage; check on a real machine with the next update)

#### Windows program launch follow-up (2026-10-22)
- [x] **Reddit Desktop in a Fedora box:** package installs now fail visibly if a new desktop entry uses `sloth-exe`,
  if export fails, or if the exported host `.desktop` lacks a `distrobox-enter` command or still invokes `sloth-exe`.
  The running Fedora box no longer has the Reddit package's source desktop entry, so a live relaunch could not be
  reproduced; `tools/tests/test_apps.py` checks that invalid exports cannot be recorded as successful installs.
- [x] **Medium** — Notepad++ starts again after closing: the install succeeded, but the start handler exited after 4–9 seconds
  and cycled through four runner settings even though the user saw the app open. Improve detection of a live Windows
  process after `umu-run` exits (check the prefix's Wine processes/wineserver), and only start another recovery attempt
  after confirming the previous app is no longer running. Reproduce that closing the app does not reopen it.
  (2026-10-26: after a quick exit the handler waits up to 6 s while anything, wineserver included, still runs in
  the environment; a clean exit (code 0, no error in the log) after 3 s counts as the user closing it and is not
  restarted. Check on a real machine with Notepad++)
- [x] **Medium** — 7-Zip required repeated installs: the saved log has one installer run, four quick-exit recovery attempts,
  and then a `7Z2605` Start menu entry. Reproduce the install and launch flow, then fix recognition or process tracking
  so a successful install is not mistaken for a failed app launch and repeated installation is unnecessary.
  (2026-10-26: the cause was that `7z2605-x64.exe` was not recognized as an installer, so it was run as a program
  and "healed" by running the installer again. Installers are now recognized by their contents too: known
  installer builders, or setup/install in the version information (7-Zip: "7-Zip Installer", checked on the real
  file). Check on a real machine)
- [x] **Medium** — Open `.iso` disk images with a double-click (idea, 2026-10-26): mount them without a password and
  show the contents. If the image has a `setup.exe` or an `autorun.inf`/`autorun.exe`, ask what to do (start the
  installer through the .exe handler, or just open the folder); remember the choice if the user asks. Offer
  "Eject" in Dolphin and unmount at sign-out.

- [x] **Medium** — Finish the install when the installer starts the program at its end (2026-10-26, real machine,
  IrfanView): with the installer's last "Open IrfanView" box left ticked, the program started from the installer
  and the install screen kept waiting; the Start menu question only came after the program was closed. Everything
  worked after that (installed, started without errors), but the user waits without knowing why. Likely cause: the
  `.exe` handler waits until the whole Windows environment is quiet, and the started program runs in it. Fix idea:
  treat the install as done when the installer's own process ends (or when a new program window of the installed
  program appears), ask the Start menu question then, and leave the running program alone.
  Done 2026-10-27: the cause was the recognition, not the waiting. The install only counted as done when it was
  certain what got installed (a shortcut, or the registry's uninstall entry), and Wine writes the registry to disk
  only later or when the environment stops, so with no shortcut it became certain only after IrfanView closed. Now
  a new .exe of the install that runs is enough (`detect.installed_running`; not in a temporary folder and not an
  installer itself), and the uninstall entry is saved afterwards, when the installer's environment stops. Tests:
  `tools/tests/test_apps.py`. Check on a real machine
  2026-10-27, real machine with the 1.1 build: it still waited. Without the log the cause is not known; the second
  round fixes the three likely ones: a reinstall (the .exe was not new), the contents check finding an installer
  builder's name inside the program, and Proton's helper processes keeping the installer's name in their command
  line after it exited. Now an .exe written during the install (its change time, which installers cannot set
  back) that runs is enough, by name only, whether the installer or its helpers still run or not.
  Third round, from the log (2026-10-27): the real cause. Only "iview476_x64_setup.exe" was ever seen running, even
  with IrfanView open: Proton gives Wine `WINEPREFIX=<prefix>/pfx/` (umu's `pfx` link points to the environment
  itself), and `library._prefix_procs` looked for the plain path, so it only found umu's own processes (whose
  command line has the installer's name) and never a Windows program. Now the resolved path is compared. This
  also affects "already running" at launch and the launcher hand-over watch (Battle.net), which saw only umu's
  processes too: check those on a real machine as well
- [x] **Small** — The same when reinstalling or updating into the existing folder: the program's .exe was already
  there before the install, so it was not "new". Done 2026-10-27 with the change time (above).
- [x] Done 2026-10-27: `sloth_exe/winui.py` (the marker files next to the program, or named in the last 1 MB of a
  single-file bundle), checked before the anti-cheat check when a program starts; the text in all 50 languages.
  Tests: `tools/tests/test_winui.py` (with .exe paths as arguments it tells what each one is; the real MAUI app:
  WinUI 3, its Avalonia rewrite: not). Check on a real machine.
  **Small** — Recognize WinUI 3 / .NET MAUI programs and say so in plain language instead of trying every
  setting (2026-10-27, a real .NET 10 MAUI app: `Microsoft.WinUI.dll`, `Microsoft.WindowsAppRuntime.dll`,
  `WebView2Loader.dll` in its single-file bundle). Wine cannot run WinUI 3 (DirectComposition, Windows App Runtime),
  so no Proton setting helps. Text like the anti-cheat one (`anticheat.maybe_text`): "This program is built on
  Windows' newest interface, which does not run on Linux yet." The bundle manifest of a single-file .NET app lists
  its files uncompressed, so the names can be read without running it.
- [x] (Closed, the user, 2026-11-25: not seen since; reopen if someone reports it) (Set aside 2026-10-27, not important for now) **Small** — An `.exe` on a USB stick or other FAT/exFAT/NTFS drive (every file looks executable there) must open
  with the `.exe` handler on a double-click: Dolphin offered to run it directly, and that failed with "failed to
  launch, status code: 203" (2026-10-27, real machine). Copied into Downloads it started fine.
- [x] Live mode: Windows programs start in the live system too (2026-10-27, real machine: an Avalonia .NET program
  ran without problems; the one that did not was the WinUI 3 / MAUI app above, which runs nowhere on Linux)
- [x] **Small** — Live mode, optional: run the bundled Proton and runtime from `/usr/share/sloth-os/windows-runtime`
  (writable there) instead of copying ~2 GB into a home folder that lives in RAM or on the USB stick: a faster
  first start and less memory. (2026-10-27: `windows-runtime-seed` links them in the live system (`rd.live.image`
  and the bundled folder writable), the installed system still copies; `windows-prepare` does not look for a newer
  Proton in the live system, that would download into the memory too. Tests: `tools/tests/test_runtime_seed.py`
  (installed, live, live but read-only, a second run). Check with the next ISO)
- [x] (Closed, the user, 2026-11-25: not seen since; reopen if someone reports it) (Set aside 2026-10-27, not important for now) **Small** — Ejecting a USB stick took about a minute ("closing the process") after `.exe` files were started
  from it (2026-10-27). Suspect: the runner uses the program's folder as the working directory, so Wine's
  background processes (wineserver) hold the stick for a while. Waiting for `fuser -vm` output; fix idea: a working
  directory outside removable drives, and stop the environment's background processes when the program closes
#### Installation and storage
- [x] **Large** — Ask what to do with additional disks and partitions during installation. Leave them untouched and
  unmounted by default; only format after explicit selection and confirmation, then offer automatic mounting.
  In the “Next to Windows” flow, protect Windows, EFI, recovery, MSR, and BitLocker partitions. Test both
  installation flows on multi-drive systems. (2026-10-26: "Other disks" on the disk page: leave it alone (default) /
  use it with its files (ext4, btrfs, xfs) / erase it for programs and games (btrfs; encrypted with a key file if the
  system is). A disk with NTFS or BitLocker can only be left alone, checked by the helper too. Mounted under
  /var/mnt with nofail; the erased disk belongs to the first user. Tested on loop disks
  (`tools/tests/test_extra_disks.sh`); still to test on a real machine with two drives, also next to Windows)
- [x] **Medium** — The .exe handler asks which drive a new Windows program goes to when there is more than one
  (with the free space, and "Always install here"); internal drives under /var/mnt or /run/media with a Linux file
  system are offered by themselves, USB sticks are not (2026-10-26; check on a real machine)
- [x] **Medium** — Before disk changes, run a compatibility check for boot mode, free space, Secure Boot, and Windows
  encryption or hibernation. Explain blockers and safe next steps in plain language. (2026-10-27: the installer's
  first page checks the computer (`sloth_installer.system.machine_check`): legacy BIOS mode blocks "Install" and
  says how to start in UEFI mode (the whole-disk install did not check this before; the helper refuses it too,
  before any disk is touched, `error.not_uefi`); less than 4 GB of memory and a laptop on battery are warnings;
  Secure Boot with an NVIDIA card is a note (Sloth Center asks for the key once after installing). Next to Windows,
  the disk survey already explained BitLocker, hibernation / fast startup, a disk to be checked, MBR, legacy mode and
  too little space; the disk list marks disks that are too small. Texts in all 50 languages. Tests:
  `tools/tests/test_machine_check.py`. Check on a real machine, also one started in legacy mode)
  2026-10-28, HP laptop: the battery warning stayed after the charger was plugged in; the first page now checks
  again every 3 s. Also from that install: with the 128-layer chunkah image the bar stood at 80% for minutes (the
  files are copied, bootc puts the system together and writes little); a new stage text says so ("Putting Sloth OS
  together… this can take a few minutes", all 50 languages). Both need a new ISO
- [x] Show the target disk and planned erase/resize/create/format/mount operations on the installer's confirmation page;
  the existing confirmation checkbox is required before applying changes. The temporary install partition is identified
  as mounted only during setup and deleted at the end.
- [x] Guide users through creating Sloth OS installation media, with a clear warning before erasing a USB drive.
- [x] **Medium** — With more than one display, let users choose the main display in the installer (idea, 2026-10-26):
  show the installer there, and carry the choice (main display, arrangement) over to the installed system's login
  screen and desktop.
- [x] **Large** — Help users selectively migrate personal documents and supported browser data from Windows, with a preview.
  (Done in 1.5: the folders with their sizes to tick, the bookmarks, the programs and Steam games; from another
  Linux too since 2.0, idea 8)
  (2026-11-10, first parts: the programs used on Windows offered in the wizard, and the Steam games copied without a
  new download; see "Moving over from Windows: programs and Steam games" at the top)
- [x] **Medium** — Show storage health warnings when supported, and help users back up important files if a drive may be failing.
  (2026-10-26, System health: the drives' SMART reports through UDisks, with a File backup button; check on a real machine)
- [x] **Medium** — Identify reclaimable storage, estimate the space to be freed, and let users review items before cleanup.
  (2026-10-26, a first step: the Disks page shows what uses the space, and Clean up also removes the system's
  temporary files and cached update data. 2026-10-27, the review: "Clean up…" first measures and lists the items
  with their size, each with a tick box: temporary files not used for a month (~/.cache, except Sloth OS's own
  folder: the self-healing logs and the shared knowledge; links are not followed), the Trash, components no app uses
  anymore (Flatpak), Windows installers already used (in the home folder, from the programs' records; not ticked by
  default, they are the user's own files), and the system's temporary files (rpm-ostree, administrator approval,
  size only known afterwards). Only the ticked ones are deleted; the result is the space really freed.
  `sloth_center/cleanup.py`, tests: `tools/tests/test_cleanup.py`. Check on a real machine)

#### Sloth Center, setup, and support
- [x] Add a system status page with OS version, update status, available storage, and a direct Feedback link.
- [x] Offer a short first-run guide to Updates, Programs, Games, backups, Feedback, and Disks; users can skip it or
  reopen it from the sidebar.
- [x] **Medium** — System and driver overview for graphics, audio, Bluetooth, and connected peripherals (2026-10-26):
  the Drivers and hardware page has the graphics card, Displays, Bluetooth (no adapter / off with "Turn on
  Bluetooth" / the connected devices with battery, "Pair a device"), Sound and Controllers. Bluetooth is read from
  BlueZ with a short timeout in the background: without an adapter the service does not start and asking it would
  wait (found on the developer machine). It follows the tray (refresh every 3 s while the page is open) and counts an
  rfkill block as off; "Turn on Bluetooth" lifts the block and sets Powered again while the adapter wakes up.
  Tests: `tools/tests/test_bluetooth.py`. Checked on a real machine (2026-10-26)
- [x] **Medium** — Application privacy overview (2026-10-26): Account and security → "App permissions" lists
  the Flatpak apps that can use the camera (all devices, or the camera portal), the microphone (the sound socket,
  or PipeWire directly) and the location (the location portal). It only reads; "Change app permissions" opens
  KDE's Flatpak permissions page (a switch here would also take the speaker or the game controllers away).
  Tests: `tools/tests/test_privacy.py`. Checked on a real machine (2026-10-26)
- [x] **Medium** — Add a security overview for disk encryption, Secure Boot, and updates, with plain-language guidance.
  (2026-10-26, a Security card on the System status page; check on a real machine, with and without encryption)
- [x] **Large** — Offer a privacy-reviewed diagnostic bundle for Feedback. Redact personal data, let users review it, and
  require their choice before attaching it. (Done in 2.0: idea 11, sloth_center/diagnostics.py)
- [x] **Medium** — Guided Wi-Fi troubleshooting (2026-10-26): System status → Network → "Check Wi-Fi". Step by
  step in plain language: is there an adapter (if not: Drivers and hardware), is it turned on (a key or switch on
  the computer, or "Turn on Wi-Fi"), is it connected ("Choose a network"), how strong the signal is, does the
  internet answer (a sign-in network: "Open the sign-in page"; no internet: restart the router). It reads
  NetworkManager and rfkill only. Tests: `tools/tests/test_wifi.py`. Checked on a real machine (2026-10-26); a hotel
  or train network not yet
- [x] **Medium** — Keep essential installation, recovery, and troubleshooting help available offline.
  (2026-10-28: Sloth Center → Help (`HelpPage.qml`), built in, nothing downloaded: Sloth OS doesn't start (the
  boot menu shows itself after a failed start, or Esc / Shift; the second entry is the previous version; "Reset
  this PC" in the same menu), an update caused trouble, no internet / Wi-Fi, a missing or overwritten file, a
  Windows program or game doesn't start, no sound, the screen looks wrong, installing again or on another
  computer (save the settings file first), asking for help. Each answer has a button to the page that fixes it
  (`openModuleById`). In every language the answers quote the page and button names from that language's own
  translations, so they match the screen. Check on a real machine)
- [x] (2026-11-07, the guest account, test branch) **Large** — Make temporary, limited guest accounts easy to create without exposing the owner's personal files.
- [x] (2026-11-07, Sloth Center → Accessibility, test branch) **Large** — Provide accessible controls for text scaling, contrast, screen reader, and keyboard navigation.
- [x] **Medium** — Manage startup applications (2026-10-26): Services page, "Programs that start when you sign
  in": the user's own autostart entries (Steam, Discord, … also those added through the Flatpak background portal)
  with their name, description and a switch (`Hidden=true`, as KDE's own settings do). The system's parts
  (/etc/xdg/autostart) are not listed, turning those off would break something. The startup impact is not shown:
  it cannot be measured reliably. "Add a program…" opens KDE's autostart settings: Steam's own "start with the
  computer" option cannot write there from its Flatpak. Tests: `tools/tests/test_startup.py`. Checked on a real
  machine (2026-10-26, Steam added and turned off)
- [x] (2026-11-07, Sloth Center → Power and battery, test branch) **Large** — Gather laptop power-saving and performance modes, display and sleep settings, and supported battery
  health or charge limits in one place, with clear effects on battery life and gaming.

#### Updates, backup, and recovery
- [x] **Quick** — Explain that updates download the needed system parts, their size varies, free disk space is needed, and a restart applies the new version.
- [x] **Medium** — Avoid restart prompts during user-defined quiet hours (2026-10-27): Updates → Quiet hours, on/off
  and from / to in whole hours (over midnight too). The notifications that ask for a restart (an update is ready,
  the NVIDIA driver is ready) do not speak then and come again when the quiet hours end (a one-time user timer,
  `systemd-run --user`); nothing restarts by itself. It goes into the settings file too.
  `sloth_common/quiet_hours.py`, tests: `tools/tests/test_quiet_hours.py`. Check on a real machine
- [x] **Medium** — Let users choose when the automatic updates download (uupd's timer; needs administrator approval).
  (2026-10-28: Updates → "When system updates download", an hour list. The first version set `uupd.timer`, but the
  image has no uupd (the HP did not show the card): the system update is `rpm-ostreed-automatic.timer` (an hour
  after start, a day after the last run, and 4:00 from Universal Blue's `override.conf`; never on a metered
  connection, the service's `ExecCondition`), and it does not wait for a busy computer, so that sentence went.
  `sloth-helper update-time <hour>|default` writes `zz-sloth-time.conf`, which clears every trigger and sets only
  the chosen hour (`Persistent`: at the next start if the computer was off); the name must sort after
  `override.conf`, `50-` did not (checked with `systemctl cat` in the image). Also under `sloth-helper-versions`;
  one approval per change (a list, not a spin box). App updates (`flatpak-system-update.timer`, 2 minutes after
  start) are not changed. Tests: `tools/tests/test_update_time.py`. Check on a real machine: `systemctl
  list-timers rpm-ostreed-automatic.timer` after choosing an hour)
- [x] Limit the download speed (2026-10-28; asked for again and again, it was missing from every system the
  developer tried). Neither rpm-ostree nor Flatpak can limit their own download, so it is on the connection:
  Sloth Center → System status → Download speed limit: a switch, any number with kbit/s, KB/s, Mbit/s or MB/s,
  and **always** (every download of the computer, the default) or **only while updates download**
  (rpm-ostreed and flatpak-system-update drop-ins: `net-limit update-start/update-stop`). No password:
  `sloth-helper-netlimit` has its own polkit action (org.slothos.helper.netlimit, allow_active yes), it can only
  slow the downloads down. tc's ingress policer on the interfaces with a default route
  (`/usr/libexec/sloth-os/net-limit`, logic in `sloth_common/net_limit.py`); `iproute-tc` was not in the image
  (that is why the limit asked for during the 1.2 ISO build did not work); a connection that comes up later gets
  it from the NetworkManager dispatcher (`90-sloth-net-limit`). Tests: `tools/tests/test_net_limit.py`. Check on a
  real machine: a speed test at 10 MB/s, Wi-Fi reconnect, "only while updates", no password prompt
- [x] **Medium** — Warn before large downloads on metered or mobile connections (2026-10-26): the Updates page shows
  the download size of the waiting update, and "Install update" on a metered connection asks first ("Download
  anyway" / "Later"). The automatic update (rpm-ostreed-automatic) already skips metered connections. The size: checked on a real
  machine (2026-10-26); the metered question (a phone hotspot) not yet
- [x] **Medium** — Smaller system updates (done in 1.2: chunked images, a typical update ~300 MB) (measured 2026-10-26 on ghcr): every build rebuilds all 23 of our own
  layers, so even a one-line change downloads about 2.3 GB (with the daily base image changes 3.8 GB) of the
  6.5 GB image; the two biggest are the gaming `dnf` module (~800 MB) and the umu/Proton script (~840 MB).
  Rechunking (BlueBuild `rechunk`, content-based layers) would download only what changed. The first update after
  the switch is a full download; check the installer (`ostree.final-diffid`) with a rechunked image first.
  Tried 2026-10-26 on the `test/chunked-oci` branch (`build_chunked_oci: true`, plus an install-test CI job):
  the first build worked (129 layers, 4.7 GB instead of 6.5 GB; `ostree.final-diffid` present, so the installer
  check passes), but every later build crashes in rpm-ostree 2026.2 when it uses the previous image as the
  baseline (`ostree-ext/src/chunking.rs:423` assertion, `left: 845, right: 0`). Wait for a fixed rpm-ostree, or
  try BlueBuild's `chunkah` option instead.
  `chunkah` (2026-10-27/28, same branch): every build works (128 layers, 4.5 GB image, the ISO 5.2 GB instead of
  7.05 GB); the CI install test passes; installed on the HP laptop from a test ISO and updated on it. Downloads: a
  one-line change ~1.05 GB, the whole 1.1.1 work 1.6 GB, a rebuild with nothing changed still ~1 GB (12 of 128
  layers differ every build: find which and make them reproducible). Before it goes to `main`: the build pulls
  `quay.io/coreos/chunkah:latest` every time, and a quay.io outage (502) failed a build (2026-10-28): pin a version
  if BlueBuild allows it; the installer's 80% step is longer with 128 layers (a stage text says so now). The HP
  laptop stays on the branch image for good: it is the preview machine, two steps ahead of the release.
  2026-10-28: `normalize-mtimes.sh` (fixed times for files changed in the last 3 days, before the initramfs and at
  the end): a rebuild with nothing changed went from ~1 GB to 353 MB (3 of 128 layers); the CI now also boots the
  installed disk in a UEFI VM (`sloth login:` reached).
  On a real machine (2026-10-28, the HP, from the chunkah ISO): the network folders commit (5793d74) came as an
  update of 3 layers, about 300 MB, and installed fine.
  chunkah pinned (2026-10-28): `BB_BUILD_CHUNKAH_VERSION: v0.7.1` in `build.yml` (the same image as `latest` then;
  the action has no input for it, the CLI reads the variable). It is still pulled from quay.io on every build
  (the CLI retries 5 times), so a long quay.io outage can still fail a build; a later build fixes it.
  Released as **Sloth OS 1.2** (2026-10-28, `main` = `v1.2`): the ISO 5.2 GB, the first update from 1.1 is a
  full 4.5 GB download (128 of 128 layers, as expected); the build tries a second time when a registry does not
  answer (ghcr.io 503 the same day).
- [x] Show backup availability and last backup time in Sloth Center (File backup page).
- [x] **Medium** — Let users schedule file backups, choose retention, and estimate required storage. (Closed
  2026-10-27: the backup runs every hour by itself (`sloth-home-snapshot.timer`, also caught up after the computer
  was off) and "Back up now" is on the page; the keep time is chosen there (2 weeks / 1 month / 3 months: every hour
  of the last day, then one a day, then one a week; the oldest go sooner when the disk is filling up). A separate
  schedule is not offered: a snapshot only stores what changed and takes a moment, so hourly is right for everyone.
  The storage is not estimated in advance: Btrfs snapshots share the unchanged data, so a number would be a guess;
  the Disks page shows the space really used ("System, earlier versions and other").)
- [x] **Medium** — Guide users through restoring a selected file (2026-10-26): File backup → "Restore a file…"
  (pick the file) or "Find deleted files…" (pick the folder it was in) opens the same "Previous versions" window
  as right-click in the file manager, for those who do not know that menu. Checked on a real machine (2026-10-26)
- [x] **Medium** — Verify backups by checking that the saved states can be read (2026-10-26): File backup →
  "Check the backup" reads back a sample of 300 files of the latest saved state (no password, nothing changed)
  and says in plain language whether all of them can be read; files the user may not read anyway are not
  counted as a fault. Tests: `tools/tests/test_backup_verify.py`. Checked on a real machine (2026-10-26)
- [x] **Medium** — Back up and restore Sloth OS settings after reinstalling or when moving to another machine.
  (2026-10-27: File backup → Sloth OS settings: "Save settings to a file…" / "Load settings from a file…". The file
  (readable JSON) holds Sloth OS's own settings files (sharing, the disc image choice, the display and sound profiles,
  where Windows programs go, the developer panel) and the look (color scheme, taskbar layout). Nothing personal.
  Loading writes only these files back (whatever the file says), keeps a program location only if that drive exists
  here, and sets the look again. `sloth_center/settings_backup.py`, tests: `tools/tests/test_settings_backup.py`.
  Check on a real machine)
- [x] **Medium** — Reinstall the apps too when loading the settings (2026-10-27): the settings file keeps the installed
  apps (their Flatpak ids); after loading, "Install them with Sloth Welcome" opens the wizard at the first app step
  with them ticked (`welcome-progress.json`, added to a selection already there; the passwords and sharing steps
  are not shown again). The wizard keeps only the apps its catalog knows and does not install again what is there.
  Windows catalog apps (e.g. Battle.net) are not in it yet. Tests: `tools/tests/test_settings_backup.py`. Check on
  a real machine
- [x] (2026-11-07, Games → Game saves, test branch) **Large** — Protect game saves, including saves without built-in cloud support; show backup status and help restore them.
- [x] **Medium** — Offer system rollback after an update from Sloth Center, with a clear explanation and restart
  flow (already on the Updates page: the explanation, a confirmation that files and settings are kept, then
  "Restart now"; earlier versions can be kept and started there too)
- [x] **Large** — Before significant settings or driver changes, offer a recoverable state and a clear way to revert.
  (Done 2026-11-19: idea 10, restore points on the Updates page)

#### Gaming, devices, and connectivity
- [x] Roblox (2026-10-29, a Reddit comment: "roblox studio" stopped someone from switching): Roblox blocks its
  Windows version on Linux, so the Sloth Welcome offers the community apps instead: **Sober** (the games, runs
  Roblox's Android version natively; ~3.3 M installs on Flathub) and **Vinegar** (Roblox Studio under Wine; works,
  with rough edges). Both are unofficial: Roblox could block them. Icons from Flathub, texts in 50 languages
  Later the same day Vinegar was replaced by the official Roblox Studio installer (`win.robloxstudio`, like the
  game launchers): it runs in the .exe handler with a working login (see below), Vinegar crashed a lot (Reddit)
- [x] Logins through the browser for Windows programs (2026-10-29, Roblox Studio through the .exe handler: it starts,
  but the login never came back). The browser hands the result back with a link (`roblox-studio-auth:…`) that the
  program registered in Windows; Linux did not know it. Now the .exe handler reads the link types from the program's
  registry after installing and on every start, and registers a hidden handler (`sloth-url-<program>.desktop`,
  `sloth-exe --open-url`) that gives the link to the program, joining it if it runs. Works for every such program
  (battlenet:, uplay:…), not only Roblox. Also: Microsoft Edge WebView2 (which installers bring for these logins)
  no longer counts as the installed program and gets no Start menu entry. Tried on the HP the same day: the
  Roblox Studio login works, without Vinegar. Known rough edge: the maximize button does nothing (Wine undoes the
  maximized state, KWin rules "ignore requested geometry" and "obey geometry restrictions" did not help), but
  resizing works and Studio opens in a large window (it does not remember a size). Note: every Proton window has the class `steam_app_default`, so a
  KWin rule by class would hit every Windows program
- [x] (2026-11-13, KDE's pages inside Sloth Center → "One settings app" above, test branch) **Medium** — "Two settings apps" (2026-10-29, a Reddit comment): Sloth Center and KDE's System Settings live
  side by side, like Windows' Control Panel and Settings. Suggested: Sloth Center's pages as KCMs inside System
  Settings (https://develop.kde.org/docs/features/configuration/kcm/). KCMs are C++ plugins and Sloth Center is
  Python, so not as a rewrite now; first make the two find each other: a "Sloth Center" entry in System Settings
  (a .desktop entry in its sidebar), an "All settings" button in Sloth Center, and a look at which KDE pages
  duplicate a Sloth Center page (hide or link them). Later: whether some pages could be real KCMs
  Decision (2026-10-30): the real merge (one settings app) is set aside. Estimate: Sloth Center is 18 pages
  (~5800 lines of QML, ~7700 of Python); each page would need a C++ KCM wrapper and its Python backend rewritten in
  C++ or moved behind a D-Bus service, with KDE's gettext translations, about 3–6 weeks, and every Plasma update
  could break it. A middle way if it comes back: each Sloth Center page as its own entry in System Settings' sidebar
  that opens Sloth Center at that page, about 1–2 days
- [x] **Large** — Add an optional gaming mode that applies performance and notification settings while a game runs, then
  restores normal settings when it closes. (Done in 2.0: "Game mode", idea 1)
- [x] **Medium** — Performance display for frame rate, system load, and temperatures (2026-10-26): the per-game
  "Show FPS and performance while playing" (Games page, MangoHud) showed the frame rate and the CPU and GPU load;
  turning it on now also writes a MangoHud.conf with the CPU and GPU temperatures and the memory, for Windows
  programs and in Steam's Flatpak folder, only where there is none yet. Tests: `tools/tests/test_overlay.py`.
  Check on a real machine (a Steam game with the FPS display on)
- [x] **Medium** — Test and select controllers, microphones, and audio output devices before gaming (2026-10-26):
  Drivers and hardware → Sound: choose the speakers or headphones and the microphone (the default for games and
  calls), "Play a test sound", "Test the microphone" (records four seconds, says whether it heard anything, plays
  it back), and a muted microphone can be unmuted. The controllers were already there (list, battery, pairing,
  "Test the buttons"). Tests: `tools/tests/test_sound.py`. Checked on a real machine (2026-10-26)
- [x] **Medium** — Share concise, community-informed game fixes with version details and a way to report outdated guidance.
  (2026-11-25: every shared setting says how many players it worked for and the month of the newest report:
  ProtonDB's summary ("reports", "last", seed/protondb.py in the knowledge repository) and Sloth OS machines'
  ("machines", "last", the Worker's export). Outdated guidance: a setting that failed on 2+ Sloth OS machines and on
  more than a quarter of them is "disputed" in the export; machines skip it, also when it comes from ProtonDB, and
  "Will it run?" says it was reported not to work anymore. Sloth Center → a game's "What's wrong with the game?":
  "It worked for 12 other players, last confirmed in September 2026", and "It starts, but doesn't work right" counts
  the fix in use as failed (reported with the Steam games switch on) and tries the next one. 6 texts in 50
  languages; tests: test_steam_doctor (15), test_game_check; the Worker's export tried with wrangler dev; the card
  checked offscreen in English and Hungarian. The knowledge repository's scripts and workflows are English now)
- [x] **Large** — When a game fails or crashes, offer a readable diagnostic summary and relevant, verifiable fixes.
  (Done in 2.0 for Steam games: "What's wrong with the game?", idea 3; Windows programs had it before)
- [x] **Medium** — Help users move supported game libraries between drives without downloading again, updating launcher paths.
  (2026-10-28, Steam: Games → each Steam game shows its drive and size, and "Move to another drive…" lists Steam's
  own folder, the libraries Steam has, and a `SteamLibrary` folder on every other internal Linux drive (USB sticks
  left out). `sloth_common/apps/steam_library.py` moves what Steam's storage manager moves: the files, the Proton
  environment (`compatdata`, part of the saves), the shader cache and workshop content, then the manifest last, and
  updates `libraryfolders.vdf` (registering a new library with its `libraryfolder.vdf`). Same drive: a rename;
  another drive: copy, size check, only then delete the old one; a failed copy leaves the game where it was. The
  Flatpak Steam gets a user filesystem override for the new library. Steam must be closed (the page offers it).
  Tests: `tools/tests/test_steam_move.py` (rename, copy, a copy failing halfway, refusals, a manifest pointing
  outside the library). Heroic / other launchers: not yet. Check on a real machine with a second drive)
- [x] **Quick** — Show network status and latency, with basic guidance when the connection may affect online play (2026-10-23, Sloth Center's System status page).
- [x] **Medium** — Help configure NAS devices and shared folders, preserving the connection after restart when requested.
  (2026-10-28, Disks → Network folders: the computers that share folders on the network are found by themselves
  (Avahi, `avahi-browse _smb._tcp`, the same as Dolphin's Network place), or an address is typed the way Windows
  writes it (`\\NAS\Photos`), or `smb://`, `nfs://`, `sftp://`. "Add" puts it in KDE's side panel
  (`user-places.xbel`, so Dolphin and every file dialog show it, after a restart too) and opens it; KIO's sign-in
  window remembers the password in KWallet, which keeps the connection over a restart, and kio-fuse gives the
  files to non-KDE programs as paths. No administrator rights, no fstab. `sloth_center/netfolders.py`; tests:
  `tools/tests/test_netfolders.py`. Checked on the HP with the Unraid NAS at home (2026-10-28). A computer that
  shares no folder (Unraid: "Export: No") answered with a password prompt that could never work: now the shares
  are listed first (`smbclient -L` as a guest), and the page says it shares nothing, or which folders it has,
  instead of adding it)
- [ ] (On demand, the user, 2026-11-25: LocalSend covers it until someone asks for more) **Large** — Allow consent-based file sharing with another device on the local network without a cloud service.
  (The small version is in 2.0: LocalSend in Sloth Welcome, idea 9; our own is still open)
- [x] **Medium** — Monitor refresh rate, VRR and HDR for gaming (2026-10-26): Drivers and hardware → Displays.
  Each monitor by its own name (EDID), its refresh rate now and the highest at the same resolution with a "Use
  144 Hz" button (found on a real machine: a 144 Hz monitor running at 100 Hz), and switches for VRR and HDR only
  where the monitor supports them, through kscreen-doctor. After a change it asks "Keep?" and goes back by itself
  after 15 seconds, as KDE's own display settings do. The resolution stays in "More display settings".
  Tests: `tools/tests/test_display.py`. Checked on a real machine (2026-10-26)
- [x] **Medium** — Let users save and quickly switch display and audio profiles, such as desktop, TV, or headset setups.
  (2026-10-27: Drivers and hardware → Display and sound profiles. A profile is the monitors' state (on or off, size,
  refresh rate, position, scale, main one) and the default speakers / headphones and microphone, saved with a name
  from the current setup and applied with one click through the Displays card's "Keep this setting?" (going back
  puts the sound back too). Only connected monitors are changed, a missing one is left out and named; a profile
  that would turn every screen off is not applied; the mode is found again by size and refresh rate.
  `sloth_center/profiles.py`, tests: `tools/tests/test_profiles.py`. Check on a real machine, also with a TV)
- [x] **Medium** — Maintain hardware and game compatibility notes, including which GPU, controller, and settings worked well.
  (2026-10-28, together with the "Will it run?" idea: Games → "Will it run?", a search over ~20 000 games. Marks:
  🟢 runs well (85%+ of the reports say it works), 🟡 runs but may have issues (50%+), 🟠 often doesn't start,
  🔴 blocked by its makers (AreWeAntiCheatYet "Denied": "Not Sloth OS's fault…") or by its anti-cheat ("Broken"),
  🦥 tested by Sloth OS, ⚪ too few reports. Each result says how many players report it working, the share per
  GPU vendor (AMD / NVIDIA / Intel), the anti-cheat, a Linux version, and whether the shared knowledge has a
  working setting (applied by itself; no "Proton" wording). Installed Steam games show their mark too. Data: the
  knowledge repository's `games-index.json` (monthly, `seed/games_index.py` from ProtonDB (ODbL) and
  AreWeAntiCheatYet (MIT); `sloth-tested.json` by hand), downloaded weekly by Sloth Center and kept for offline use.
  `sloth_common/game_check.py`; tests: `tools/tests/test_game_check.py`. Controllers are not in the data
  (ProtonDB has no controller field); a later step could add them to `sloth-tested.json`)

### Sloth OS 1.0 released (2026-10-21)
The repository is public (`Sloth-OS-Linux/sloth-os`), the daily build is back on, the installer ISO is on SourceForge
(`1.0/sloth-os-1.0-x86_64.iso`, 6.2 GB, SHA-256 `ed01d760…a4ddbe`), and the website has a download page with system
requirements and a USB guide. Since the release the whole repository is in English (comments, documentation, commit
messages); Sloth Center's translation keys are English sentences.
- [x] Make the two images public on ghcr.io (2026-10-21; it needed "Public" under the organization's Settings → Packages →
  Package creation first); installed machines update without signing in
- [x] Redeploy the shared knowledge Worker (2026-10-21; the feedback issues' text is English now)
- [x] **Sloth OS 1.0.1** (2026-10-21): the installer no longer offers the Ventoy stick it runs from as an install target
  (tested in a VM with Ventoy 1.1.18), and Windows installers count as done as soon as the installed program runs
  (Battle.net's login window). ISO on SourceForge (`1.0.1/sloth-os-1.0.1-x86_64.iso`, SHA-256 `e0729d30…71bf3`), the
  website's download page points to it

### Next steps (2026-10-20 evening, in order; details below)
**Required before publishing**
1. [x] File backup and "Previous versions" (To do, item 8): done (2026-10-20), the test below
2. [x] Resetting the computer from Sloth Center: done and tested on a real machine (2026-10-20); the boot menu
   variant later
3. [x] **The whole test on a real machine, after a full reset, with the latest image** (below: "Test after the
   2026-10-20 reset")
4. [ ] Old (BIOS-only) machines (To do, item 2): after 1.0 (decision: 2026-10-20, 1.0 is UEFI only)
5. [x] A new ISO with squashed layers once the system is ready (including the installer fix: black screen after 90%)
6. [ ] Native-speaker review of the translations (To do, item 7): it will come through feedback
7. [x] Last: making the repository public, daily build, ISO hosting (To do, items 3–4). The website already exists:
   https://github.com/Sloth-OS-Linux/sloth-os-linux.github.io

### 2026-10-20 evening: what happened (in short)
- **VM test** on the 13:36 image (Welcome, Battle.net, EA app, Ubisoft, Updates, File backup, zram): the bugs found
  are fixed (EA Start menu and recipe, the Previous versions buttons, Wine sample programs, Programs browser, Games
  drop-down), details below ("Bugs of the VM test")
- **New:** Feedback from Sloth Center (live: `Sloth-OS-Linux/feedback`, in 50 languages), password-free "Back up
  now", Welcome continues after an interruption, reset from the boot menu (the files stay)
- **Installing next to Windows in a VM:** two serious bugs fixed (the boot loader went onto the Windows EFI partition;
  the boot menu did not come up on any machine, because `${cmdpath}` was empty). Installer fix: needs a new ISO
- **After fingerprint + PIN the login screen did not start** (on the developer's machine): authselect removed
  `with-altfiles`; fixed, and at startup it also repairs machines already broken
- Website: real screenshots, a Sloth Center section, FAQ (feedback); shared knowledge: EA recipe (PR #1, merged)
- Decisions: 1.0 is for UEFI machines only (BIOS later); parental controls and Windows programs in Discover after 1.0

### Summary of 2026-10-21 evening (the 14:01 ISO, installer `c466ce8` + image `887dcf1`; on two USB sticks)
**Tried on a real machine (HP), works:** encrypted whole-disk install, Welcome continuing after an interruption,
Sloth Center on the taskbar, PIN and fingerprint (without a false error message), boot menu and reset (a backup before,
warnings), feedback with a log (#5), File backup and Previous versions, EA app (the installer does not spin), Games page,
muting, Heroic/Epic, zram, taskbar balloon on the right, WoW Classic from Battle.net.
**Still open:**
- [x] Running Welcome again on an existing system (ticks, current appearance): works well on the new install
- [x] **Installing next to Windows (with and without encryption):** the loop-disk tests pass for both (below); a real
  Windows VM was not run, which the user accepted as sufficient for now (2026-10-22)
- [x] NVIDIA machine (at home, the developer machine: RTX 5060 + AMD iGPU): Drivers and hardware page, Secure Boot MOK
- [x] Steam takeover, firmware in Discover
- [x] **Support (Ko-fi, `ko-fi.com/slothos`, 2026-10-21):** a quiet link on Sloth Center's Feedback page and on Welcome's
  last page (in 50 languages; the address is in the text too, in case there is no browser), README, `.github/FUNDING.yml`
  (GitHub "Sponsor" button), the website's footer and FAQ
- [x] **Moved to the Sloth-OS-Linux organization** (2026-10-21): `sloth-os` and `sloth-os-knowledge` moved, the
  secrets stayed, the first build to the new place (`ghcr.io/sloth-os-linux/sloth-os(-nvidia)`) is fine. The packages
  are still private: set them public in Package settings when going public. The old images under the
  personal GitHub account can be deleted after the final ISO
- [x] **ISO hosting: SourceForge** (2026-10-21, free, unlimited, with mirrors): sourceforge.net/projects/sloth-os,
  user `slothos`; upload with SFTP/rsync (`frs.sourceforge.net:/home/frs/project/sloth-os/`), the key on this
  machine: `~/.ssh/sloth_sourceforge` (tried). Metadata, categories, logo done
- [x] (Left as it is, the user, 2026-11-25: if anyone objects, the name changes then) Checking the name by hand (TMview, SZTNH); web search 2026-10-21: there is no operating system called "Sloth OS"

### The test of 2026-10-21 (real machine, reinstalled from the morning ISO, `d43e36f`)
The ISO was built locally (`out/sloth-os.iso`, 08:33, from the `latest` image, with the installer fix in it).
1. [x] **Image version:** fresh ISO, the `d43e36f` image
2. [x] **Welcome interrupted:** continues from there, remembered everything
3. [x] **Sloth Center on the taskbar**
4. [x] **Fingerprint + PIN:** the PIN works. For the fingerprint "administrator password needed", and after enrolling,
   unlocking with a finger does not work. Checked in a container: it is correct (it turns on `with-fingerprint` next to the
   PIN profile too), but **the login screen's (`plasmalogin`) PAM uses `password-auth`, which has no fingerprint**:
   after a restart the finger never works, only on the lock screen (`kde-fingerprint`) and for approvals. To clarify:
   where it was tried (after a restart / Win+L), what the exact message was, and whether the switch stayed on
5. [x] **Boot menu:** comes up with Esc, the entry is in the system's language (English), it runs
6. [x] **Feedback:** "Couldn't send it" with a log attached. **Fixed:** Sloth Center cut the log to 500 KB in raw
   bytes, the service looks at the whole request (576 KB); JSON encoding blew up the non-ASCII characters and the
   backslashes of Wine logs, so a 413 came back. Now it keeps the encoded request under the limit (tried on the live
   endpoint: old encoding 413, new 200). The tries are in the feedback repository: #2, #3, #4 (closed). Try again on a real machine
7. [x] **File backup:** "Back up now" without a password, the Previous versions buttons, restoring: all good. Request: a
   backup is needed before a reset. **Done:** in "Keep my files" mode the reset makes a saved state by itself (also when
   started from the boot menu); in "Remove everything" mode a warning (the backups on the machine are deleted too),
   a Pika Backup button, and you can only go on after ticking "I have saved what I need". Website: FAQ and home page
   (`sloth-os-linux.github.io`)
8. [x] **EA app:** installs, it is right in the Start menu, starts from there. **Bug:** at the end of the installer the EA
   app starts, the installer does not exit until then, and the .exe handler spins ("still downloading a few components")
   until the EA app is closed from the taskbar. **Fixed:** the end of the install is now watched while the installer runs
   (if the installed program certainly exists and already runs: done); the still running installer is not killed, it is
   waited for in the background; Welcome's queue moves on meanwhile (`sloth-exe: queued-done`). Instead of the
   misleading "download" text, "Finish the installation…" as soon as the installer runs. Try again on a real machine
9. [x] **Games page:** the upscaling drop-down is right
10. [x] **Balloon:** in the mac-like layout it still comes from the top left corner (from the "start" button). Likely cause:
    Wine aligns it inside the work area, below the panel with a top panel, but `wine-balloons` looked for it within
    64 px of (0,0). **Fixed:** it measures from the work area's corner, with a bigger margin when scaled. Check it in the
    Windows layout too. WoW Classic starts from Battle.net
11. [ ] If there is time left: zram is good (22.4 GB compressed reserve with 15 GB of memory); firmware in Discover not
    yet; Steam takeover later
- [x] HP laptop with encryption: fine (2026-10-21 afternoon, tried again)

#### Second round (2026-10-21 afternoon, with the `5bec760` image)
- [x] HP + encryption good; reset: the warnings show, everything works; EA installer good;
  muting: gone; Heroic works with the Epic account
- [x] **Fingerprint:** turns on, works perfectly after a restart, but Sloth Center shows a red error ("administrator
  approval needed"). On the real machine `authselect` returns an error code while switching (it does not happen in a container).
  **Fixed:** the helper checks whether the feature really switched, the error text goes to the log
- [x] **Feedback still did not go out:** Cloudflare blocks Python's default User-Agent ("Python-urllib")
  (403, error 1010), the request did not even reach the service. **Fixed:** a custom User-Agent (tried on the endpoint:
  it reaches the service). Again on a real machine
- [x] **Balloon in the mac-like layout still at the top left** (at the sloth head). The service is in the image and turned
  on. **Fixed / investigation:** it watches the top left third (the small windows of tray icons are skipped), a fallback
  recognition from `_NET_WM_PID`, and it logs everything (`wine-balloons`: "balloon: …" / "popup window, left alone: …");
  tried on Xvfb. If it is still wrong on a real machine: Save log, and the `wine-balloons` lines will tell
- [x] **Running Welcome again on an existing system** (request): the already installed apps with a tick and an "Already
  installed" label (Flatpak: their folder; Windows program: the .exe handler's records, with a Start menu entry), they are
  not installed again; the current color scheme and taskbar layout are the defaults (from Plasma's settings). Tried
  offscreen in the image
- [x] Feedback with a log: works (#5); fingerprint: fine
- [x] **The encrypted install failed with the 12:52 ISO** ("Something went wrong while copying…"): yesterday's
  `hide_other_esps` asked for the partition numbers with `lsblk`, and the open encrypted layer (`/dev/mapper/
  sloth-root`, without a number) came first in the list → TypeError, the copy did not even start (the morning ISO did
  not have this yet). **Fixed:** the number comes from the kernel (`/sys/class/block/<partition>/partition`); tried on a
  loop device with an open LUKS. New ISO
- [x] **Install test in a container** (`tools/tests/install/`: `all.sh [full|full-enc|win|win-enc]`, on the podman machine
  or on Linux, as root; in the live image, on a loop disk, from the ISO build's storage; UEFI faked). Result 2026-10-21 (14:01 ISO):
  - full-enc and full: the install runs (about 12 minutes), LUKS2 opens with the password, language/keyboard/time zone/account fine.
    There was no boot loader on the EFI partition, because it ran without UEFI (the faked UEFI run is still to do)
  - **win and win-enc: they run, 0 errors** (2026-10-21 evening, on Linux: `SLOTH_BUILD_DIR=/mnt/adatok/sloth-iso-build
    SLOTH_TEST_DIR=… all.sh win win-enc`; UEFI faked, the helper from the repository): NTFS shrinks from 100 to 55 GB, intact,
    the file on it unchanged; the boot loader on its own EFI partition, the Windows EFI partition untouched, the
    Windows entry in the boot menu, the menu is shown; LUKS2 opens with the password, crypttab and `rd.luks.uuid` fine; local
    time. Still to try on a real Windows machine (whether Windows starts afterwards, the boot menu)
  - **Retest 2026-10-22, current source:** fresh ISO built with Podman storage on the data disk; `win` passed 18/18 checks,
    `win-enc` passed 22/22. Both verify the Windows EFI partition and NTFS user file stay intact. The custom-storage test
    runner now gives the live container the same graphroot path as the host. A real Windows VM was not run; the user
    considers the loop-disk results sufficient.
  - Note: on WSL the disk files go to C: (the WSL disk is sparse, the test runs fstrim after each case); once
    C: filled up (1.4 GB), and WSL crashed. One case needs about 15 GB of free space
- [x] The installer's error page: a "Save log…" button (by default onto the plugged-in USB stick), instead of the `/tmp` path (in 50 languages)
- NVIDIA: will turn out at home; until then the website says "at your own risk, not tested yet". Next to Windows: soon.
  Steam takeover later

### Test after the 2026-10-20 reset (latest image, real machine)
Checked in advance in a VM (2026-10-20 evening, the 13:36 image, `71b9b89`, encrypted disk, open network); what was
fine there needs to be checked only once on a real machine:
- [x] (fixed 2026-10-20 evening, below) **Welcome, interruption:** in a VM (restarted suddenly while Steam was installing): Welcome starts from the beginning,
  the choices (language, apps) are lost, it does not mark the already installed apps (it offers them again). Choosing them again, it ticks
  the installed ones at once and installs the rest; the end is fine. It works, but it is inconvenient: see below, bugs
- [x] **First .exe on a fresh system:** in a VM the Battle.net installer appeared within 20 s (2026-10-20)
- [x] **Battle.net:** in a VM it installs, starts, the login window comes; starting a game on a real machine (needs an account)
- [x] **EA app:** in a VM it installs from Welcome and starts (2026-10-20). Bugs (fixed, below): it did not get into the
  Start menu, the helper programs were ticked on the list. On a real machine: whether it starts from the Start menu, also
  after the EA app's own update (when closed it had just updated: the link already pointed to the new version)
- [x] **Ubisoft Connect:** in a VM it installs, starts, stays open (1 minute), the Start menu entry is right
- [x] **Taskbar balloons:** without signing in none of the launchers goes to the taskbar; on a real machine, with an account
- [x] **Updates page:** in a VM the version is right (Sloth OS 1.0 (Fedora Atomic 44) · date), after a check it says
  "up to date" (correctly), the previous version can be restored; the system update runs with a signature (`ostree-image-signed`).
  The "there is a new version, but it says up to date" bug was only shown by the old (10-19) image, before updating
- [x] **Snapshots and "Previous versions":** in a VM: 2 saved states after "Back up now"; the overwritten file is the original
  after Dolphin right-click → "Previous versions" → Restore. Bug (fixed, below): the buttons had no text
- [x] **zram** (Advanced settings): in a VM after "Larger" and a restart 7.7 GB → 11.6 GB (with 8 GB of memory)
- [x] **Steam takeover and migration:** needs a Steam account (on a real machine)
- [x] **Firmware:** whether the BIOS/firmware shows on Discover's Updates page (fwupd); nothing to check in a VM
- [x] **Sloth Center on the taskbar:** whether it is there for a new user (after the reset); for existing users it does not
  appear by itself (only when changing the layout), that is how it was in the VM
- [x] **Installing next to Windows, in a VM** (2026-10-20, with a "Windows" test disk: GPT, a Windows EFI partition
  with `bootmgfw.efi`, MSR, an 80 GB NTFS with 2 GB of data; the 10-19 ISO, with the fixed installer helper). Good: recognition
  ("Has Windows on it", "Next to Windows" by default, max. 57 GB), the confirmation page, shrinking and installing (without a
  black screen), NTFS intact (the files are there), the clock (`adjtime: LOCAL`), the boot menu for 5 s, with Windows in it (the
  chainloader reaches the Windows boot loader) and "Reset this PC". **Two bugs, fixed:**
  - The boot loader went onto the **Windows EFI partition** (bootupd picks the disk's first EFI partition, not the
    mounted one), ours stayed empty, the boot menu's files went nowhere. Fixed (`sloth-install-helper`,
    `hide_other_esps`): for the duration of the install the other EFI partitions' type is "Microsoft basic data", then back
  - **The boot menu did not come up on any machine** (neither after a failed start nor next to Windows): `custom.cfg` used
    `${cmdpath}`, which is empty there because of bootupd's `configfile` (checked in the GRUB console). Fixed
    (`grub-custom.cfg`): our own EFI partition is found by `search --file /EFI/fedora/sloth-boot.env` (`sloth_dir`,
    exported for the menu entries). Existing machines get it with the next image (`boot-env ensure-config`)
- [x] The installer's confirmation page says that after shrinking, Windows may show "Scanning and repairing drive"
  on its first start, and tells the user to keep the computer plugged in until it finishes.
- [x] A new ISO with the installer fix (`hide_other_esps`); then on a real machine, next to a real Windows (tester)
- Later, when there is a machine / tester: an NVIDIA machine (the gaming machine), a BIOS-only machine, printer and scanner

**Bugs of the VM test (2026-10-20 evening)**
- [x] **After turning on fingerprint and PIN the machine did not get to the login screen** (2026-10-20 evening,
  real machine; reproduced in a VM). Not PAM: on every change (fingerprint, PIN, work account) authselect
  rewrites `/etc/nsswitch.conf`, and without `with-altfiles` it removes `altfiles` from it; on an Atomic system the
  system users (including the login screen's `plasmalogin` user) are in `/usr/lib/passwd`, so the
  login screen exited at once ("getpwnam_r( "plasmalogin" ) username not found"). Fixed (`sloth-helper`):
  `keep_altfiles` after every authselect change (at `select` right away), and `sloth-login-repair.service` at startup,
  before the login screen, also on machines already broken. In a VM: after the fix the login screen comes back,
  and one can sign in with a PIN with fingerprint turned on too. On a real machine: fingerprint + PIN again
- [x] **EA app: it did not get into the Start menu.** `EADesktop.exe` was on the list twice (from the main and the `compatibility32`
  folder), the entry's name is made from the file name, so the ticked row created it and the unticked one deleted it right away.
  Fixed (`sloth_exe/controller.py`, `confirmShortcuts`): an unticked row does not delete what a ticked one asks for
- [x] **EA app: the helper programs (App Recovery, Error Reporter, Updater) were ticked, EADesktop was not.** There was
  no EA recipe. Fixed: the `ea-app` recipe (`recipes.json`, `updated` 2026-10-20; prefer `eadesktop.exe`, the helpers
  skipped); it must go into the shared knowledge repository too (otherwise the newer downloaded file overrides it)
- [x] **EA app: the Start menu would have pointed to the versioned folder** (`EA Desktop\13.809.0.6322\…`), which disappears
  after the EA app updates. Fixed (`detect._via_link`): instead of the versioned path, the one through the link next to it
  (`EA Desktop\EA Desktop\EADesktop.exe`); with equal scores the shallower path without a version number wins. Test:
  `test_ea_app_versioned_dir`
- [x] **Wine's sample programs (Iexplore, Wmplayer, Wordpad) in the Start menu chooser.** In a new environment they are created
  while the installer runs, so they looked like "new" .exe files. Fixed: `detect.WINE_BUILTIN` filters them out
- [x] **"Previous versions" window: empty buttons, a window without a title.** Python cleaned up the translator object
  (`Cannot call method 't' of null` in the log). Fixed (`versions.py`): it stays in a variable
- [x] **Sloth Center → Programs → "Install a program…":** the browser did not open in the Downloads folder
  (`StandardPaths is not defined`). Fixed: `import QtCore` (`WinProgramsPage.qml`)
- [x] **Sloth Center → Games: the upscaling drop-down is empty.** `indexOfValue` ran before the model was loaded.
  Fixed (`GamesPage.qml`)
- [x] **File backup: "Back up now" asked for a password** in the "only for risky things" mode too. Decision (2026-10-20): it should
  not ask. Fixed: `sloth-helper-backup` (only `snapshot-now`), its own polkit action (`org.slothos.helper.backup`,
  `allow_active: yes`; like Windows' File History). Deleting and the settings still need a password
- [x] **Welcome after an interruption** continues where it was (2026-10-20): `welcome-progress.json` (step, language,
  chosen apps, appearance, password choice, the finished apps and the queue of Windows installers); interrupted while
  installing: at the last category, with the same choices (the installed ones are done at once); interrupted at the end:
  it offers the Windows installers again; deleted at the end. Tried offscreen (real controller, fake installer);
  on a real machine: a restart in the middle of Welcome after the reset
- [x] Welcome, sharing step: removed the stale "Windows programs" parenthetical; the page is called "Programs" now.
- [x] System health, in a VM: "Machine Check Exception Logging Daemon" did not start (a VM has no MCE); check on a real
  machine whether it comes up; if only in a VM, do not report it in a VM

**Open bugs (small)**
- [x] Mute: it unmutes by itself (2026-10-20, based on a `pactl subscribe` + `alsactl monitor` log). Not the
  key: PipeWire's AirPlay discovery (`pipewire-config-raop`) added every Mac on the network as a sound output
  (school Wi-Fi, ~20 devices); on a Wi-Fi change and every few seconds afterwards new outputs came, and each of them
  lifted Plasma's "mute everything" state. Fixed: the package is removed from the image (`slim-image.sh`).
  Check on a real machine after the update: mute, Wi-Fi off and on, whether it stays muted
- [x] Installing the first .exe on a fresh system was "loading" for minutes (2026-10-20, real machine, after reinstalling). By
  default umu looks for the latest UMU-Proton and runtime on every start, and if the bundled one is not the latest,
  downloads them first. Fixed (`backend.local_runtime`, `runner.py`): in the foreground the latest Proton on the machine (or the bundled
  one) starts (`PROTONPATH`), the runtime is not updated (`UMU_RUNTIME_UPDATE=0`); updating stays in the background
  (sloth-windows-prepare). Check on a real machine
- [x] Sloth Center on the taskbar by default (next to Dolphin and Discover; for a new user and when changing the layout)
- [x] The taskbar balloon of Windows programs (e.g. Battle.net, EA app when minimized to the tray) came from the top left
  corner of the screen (2026-10-20, real machine). Wine puts the balloon in the middle of the tray icon's window; on Plasma these
  (invisible) windows are in the top left corner because of xembedsniproxy. Fixed: `sloth-wine-balloons.service`
  (`/usr/libexec/sloth-os/wine-balloons`, libX11 through ctypes, waits for events) moves the popups of Wine's explorer.exe that land there
  to the bottom right corner of the work area, above the tray icons. Tried on Xvfb; check on a real machine
- [x] Sloth Center, Updates: after a check / install, Sloth Center had to be reopened to see the new version
  or the pending restart (2026-10-20). It read the state from the D-Bus proxy's cache, which only updated
  late. Fixed: it always asks directly (`Properties.Get`), and looks again 2 and 8 s after an operation.
  Check on a real machine
- [x] Log noise: every 30 seconds "BAT0: chmod … charge_control_*_threshold failed". Universal Blue's
  `99-thinkpad-thresholds-udev.rules` did not check whether the file exists (an HP has none). Fixed (2026-10-20):
  a fixed rule of the same name in `/etc/udev/rules.d` (only if the file exists; it works the same on ThinkPads)
- [x] On a Hungarian system Sloth Center showed most texts in English ("Updates", "Open"): the translation catalog
  laid the English fallback over Hungarian too, and Sloth Center's hu.json only had a few lines (back then the
  Hungarian text itself was the key). Fixed (2026-10-20, `sloth_common/i18n.py`); since 2026-10-21 the keys are English
  and hu.json is a full translation
- [x] **Sloth Center, Updates: "up to date" although there is a new version** (2026-10-20, real machine): Sloth Center
  looked at the "ref-has-new-commit" field of rpm-ostree's CachedUpdate, which is always false for a container image; there
  "manifest-diff" (added / removed layers) shows the new version. Until then only the automatic background update
  brought the new one. Fixed (`updates.py`, `update_available`)
- [x] **rpm-ostree crash during an update** (2026-10-20, real machine: "Bus owner changed … daemon crashed", the
  download was interrupted; before it in the log "Forcibly closing transaction due to timeout", then a core dump in
  `deploy_transaction_execute`). Cause: Sloth Center did not close the connection at the end of the transaction (the command-line
  rpm-ostree does), the service forcibly closed it after 30 s, and a newer operation running then crashed. Fixed
  (`rpmostree.py`, `Transaction._close`): for the operations of Updates, Advanced settings, Drivers and the Developer panel
  too. Check on a real machine: after an update check there is no more "Forcibly closing" in the log
- [x] **A notification about an update prepared in the background** (2026-10-20, at the user's request): the automatic update
  quietly prepared the new version, and it looked as if the update came "only after a restart". Now a Plasma
  notification says so ("An update is ready … it installs at the next restart", with a "Restart now" button), once per
  version: `sloth-update-notify.path` (when `/run/ostree/staged-deployment` changes) and at login
  (`sloth_center/update_notify.py`). Tried with a fake rpm-ostree; check on a real machine that the path unit starts
- [x] Boot loop with an encrypted disk: it was a user error, not the system's (2026-10-20: tested again, it works)
- [x] Installer, account page: the password fields' placeholder is English ("Password"). It is Kirigami's own text and does
  not follow the installer's language change; emptied (the label is there), for the encryption password fields too (2026-10-20)
- [x] Welcome without internet: "Skip" did not move on. Not a bug: in the first (browser) step without a choice the
  "You did not choose a browser" question comes deliberately; in the VM fast repeated clicking opened and closed it
- [x] "Save log": the file name was Hungarian on an English system too. Now in the interface's language, ASCII letters only (2026-10-20)
- [x] **Battle.net: opens, closes after ~30 s (code 3)** (2026-10-20, based on the program's own logs):
  a 32-bit program, and there was not a single 32-bit library on the system (Fedora's wine-core is 64-bit only).
  The runtime passes the system's graphics driver to the program; for a 32-bit one there was nothing, so it got no
  Vulkan (`VK_KHR_surface` missing, DXVK: "Required instance extensions not supported"), the built-in
  browser engine's GPU process exited, and the program crashed. The runtime's 32-bit helper did not start either
  ("i386-linux-gnu-capsule-capture-libs … No such file": the file exists, `/lib/ld-linux.so.2` was missing).
  Fixed: `mesa-dri-drivers.i686`, `mesa-vulkan-drivers.i686` (gaming.yml; ~400 MB), on NVIDIA the driver's 32-bit
  part (`nvidia-32bit.sh`, check in the CI log). It probably affected the other 32-bit installers too.
  Also: the .exe handler does not remember a setting as "working" for a program exiting with an error code within 45 s.
  **Tried on a real machine (2026-10-20, ed2bd39 image): Battle.net starts, WoW Classic installs.** Still to check:
  starting the game from Battle.net
- [x] **EA app: solved** (2026-10-20, real machine: it installed and started on the 8th try). The installer copies the files
  into the `EA Desktop\EA Desktop` folder, then one of its own steps renames it to `EA Desktop\<version>\EA Desktop`,
  and asks for a link in the old place; Wine 10 does not create it, and the next step (starting the service) comes
  within milliseconds. Fix: `sloth_exe/stagedlinks.py` – while an EA installer or the EA app runs, it watches the folder
  with inotify, and right after the rename (~1 ms) puts a Linux link in its place (Wine follows it); before starting it
  points it at the latest version (the EA app's updates switch the same way). Test: `tools/tests/test_stagedlinks.py`.
  With Proton 11 (Wine ≥ 10.19, real links) the fix becomes unnecessary by itself, it does not get in the way.
  **In general, for every program** (2026-10-20 afternoon): Wine 10 writes every skipped link request into the log
  (`fixme:file:CreateSymbolicLinkW (L"<link>" L"<target>" …): stub`); the .exe handler used to silence it (`fixme-all`),
  now it turns the `file` channel back on, and creates the link by reading the line (`stagedlinks.from_log_line`: only
  inside the program's environment, never overwriting an existing file, with Windows-style case handling). Through the log
  this arrives a few milliseconds later than the watcher that worked for EA, so EA keeps its own; for the other programs it is enough
  **Still to check:** through the .exe handler (Welcome / double-click), installing and starting a game, the EA app's update
- [x] (EA app works, the user, 2026-11-25) **EA app – the investigation** (2026-10-20 morning, real machine, with umu-run, with detailed logs):
  - INST-14-1627: at the end the MSI cannot start `EABackgroundService` (`service_start returning 2`, the
    file is not under `…\EA Desktop\EA Desktop\`). Cause: the EA app installs with **symbolic links**
    (`EAX_DISABLE_SYMLINKS="0"`; the files into a versioned folder, `EA Desktop\EA Desktop` is only a link), and the link is
    not created under Wine. Lutris' ea-app-standard recipe works around this too (it takes the error code as success, then
    moves the versioned folder into place)
  - `EAX_DISABLE_SYMLINKS=1` on the installer's command line: the installer accepts it, then **sets it back to 0 itself**
  - The MSI can be extracted: `EAappInstaller.exe -layout C:\eamsi -quiet` (got it: EAapp-13.809.0.6322-16067214.msi).
    Directly (msiexec, from a .bat file, with all of the installer's parameters, `EAX_DISABLE_SYMLINKS=1`): the file copy
    starts, but one of EA's own steps (CustomActionData: InstallAction=Install…) stops with 1603
  - GE-Proton11-11 (`PROTONPATH=GE-Proton`), the original installer: it stops right at the start, at `JunoInitializeSession` (a .NET step),
    with 1603; before that `mscoree … installroot`: the environment has no wine-mono
  - **The cause** (2026-10-20, looked into): UMU-Proton-10.0-4 is built on Wine 10.0, where `CreateSymbolicLinkW` is only a
    stub: it reports success but creates no link (the same symptom with the EA app's updates: thewaryfox.com,
    2026-02-08). Wine has link support since 10.19 (reparse points); Valve's Proton 11.0-2e (2026-10-09) explicitly
    brings EA app fixes too. There is no UMU-Proton 11 yet (the latest: 10.0-4), there is GE-Proton11 (see above, the .NET step)
  - **Two ways:** (A) filling in the missing link on our side, independent of Proton: during the install a watcher
    puts a Linux link to the versioned folder in place of `EA Desktop\EA Desktop` (Wine follows it), and before starting we
    always point it at the latest version (because of the EA app's updates). Test: `ea-proba7.sh` (2026-10-20).
    (B) Proton 11, once there is a UMU-Proton 11, or GE-Proton11's .NET problem is solved
  - Earlier ideas: (1) Lutris' way: accept the installer's error, and put the versioned folder in place (for this one
    needs to know where the files are before the rollback: stop it before the rollback, or save them after the file
    copy); (2) GE-Proton 11 with wine-mono (`winetricks`/`mono` into the environment), because links may work there;
    (3) the `CustomActionData` step's own log (EA ProgramData/Logs)
- [x] **Epic:** the new installer (EpicInstaller-20.3.3.exe, from the website) fails its own signature check under Wine
  ("Certificate CN does not match 'Epic Games Inc.'"). Decision (2026-10-20): Heroic instead of Epic and GOG. The two
  Windows launchers were removed from Welcome, Heroic's description says why we recommend it; whoever opens the Windows
  installer anyway gets Heroic recommended by the .exe handler too (below)
- [x] **Teams (MSTeamsSetup.exe):** a .NET installer, it crashes under Wine (Mono); the new Teams does not run under Wine
  anyway. Fixed (2026-10-20): the .exe handler recognizes popular installers that have a Linux version
  (`sloth_common/apps/native.py`, ~40 programs, a local list, works without internet too), and recommends that from Discover; the
  Windows install stays available next to it. Three kinds of text: "fits better" (e.g. Discord, Chrome),
  "the Windows one does not work reliably here" (Teams, Steam), and Epic/GOG -> Heroic, with the reason
- [x] (Both work as they are, the user, 2026-11-25) EA app, Ubisoft Connect: whether they need `LAUNCHER_STUBS` (the test decides)
- [x] `tools/tests/test_apps.py`: 4 tests failed: /tmp is tmpfs here, where the library rightly does not allow Windows programs;
  the test's temporary folder is on disk now (`~/.cache`), all 30 pass (2026-10-20)

**Later**
- [x] (After 1.0; decision: 2026-10-20; steps 1–3 done 2026-11-06, see "Parental controls" at the top) Child account and parental controls. Survey (2026-10-20), about 3–4 times the work of today's file backup:
  1. Creating a child account (not an administrator) from Sloth Center: small
  2. Restricting apps: malcontent 0.14 (it is in Fedora 44) – filtering by age rating, forbidding installs,
     forbidding single apps; Flatpak (and so Welcome) respects it, Discover to be checked. Our own interface in Sloth
     Center (malcontent-control is GNOME's): medium
  3. Screen time and bedtime: malcontent only keeps records, enforcement is in GNOME, there is none on KDE;
     we need our own (warning notifications, locking / signing out at the end, signing in only in the allowed
     time): bigger
  4. Web filtering: a family-friendly DNS only for the child's account (or malcontent's NSS module), turning off the browsers'
     own DNS (DoH) with a policy: medium, a lot of testing
  Suggested order: 1+2+3 in one round, web filtering separately
  Until then a "Coming soon" menu item shows it in Sloth Center (Parental controls, 2026-10-20)
- [x] (Not planned, the user, 2026-11-25) Our own Flatpak repository for the apps from GitHub (e.g. ArtCraft), so Discover updates them
- [x] Not needed (2026-10-27, measured on the laptop: `btrfs filesystem du` shows 0 B exclusive for
  `compatibilitytools.d`, so the `--reflink=auto` copy already shares its blocks with the image's copy; a link
  would also break Proton, which writes `dist.lock` and `default_pfx` into its own folder, and a newer bundled
  Proton would remove the old one under programs pinned to it).
  A link instead of the duplicated copy of Proton (about 1.4 GB on disk). Plan (2026-10-20): first check on the machine
  whether it really takes space (`windows-runtime-seed` already copies with `--reflink=auto`); if so, a link to the bundled
  copy instead of the Proton folder (Proton does not write into its own folder), the runtime (Steam Linux Runtime)
  stays a copy, because umu updates it in place. Small work
- [x] **Feedback from Sloth Center** (2026-10-20, at the user's request). **Live (2026-10-20 evening):**
  - [x] Worker: `POST /v1/feedback` (a GitHub issue with the `feedback` + kind labels, the text in a code block, 5 a day per address)
    and `GET /v1/feedback/log/<id>` (the log only with `LOG_TOKEN`, for 30 days, the `feedback_logs` table). Tried with a fake D1
    and GitHub, then live too (test issue #1: labels, the log 401 without the token, readable with it)
  - [x] Sloth Center: a "Feedback" page under System health (`feedback.py`, `FeedbackPage.qml`; the log from
    `health.write_log`, its end, max. 500 KB). Works on a real machine (#5)
  - [x] Repository: `Sloth-OS-Linux/feedback` (English README), labels: `feedback`, `bug`, `idea`, `other`. Private
    since 2026-10-30 (it was public): people write their e-mail address or name into the description without
    reading the note. The Feedback page's note (50 languages), the repository's README and the website's FAQ say so
  - [x] Going live: the `feedback_logs` table (with `--command`; the `--file` import gives a permission error with the OAuth token),
    `GITHUB_TOKEN` (fine-grained, only writing Issues of the feedback repository; **replace it before it expires**), `LOG_TOKEN` (on the
    machine: `/mnt/adatok/sloth-dev/feedback-log-token`), `FEEDBACK_REPO` in `wrangler.toml`, `wrangler deploy`
  - [x] Translation into all 50 languages (2026-10-20; the other languages are machine quality, also for the native review)
  - [x] The website's FAQ: Sloth Center → Feedback
  - Reviewing together here: `gh issue list -R Sloth-OS-Linux/feedback -l feedback`; the log:
    `curl -H "Authorization: Bearer $(cat /mnt/adatok/sloth-dev/feedback-log-token)" <link>`
- [x] **A verified update indicator** (2026-10-22): on Sloth Center's Updates
  page a green tick, "Verified updates ✓ – the system only accepts updates signed by Sloth OS"
  (`ostree-image-signed` in the running version's origin); if it is not turned on, a warning
- [ ] Work account: Entra ID; opening the password store (KWallet) with a PIN / fingerprint (details below, Sign-in)
- [x] Bringing Steam games into self-healing and the shared knowledge (2026-11-25, see "Steam games and the shared knowledge")
- [x] Reset from the boot menu (below, item 8)
- [x] (After 1.0; decision: 2026-10-20) Windows programs in Discover (details below; done 2026-11-25 on the Updates page instead)

### Important: the test of 2026-10-16 still ran with the old image
The tested ISO (`out/sloth-os.iso`) was made on 2026-10-16 at 08:17, when the registry's `latest` tag still pointed to the
image of 2026-10-15 22:31 (`35e4c9d`). The fixes of 10-16 (below) only got into `latest` at 11:33;
that is why "Sloth OS 44" still showed, and why Battle.net behaved the old way. **A new ISO
only after pushing the current work and the CI build.** The version running on the installed machine: Sloth Center →
System health → Save log (its start now shows the running image too).

### Done 2026-10-19: unified Windows app management (the requests of the 2026-10-16 evening test)
Tried with unit tests (`tools/tests/test_apps.py`, on Linux, without Qt and Wine) and by loading the Qt modules,
**not yet on a real machine**.
- **A shared application library** (`sloth_common/apps/`: library, menu, winreg, detect, steam): the .exe handler and
  Sloth Center use the same (the earlier double folder reading is gone)
- **A visible place: `~/Applications/<program>/`**: `windows/` (the program's Windows environment), `.sloth/app.json`
  (data), a "Program files" link to the installed files, the folder's icon in Dolphin. The place can be set in Sloth
  Center (only a Linux file system; a clear message for NTFS/exFAT/FAT), the programs
  can be moved (the Start menu entries stay valid). From the old place
  (`~/.local/share/sloth-os/windows-programs`) they move over once, with a rename (running programs stay)
- **Recognition after installing:** from the registry's "Uninstall" entry the real name ("Battle.net"), publisher,
  version, install location; the launcher from the shortcuts, the registry's icon or scored .exe files (the
  updaters, crash reporters, uninstallers drop out; the same name only once). The install is only done when nothing
  runs in the program's environment any more. If it is not certain: a "Another file…" browser. At the end "Start"
- **An already running program:** does not start again ("X is already running"); if something else runs in its environment (e.g. the launcher, and the user
  starts a game), it joins that (`runinprefix`), it does not wait until it ends
- **Sloth Center → Windows programs:** Start, Files, Start menu, Repair (deleting the remembered start
  settings), Reinstall, Move, "Install a program…", the programs' location
- **Steam takeover:** adding the Windows programs added to Steam by hand (`shortcuts.vdf`) without
  reinstalling: "Through Steam" (only an entry, Steam starts it) or "Take over" (a reflink copy of Steam's
  environment, Sloth starts it from there). Neither touches Steam's files; we never start Steam's environment
  with our own runner
- **Dolphin 128 TB:** the loop device of composefs (the system's read-only image, since Fedora 42) showed as a nameless
  volume; a udev rule hides it (`/usr/lib/udev/rules.d/90-sloth-udisks.rules`), the
  system partition's name is "Sloth OS". Display only, mounts are not touched. Check on a real machine
- **Save log** (System health): at its start the running image, the disks, the mounts and the loop devices
- **Epic:** the 64-bit client starts instead of the 32-bit launcher (as in Lutris)
- **Translations:** the new texts in all 50 languages

### Done 2026-10-16 (the morning test's bugs, details below, "The morning test's result")
Everything pushed; tried with simulation / unit tests, **not yet on a real machine** (the 10-16 ISO did not have them
yet, see above).
- **Welcome:** the apps install one by one, in order, with the total download size; a Restart button at the end;
  refreshing the taskbar icons on closing
- **.exe handler:** installs a program only once (Open / Reinstall); Battle.net starts with the client
  (until now the client closed too when the launcher exited)
- **Steam's first start:** a Plasma notification while Steam downloads itself
- **Version number:** "Sloth OS 1.0 (Fedora Atomic 44)"

### Next test (a new ISO after the CI build of the 2026-10-19 changes)
- [x] **Welcome:** 4–5 apps at once: they install in order, one by one; the label is only "Installing X…" and the progress bar
  (without the size since 2026-10-19, at the user's request); no double row; Restart at the end, then the icons on the taskbar; whether the icons are right without Restart too
- [x] **Steam:** whether the notification comes on the first start ("Steam's first start", "x MB downloaded"), whether it disappears when
  Steam opens; then `bootstrap_log.txt`. 2026-10-19: it works, it shows it right
- [x] **Battle.net:** install, start from the Start menu; whether it stays open; signing in, installing and
  starting a game; only one entry in the Start menu
- [x] **.exe handler:** opening the same installer again says "already installed", Open starts it
- [x] **Application library:** after installing, Battle.net is in the `~/Applications/Battle.net/` folder (in Dolphin
  with the program's icon, with "Program files" in it); its name is "Battle.net" (not "Battle Net"); on the choice list one
  entry is ticked; the "Start" button starts it. An installer that exits as a downloader (e.g. Battle.net,
  EA app): the .exe handler waits for the actual install. The background log: `~/.cache/sloth-os/apps/<program>/naplo/`
- [x] **An already running program:** starting it again from the Start menu while Battle.net runs says "already running"; starting a game
  from Battle.net (and from the Start menu, if there is an entry) while Battle.net runs
- [x] **Sloth Center → Windows programs:** Start, Files, Start menu, Repair, Move (to another folder,
  whether it starts from the Start menu afterwards), changing the location to an NTFS USB stick (a clear message), Remove
- [x] **Steam takeover:** a Battle.net added to Steam by hand appears among "Programs added to Steam";
  both "Through Steam" and "Take over"; afterwards it starts from Steam the same way too
- [x] **Migration:** a program in the old place (`~/.local/share/sloth-os/windows-programs`) is under
  `~/Applications` after the update, and starts from the Start menu
- [x] **Dolphin:** there is no nameless 128 TB drive among the Devices; the system partition's name is "Sloth OS"
- [x] **Save log** (System health): its start shows the running image and the disks
- [x] **System information:** "Sloth OS 1.0 (Fedora Atomic 44)"
- [x] **Open questions for the test of the 2026-10-19 ISO** (answers here; tick what is fine). Fine so far: fingerprint,
  PIN, the encrypted disk's padlock password prompt (the dots fixed):
  - [x] Compressed memory reserve (Advanced settings): after changing it and restarting, does it show the new size?
    (not tested yet)
  - [x] Does the PIN work on the lock screen (Win+L) too, not only at login? Yes, everywhere
  - [x] System information: does "Sloth OS 1.0 (Fedora Atomic 44)" show? "Sloth OS 44" was on Sloth Center's Updates
    page ("Current version"): it was made from rpm-ostree's version label ("44.2026…"). Fixed: from the system version's
    own os-release (PRETTY_NAME); for an update not downloaded yet "Sloth OS" + date
  - [x] Welcome, several apps at once: do they install in order, one by one? Yes; Vivaldi installed too. The
    Restart button at the end works
  - [x] System update: has there been one? Was everything fine on the Updates page? Yes, fine
  - [x] Battle.net again, after the background preparation: does its own installer come up (see the bugs below); because
    of the boot loop (below) it did not get this far yet
- [x] The rest of the morning test: encryption, updates with signature verification, an NVIDIA machine, next to Windows (needs a tester)
  (2026-10-29: next to Windows done on a real computer, see "Installer, next to Windows"; NVIDIA works with Secure
  Boot off; encryption and signed updates were checked earlier)
- [x] Watching the still open bugs (2026-10-20: all solved): muting (which button: key / tray icon; when does it come back: by itself, on a
  notification's sound, on changing the volume, at login?), Discover updating the fresh apps (what did it update:
  the app itself or an extension, e.g. `GL.default`?), Vivaldi from Welcome (the error message in the saved log)

### Done 2026-10-15 afternoon and night (details at the phases)
Everything pushed; most of it is only tried with simulation and on a loop device, **not yet on a real machine / in a VM**.
- **The bugs of the first real-machine test fixed:** the live system's language after "Try", Welcome's status texts,
  icons after installing, Battle.net (see below, "Earlier (2026-10-15)")
- **A self-healing runner for Windows programs** (phase 2): recognition (umu database, Steam AppID), recipes (Battle.net,
  Ubisoft Connect, Epic, GOG Galaxy), diagnosis from the background log (missing DLL → component, Vulkan error → WineD3D…),
  self-healing with other settings and Proton versions (with a Btrfs snapshot), rollback after a Proton update
- **Shared knowledge** (phase 2): Cloudflare Worker + D1 (`sloth-os-knowledge.slothos.workers.dev`), the public
  `Sloth-OS-Linux/sloth-os-knowledge` repository (hourly export, a monthly ProtonDB base: 287 games, daily watching);
  sharing only with permission (a new step in Welcome, a switch in Sloth Center); described in the README
- **Installer** (phase 4): installing next to Windows (shrinking or free space, recognizing BitLocker / fast startup / BIOS,
  a visible boot menu with Windows, a local-time clock), disk encryption (LUKS2, separate /boot, a password prompt with the
  chosen layout and a padlock icon)
- **Installed system:** the automatic NVIDIA version (in the background, with a notification, with a Secure Boot key), signed
  updates (both variants' signatures accepted, switching older installs once), protecting the boot order
  next to Windows, notifications in the top right corner, `sloth-center --page <page>`
- **Translations:** every new text in all 50 languages (Welcome, installer, Sloth Center)

### Morning test (a new ISO after today's CI build)
On a real machine and/or in a VM; whatever does not work comes back here as a bug.
- [x] **Live system:** after choosing a language, "Try" → the desktop comes up in the chosen language; notifications at the top right
- [x] **Installer, whole disk:** a plain install; then the same **with encryption** (a padlock icon at boot, the password works with the
  chosen layout, e.g. "z"/"y" for Hungarian; after a wrong password it asks again)
- [x] **Installer, next to Windows** (in a VM with a Windows disk or an NTFS + EFI test disk): the survey and
  the slider, the explanations (e.g. hibernated Windows), the install, the Windows entry in the boot menu, Windows
  still starts afterwards, the clock is right in both systems. 2026-10-29: installed next to Windows on a real
  computer with the 1.2 ISO, everything worked. The website (Download, FAQ, Getting started, Press) and the press
  kit no longer say it was tried on few real Windows computers
- [x] **First start:** quiet boot, hidden GRUB (a visible menu next to Windows), the account from the installer, Welcome
- [x] **Welcome:** the new "Sharing experiences" step (yes / no, Next only after a choice), installing the apps
  (what it downloads / installs, "x / y MB"), the icons show right away, Steam on the taskbar with its icon
- [x] **.exe handler:** installing Battle.net and starting it from the Start menu (whether it keeps running), a simple .exe, a game;
  the background log (since 2026-10-19 `~/.cache/sloth-os/apps/<program>/naplo/`) and the remembered setting
  (`~/Applications/<program>/.sloth/app.json`)
- [x] **Sloth Center:** the Windows programs page (sharing switch), the Drivers page, looking through the other pages
- [x] **Updates:** whether a system update goes through with signature verification (`rpm-ostree status`: `ostree-image-signed`);
  whether the old install on the test laptop switches by itself (`sloth-signed-updates`)
- [x] **On an NVIDIA machine** (if one is at hand): it downloads the NVIDIA version by itself, notifies, and that runs after a restart
- [x] Where the names "Fedora" or "Universal Blue" still show (login screen, Discover, System Settings)

### The morning test's result (2026-10-16, real machine, USB stick, whole disk, without encryption)
Fine: the live system and its language, a plain install, quiet boot, hidden GRUB, login, Sloth Center.
Still to do: encryption, next to Windows (needs a tester, there is no Windows machine), an NVIDIA machine.
Bugs found (we fix them one by one):
- [x] **Welcome, installing apps (big bug):** the process shows the apps all over the place. The same app (e.g.
  Steam) appears several times, sometimes with the same size, and one cannot tell whether only the display is wrong, or
  it really downloads it several times. Request: install from top to bottom, one by one. Downloading may go in parallel,
  but the text only says "Installing …", it should not mention the download. Fixed (tried with simulation,
  still to test on a real machine): the cause was a single shared transaction (every extension showed with the app's name);
  now a separate transaction per app, a size survey before it, the label "Installing X…", below it "330 MB / 430 MB"
- [x] **The end of Welcome:** there should be a restart button, so everything loads properly. Done (test on a real machine):
  if an app was installed, Restart is the main button with a short explanation; "Let the fun begin!" stays too
- [x] After closing Welcome, the taskbar still shows the generic icons instead of the apps' icons (fine after a restart).
  Fixed (test on a real machine): before pinning to the taskbar, `kbuildsycoca6` and an icon reload signal
  (`/KIconLoader iconChanged`); if that is not enough either, the Restart button solves it
- [x] **.exe handler (big bug):** it lets the same program be installed twice (or more), and it appears in the Start
  menu several times too. Fixed (still to test on a real machine): if the program already exists (the same name
  or the same installer file), "X is already installed.", Open (by default) or Reinstall into the same
  folder; no new folder (`-2`, `-3`) and no new Start menu entry is made. The old duplicates stay, they can be deleted by hand
- [x] Battle.net still does not start, it behaves the same as before. No data arrived in the shared knowledge
  (no export in the `sloth-os-knowledge` repository until the morning of 2026-10-16), check whether the system sends reports.
  The likely cause is found and fixed (test on a real machine): Proton's `waitforexitandrun` mode waits for the previous
  session before starting, not for the child processes, and umu also only waits for the started process.
  "Battle.net Launcher.exe" starts the client and exits; then the runner stops, and the client's window
  disappears too (from Steam it worked because Steam waits for every process). Now the client (`Battle.net.exe`)
  starts directly (`quirks.launch_target`, like Lutris' Blizzard recipes); the self-healing data belongs to the
  client, so the old, mistaken "does not work" entries do not count
- [x] .exe handler: if a program already runs and the user starts it again, because of `waitforexitandrun` the new start
  waits until the previous session ends ("Starting…"). Fixed (2026-10-19, test on a real machine): if the same
  program runs, "X is already running"; if something else runs in its environment, it joins that (`runinprefix`)
- [x] (EA app and Ubisoft Connect work, the user, 2026-11-25) Check whether the other launchers (EA app, Ubisoft Connect, Epic, GOG Galaxy) also hand over to another
  process; if so, `quirks.LAUNCHER_STUBS`. Done for Epic (2026-10-19: the 64-bit client instead of the 32-bit
  launcher, as in Lutris); the EA app (`EALauncher.exe`) and Ubisoft Connect (`UbisoftConnect.exe`) run with the launcher in Lutris
  too, for these the test decides
- [x] Steam (Flatpak) did not open: it loaded for about 10 s, then nothing. Later it started after all, just when
  the user added the "Battle net" entry instead of Battle.net to the Start menu in Sloth Center (it may be
  a coincidence, but it took very long). Likely cause: on its first start Steam downloads its own client
  without a window. Now a Plasma notification says so ("Steam's first start", "x MB downloaded") if Steam does not
  open within 15 s, and the notification disappears when Steam's window appears
  (`sloth_center/steam_first_run.py`, `sloth-steam-first-run.path`). Test on a real machine, and check
  `~/.var/app/com.valvesoftware.Steam/.local/share/Steam/logs/bootstrap_log.txt` to see whether this really was the cause
- [x] (2026-10-20: not caused by encryption, solved) Installed with an encrypted disk, the machine sat on the logo for half an hour (report of 2026-10-19). The image's initramfs is
  fine (crypt, systemd-cryptsetup, the Plymouth password prompt, lock.png, layouts); waiting forever on the logo
  points to the password prompt (systemd waits for the password without a timeout), the small padlock probably went unnoticed or was not
  visible. Fixed: a bigger padlock and an input line. At the next test: whether it shows, and what Esc shows
- [x] On the encrypted disk's password prompt squares showed in place of the typed characters (the initramfs font has no "●").
  Fixed (2026-10-19): the dots come from an image (dot.png), not from text
- [x] (Battle.net has run perfectly for a long time, the user 2026-11-25) Installing Battle.net after a fresh (encrypted) install: "Preparing the Battle.net installation…" for 20 minutes, the
  Battle.net installer itself did not come up (test of 2026-10-19). Likely cause: the background preparation starting 3 minutes
  after login (`sloth-windows-prepare`, downloading Proton and the runtime) ran with the "idle" disk priority,
  which almost stops next to other disk work (installing apps, encryption), and umu quietly waited for it.
  Fixed: the .exe handler takes it over at the start (stops the one running in the background, and continues in the foreground,
  with visible progress), in the background "best-effort" priority 7; after 60 s of silence a "Still working…" text. Watch
  at the next test; if it happens again: Save log (with the `sloth-windows-prepare` log in it)
- [x] (2026-10-20: it was a user error, tested again, it works) **Starting with an encrypted disk: after the password the machine restarts** (2026-10-19 evening, on a machine installed
  from the afternoon ISO, not on the first start). The padlock password prompt appears, after typing the password the machine's
  (BIOS) logo comes again, then the password prompt again. The user reinstalls. Questions: does it start with the previous
  entry in the GRUB menu (Esc at boot); was there a system update or an NVIDIA switch before (a change that takes
  effect after a restart); does the GRUB menu appear by itself after the failed start. According to the user there
  was a change "effective after a restart / login" before, they do not remember which; they did not change anything in
  the Advanced settings. Reinstall from a fresh ISO.
  VM test (2026-10-19 evening, the 20:30 ISO, Hungarian layout, encryption): install, first start (padlock, dots,
  login screen), automatic login in Welcome, Restart, password: straight to the desktop. The boot loop
  did not come up; the VM has no NVIDIA and there was no system update, watch these on the real machine
- [x] **Installer: a black screen at the end instead of the "Restart" page** (VM test 2026-10-19). The install
  went through, but when deleting the work partition (`finish_partitions`) systemd stopped `var-tmp.mount`, and with it
  `basic.target` (RequiresMountsFor=/var/tmp) and the live desktop, installer included. Cause: the work partition was
  bind-mounted over /var/tmp, so var-tmp.mount was bound to the partition. Fixed: it is mounted as an overlay
  (according to systemd the source is "overlay", not the partition; tried in a VM), needs a new ISO. With the 20:30 ISO
  the install is fine too: if the screen goes dark after 90%, after waiting 2 minutes the power button restarts it
- [x] Installer, account page: the password fields' placeholder is English ("Password"); fixed 2026-10-20 (see above)
- [x] **The update failed with "Something went wrong"** (2026-10-19 evening, on the HP, even after two restarts): on a new
  push CI cancelled the running build, which by then had already pushed `latest`, but could not sign it;
  the machines updating with signature verification reject the unsigned `latest`. Fixed: on the main branch a running build
  is not cancelled (`cancel-in-progress` only for PRs); Sloth Center shows a clear message for this error
  ("The latest update is not available yet…")
- [x] **.exe handler: not a single Windows program install started** (2026-10-19 evening, real machine, unencrypted
  install): "Still working…" spun for half an hour. According to the log Proton and the runtime were downloaded within
  1 minute; when starting the install `AttributeError: 'App' object has no attribute 'slug'` (runner.py, a leftover of the
  morning's application library rework, `program.id` instead of `program.slug`). Fixed, and any unexpected error
  while starting the runner now shows an error page instead of spinning on. Smoke test with Qt
- [x] .exe handler: an unfinished install (the installer did not run to the end, only the folder and the recipe's setting were
  created) was "already installed", Open started nothing. Now only a finished install counts (a Start menu entry
  or the recognition's data); the new install goes into the unfinished folder, no duplicate
- [x] Sloth Center's "Save log" file name is Hungarian (`sloth-os-naplo.txt`), on an English system too; fixed 2026-10-20 (see above)
- [x] `tools/tests/test_apps.py`: 4 tests fail on this machine (before the 2026-10-19 fix too), check it; fixed 2026-10-20 (see above)
- [x] **Proton and Steam Runtime in the image from the factory** (2026-10-19, the user's request): UMU-Proton-10.0-4 and
  the Steam Linux Runtime (sniper 3.0.20261007.263965) pinned, with checksums (`files/scripts/windows-runtime.sh`,
  `/usr/share/sloth-os/windows-runtime`, 2.2 GB unpacked). On first use `windows-runtime-seed` copies them into the
  user's folder (the .exe handler's "Preparing the first start…" step and sloth-windows-prepare),
  afterwards umu starts without internet too, and updates in the background. Tried locally (copying, pv-verify: OK);
  test on a real machine: a fresh install, an .exe without internet. The ISO's size: at the end with squashing
  (`SLOTH_SQUASH=1`) and, if needed, reduce it otherwise
  - [ ] Later: a factory template environment with the most common components (e.g. vcrun2022), if the tests say it is needed
- [x] Welcome without internet: "Skip" does not move on on the app pages (VM, 2026-10-19); not a bug (see above)
- [x] The mute button mutes, but it does not stay that way: the volume comes back to the previous one, something overrides it. 2026-10-19:
  it came up again; muting lifts almost immediately as soon as any button is pressed (keyboard).
  The cause was AirPlay discovery (see above, "Open bugs", 2026-10-20)
- [x] **Dolphin, Devices: the nameless 128 TB drive** (2026-10-19 evening, based on the user's pictures and the saved
  log): not a loop device (the machine has none), but the system's root itself, the composefs overlay mounted on /.
  Of the overlay mounts KDE Solid deliberately shows the one mounted on / (for live systems), and it can only be hidden with the
  `x-gvfs-hide` option in /etc/fstab (there is no upstream fix). Fixed:
  `sloth-hide-root-overlay.service` adds the line `composefs / overlay ro,noauto,x-gvfs-hide 0 0` (on existing
  machines too). Tried in a VM: `StorageAccess.ignored = true`, after a restart systemd-remount-fs is fine.
  The 128 TiB is the recursive size in "Properties", including the virtual size of /proc/kcore. Besides, the system partition
  showed under the name "root" (Dolphin shows the file system's label, the udev name has no effect): the new installer gives it a
  "Sloth OS" label; on earlier installs "root" stays
- [x] **Reporting a successful start did not work on an encrypted disk** (VM, 2026-10-19): `boot-env` took the parent of the
  /dev/mapper/… root (the partition) as the disk, "No EFI partition.", sloth-boot-ok.service
  failed, so the boot menu would have come up on every start. Fixed: the disk from the chain of ancestors (`lsblk -s`)
- [x] Dolphin, Devices: the SSD's size shows as 128 TB. First fix (2026-10-19, not enough, see above): the
  nameless entry was the loop device of composefs (the read-only system image since Fedora 42); the 128 TB
  is probably the virtual size of /proc/kcore in the root's size calculation. A udev rule hides it
  (`90-sloth-udisks.rules`), the system partition's name is "Sloth OS". If it still shows at the test: Save log, at its
  start the disks and the loop devices
- [x] (2026-10-20: it was a faulty base package update, solved) Discover also updated the apps just installed from Welcome (e.g. Steam) (check why).
  Likely cause (2026-10-19): the base image's automatic app updater (`flatpak-system-update.timer`, 2 minutes after
  power-on) ran during Welcome. Now it is skipped while Welcome runs; watch at the test.
  Test of 2026-10-19: according to the user it only updated some Fedora base package (probably a
  Flatpak runtime, e.g. the Fedora Platform or `GL.default`), not the apps; so it is fine
- [x] The system's name is "Sloth OS 44" (Fedora's version number shows): Sloth OS should get its own version number (e.g. 1),
  and somewhere (e.g. in System information) it should show that it is based on Fedora Atomic. Done (check on a real
  machine): "Sloth OS 1.0 (Fedora Atomic 44)" (`branding.sh`: VERSION, PRETTY_NAME; VERSION_ID stays 44;
  `/etc/xdg/kcm-about-distrorc`: UseOSReleaseVersion)

### To do, in order of importance
**Required before publishing:**
1. [x] **The test above to the end, and fixing the bugs found.** There are many big new features that we only tried with
   simulation; before publishing all of them must work on a real machine. Still open from the morning test's bugs
   (in order): muting (the volume comes back; our code does not touch the volume, it must be observed on a real machine),
   Discover updating fresh apps, checking the other launchers (`LAUNCHER_STUBS`). Dolphin 128 TB and
   restarting a running program fixed (2026-10-19), check at the test. (2026-10-21: the real-machine test passed)
2. [ ] **Old (BIOS-only) machines** (after 1.0; decision: 2026-10-20, 1.0 is UEFI only)**:** whether the USB stick starts in BIOS mode, installing on a BIOS machine (the whole-disk
   install already has the BIOS boot partition); next to Windows on BIOS may stay with a "not supported" explanation
3. [x] **Making the repository public** and turning the daily automatic build back on (`.github/workflows/build.yml`), done
   2026-10-21. It is what lets installed machines get updates without signing in (once the ghcr.io packages are public too),
   and lets the installer check that updates are available without `--skip-fetch-check`.
   - [x] Secrets and personal data in the repository's whole history (2026-10-19): gitleaks (113 commits, all branches):
     no hits; manual search (e-mail, name, machine name, own paths, IP addresses, keys): every commit with the GitHub
     noreply address; `deploy-vm.sh` (`0fede6b`) only contains a VM-internal address (`10.0.2.100`);
     `SB_PASSWORD = "universalblue"` is Universal Blue's public Secure Boot password. The pictures have no personal
     metadata; the C2PA marking of `docs/branding/logo-source.png` only says that it was made with AI. 2026-10-21: the
     46 commits since then checked again, nothing
4. [x] **ISO hosting and download:** GitHub releases accept at most 2 GB per file, the ISO is 6.2 GB; done on
   SourceForge (free, with mirrors), with an SHA-256 checksum (2026-10-21)
5. [x] **Website and documentation:** download, writing the USB stick (from Windows too, with a GUI), first steps, FAQ
   (next to Windows, encryption, NVIDIA, privacy). Done (2026-10-19): the `codex/website-docs` start
   reviewed and fixed (home page, first steps, Windows programs, privacy, FAQ; the real
   logo, licenses and ODbL in the footer). 2026-10-21: the download page (SourceForge, system requirements, Fedora Media Writer /
   Rufus, boot menu keys, checksum, licenses) and the release texts are live on sloth-os-linux.github.io; the repository's
   stale `website/` copy was removed (the site lives in `Sloth-OS-Linux/sloth-os-linux.github.io`)
6. [x] **Licenses and names:** done (2026-10-19): the code is Apache-2.0 (`LICENSE`, like Universal Blue and BlueBuild),
   our own artwork (logo, wallpapers, boot animation) CC BY-SA 4.0, the app icons of Welcome belong to their vendors (`NOTICE`;
   in the image `/usr/share/licenses/sloth-os/`, in the wallpapers' data too). The ODbL marking of the ProtonDB data
   is on the download page (2026-10-21).
   - [x] The name "Sloth OS" (2026-10-19, not a legal opinion): there is no operating system with this name (there is a browser-based
     student joke project on GitHub); in the US a "SLOTH" trademark in class 9 for a "slow TV" player app
     (USPTO 6130782), another product area. EUIPO's machine search did not work: check by hand in TMview and
     at SZTNH too, or ask a trademark lawyer
7. [ ] **Native-speaker review of the translations** at least for the most common languages (English, German, Spanish, French…);
   the rest may stay machine-made, marked (decision 2026-10-21: it will come through feedback)

8. [ ] **Basics missing for people coming from Windows** (2026-10-19, agreed with the user; the size of the work still to
   agree):
   - [x] **Backing up and restoring your own files:** automatic Btrfs snapshots of home (hourly / daily,
     the old ones are deleted by themselves), right-click → "Previous versions" in Dolphin (as in Windows), a switch in Sloth
     Center for backing up to an external disk and for restoring
     - [x] **Snapshots** (2026-10-20): the installer does not create subvolumes, so at startup, before login,
       `/var/home` becomes a separate subvolume (`sloth-home-layout.service`, `home-snapshots layout`: a reflinked
       copy, an `mv --exchange` swap, the old one is deleted only afterwards; after an interruption it continues at the next
       start). The big, re-downloadable folders (`~/.cache`, the Flatpak apps' `cache` folders, Steam's `steamapps`,
       `~/Games`) are separate subvolumes too, so they stay out. An hourly snapshot (`sloth-home-snapshot.timer`) under
       `/var/home/.snapshots/<UTC time>`; keeping: every hour of the last day, then one a day (for at most 14
       days), then one a week, 2 weeks / 1 month (default) / 3 months. If the free space drops below 10% (but at least 3 GB),
       the oldest are deleted (the newest stays), and no new one is made
     - [x] **Previous versions** (Dolphin, right-click on a file, a folder or a folder's empty area; `sloth-versions`):
       for a file only the different versions, marked "Same as the current one"; Open (read-only),
       Restore (the current one to the Trash), Save as a copy (with the date in its name), for a folder "Bring back deleted
       items" (the existing ones are not touched) and the number of items deleted since
     - [x] **Sloth Center → File backup:** on/off, keep time, "Back up now", the list of saved states (Open
       in Dolphin), deleting them all. The operations that ask for a password go through sloth-helper
     - Test: `tools/tests/test_snapshots.py` (on a real Btrfs loop device, in the Sloth OS image; 9 tests), the two
       interfaces with offscreen screenshots. **Not yet on a real machine:** the first-start conversion with an existing,
       big home folder (how long it takes), SELinux labels afterwards, the Dolphin menu item, the Trash
     - [x] **Backup to an external disk** (2026-10-20): Pika Backup (Flathub), with a card on the File backup page: what it does,
       three steps to set it up, Install (in Discover; the card notices by itself when it is done) / Open
   - [x] **Resetting the computer** ("Reset this PC", 2026-10-20; tested on a real machine on 2026-10-21):
     Sloth Center → Reset this PC, with two modes; for both it lists what stays and what is deleted, and
     asks for confirmation. `files/system/usr/libexec/sloth-os/factory-reset`, in two steps:
     - now (sloth-helper `factory-reset`, with progress): downloading the latest version, removing the system packages
       added by hand (`rpm-ostree reset`) and kernel parameters (the installer's, the image's `kargs.d` and the
       drivers' parameters stay). It can be withdrawn until the restart (the prepared version is deleted too)
     - at the next start, before login (`sloth-factory-reset.service`, with a label under the Plymouth animation):
       the apps go (system and user Flatpaks), `/etc` follows the factory `/usr/etc` (stays: accounts,
       machine name, language, keyboard, time zone, encryption, the machine's keys; on a domain-joined machine the login
       settings), the services follow the factory defaults, then it restarts
     - **Keep my files:** the files, the apps' data (e.g. Steam's games), the accounts, the Wi-Fi and the saved
       states stay; the desktop settings (`~/.config`) go into the "Old settings" folder, so Welcome
       starts again too
     - **Remove everything:** every account, home folder and saved state is deleted; Sloth Center asks for the new account's name
       and password before, and `sloth-first-user` creates it
     - Test: `tools/tests/test_factory_reset.py` (9 tests), resetting `/etc` on the real image's 4747 files, the
       whole startup step in both modes in a container (with accounts, together with first-user), the preparation
       with a fake rpm-ostree, the interface with an offscreen screenshot
   - [x] **Reset from the boot menu** (2026-10-20, the files stay): a GRUB menu entry in the system's language
     (in English for non-Latin scripts; `sloth_reset_title`, written by sloth-boot-ok), which sets a marker on the EFI partition
     (`sloth_reset=keep`) and restarts; `sloth-boot-reset.service` records it at the next start, and the existing
     `factory-reset boot` does it (without download and packages, with the version on the machine). "Remove everything" only from
     Sloth Center (it needs a new account). From now on `custom.cfg` is updated on existing machines too, if the template
     differs. GRUB syntax (`grub-script-check`) and the labels tried; tested on a real machine on 2026-10-21 (Esc, the entry,
     the reset runs)
   - [x] **Moving over from Windows** (2026-10-19): a new step in Welcome after sharing (only if there is an NTFS or
     BitLocker partition; it does not mount at startup, so it asks for no password), and from Sloth Center's Disks page too
     (`sloth-welcome --windows-import`). The Windows partition is only mounted read-only (udisksctl), and unmounted at the end (on
     closing too). Desktop, Documents, Downloads, Music, Pictures, Videos into the matching folders (xdg-user-dir), with a
     space check before; whatever is already there is skipped (it can continue), a clashing name gets a "(Windows)" suffix; `.lnk`,
     `desktop.ini` and junctions are skipped. Bookmarks (Chrome, Edge, Firefox) into one HTML file on the Desktop. The
     OneDrive folder is skipped (Cloud storage). A clear message for BitLocker and errors. `sloth_common/windows_import.py`,
     in 50 languages. Tried on a real NTFS partition (loop device) and in Welcome's interface (offscreen, with screenshots);
     still to test next to a real Windows

**Important, but not blocking the release:**
- [x] **More apps and Windows game launchers in Welcome** (2026-10-19, the user's request): 20 new Flathub apps
  (browser: Floorp, Tor Browser; office: Thunderbird, Obsidian, Joplin, Bitwarden; media: Elisa, Stremio, Plex,
  Jellyfin; chat: Zoom, Slack, Teams for Linux, Element, Viber; games: itch, RetroArch; creative: Audacity,
  darktable, Shotcut), and in the Games step the Windows launchers: Battle.net, EA app, Ubisoft Connect, Epic Games,
  GOG Galaxy, Rockstar Games (a new `windows` source in the catalog: downloading the official installer, a "Windows program ·
  you install it after the wizard" label, an explanation at the top of the step). If there is one, there is no Restart at the end: "Continue to
  installing the Windows programs" → Welcome hides, the installers open one by one in the .exe handler
  (`sloth-exe --queued`: the install starts at once, "Start" in a separate process, so the queue goes on), and at the end
  Welcome comes back with the Restart button. Icons are local (from the vendors' installers / Wikimedia Commons, NOTICE),
  in 50 languages. Tried: the download (EA app), the interface with screenshots, the queue with a fake sloth-exe; test the
  whole queue (Battle.net + EA app) on a real machine. Note: Ninite is not good for this (Windows only, it would install
  into one environment, and most game launchers are not in it)
- [x] **OneDrive and Google Drive as a folder** (2026-10-19): rclone (a Fedora RPM, for both), like Windows'
  "Files On-Demand": in the `~/OneDrive` / `~/Google Drive` folder every file is visible, only the opened ones are downloaded
  (full local cache, 30 days / 20 GB). Signing in in the browser (rclone's local callback), automatic answers to the setup's
  questions (`/usr/libexec/sloth-os/cloud-drive`); mounting: `sloth-cloud@.service`
  (a user service, by itself at login). Sloth Center → Account and security → Cloud storage (Sign in,
  Open, Disconnect), in 50 languages. kio-gdrive's Google sign-in got stuck on Google's blocks several times, so it is
  not that. Tried locally up to the sign-in; test with real accounts (OneDrive personal and business, Google)
- [x] **Connecting a phone** (the equivalent of Windows' "Phone Link"; 2026-10-19): KDE Connect is not on Flathub,
  so it came back as an RPM, but it is off by default (`slim-image.sh`: starting by itself, D-Bus activation and
  Start menu entries set aside), so it only runs and announces itself on the network for those who ask for it. Turning it on in
  Welcome (Chat, a new `system` source in the catalog) and in Sloth Center (Drivers and hardware, a switch);
  both call `/usr/libexec/sloth-os/phone-link on|off|status`, without a password. Tried locally.
  Test on a real machine: pairing with a phone; whether the firewall lets it through (Fedora's default zone leaves the ports
  1025–65535 open, check that it is so here too)
- [x] **BIOS/firmware updates** (fwupd, LVFS; HP supports it too): Discover's fwupd plugin is part of
  `plasma-discover-libs`, and fwupd is in the image too (2026-10-19: in `tools.yml` to be sure), so in principle it
  already shows on Discover's Updates page. Check on the HP; if not, on Sloth Center's Updates page
- [x] **Printer and scanner:** 2026-10-19: `hplip`, `sane-backends-drivers-scanners` and `skanpage` in `tools.yml`
  (the scanning app as an RPM, not a Flatpak: the HP scanners' driver would not be visible inside the Flatpak). Test with an HP
  printer and scanner
- [x] (2026-11-06, Sloth Center → Parental controls; web filtering still to do) **Child account and parental controls:** screen time, what may be installed, which apps may be started; on Sloth Center's
  Account and security page
- [x] (Done 2026-11-25: the system and the Windows programs on the Updates page, the apps in Discover) **Updating every app in one place, in Discover** (decision: 2026-10-16). Discover already updates every Flatpak
  that Welcome installs from Flathub (that is why it updated Steam right away too). Still to do:
  - [x] (Not planned, the user, 2026-11-25) **Our own Flatpak repository for the GitHub-package apps** (e.g. ArtCraft; this is the first step): a GitHub Action
    uploads them from the releases (with an SHA256 check) into our own signed Flatpak repository (e.g. Cloudflare R2 or
    SourceForge). Welcome installs from there, Discover updates from there, `sloth-github-bundle-update.timer`
    can go (switching the already installed ones to the repository once). Needs: storage and a GPG key in CI
  - [x] (2026-11-25, the simpler way, as planned below: no Discover plugin to keep up with every Plasma) Sloth
    Center → Updates → **Windows programs** (sloth_center/winupdates.py): which ones are installed (they update
    themselves when started, as on Windows), when the Windows runtime was last checked (sloth-windows-prepare, every
    6 hours) with "Check now", and the programs kept on an earlier runtime because the newest did not start them
    (heal.py's records). 6 texts in 50 languages; tools/tests/test_winupdates.py; the card checked offscreen in
    Hungarian. **Windows programs in Discover:** our own Discover plugin (C++, a KDE module) that shows the installed
    Windows programs and the Proton update. Big work, and it must be maintained with every Plasma update; the
    programs (Battle.net, Steam, Epic…) update themselves anyway. First check whether a
    simpler way (e.g. AppStream data + Sloth Center's Updates page) is enough
  - [x] **System update in Discover** (2026-10-19): it turned out from the source that there is no double update.
    Universal Blue removes Discover's rpm-ostree plugin (`plasma-discover-rpm-ostree`) from the KDE image, so
    Discover only shows the apps; Sloth Center updates the system. Meanwhile `ublue-os-update-services`
    prepares the system update by itself (`AutomaticUpdatePolicy=stage`), and updates the apps (Flatpak) by itself 2 minutes
    after power-on and daily (on an unmetered connection). Done: an "Apps" part on the Updates page (what updates
    by itself, "Open in Discover"); the app updater does not run while Welcome runs (a drop-in for the
    `flatpak-system-update` / `flatpak-user-update` services)
- [x] Next to Windows: full protection of the boot order (2026-10-19; still to test with a real Windows): a Windows-side
  helper (`/usr/share/sloth-os/windows-helper/`: `Sloth-OS-boot.cmd` + `sloth-boot-order.ps1`, texts in 50 languages).
  It has to be started once in Windows (double-click, UAC): a scheduled task on every Windows start and daily,
  with system rights; if Windows Boot Manager went first, it puts Sloth OS back (`bcdedit /set {fwbootmgr}
  displayorder … /addfirst`), it leaves other orders (e.g. a USB stick) alone. From bcdedit's language-dependent output it only
  reads the GUIDs and the name "Sloth OS" (tried with fake Hungarian output). When installing next to Windows the installer
  puts it on the Windows Public Desktop (a "Sloth OS" folder), afterwards Sloth Center → Advanced settings
  → "Place the helper in Windows" (a clear message for a hibernated / fast-startup Windows)
- [x] (Not needed, the user, 2026-11-25: the installed system finds the NVIDIA card and switches by itself; only an offline NVIDIA install would need it) A separate NVIDIA ISO "for advanced users" (starts with the NVIDIA driver even without internet), if the hosting allows
- [x] A handler for Linux packages (.AppImage, .deb, .rpm; a clear message for Mac files) – phase 2 (2026-10-19,
  still to test on a real machine; details at phase 2)
- [x] .exe handler: "repair / reinstall" – phase 2 (2026-10-19: Sloth Center → Windows programs → Repair,
  Reinstall)
- [x] **Application management, next steps** (on the 2026-10-19 base):
  - [x] Import from other places (2026-10-19, still to test with a real Lutris / Bottles): the Steam takeover
    generalized (`sloth_common/apps/imports.py`): Steam (`shortcuts.vdf`), Lutris (`pga.db` + `games/*.yml`, native
    and Flatpak), Bottles (`bottle.yml`, External_Programs), an earlier `~/.wine` (registry + shortcuts). "With the original
    app" (Steam / Lutris / Bottles starts it) or "Take over" (a reflink copy); the original is not touched
  - [x] Recipes from the shared knowledge (2026-10-19): `recipes.json` in the `sloth-os-knowledge` repository (edited by hand,
    the `recipes` Action checks it on every change and PR: `seed/validate_recipes.py`), and built into the image
    (`/usr/share/sloth-os/recipes.json`, without internet too); `sloth-windows-prepare` downloads it, the newer one (`updated`)
    wins. The machine checks it again too (`sloth_common/apps/recipes.py`): only allowed fields and values (launcher →
    client, the .exe files going into the Start menu and the ones to skip, components, Proton switches, arguments, turning DLLs off
    `=d`/`=b`; no command, arbitrary variable or native DLL). The data of the recipes written into the code moved over; only
    writing the settings files stayed in the code (Battle.net, Ubisoft). The first recipes: Battle.net, Epic, GOG Galaxy, Ubisoft Connect
  - [x] The Linux package handler (below) should install into `~/Applications` too (AppImage), with the same library
    (2026-10-19: `sloth_common/apps/packages.py` `install_appimage`, it updates in the background)
- [x] Bringing Steam games into self-healing and the shared knowledge (2026-11-25, see "Steam games and the shared knowledge")
- [ ] Sign-in, next steps (see phase 3, Account and security):
  - [x] Storing the PIN in the TPM (now a scrypt hash under `/etc/sloth-os/pin`; the TPM would also limit the attempts
      Done 2026-11-25: /usr/libexec/sloth-os/pin-verifier (root, behind sloth-pin.socket) keeps and checks the PIN.
      With a TPM the PIN unlocks a random secret sealed in it (tpm2-tools; the sealed object is counted by the TPM's
      dictionary-attack protection, the storage key is not): nothing on the disk to guess from. Without a TPM: the
      scrypt hash, root-only now (it was readable by the user's group, because the lock screen checked in the user's
      name). pin-check only asks the socket; a caller can check its own PIN only (root: any). The wrong tries are
      root's count (the user could reset them before). An old PIN moves into the TPM when typed right. Sloth Center
      asks the socket whether a PIN is set, and says when the TPM keeps it (1 text, 50 languages).
      tools/tests/pin_pam_test.sh: real PAM, without a TPM and with swtpm, 61 OK (also the TPM locked out: the PIN
      waits, the password works, a new PIN can still be set). Still to see on a real TPM (the HP)
    in hardware, and the hash could not be taken to another machine)
  - [ ] Work account: Entra ID (next to the current Active Directory)
  - [x] Opening the password store (KWallet) on a password-free login (PIN, fingerprint, security key): now
    it asks for the password at the first use
    - [x] PIN (2026-11-26, like Windows Hello): Sloth Center's PIN form has an optional "Your account password" field
      (only with a TPM). pin-verifier checks it (unix_chkpwd) and keeps it encrypted with keys derived from the
      PIN's sealed secret, so only the right PIN through this TPM brings it back; without a TPM nothing is kept (a
      4-8 digit PIN guarding a copy on the disk could be guessed). The new PAM module pam_sloth_pin.so (C, built in
      the image by `pam-sloth-pin.sh`, the build tools removed again) replaces pam_exec + pin-check in the "sloth"
      authselect profile: on the sign-in screen (root, plasmalogin/sddm/login only) the right PIN puts the password
      in PAM_AUTHTOK, and pam_kwallet opens the store. Never to the lock screen, sudo or a caller in the user's
      name. After a password change the copy is dropped at the next PIN sign-in (the store asks once, the PIN row
      says to set the PIN again with the password). Systems with a PIN from before keep pam_exec until the PIN is
      set again (the helper selects the profile anew). Tests: `tools/tests/pin_wallet_test.sh` (real PAM, swtpm,
      what pam_kwallet would get: 25 OK), `pin_pam_test.sh` still 61 OK. 5 texts, 50 languages
    - [x] Telling the people who have a PIN already (the user, 2026-11-26: clear everywhere, a pop-up after the
      update): `sloth_center/pin_notify.py` + `sloth-pin-notify.service` (user, at sign-in). An account with a PIN in
      the TPM that does not unlock the store gets one notification at the first sign-in after the update: what to
      do and where ("Sloth Center → Account and security → Change PIN", built from Sloth Center's own translated
      names), "Set it up now" opens the page. Once per reason: told again only if the password changes later
      (pin-verifier marks the dropped copy, `"dropped"` in the status). Sloth Center's PIN row says the same until
      it is done (two texts: from before / the password changed), and the "Ways to sign in" intro no longer says a
      PIN always makes the store ask. The PIN state moved to the light `pin_state.py`. Tests:
      `tools/tests/test_pin_notify.py` (6), both PAM tests again (25 + 61 OK). 7 texts, 50 languages (de and ro
      now informal like the rest of their Sloth Center)
    - [x] At the release: a line in `whats_new.NOTES` for that version, and on the website (FAQ / sign-in card):
      "a PIN set up before: set it once more with your password, then it unlocks the saved passwords too"
    - [x] On the HP (real TPM): set the PIN with the password, restart, sign in with the PIN: Wi-Fi / a network
      folder opens without the wallet asking. Before that: the notification at the first sign-in after the update
      (the HP's PIN is from before)
    - [x] Fingerprint and security key: no secret to unlock it with (they only say yes/no); stays as it is
- [x] Developer panel in Sloth Center (repository, builds, testing from a GUI) – phase 3 (2026-10-19, see below)
- [x] (Reviewed 2026-11-25 with the user: done; new ones as they come up, see below) Extending the advanced settings continuously – phase 3. 2026-10-19: compressed memory reserve (zram: default /
  larger / off, `sloth-helper zram`, `/etc/systemd/zram-generator.conf`; checked with zram-generator in
  Fedora 44), PIN sign-in (Account and security)
- [x] ISO size: squashing the layers, a space-saving ISO build – phase 4 (2026-10-19, see phase 4)
- [x] (2026-10-20: it installs without errors now) Vivaldi did not install from Welcome (cause unknown; watch at the test). A possible cause: the
  automatic app updater above ran at the same time as Welcome (now it is skipped while Welcome runs)

## Earlier (2026-10-15)
- First test on a real machine (2026-10-15 afternoon, from a USB stick, a test laptop with Intel UHD). The bugs found are fixed,
  check again with the next image and ISO:
  - [x] In the live system the desktop stayed English after "Try": now Plasma restarts in the chosen
    language (`plasma-localerc` + the session's environment + restarting plasmashell)
  - [x] While installing, Welcome only showed the downloaded MB: now also which app (or which app's
    component) is downloading / installing, "x / y MB" while downloading; the progress bar follows the size
  - [x] Freshly installed apps (the Steam put on the taskbar too) had no icon until a restart: the Flatpak
    icon folder did not exist when Plasma started (no preinstalled apps). Now `tmpfiles.d` creates it
  - [x] Battle.net started after installing, then exited after about 10 s (through Steam it worked): the
    .exe handler now starts it according to Lutris' recipe (hardware acceleration off in Battle.net.config,
    `locationapi=d`), `sloth_exe/quirks.py`; the settings of the other launchers (EA, Ubisoft, Epic) can come here
  - Vivaldi did not install from Welcome (among the to-dos, see above)
- To do for 2026-10-15: a new ISO and a full VM test (account in the installer, first start without the KDE wizard, hidden
  GRUB and quiet boot, Welcome, desktop, Sloth Center, .exe handler); reviewing the gaming items; Developer panel.
- Every translation is done (Welcome, installer, .exe handler, Sloth Center: 50 languages); the native review is still to do.
- Fourth VM test (2026-10-15, Hyper-V): installing the morning ISO (6.9 GB) got stuck after `bootc`; the cause
  is found and fixed (phase 4). Also done the same day: the start menu names in all 50 languages, a slimmer image
  (the troubleshooting tools stay), Falkon instead of Firefox in the live system, a faster ISO build
  without podman commit, the screen does not turn off while installing.
- Next: CI rebuilds the image, then a new ISO (preferably on the stronger machine; the build needs about 45 GB of
  space), then a full VM test. In the VM dynamic memory should be off.

## Earlier (2026-10-14 evening)
- Third VM test (new ISO, 4 GB RAM, without internet): our own installer went through. Works: language switching,
  live keyboard switching in the test field, disk name (`vda · HDD · 43 GB`), focus frame, a moving progress bar,
  retrying after an error, the work partition (mounted system-wide over `/var/tmp`, afterwards the system partition
  grew to 39.5 GB), renaming the boot entry, writing the language/keyboard, copying Firefox without internet;
  KDE's welcome does not come up. The first start brings up Plasma Setup in Hungarian.
  We stopped there: Plasma Setup, creating an account (test / sloth). Next: Sloth Welcome (the new "Passwords"
  step), the desktop, Sloth Center's new pages, the .exe handler.
  New to-dos from the test:
  - [x] KDE's first-start wizard (Plasma Setup) is removed: the account is asked by the Sloth OS installer
    (a new "Your account" page), created on first boot by the `sloth-first-user` service; Welcome asks
    the rest. Still to test in a VM (needs a new image + a new ISO)
  - [x] The new ISO already needs the fixed installer helper (in the VM it was copied by hand): building a new ISO (2026-10-15)
- Second VM test (the first own ISO, 6.8 GB): hidden GRUB, boot without text, Firefox on the taskbar, switching the language
  in the chooser right away: fine. The install did not go through; the bugs found are fixed (phase 4, "Own installer"),
  but it must be checked again in a VM. Next step: a new ISO (`tools/build-iso.sh` on Linux, `tools/build-iso.ps1`
  on Windows; needs the GitHub CLI's `read:packages` scope), then a VM test to the end: install, first start, Welcome.
- Sloth Center's open phase 3 items are done (user services, environment variables,
  the list of versions, controllers, password-free administrator, sign-in methods, the Games module); still to test in a VM.
- Sloth Center's translation is done in all 50 languages (2026-10-15); the native review is still to do.
- Afterwards: installing next to Windows.

## Phase 0 – Base image ✅ (this repository)
- [x] Universal Blue Kinoite base, AMD/Intel + NVIDIA variants
- [x] Renaming (os-release)
- [x] Gaming packages: gamescope, mangohud, gamemode
- [x] Nothing preinstalled, not even Steam: the user chooses everything in the welcome wizard (the Firefox RPM goes too);
  only what they installed goes on the taskbar
- [x] The first successful build in GitHub Actions (both images)
- [x] Test in a VM and on our own machine. First VM test (2026-10-13), results:
  - [x] Hidden boot menu, Plymouth animation, the name "Sloth OS" (TTY, machine name, Plasma Setup "Under the hood: Sloth OS")
  - [x] Sloth Welcome starts full screen; switching the color theme works at once; the taskbar layout can be chosen; all 6 categories appear
  - [x] Installing apps from the wizard (2026-10-15, real machine: works; Vivaldi did not install)
  - [x] Fixed: the "Chat" category's icon was missing (`internet-chat` is not in Breeze; now `kopete`, fallback `dialog-messages`)
  - [x] Fixed: on the app cards the unselected ones showed a tick too (Breeze has no `checkbox-unchecked`, the ticked `checkbox` came instead); now a real checkbox and a stronger highlight
  - [x] Fixed: the color theme cards centred row by row, evenly distributed (7 cards: 4 + 3)
  - [x] Desktop, taskbar, Sloth Center, .exe handler, the splash screen during boot (checked in later tests)
  - [x] Fixed: Sloth Center did not open (`NameError` when loading the Updates module); check again in a VM
  - [x] Fixed: Windows apps with a launcher (e.g. Battle.net) closed after starting (always `waitforexitandrun`
    instead of `PROTON_VERB=run`); check again in a VM
  - Note: the text kickstart install sets `multi-user.target` (needed: `xconfig --startxonboot`),
    and if the installer does not create `/etc/plasma-setup-done`, KDE's Plasma Setup wizard comes up

## Phase 1 – Its own face
- [x] Logo: a matte silver sloth face, without an outline (`files/system/usr/share/sloth-os/logo/`, source: `docs/branding/`)
- [x] Distinct OS emblem: a silver-gray sloth hanging from a branch for the Start menu; the Sloth Center keeps its own icon. Fastfetch prints a matching Sloth OS ASCII logo.
- [x] Boot animation (Plymouth): a white dot running around the edge of the logo (`files/system/usr/share/plymouth/themes/sloth-os/`, preview: `docs/branding/boot-preview.gif`)
- [x] Hiding the boot menu (it only appears after a failed start) and a quiet boot: bootupd's GRUB template showed the menu for 1 s on every start, and it does not look at `menu_auto_hide`, so our own `custom.cfg` (`/usr/lib/sloth-os/grub-custom.cfg`, the state on the EFI partition, `sloth-boot-ok.service`); the `quiet rhgb splash` missing from the bootc install went into the kargs
- [x] Wallpapers: 16 pictures in 4K (with AI upscaling), the ultrawide ones in 5120×2160 too; default: "Metallic Sloth Over Silver Waves" (desktop and lock screen)
- [x] A Windows-like default Plasma layout: taskbar at the bottom, start menu with the logo, pinned apps; a splash screen with the boot animation after login (`files/system/usr/share/plasma/look-and-feel/org.slothos.desktop/`)
- [x] Other layouts to choose in the welcome wizard: Windows 10, Windows 11 (centred), macOS-like (top bar + floating dock)
- [x] Color themes: Silver dark (default) and light, Snow White, Midnight Black, Mist Blue, Night Blue, Sage (`tools/branding/gen_colors.py`, preview: `docs/branding/color-schemes-preview.png`)
- [x] Our own Plasma theme: the style is done, nothing else is planned (decision: 2026-10-15)
- [x] Login screen (Plasma Login Manager, SDDM as a fallback): the Sloth OS wallpaper, Sloth Silver colors
- [x] (Done, the user 2026-11-25) Check where the name "Fedora" or "Universal Blue" still shows. So far:
  - [x] System information, boot menu entries, machine name: they come from os-release (Sloth OS)
  - [x] KDE's welcome app (`plasma-welcome`) is removed from the image (`files/scripts/remove-default-apps.sh`), Sloth
    Welcome runs instead. The earlier turning off with `kded6rc` did not work (in the live system it covered the installer)
  - [x] Default wallpaper: our own Sloth OS wallpaper
  - [x] The firmware (BIOS/UEFI) boot entry's name: our own installer renames it to "Sloth OS" (because of an `lsblk` bug it
    did not run until now, fixed)
  - [x] Look through in a VM: login screen, Discover, System Settings
  - [x] The Sloth tools' names and descriptions in the start menu in all 50 languages (2026-10-15; until then they showed in
    Hungarian in every language). The `.desktop` files are written by `tools/gen_desktop_entries.py` from the translations

## Phase 2 – Gaming that just works
- [x] Building in umu-launcher (the official GitHub RPM, a pinned version + SHA256: `files/scripts/umu-launcher.sh`)
- [x] Windows programs without Steam and without internet too: Proton is downloaded in advance in the background after login
  and kept fresh (`sloth-windows-prepare.timer`); if it is not there yet and there is no network, the system Wine starts it
  (`wine-core`, `wine-dxvk`, `wine-mono`; `sloth_exe/backend.py`)
- [x] **.exe handler** (`files/system/usr/lib/sloth-os/sloth-exe/`): double-click an .exe/.msi →
  install (a separate folder per program, the shortcuts into the Start menu) or start; the first time, downloading the
  components with progress. The user never sees the word "Wine", "Proton" or "prefix".
  - [x] The list of installed Windows programs and removing them in Sloth Center
  - [x] Editing the Start menu entries afterwards (Sloth Center → Windows programs → Start menu)
  - [x] Repair and reinstall in Sloth Center (2026-10-19)
  - [x] Per-game fixes automatically (umu database: GAMEID based on the program's name) – see below
- [x] **A self-healing runner: every Windows program should start, without settings** (idea: 2026-10-15). There is no Proton
  setting good for everything (what one needs breaks another), so the system finds the working one per program
  by itself. The user only sees: "Starting…", and the program starts. Steps:
  1. [x] **Recognition** (`sloth_exe/identify.py`): from the .exe's version data (product name; "Launcher",
     "Setup", version number cut off) umu's database (it comes with the system, `sloth-windows-prepare` updates it),
     if it is not there, the Steam store (an exact name match) → `GAMEID=umu-<Steam AppID>`. That brings
     umu-protonfixes' fixes and Proton's own fixes tied to the AppID. It searches once, and remembers the result
  2. [x] **Recipes** for the known launchers (`sloth_exe/quirks.py`, based on Lutris' tried installers,
     adapted to Proton): Battle.net (GPU acceleration off, `locationapi=d`), Ubisoft Connect (overlay off,
     d3dcompiler_43), Epic (`-opengl -SkipBuildPatchPrereq`), GOG Galaxy (`libglesv2=d`, Visual C++, .NET 4.8,
     `/runWithoutUpdating /deelevated`). Lutris' recipes for the EA app and Rockstar only install fonts, and
     Proton brings those. Still to test with real launchers
  3. [x] **Diagnosis** (`sloth_exe/diagnose.py`): the runner's output always goes into the background
     (`<program>/naplo/<exe>.log`, without the "fixme" noise). If the program exits quickly, fixing the recognized errors:
     a missing DLL → the matching component (Visual C++ 2005–2022, DirectX parts, XAudio, PhysX, MSXML, VB6…,
     winetricks through umu); .NET → dotnet48; a Vulkan/DXVK error → WineD3D; a built-in browser
     GPU error → `--disable-gpu`
  4. [x] **Self-healing** (`sloth_exe/heal.py`): if there is no recognized cause, a sequence of attempts (default, without fsync,
     WineD3D, GE-Proton, an older Proton; at most 4 attempts per start, then a clear error message).
     Before a Proton switch a reflink snapshot of the program's folder (Btrfs; on other file systems the Proton switch
     is skipped, it can only step forward), restored after a failed attempt. It remembers the working setting per .exe.
     If a launcher hands over (e.g. Battle.net Launcher → Battle.net), that is not an error: it waits for it
  5. [x] **Rollback after updates:** after the working version it tries the newer one first; if that does not work, back to the
     working version (from the snapshot), and that program stays on it until an even newer one comes.
     `sloth-exe --maintenance` deletes the old Protons (the latest, one spare and the versions used by
     programs stay)
  6. [x] **Shared knowledge** (`sloth_exe/community.py`, service: `services/knowledge/`): what worked on other Sloth OS
     machines is the first attempt here. Reading: a static `knowledge.json` from the public
     `Sloth-OS-Linux/sloth-os-knowledge` repository (downloaded by `sloth-windows-prepare`). Sharing: only if the
     user turns it on (Sloth Center → Windows programs → "Share experiences", off by default);
     the report is anonymous (only a hash of the program's name, the machine is a random number), it is queued, and goes out
     in the background. The service is a Cloudflare Worker + D1 (`https://sloth-os-knowledge.slothos.workers.dev`):
     it only accepts allowed settings, one vote per machine, a setting is published if it worked on at least 3 machines and in
     75% of the cases, 500 reports a day per address. The summary is written hourly by the knowledge repository's
     GitHub Action (a monthly heartbeat, so the schedule does not stop)
     - [x] A separate step in Welcome (after Passwords): what it is, what goes out and what does not; the user chooses
       (yes / no, neither is selected in advance), it can be changed later in Sloth Center. Description: README
     - [x] A base from ProtonDB's open data (ODbL): every month the knowledge repository's `protondb` Action extracts from the latest
       release the working setting per game and GPU vendor (Proton variant, switches,
       components; only the last 2 years, at least 3 reports, only if not the default). 2026-10: 287
       games. For recognized games (with a Steam AppID) this is the first attempt if there is no own or Sloth OS data
     - [x] More allowed switches: NVAPI, hiding NVIDIA, large address aware, heap delay free,
       D3D10/11 off, old GL strings, write watch off (in the Worker, on the machine and in the ProtonDB processor too)
     - [x] Monitoring the service (2026-10-16): the knowledge repository's `monitor` Action checks the Worker daily, the
       validation of reports and the export; on an error an issue opens (e-mail), it is closed when things are fine again.
       The error path has not been tried live yet
  - Tried (2026-10-15) with the real controller and a fake runner: a missing DLL, a Vulkan error, an unknown
    crash, rollback after an update on Btrfs, a hopeless case, a launcher handover, leftover Wine processes.
    Partly tried on a real machine since (Battle.net, EA app, Ubisoft Connect)
  - Test: going through the big launchers (Battle.net, EA, Ubisoft, Epic, Rockstar, GOG) and a few popular games
    after every bigger change, on a real machine (AMD, NVIDIA, Intel)
- [x] Proton on by default in Steam for every game (`sloth-steam-proton-default.service`)
- [x] MangoHud / gamescope Flatpak Vulkan layers for the Steam Flatpak (`sloth-steam-vulkan-layers.timer`)
- [x] A clear error message if a game cannot run on Linux because of anti-cheat (.exe handler: it says so right away for Vanguard, FACEIT, Ricochet…; for Easy Anti-Cheat / BattlEye if the game exits quickly). Still to do: the same for Steam games
- [x] **A handler for Linux packages** (2026-10-19, still to test on a real machine): the .exe handler opens them (it recognizes them
  by the file's contents), shared code: `sloth_common/apps/packages.py`. AppImage: under `~/Applications/<name>/`
  (a copy, with a reflink on Btrfs), made executable, into the Start menu with its own name, icon and categories
  (`sloth-exe --run`, it starts after moving too), or only running it; FUSE 2 (`fuse-libs`) is in the image.
  .deb: into an Ubuntu box (`sloth-ubuntu`), .rpm: into a Fedora box (`sloth-fedora`), the new apps into the Start menu
  (`distrobox-export`), next to it "Search in Discover"; on removal it is deleted from the box too. Mac files: a clear
  message and a Discover search; we do not run Mac command files. That is why Sloth Center's page became "Programs".
  The data of programs without files of their own (started from elsewhere, boxed) is hidden
  (`~/.local/share/sloth-os/apps/`), so there is no empty folder in `~/Applications`. Also done (2026-10-19):
  AppImage updates in the background (`sloth-exe --maintenance`, called by `sloth-windows-prepare.timer`): from the AppImage's own
  update data (ELF `.upd_info`: `zsync|…` or `gh-releases-zsync|…`) the `.zsync` header; with an SHA-1 match
  nothing to do, otherwise a full download, check, replace; only on an unmetered connection, and if the program is not
  running. Tried on a real AppImage (AppImageUpdate): reading the data and the header. If a .deb, .rpm or
  AppImage is on Flathub too (an exact name match), we recommend that ("Install from Discover" is the main button).
  The original plan: Linux apps downloaded from the net should install
  on a double-click too, with progress, a Start menu entry, and be removable in Sloth
  Center. Until then nothing handled any of them:
  - `.AppImage`: not executable when downloaded, a double-click brings "Open with…"; many need `libfuse2` too
    (check whether it is in the image). Plan: into its own folder, executable, Start menu, updating if the
    AppImage supports it
  - `.deb`: cannot be installed on Fedora at all. Plan: in the background into an Ubuntu box (`distrobox`, Sloth
    Center's box management already exists), the app appears in the Start menu like a native one, the word "box" is not shown
  - `.rpm`: cannot be installed "just like that" on an Atomic system. Plan: if it has a Flatpak version, we recommend that;
    otherwise into a Fedora box; layering into the system only in the advanced settings
  - `.flatpakref` / `.flatpak`: Discover already handles them (check in a VM)
  - Mac apps and disk images: `.dmg`, `.xip`, `.pkg`, `.mpkg`, `.app` (in a zip too: `.app.zip`), `.sparseimage`,
    `.sparsebundle`, `.cdr`, `.smi`, old `.img` / `.dc42` disk images, and iOS apps (`.ipa`).
    Recognition by MIME type too (e.g. `application/x-apple-diskimage`, `application/x-xar`); the `.command` /
    `.tool` scripts are shell scripts, for these only a warning. They cannot run on Linux (Darling is experimental,
    it does not run graphical apps), so
    a clear message: "This program was made for Mac, it does not run on this computer"; if the app is on Flathub (e.g.
    Spotify, Discord, VS Code), we offer its Linux version with one click; the files in it
    (font, document) can be extracted with Ark

## Phase 3 – Our own GUI tools
Goal: **every terminal task should have a graphical equivalent.** Where KDE already has a good GUI, we use that
(and check that it is preinstalled); where there is none, our own tools fill the gap (Python + PySide6/QML,
operations needing permission through polkit, with a password window).

### Our own tools
- [x] **Welcome wizard** at the first login (`files/system/usr/lib/sloth-os/sloth-welcome/`):
  color theme, then in separate steps per category browser, office programs, music and video, chat, games,
  creative (with ArtCraft in it). Nothing is selected by default; installing with progress, retrying on a network
  error; the browser goes on the taskbar.
  - [x] Choosing the taskbar layout
  - [x] Multilingual: in all 50 usable languages of the Fedora installer (where Anaconda is at least half
    translated, plus Norwegian Bokmål), with right-to-left writing (Arabic, Hebrew) and fonts for every script
    (`sloth_welcome/translations/*.json`, check: `tools/check_translations.py`); by default it starts in the system's language,
    it can be switched on the first page. Sloth Center is translated into all 50 languages too.
    Still to do: native review (the translations were made by AI)
  - [x] Quick buttons at the end: Steam sign-in, online accounts, language and region (the installer asks for the language)
  - [x] Updating ArtCraft: a user install + a daily background updater (`sloth-github-bundle-update.timer`, with an SHA256 check)
- [x] **Sloth Center** (one app, split into modules; `files/system/usr/lib/sloth-os/sloth-center/`):
  - [x] Updates and rollback (check, install with progress, restart, back to the previous one, keeping the current version);
    the list of every version on the machine: any of them can start next time without downloading (`ostree admin set-default`),
    and can be kept one by one
  - [x] Drivers and hardware: recognizing the graphics card, switching between the NVIDIA ↔ AMD/Intel versions (`rpm-ostree rebase`),
    enrolling the Secure Boot key with a step-by-step guide (`mokutil`); still to test on a Secure Boot machine with NVIDIA.
    Controllers: the list of connected ones (cable / Bluetooth, battery level), pairing and trying the buttons
    with KDE's modules. Note: while the repository was private, switching needed a registry sign-in (Developer panel →
    Sign in to the package registry, 2026-10-19)
  - [x] A shared administrator helper (`/usr/libexec/sloth-os/sloth-helper` + polkit `org.slothos.helper`): fixed operations, with a graphical password prompt
  - [x] Administrator without a password prompt (Sloth Center → Account and security, and simplified in Welcome's "Passwords"
    step): a polkit rule per topic (`/etc/polkit-1/rules.d/49-sloth-admin.rules`, source:
    `/etc/sloth-os/admin-policy.json`, written by `sloth-helper admin-policy`, always only for the calling user),
    sudo without a password (`/etc/sudoers.d`), automatic login (Plasma Login Manager). Still to test in a VM
    (`pkcheck`). Still to do: opening the password store (KWallet) automatically on an automatic login; administrator
    rights can be set in KDE's Users module. The original plan:
  - Administrator without a password prompt: when creating the account (installer / first start) one can choose whether the user
    is an administrator, and if so, whether to ask for a password for administrator operations. If not, everything
    runs without questions (a polkit rule for the user or a separate group, e.g. `/etc/polkit-1/rules.d/`, + sudo NOPASSWD).
    Not just "for everything / for nothing": it should be choosable per topic what needs a password (installing programs,
    updating, network and devices, date and language, services and drivers, disks, users and passwords,
    booting and system packages; the last three protected by default), plus automatic login,
    opening the password store (KWallet) automatically, the password in the terminal (sudo). It should also be changeable
    later in Sloth Center, without a terminal
  - [x] Sign-in methods based on the hardware (Sloth Center → Account and security; only what the hardware supports
    is shown): fingerprint (`fprintd`, enrolling in KDE's Users module, turning on with `authselect`
    with-fingerprint), security key (FIDO2/YubiKey: enrolling with `pamu2fcfg`, `authselect` with-pam-u2f), work
    account (Active Directory: `realm join/leave` from a form). Fingerprint tested on a real machine (2026-10-21).
    Still to do: Entra ID, opening the password store on a password-free login. The original plan:
  - [x] PIN (2026-10-19; the PAM part tried with `pamtester` in a Fedora 44 container:
    `tools/tests/pin_pam_test.sh`, 14/14; works on a real machine on the login and lock screens, 2026-10-21): Sloth Center →
    Account and security, 4–8 digits, easy-to-guess ones (1111, 1234…) forbidden. Our own authselect profile
    (`vendor/sloth` = Fedora's `local` + with-sloth-pin, `files/scripts/pin-authselect.sh`); a
    `pam_exec` line goes before pam_unix (`/usr/libexec/sloth-os/pin-check`), so both the password and the PIN can be typed into the same field.
    The PIN as an scrypt hash in `/etc/sloth-os/pin/<user>.json` (`sloth-helper pin-set/pin-remove`); only
    accepted in local services (login, lock screen, approval), never remotely (ssh);
    after 5 wrong attempts a longer and longer wait (at most 1 hour), the password works meanwhile. Storing in the TPM: later
  - [x] Face recognition: decision (2026-10-19), not built in for now. Howdy is only available from personal COPRs,
    and it would go into PAM (a bug in it affects logging in); if there is an infrared camera, the Account and security page
    explains this and recommends the PIN or the fingerprint. Look again if a maintained solution gets into Fedora
  - Sign-in methods based on the hardware (wizard + Sloth Center; the machine recognizes what it can do and offers only that):
    password; a PIN with 4/6/8 digits (our own PAM module, only a hash stored on the machine, preferably with the TPM, waiting after
    failed attempts); fingerprint (`fprintd`, if there is a supported reader); face recognition (Howdy, only with an
    infrared camera, like Windows Hello; not in the Fedora repositories); a work account (Active Directory: `realmd` + `sssd`,
    joining a domain from a GUI; later Entra ID); a security key (FIDO2/YubiKey, `pam_u2f`).
    There is no finished solution yet for a phone passkey for local login on Linux, keep watching.
    Note: with a PIN, fingerprint or face the password store (KWallet) does not open by itself, this has to be solved
  - [x] System packages (advanced): RPM layering and removal (`rpm-ostree install/uninstall`)
  - [x] Booting (advanced): kernel parameters (`rpm-ostree kargs`), showing the boot menu for dual boot
  - [x] Services: the common ones with understandable names and switches, an advanced list with start/stop (`systemctl`);
    the user's own services without a password (`systemctl --user`), the session's basics are protected
  - [x] System health: a "What is wrong?" view in plain language (storage, services that did not start, crashes, out-of-memory, graphics card and disk errors, temperature), saving the log for asking for help (`journalctl`)
  - [x] Disks: the drives' usage, health (SMART) and temperature, deleting unneeded app components (`df`, `smartctl`, `flatpak uninstall --unused`)
  - [x] Developer environments: creating and deleting boxes (Ubuntu, Debian, Arch, Fedora), installing programs into the box, apps into the Start menu (`distrobox`); still to test in a VM
  - [x] Environment variables and startup settings (Advanced settings): your own variables in
    `~/.config/environment.d` without a password, the other programs' variables shown, the risky ones
    (e.g. `PATH`) marked; programs started at login: KDE's Autostart module
  - [x] Advanced settings: every system setting that has no KDE GUI (grows continuously). Reviewed 2026-11-25:
    the terminal-only list is covered; the one gap seen in real reports (a Lite-On / Realtek Wi-Fi card that needed
    `options rtl8188ee ips=0 fwlps=0`) is now **Driver options** (sloth_common/driver_options.py, sloth-helper
    driver-options): known fixes offered for the drivers this computer uses (Realtek rtl8188ee-family power saving,
    rtw88 / rtw89 / MediaTek mt7921 link power saving), and your own option or a driver turned off, checked against
    the driver's real parameters (modinfo), never a driver the computer needs to start (disks, file systems, USB
    keyboards, disk encryption). /etc/modprobe.d/sloth-user.conf, from the next start. 14 texts, 50 languages;
    tools/tests/test_driver_options.py (4); the card checked offscreen in Hungarian. From now on: a setting that
    turns out to need a terminal (feedback, issues) gets its place here
- [x] **Games:** per-game settings (FPS display: MangoHud, upscaling: gamescope FSR, performance mode:
  GameMode) without the words Proton/Wine (Sloth Center → Games). For Steam games it goes into the launch options
  (`localconfig.vdf`, the user's own entries stay; it can only be written while Steam is closed, the interface closes it),
  for Windows programs into the program's data (`.sloth/app.json`), and the .exe handler applies it when starting
  (`sloth_common/gamesettings.py`). The upscaling drop-down tested on a real machine (2026-10-21); still to test with real games

### Existing KDE / Flatpak GUIs (check that they are in the image)
Decision (2026-10-15): only what is essential for the system to work stays in the image; the rest
can be installed from Discover. What stays: Partition Manager, System Monitor, Dolphin, Konsole, Discover,
System Settings, KWrite, Ark, Spectacle, firewall settings, printers, Bluetooth, the Orca screen reader,
the password store (KWallet), the Chinese/Japanese/Korean input methods, `podman` + `skopeo`, and whatever our own tools
use. **The tools needed for troubleshooting stay too** (daily use needs no terminal, but if
something breaks, there should be something to fix it with): log viewer (kjournald), Filelight (what takes the disk), `nano`, `vim`,
`htop`, `nvtop`, `tmux` (on a text console too), remote help (KRdp / krfb).
- [x] Removing the rest (`files/scripts/slim-image.sh`, at the end of the modules): Kate (KWrite stays), KDE Connect,
  Help Center, `just` (with `ublue-os-just`), `toolbox` (`distrobox` stays), `buildah`, `cosign`, `ibus`
  (fcitx5 stays, Chinese/Japanese/Korean input works with it too), the KDE and Fedora wallpapers, BlueBuild's
  nushell plugins. Checked package by package what depends on them; tried locally: `/usr` 9612 → 8751 MB.
  `git` stays (to decide). Still to check in a VM that everything needed is there
- [x] Apps and updates: Discover · Flatpak permissions: System Settings
- [x] Firewall (`firewall-cmd`): System Settings' firewall module
- [x] Partitions (`fdisk`, `mkfs`): KDE Partition Manager
- [x] Processes (`top`, `kill`): System Monitor
- [x] Network, VPN, printers, users, machine name: System Settings

### Developer panel (for developing Sloth OS) – done 2026-10-19 (still to test on a real machine)
Sloth Center → Developer panel (`sloth_center/devpanel.py`), without terminal, `gh` and `cosign` (it calls the GitHub REST API
directly; the GitHub calls tried live):
- [x] Connection: repository and GitHub token; a button creates the token on GitHub with the scopes filled in (repo,
  workflow, read:packages); it goes into the password store (`secret-tool`; if there is none, a file only the user can read)
- [x] Builds: the state of the latest runs, starting image and ISO builds, opening on GitHub, Actions minutes this month
  (if the token and the account allow it)
- [x] Signing key: whether `SIGNING_SECRET` is set; a new key pair with cosign in Podman; the panel commits `cosign.pub`,
  puts the private key on the clipboard, and opens the GitHub secrets page (uploading the secret directly would need
  libsodium). When changing the key it warns: installed machines' updates stop until the new key reaches them with an update
  still signed with the old one
- [x] Trying out: signing in to the package registry (`sloth-helper registry-login`, `/etc/ostree/auth.json`), switching to a
  build (the `<commit>-<Fedora version>` tag, rpm-ostree rebase) and back to the latest, a virtual machine (GNOME Boxes)

## Phase 4 – Release
- [x] Making the repository public, turning the daily automatic build back on (`.github/workflows/build.yml`) (2026-10-21)
- [x] **Our own Sloth OS installer** (`iso/`): a live system from the USB stick, trying without installing, without Anaconda
  - [x] First version: language (Welcome's 50 languages), keyboard, time zone, installing on the whole disk
    (our own partitioning + `bootc install to-filesystem`, the image is in the ISO, it works without internet too),
    progress bar, restart; the installer asks for the account too (it is created on first boot). Build:
    `tools/build-iso.sh` (Linux) or `tools/build-iso.ps1` (Windows), locally with Podman, or `.github/workflows/iso.yml`
  - [x] The installer in all 50 languages
  - [x] A full-screen "Try / Install" chooser; a browser in the live system for trying
    (Falkon since 2026-10-15; no browser goes into the installed system, the user chooses in Welcome)
  - [x] Hidden GRUB on the ISO (Esc brings it up); the firmware boot entry's name is "Sloth OS" (not "Fedora")
  - [x] A smaller ISO: the image to install unpacked, the shared files only once (goal about 5 GB)
  - [x] The bugs of the second VM test (2026-10-14) fixed:
    - with 4 GB of RAM the install ran out of memory (`bootc` unpacked the layers into `/var/tmp` in RAM):
      now it uses a temporary work partition at the end of the disk, which it then adds to the system partition;
    - at the end of the install it did not find the root partition, and did not rename the boot entry either (`lsblk --json`
      gives a flat list without `--tree`); the progress bar stood at 36% during the copy (now it follows the data written to disk);
    - KDE's welcome covered the installer; the chosen keyboard did not switch in the live system
      (so the test field showed nothing; now `kwriteconfig6 --notify`, and KWin does not follow locale1);
    - with the keyboard: the arrows did not work in the opened lists, the focus was not visible; the disk's name was
      "0x1af4" (now vendor, model, HDD/SSD/NVMe)
  - [x] ISO build without podman commit (2026-10-15): the unpacked storage of the image to install goes into a separate folder
    (`iso/payload.sh`), and it is mounted into the live system when the ISO is made. The commit that alone took an hour and a half
    on the slow machine is skipped. On the old way `mksquashfs` skipped about 1000 whiteouts ("Cannot stat … ignoring");
    this probably did not break the install (the storage puts the layers together from the `tar-split` headers),
    and on the new way the whiteouts stay as `.wh.` files (tried, the layers' checksums match
    after squashfs and overlay too)
  - [x] Fourth VM test (2026-10-15, Hyper-V, generation 2 VM): `bootc` went through ("Installation complete!"),
    then the helper stopped without a log ("Installation failed"). Cause: at the end `bootc` remounts the target
    read-only, and setting up the boot menu (`custom.cfg`) threw an exception. Fixed: before writing it remounts it
    writable, and the helper writes every unexpected error into the log
  - [x] While installing, the screen does not turn off, lock, or the machine go to sleep (the live system's settings in
    `livesys-session-extra` + the installer's D-Bus inhibition for the duration of the install)
  - [x] `tools/build-iso.ps1`: runs `build-iso.sh` directly in the Podman machine's WSL distribution (until now
    it downloaded the image twice, and the Windows → ssh → Podman path got stuck under heavy load); WSL needs
    cgroupfs and containers without cgroups (`build-iso.sh` sets it by itself)
  - [x] A space-saving ISO build (2026-10-19): the temporary OCI copy
    (about 12 GB) is skipped, the unpacker reads directly from the downloaded storage (mounted in, as a
    `containers-storage:[overlay@…]` source; tried with a small image in Podman on WSL). The peak is about 25–28 GB this way.
    CI does not download the image twice either. Hardlinking the unpacked copy to the downloaded layers was left out
    (containers/storage's own files, too risky)
  - [x] ISO size (2026-10-15: 6.9 GB, of which the squashfs 6.2 GB; zstd-19 stays; the 1.0 ISO: 6.2 GB):
    - [x] Only Sloth OS's own wallpapers stay, BlueBuild's nushell plugins are removed
      (`files/scripts/slim-image.sh`; the installed system is smaller too)
    - [x] Falkon instead of Firefox in the live system (decision: 2026-10-15): KDE, based on QtWebEngine/Chromium; an RPM,
      QtWebEngine is already in the image, so about 14 MB instead of the Firefox Flatpak's about 0.5 GB.
      Only in the live system (`iso/build.sh`); when installing without internet no browser is copied,
      the user chooses in Welcome (9 browsers now)
    - [x] Squashing the layers of the image to install into one, with a switch (2026-10-19): `SLOTH_SQUASH=1`
      (`tools/build-iso.sh`), `-Squash` (`tools/build-iso.ps1`), `squash` (CI). The replaced / deleted files (e.g. the
      old kernel) drop out; estimate: 0.5–1 GB. The price: the first update downloads the whole image, so it is off by default;
      for releases. Used for the 1.0 ISO
  - [x] Installing next to Windows (2026-10-15; still to test with a real Windows): on the disk chooser, for a disk with Windows,
    "Next to Windows" (default) or "erase the whole disk", with a size slider. The helper surveys the disk
    (`sloth-install-helper probe`): UEFI and GPT are needed; the existing free space if it is enough, otherwise shrinking the largest
    NTFS partition (C:) with `ntfsresize` (Windows keeps 20 GB of free space). Sloth OS gets its own EFI
    partition (Windows' one is not touched), the boot menu is shown, with Windows in it (`EFI/fedora/sloth-windows.cfg`,
    to a Windows boot loader on any disk), the hardware clock keeps local time. It recognizes and clearly
    explains: BitLocker (space has to be freed in Windows; it warns about the recovery key),
    fast startup / hibernation (from the header of `hiberfil.sys`), a pending disk check, BIOS mode, an MBR disk,
    too little space. Tried on a loop device: shrinking (the files intact, the partition's start unchanged), free
    space, hibernated Windows, BitLocker with and without free space. In a VM and in the container test (2026-10-21) the whole install
    and the Windows entry of the boot menu work
    - [x] Protecting the boot order (`sloth-boot-order.service`): if a Windows update put "Windows Boot Manager" at the
      front of the order, Sloth OS goes back to first place at its next start (it leaves other things, e.g. a USB stick put
      first, alone). Limit: until then the machine starts Windows; Sloth OS has to be chosen once from the machine's own
      boot menu. The Windows-side helper (2026-10-19, see the to-dos above) prevents this
  - [x] On an NVIDIA machine the NVIDIA version automatically (2026-10-15; still to test on a real NVIDIA machine): only the
    AMD/Intel one fits on the installer ISO, so the installed system handles it: `sloth-nvidia-auto.timer`
    (2 minutes after startup, then hourly until it succeeds) with an NVIDIA card, `rpm-ostree rebase` in the background
    to the NVIDIA image, with Secure Boot it also prepares enrolling the key; it runs once (it does not overwrite switching back
    by hand). A notification for the user (`sloth-nvidia-notify`): "Restart now" or the guide on Sloth Center's
    Drivers page (`sloth-center --page drivers`)
  - [x] Updates with signature verification after installing (`ostree-image-signed`; 2026-10-16): both images
    accept the other variant's signature too (`files/scripts/signing-family.sh` after the signing
    module; otherwise switching AMD/Intel <-> NVIDIA would get stuck). The installer writes the signed reference if
    policy.json requires a signature (otherwise the old one stays, so there are updates). Older installs are
    switched once by `sloth-signed-updates.timer` (the prepared version waiting for a restart too)
  - [x] Disk encryption (2026-10-16; tested on a real machine 2026-10-21, with the password prompt at boot): on the
    disk chooser "Encrypt the disk" (by default with the account's password, or a separate one; at least 8 characters),
    on a whole disk and next to Windows too. LUKS2 on the system partition (TRIM enabled), a separate unencrypted
    /boot (1 GB; GRUB cannot open LUKS2), `rd.luks.uuid` and crypttab. The password prompt runs with the chosen
    keyboard layout (`rd.vconsole.keymap`; every layout in the initramfs:
    `/usr/lib/dracut/dracut.conf.d/90-sloth-luks.conf`), the Plymouth theme shows a padlock icon instead of text
    (systemd's text is English and technical). Tried on a loop device: right/wrong password, LUKS2, TRIM, /boot, crypttab,
    the file system fills the partition. Fixed meanwhile: next to Windows it took all of the free space instead of the
    chosen size
  - [x] Old (BIOS-only) machines (after 1.0) (works with the current ISO, the VAIO runs it, the user, 2026-11-25)
  - [x] Downloading the ISO: on SourceForge (2026-10-21; GitHub releases allow at most 2 GB per file)
  - [x] **Small** — An official torrent next to the ISO, from 1.2.1 on (2026-10-29, Reddit: SourceForge is slow).
    The SourceForge download link as a web seed, so it works even when nobody seeds; the `.torrent` uploaded next to
    the ISO, and a "Torrent" link next to the website's download button
- [x] Website, download, documentation (sloth-os-linux.github.io, 2026-10-21)
