#!/usr/bin/env python3
"""Flash the board's USB identity from Linux, as CH34xSerCfg does on Windows.

Writes the CH343's configuration EEPROM over USB control transfers, from the
same configuration file as the Windows procedure (docs/usb-config/). The serial
port is never opened, so nothing reaches the CLRC663.

Without --write, only reads the EEPROM, saves it to a backup file and prints
what would be written. With --write, asks for confirmation, writes the bytes
that differ, then reads the EEPROM back and fails on any mismatch. Unplug and
replug the board (power off and on a robot) for the new identity to show up.

The tool cannot tell the board from another device on the same bridge: a
Reachy Mini Lite's motor bus reports the same IDs and the same default product
string. Flashing that bus by mistake would make the daemon take it for the NFC
board. Hence the confirmation, which names the device by its USB location so
that it can be checked against `lsusb` with the board unplugged.

Needs pyusb and a libusb backend (libusb-package, or the system's libusb), and
write access to the USB device: root, or a udev rule.

Usage:
    sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/<rev>.cfg
    sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/<rev>.cfg --write

The vendor requests and the EEPROM layout come from CH34xSerCfg_GUI
(https://github.com/mtoolstec/CH34xSerCfg_GUI, MIT licence).
"""

import argparse
import sys
import time

WCH_VID, CH343_PID = 0x1A86, 0x55D3
EEPROM_SIZE = 0x78
# (cfg key, offset, slot size, enable bit in the CFG byte)
STRINGS = (
    ("SN", 0x10, 0x18, 0x80),
    ("PROD", 0x28, 0x28, 0x40),
    ("MAU", 0x50, 0x28, 0x20),
)


def parse_cfg(text):
    """The key=value pairs of a CH34xSerCfg configuration file, keys upper-cased."""
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if "=" in line and not line.startswith(("#", ";", "[")):
            key, value = line.split("=", 1)
            values[key.strip().upper()] = value.strip()
    return values


def usb_string(image, offset):
    """The USB string descriptor stored at `offset`, or None when there is none."""
    length = image[offset + 1]
    if image[offset + 2] != 0x03 or not 2 <= length <= 0x27 or length % 2:
        return None
    return bytes(image[offset + 3 : offset + 1 + length]).decode("utf-16-le", "replace")


def build_image(current, cfg):
    """The EEPROM image `cfg` describes, on top of the `current` one."""
    configured = current[0:2] == b"\x53\x23" and current[4:8] != b"\xff" * 4
    # An erased EEPROM starts from WCH's header, as CH34xSerCfg does.
    image = (
        bytearray(current)
        if configured
        else bytearray(b"\x53\x23\x40\x00") + bytes(EEPROM_SIZE - 4)
    )
    image[0] = int(cfg["SIG"], 16)
    image[2] = int(cfg["CFG"], 16)
    image[4:6] = int(cfg["VID"], 16).to_bytes(2, "little")
    image[6:8] = int(cfg["PID"], 16).to_bytes(2, "little")
    image[8:10] = int(cfg["BCD"], 16).to_bytes(2, "little")
    image[10] = (int(cfg["POWER"]) + 1) // 2  # mA in the file, 2 mA units on USB
    image[11] = int(cfg["ATTRIBUTES"], 16)
    for key, offset, size, enable in STRINGS:
        text = cfg.get(key, "")
        encoded = text.encode("utf-16-le")
        if len(encoded) + 3 > size:
            raise ValueError(f"{key} is too long: {text!r}")
        if bool(text) != bool(image[2] & enable):
            raise ValueError(f"{key}={text!r} does not match CFG={cfg['CFG']}")
        slot = bytearray(size)
        if text:
            slot[0] = slot[1] = len(encoded) + 2
            slot[2] = 0x03
            slot[3 : 3 + len(encoded)] = encoded
        image[offset : offset + size] = slot
    return image


