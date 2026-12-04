#!/usr/bin/env python3
"""The installer's first-page check (sloth_installer.system.machine_check) with made-up /sys and /proc."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "files/system/usr/lib/sloth-os/common"))
sys.path.insert(0, str(REPO / "iso/files/usr/lib/sloth-os/sloth-installer"))

from sloth_installer import system  # noqa: E402


def write(path, text, binary=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text) if binary else path.write_text(text)


class MachineCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.firmware = self.root / "firmware/efi"
        self.firmware.mkdir(parents=True)
        self.pci = self.root / "pci"
        self.power = self.root / "power"
        self.meminfo = self.root / "meminfo"
        write(self.meminfo, "MemTotal:       16315480 kB\nMemFree:  100 kB\n")
        write(self.pci / "0000:00:02.0/vendor", "0x8086\n")
        write(self.pci / "0000:00:02.0/class", "0x030000\n")

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        return system.machine_check(self.firmware, self.pci, self.power, self.meminfo)

    def ids(self):
        return [(c["id"], c["level"]) for c in self.check()]

    def test_a_good_desktop(self):
        self.assertEqual(self.check(), [])

    def test_legacy_bios_is_no_reason_to_stop(self):
        # since 1.6: a whole disk can be installed in BIOS mode; next to Windows says itself that it needs UEFI
        self.firmware.rmdir()
        self.assertEqual(self.ids(), [])

    def test_little_memory(self):
        write(self.meminfo, "MemTotal:        2000000 kB\n")
        self.assertEqual(self.ids(), [("memory", "warn")])
        write(self.meminfo, "MemTotal:        3900000 kB\n")   # a 4 GB computer: fine
        self.assertEqual(self.check(), [])

    def test_laptop_on_battery_and_plugged_in(self):
        write(self.power / "BAT0/type", "Battery\n")
        write(self.power / "AC/type", "Mains\n")
        write(self.power / "AC/online", "0\n")
        self.assertEqual(self.ids(), [("battery", "warn")])
        write(self.power / "AC/online", "1\n")
        self.assertEqual(self.check(), [])

    def test_a_mouse_battery_is_not_a_laptop(self):
        write(self.power / "hidpp_battery_0/type", "Battery\n")
        write(self.power / "hidpp_battery_0/scope", "Device\n")
        self.assertEqual(self.check(), [])

    def test_secure_boot_with_nvidia(self):
        write(self.firmware / system.SECURE_BOOT_VAR, b"\x06\x00\x00\x00\x01", binary=True)
        self.assertEqual(self.check(), [])   # Intel graphics only
        write(self.pci / "0000:01:00.0/vendor", "0x10de\n")
        write(self.pci / "0000:01:00.0/class", "0x030000\n")
        self.assertEqual(self.ids(), [("secureboot_nvidia", "info")])
        write(self.firmware / system.SECURE_BOOT_VAR, b"\x06\x00\x00\x00\x00", binary=True)
        self.assertEqual(self.check(), [])   # Secure Boot off

    def test_every_check_has_an_id_in_the_list(self):
        self.firmware.rmdir()
        write(self.meminfo, "MemTotal:        2000000 kB\n")
        self.assertTrue({c["id"] for c in self.check()} <= set(system.CHECKS))


PCI_IDS = """# test copy of pci.ids
10de  NVIDIA Corporation
\t2803  AD106 [GeForce RTX 4060 Ti]
10ec  Realtek Semiconductor Co., Ltd.
\t8168  RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
14c3  MEDIATEK Corp.
\t0616  MT7922 802.11ax PCI Express Wireless Network Adapter
8086  Intel Corporation
\t46a6  Alder Lake-P GT2 [Iris Xe Graphics]
\t51c8  Alder Lake PCH-P High Definition Audio Controller
"""


class Hardware(unittest.TestCase):
    """Will Sloth OS work on this computer: every part found, with a driver or without (system.hardware)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pci, self.usb, self.net = self.root / "pci", self.root / "usb", self.root / "net"
        self.firmware = self.root / "efi"
        for d in (self.pci, self.usb, self.net, self.firmware):
            d.mkdir()
        write(self.root / "hwdata/pci.ids", PCI_IDS)
        write(self.root / "hwdata/usb.ids", "8087  Intel Corp.\n\t0033  AX211 Bluetooth\n")

    def tearDown(self):
        self.tmp.cleanup()

    def pci_dev(self, slot, vendor, device, cls, driver=True):
        d = self.pci / slot
        write(d / "vendor", vendor + "\n")
        write(d / "device", device + "\n")
        write(d / "class", cls + "\n")
        if driver:
            (d / "driver").mkdir()

    def usb_iface(self, dev, iface, cls, sub, proto, driver=True, product=None, ids=("8087", "0033")):
        write(self.usb / dev / "idVendor", ids[0] + "\n")
        write(self.usb / dev / "idProduct", ids[1] + "\n")
        if product:
            write(self.usb / dev / "product", product + "\n")
        i = self.usb / f"{dev}:{iface}"
        write(i / "bInterfaceClass", cls + "\n")
        write(i / "bInterfaceSubClass", sub + "\n")
        write(i / "bInterfaceProtocol", proto + "\n")
        if driver:
            (i / "driver").mkdir()

    def hw(self):
        return system.hardware(self.pci, self.usb, self.net, self.root / "hwdata", self.firmware)

    def test_a_laptop_where_everything_works(self):
        self.pci_dev("0000:00:02.0", "0x8086", "0x46a6", "0x030000")
        self.pci_dev("0000:00:1f.3", "0x8086", "0x51c8", "0x040380")
        self.pci_dev("0000:02:00.0", "0x14c3", "0x0616", "0x028000")
        (self.net / "wlp2s0/wireless").mkdir(parents=True)
        self.usb_iface("1-10", "1.0", "e0", "01", "01")
        self.usb_iface("1-5", "1.0", "0e", "01", "00", product="HD Webcam")
        self.usb_iface("1-5", "1.1", "0e", "02", "00")                     # its video stream: the same camera
        self.assertEqual(self.hw(), [
            {"id": "graphics", "name": "Intel Iris Xe Graphics", "ok": True},
            {"id": "wifi", "name": "MediaTek MT7922 802.11ax PCI Express Wireless Network Adapter", "ok": True},
            {"id": "sound", "name": "Intel Alder Lake PCH-P High Definition Audio Controller", "ok": True},
            {"id": "bluetooth", "name": "Intel AX211 Bluetooth", "ok": True},   # no product file: usb.ids
            {"id": "camera", "name": "HD Webcam", "ok": True},
        ])

    def test_parts_without_a_driver(self):
        self.pci_dev("0000:03:00.0", "0x10ec", "0x8168", "0x020000", driver=False)
        self.usb_iface("1-5", "1.0", "0e", "01", "00", driver=False, product="Odd Camera")
        self.assertEqual([(p["id"], p["ok"]) for p in self.hw()], [("ethernet", False), ("camera", False)])
        self.assertEqual(self.hw()[0]["name"], "Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller")

    def test_wifi_with_a_driver_but_no_firmware_does_not_work(self):
        self.pci_dev("0000:02:00.0", "0x14c3", "0x0616", "0x028000")      # driver bound, no wireless interface
        self.assertEqual([(p["id"], p["ok"]) for p in self.hw()], [("wifi", False)])

    def test_nvidia_waiting_for_the_secure_boot_key_counts_as_working(self):
        self.pci_dev("0000:01:00.0", "0x10de", "0x2803", "0x030000", driver=False)
        self.assertEqual(self.hw(), [{"id": "graphics", "name": "NVIDIA GeForce RTX 4060 Ti", "ok": False}])
        write(self.firmware / system.SECURE_BOOT_VAR, b"\x06\x00\x00\x00\x01", binary=True)
        self.assertTrue(self.hw()[0]["ok"])   # check.secureboot_nvidia explains the one step after installing

    def test_unknown_devices_and_other_classes(self):
        self.pci_dev("0000:00:14.0", "0x8086", "0xa0ed", "0x0c0330")       # a USB controller: not listed
        self.pci_dev("0000:05:00.0", "0x1b21", "0x1234", "0x010601")       # a SATA controller nobody knows
        self.assertEqual(self.hw(), [{"id": "storage", "name": "", "ok": True}])

    def test_no_sys_at_all(self):
        self.assertEqual(system.hardware(self.root / "x", self.root / "y", self.root / "z", self.root / "w"), [])

    def test_every_part_has_an_id_in_the_list(self):
        self.assertTrue(set(system.PCI_PARTS.values()) | set(system.USB_PARTS.values()) <= set(system.HW_PARTS))


if __name__ == "__main__":
    unittest.main()
