# Flashing the board's USB identity

Boards normally come already flashed, with the product string
`Winnie NFC <version>` (see [USB identity](hardware.md#usb-identity) for why).
To check, see [Check that the driver finds the board](#check-that-the-driver-finds-the-board):
if the board is found, there is nothing to do.

This procedure is for a board that was not flashed, such as a prototype, or
whose identity was erased. Such a board carries WCH's default identity
(product string `USB Single Serial`).

## Is it needed?

**Only to use the board with the Reachy Mini daemon.** By default
(`--nfc-port auto`), the daemon finds the board by its product string and
only opens a port that reports `Winnie NFC <version>`: an unflashed board is
ignored. Starting the daemon with `--nfc-port <port>` bypasses the search, but
that port is not stable (see [USB identity](hardware.md#usb-identity)), so
flash every board that goes into a robot.

Everywhere else, flashing is optional. The driver works with an unflashed
board as long as its port is given explicitly:

```bash
winnie-nfc --port /dev/ttyACM0 read           # COM3 on Windows
winnie-nfc --port /dev/ttyACM0 doctor --unflashed
```

```python
NTagReader(port="/dev/ttyACM0")
```

Only the automatic search (no port given) needs the product string. Flashing a
board that will go into a robot is still recommended before using it standalone,
so that it is found the same way everywhere.

## What is written

Flashing writes the USB bridge's configuration EEPROM: vendor and product IDs
(unchanged, `1a86:55d3`), manufacturer string `Pollen Robotics` and product
string `Winnie NFC <version>`. It does not touch the NFC reader.

The configuration file depends on the board's revision, and is the same on
Windows and Linux:

| Revision | File |
|---|---|
| A3 | [`docs/usb-config/WinnieNFC-A3.cfg`](usb-config/WinnieNFC-A3.cfg) |

## When to flash

**Before the board is mounted in the robot.** The board must then be the only
`1a86:55d3` device plugged into the host: the same bridge drives other devices,
a Reachy Mini Lite's motor bus among them.

A board already mounted can only be flashed in place in a **Reachy Mini
Wireless**, from the robot's Raspberry Pi (see [In a Reachy Mini
Wireless](#in-a-reachy-mini-wireless)): its motors use the Pi's UART, so the
board is the only `1a86:55d3` device there. In a **Reachy Mini Lite**, the
board sits on a hub in the head with the motor bus: the robot has to be opened
to flash it, so flash it before assembly.

## Choosing a method

| | Windows | Linux |
|---|---|---|
| Tool | WCH's CH34xSerCfg (GUI) | [`tools/flash_usb_identity.py`](../tools/flash_usb_identity.py) |
| Needs | WCH's USB driver | `pyusb`, libusb, root |
| Board in a Reachy Mini Wireless | No: take the board out | Yes, from the robot's Raspberry Pi |
| Restore WCH's defaults | Yes (**EraseEEPROM**) | No |

Both write the same EEPROM from the same file: for a board not yet mounted,
use whichever host is at hand.

## On Windows

### 1. Install WCH's driver and tool

From WCH's download page,
<https://www.wch-ic.com/downloads/category/67.html>:

1. Download and run **`CH343SER.EXE`**, WCH's USB serial driver. The configuration
   tool needs it to see the chip.
2. Download the configuration tool archive (**CH34xSerCfg**) and extract it.

WCH's manual for the tool, *WCH USB Configuration Tool CH34xSerCfg
Instruction*, is available from the same page.

### 2. Flash the board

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

### 3. Check the result

In CH34xSerCfg, click **Refresh**, select the board again and click
**ReadConfig**. The fields must read:

| Field | Value |
|---|---|
| Vendor ID | `1A86` |
| Product ID | `55D3` |
| Manufacturer String | `Pollen Robotics` |
| Product String | `Winnie NFC A3` |

Then go on to [Check that the driver finds the board](#check-that-the-driver-finds-the-board).

### Restoring the defaults

**EraseEEPROM** in CH34xSerCfg returns the chip to WCH's default identity.
The board is then no longer found automatically: give its port explicitly, as
in [Is it needed?](#is-it-needed).

## On Linux

[`tools/flash_usb_identity.py`](../tools/flash_usb_identity.py) writes the
configuration file over USB control transfers, without WCH's driver or tool.
It never opens the serial port.

### Requirements

- `pyusb` and a libusb backend (`libusb-package`, or the system's libusb). Both
  are already in a Reachy Mini's daemon virtualenv. On a PC, install `pyusb` in
  the repository's virtualenv only (it is not a dependency of the driver). This
  needs a clone of the repository with its virtualenv, created as in the
  README's [From the repository](../README.md#from-the-repository); run all the
  commands below from the root of the clone:

  ```bash
  .venv/bin/pip install pyusb
  # if the virtualenv was created with uv, it has no pip:
  uv pip install --python .venv pyusb
  ```

  The system's libusb is usually already there (`ldconfig -p | grep libusb-1.0`);
  otherwise, install `libusb-package` the same way as `pyusb`.
- Root, to write to the USB device.
- Exactly one `1a86:55d3` device plugged in: the tool refuses to run otherwise
  (see [When to flash](#when-to-flash)).

### Board alone

1. Plug only the board into the PC, and check that it is the only
   `1a86:55d3` device, and that it is the board:

   ```bash
   lsusb -d 1a86:55d3    # exactly one line: note its bus and device numbers
   ```

   Unplug the board: the line must disappear. Then plug it back in. If the line
   stays, it is another device on the same bridge, such as a Reachy Mini Lite's
   motor bus: do not flash it, the daemon would take it for the NFC board.
2. Flash it:

   ```bash
   # Read only: prints the device, the current and target identities, saves a backup
   sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg

   # Write, then read back and compare: fails on any mismatch
   sudo .venv/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg --write
   ```

   Before writing, the tool shows the device's bus and device numbers and asks
   for confirmation. Check them against `lsusb -d 1a86:55d3` (they change
   each time the board is plugged in), then type `yes`.

3. Unplug and replug the board: the new identity only takes effect after a
   power cycle.
4. Check the result:

   ```bash
   ls -l /dev/serial/by-id/
   # usb-Pollen_Robotics_Winnie_NFC_<version>_...-if00 -> ../../ttyACM<n>
   ```

   Then go on to [Check that the driver finds the board](#check-that-the-driver-finds-the-board).

### In a Reachy Mini Wireless

From a shell on the robot, in a clone of this repository, with the daemon's
virtualenv, which already has `pyusb` and libusb:

1. Switch the daemon's NFC reader off, so that it releases the board:

   ```bash
   curl -X POST http://localhost:8000/api/nfc/enabled \
        -H "Content-Type: application/json" -d '{"enabled": false}'
   ```

   The daemon remembers this choice across restarts (`nfc_enabled` in
   `daemon_config.json`): do not skip step 5.
2. Flash the board:

   ```bash
   # Read only: prints the current and target identities, saves a backup
   sudo /venvs/mini_daemon/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg

   # Write, then read back and compare: fails on any mismatch
   sudo /venvs/mini_daemon/bin/python tools/flash_usb_identity.py docs/usb-config/WinnieNFC-A3.cfg --write
   ```

   Before writing, the tool asks for confirmation: type `yes`. In a Wireless,
   the motors use the Raspberry Pi's UART, so the only `1a86:55d3` device is
   the board.

3. Power the robot off and on: the new identity only takes effect after a
   power cycle.
4. Check the result:

   ```bash
   ls -l /dev/serial/by-id/
   # usb-Pollen_Robotics_Winnie_NFC_<version>_...-if00 -> ../../ttyACM<n>
   ```

5. Switch the daemon's NFC reader back on:

   ```bash
   curl -X POST http://localhost:8000/api/nfc/enabled \
        -H "Content-Type: application/json" -d '{"enabled": true}'
   ```

   The daemon searches for the board again when the reader starts, and finds
   it by its new product string: `GET /api/nfc/status` reports it.

## Check that the driver finds the board

On either system, with no port given:

```bash
winnie-nfc doctor              # installed from PyPI
.venv/bin/winnie-nfc doctor    # from a clone of the repository
```

The first step must read `[ok]  USB identity: <port>, Winnie NFC A3`. Without
the driver, the product string can also be checked from PowerShell or from
`/dev/serial/by-id/`, as shown in [USB identity](hardware.md#usb-identity).