def describe(image):
    return (
        f"VID:PID {image[5]:02X}{image[4]:02X}:{image[7]:02X}{image[6]:02X}, "
        f"CFG {image[2]:02X}, {image[10] * 2} mA, "
        f"manufacturer {usb_string(image, 0x50)!r}, "
        f"product {usb_string(image, 0x28)!r}, "
        f"serial {usb_string(image, 0x10)!r}"
    )


def location(dev):
    """Where the device sits on USB, as lsusb names it."""
    return f"bus {dev.bus:03d} device {dev.address:03d}"


def confirm(dev, current, ask=input):
    """Whether the user confirms that `dev` is the Winnie board to flash."""
    print(
        f"\nAbout to flash the {WCH_VID:04x}:{CH343_PID:04x} device at "
        f"{location(dev)}, product {usb_string(current, 0x28)!r}.\n"
        "A Reachy Mini Lite's motor bus has the same identity: make sure this "
        "is the NFC board.\nUnplugging the board must make this device "
        f"disappear from `lsusb -d {WCH_VID:04x}:{CH343_PID:04x}`."
    )
    try:
        answer = ask("Type 'yes' to flash it: ")
    except EOFError:
        answer = ""
    return answer.strip().lower() == "yes"


def _read(dev):
    return bytearray(
        dev.ctrl_transfer(0xC0, 0x54, offset << 8, 0xA001, 1, timeout=800)[0]
        for offset in range(EEPROM_SIZE)
    )


def _write_byte(dev, offset, value):
    dev.ctrl_transfer(0x40, 0x54, (offset << 8) | value, 0xA001, None, timeout=800)
    dev.ctrl_transfer(0x40, 0x5E, 0x000A, 0, None, timeout=800)  # commit
    time.sleep(0.012)


def _find_device():
    import usb.core  # ty: ignore[unresolved-import]  # not a package dependency

    try:
        import libusb_package  # ty: ignore[unresolved-import]

        backend = libusb_package.get_libusb1_backend()
    except ImportError:
        backend = None  # pyusb's default: the system's libusb
    devices = list(
        usb.core.find(
            find_all=True, idVendor=WCH_VID, idProduct=CH343_PID, backend=backend
        )
    )
    if len(devices) != 1:
        # A Reachy Mini Lite's motor bus uses the same bridge and IDs.
        sys.exit(
            f"expected exactly one {WCH_VID:04x}:{CH343_PID:04x} device, "
            f"found {len(devices)}: unplug the others. In a Reachy Mini Lite, "
            f"the board shares a hub with the motor bus: flash it before "
            f"assembly (see docs/flashing.md)"
        )
    return devices[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("cfg", help="configuration file, from docs/usb-config/")
    parser.add_argument(
        "--write", action="store_true", help="write the EEPROM (default: read only)"
    )
    parser.add_argument(
        "--backup",
        default="ch343_eeprom_backup.bin",
        help="where to save the current EEPROM",
    )
    args = parser.parse_args()

    with open(args.cfg) as f:
        cfg = parse_cfg(f.read())
    dev = _find_device()
    current = _read(dev)
    target = build_image(current, cfg)
    print(f"device:  {location(dev)}")
    print(f"current: {describe(current)}")
    print(f"target:  {describe(target)}")
    if not args.write:
        with open(args.backup, "wb") as f:
            f.write(current)
        print(
            f"current EEPROM saved to {args.backup}. Run again with --write to flash."
        )
        return 0

    changed = [(i, v) for i, v in enumerate(target) if v != current[i]]
    if not changed:
        print("already flashed with this configuration: nothing to write.")
        return 0
    if not confirm(dev, current):
        sys.exit("not confirmed: nothing written")
    print(f"writing {len(changed)} bytes")
    for offset, value in changed:
        _write_byte(dev, offset, value)
    time.sleep(0.15)
    readback = _read(dev)
    bad = [f"0x{i:02X}" for i in range(EEPROM_SIZE) if readback[i] != target[i]]
    if bad:
        sys.exit(f"readback mismatch at {', '.join(bad)}")
    print(
        "written and verified. Unplug and replug the board (power off and on a robot)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
