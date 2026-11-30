# Flashing the board's USB identity

A new board's CH343 bridge carries WCH's default identity (product string
`USB Single Serial`). The driver finds the board by its product string
`Winnie NFC <version>`, so each board must be flashed once before use (see
[USB identity](hardware.md#usb-identity) for why).

Flashing writes the CH343's configuration EEPROM: vendor and product IDs
(unchanged, `1a86:55d3`), manufacturer string `Pollen Robotics` and product
string `Winnie NFC <version>`. It does not touch the CLRC663.

The configuration files leave the serial string unset (`SN=` empty, serial
string disabled in `CFG`), so that two boards flashed from the same file do
not share a serial number: on Linux, `/dev/serial/by-id/` names each board by
its serial number.

## Requirements

- A Windows PC: WCH's configuration tool only runs on Windows. On Linux,
  including a board already mounted in a robot, see [On Linux](#on-linux)
- The configuration file for the board's revision, from
  [`docs/usb-config/`](usb-config/):

| Revision | File |
|---|---|
| A3 | [`WinnieNFC-A3.cfg`](usb-config/WinnieNFC-A3.cfg) |

## 1. Install WCH's driver and tool

From WCH's download page,
<https://www.wch-ic.com/downloads/category/67.html>:

1. Download and run **`CH343SER.EXE`**, the CH343 VCP driver. The configuration
   tool needs it to see the chip.
2. Download the configuration tool archive (**CH34xSerCfg**) and extract it.

## 2. Flash the board

1. Plug the board into the PC.
2. Open `CH34xSerCfg.exe` from the extracted archive.
3. Click **Refresh**, then select the board in the device tree on the left:
   `WCH USB=>SerialPort` → `CH343G/P` → `USB-Enhanced-SERIAL CH343 (COMx)`.
4. Click **LoadDefault** to start from the chip's default parameters.
5. Click **LoadCfg** and choose the configuration file for the board's
   revision (`WinnieNFC-A3.cfg`).
6. Click **SetConfig** to write the configuration to the chip.
7. Unplug and replug the board: the new identity only takes effect after a
   power cycle.

## 3. Check the result

In CH34xSerCfg, click **Refresh**, select the board again and click
**ReadConfig**. The fields must read:

| Field | Value |
|---|---|
| Vendor ID | `1A86` |
| Product ID | `55D3` |
| Manufacturer String | `Pollen Robotics` |
| Product String | `Winnie NFC A3` |

Then check that the driver finds the board, on Windows or Linux:

```bash
winnie-nfc doctor
```

Without the driver, the product string can also be checked from PowerShell or
from `/dev/serial/by-id/` on Linux, as shown in
[USB identity](hardware.md#usb-identity).

## On Linux

[`tools/flash_usb_identity.py`](../tools/flash_usb_identity.py) writes the
same configuration file over USB, without WCH's driver or tool. It never opens
the serial port. It needs `pyusb` and a libusb backend (`libusb-package`, or
the system's libusb), both already in a Reachy Mini's daemon virtualenv, and
root to write to the USB device.

The tool refuses to run unless exactly one `1a86:55d3` device is plugged in: a
Reachy Mini Lite's motor bus uses the same bridge, so unplug it first.

```bash
# 1. Read only: prints the current and target identities, saves a backup
sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg

# 2. Write, then read back and compare
sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg --write
```

On a robot, stop the daemon's NFC reader first
(`POST /api/nfc/enabled` with `{"enabled": false}`), and use
`/venvs/mini_daemon/bin/python`. Then unplug and replug the board (on a robot,
power it off and on) and check `/dev/serial/by-id/` as in
[USB identity](hardware.md#usb-identity).

## Restoring the defaults

**EraseEEPROM** in CH34xSerCfg returns the chip to WCH's default identity.
The board is then no longer found by the driver, unless `--port` is given.

## Reference

WCH's manual for the tool, *WCH USB Configuration Tool CH34xSerCfg
Instruction*, is available from the same download page.
