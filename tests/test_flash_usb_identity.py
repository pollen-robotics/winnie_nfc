import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "flash_usb_identity", ROOT / "tools" / "flash_usb_identity.py"
)
flash = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(flash)

A3_CFG = flash.parse_cfg(
    (ROOT / "docs" / "usb-config" / "WinnieNFC-A3.cfg").read_text()
)
# Written over an erased EEPROM and read back on a real board, which then
# enumerated as "Pollen Robotics Winnie NFC A3" and kept its chip serial.
A3_IMAGE = bytes.fromhex(
    "53236000861ad35500004380000000000000000000000000000000000000000000000000"
    "000000001c1c03570069006e006e006900650020004e004600430020004100330000000000"
    "0000000000000020200350006f006c006c0065006e00200052006f0062006f007400690063"
    "00730000000000000000"
)


def test_an_erased_eeprom_gets_the_verified_a3_image():
    erased = bytearray(b"\xff" * flash.EEPROM_SIZE)
    assert flash.build_image(erased, A3_CFG) == A3_IMAGE


def test_a_flashed_board_needs_no_write():
    assert flash.build_image(bytearray(A3_IMAGE), A3_CFG) == A3_IMAGE


def test_the_image_holds_the_strings():
    assert flash.usb_string(A3_IMAGE, 0x28) == "Winnie NFC A3"
    assert flash.usb_string(A3_IMAGE, 0x50) == "Pollen Robotics"
    assert flash.usb_string(A3_IMAGE, 0x10) is None


def test_a_string_the_cfg_byte_disables_is_refused():
    with pytest.raises(ValueError, match="SN"):
        flash.build_image(bytearray(A3_IMAGE), {**A3_CFG, "SN": "0001"})


class FakeDevice:
    bus, address = 3, 7


@pytest.mark.parametrize("answer", ["yes", "YES", " yes\n"])
def test_writing_goes_on_once_confirmed(answer, capsys):
    assert flash.confirm(FakeDevice(), A3_IMAGE, ask=lambda _: answer)
    out = capsys.readouterr().out
    assert "bus 003 device 007" in out
    assert "motor bus" in out


@pytest.mark.parametrize("answer", ["", "y", "no", "oui"])
def test_writing_stops_without_a_yes(answer):
    assert not flash.confirm(FakeDevice(), A3_IMAGE, ask=lambda _: answer)


def test_writing_stops_without_a_terminal():
    def no_input(_):
        raise EOFError

    assert not flash.confirm(FakeDevice(), A3_IMAGE, ask=no_input)
