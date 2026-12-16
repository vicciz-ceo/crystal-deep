"""The model machine: memory, DAC, keyboard queue, serial text and speaker events (DESIGN.md sections 5, 7, 8).

Only what the program can observe is modelled. Addresses come from tools/layout.py.
"""
import collections
import os
import struct
import sys

_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import layout  # noqa: E402

from . import rom  # noqa: E402

MEM_SIZE = 0x100000
M32 = 0xFFFFFFFF
GLOBAL_ADDR = layout.GLOBAL_ADDR
GLOBAL_SIZE = {name: size for (name, _a, size, _t) in layout.GLOBALS}
VGA_ROM_BASE = 0xC0000
BOOT_IMAGE_ADDR = layout.BASE


class ModelError(Exception):
    """The test or the model itself asked for something DESIGN.md forbids (not a program error)."""


def u32(x):
    """x modulo 2^32, as an unsigned value."""
    return x & M32


def s32v(x):
    """Signed view of the low 32 bits of x."""
    x &= M32
    return x - 0x100000000 if x & 0x80000000 else x


def u16(x):
    return x & 0xFFFF


def u8(x):
    return x & 0xFF


class Machine:
    """mem: bytearray(0x100000), dac: 256 x [r, g, b] (0-63), keys: deque of scancodes, serial: list of str,
    sound: list of ('on', divisor) / ('off',), unknown: list of (address, size, why), halted: bool."""

    def __init__(self):
        self.mem = bytearray(MEM_SIZE)
        self.dac = [[0, 0, 0] for _ in range(256)]
        self.keys = collections.deque()
        self.serial = []
        self.sound = []
        self.unknown = []
        self.halted = False

    # -- memory ----------------------------------------------------------------------------------

    def _chk(self, a, n):
        if a < 0 or a + n > MEM_SIZE:
            raise ModelError("address 0x%X (+%d) is outside the modelled 1 MB" % (a, n))

    def r8(self, a):
        self._chk(a, 1)
        return self.mem[a]

    def r16(self, a):
        self._chk(a, 2)
        return struct.unpack_from("<H", self.mem, a)[0]

    def r32(self, a):
        self._chk(a, 4)
        return struct.unpack_from("<I", self.mem, a)[0]

    def s32(self, a):
        self._chk(a, 4)
        return struct.unpack_from("<i", self.mem, a)[0]

    def w8(self, a, v):
        self._chk(a, 1)
        self.mem[a] = v & 0xFF

    def w16(self, a, v):
        self._chk(a, 2)
        struct.pack_into("<H", self.mem, a, v & 0xFFFF)

    def w32(self, a, v):
        self._chk(a, 4)
        struct.pack_into("<I", self.mem, a, v & M32)

    def read(self, a, n):
        self._chk(a, n)
        return bytes(self.mem[a:a + n])

    def write(self, a, data):
        data = bytes(data)
        self._chk(a, len(data))
        self.mem[a:a + len(data)] = data

    # -- globals (by their tools/layout.py name) ---------------------------------------------------

    @staticmethod
    def _gaddr(name):
        try:
            return GLOBAL_ADDR[name], GLOBAL_SIZE[name]
        except KeyError:
            raise ModelError("no global named %r" % (name,)) from None

    def g(self, name):
        """Unsigned value of a global (BOOT_DRIVE is a byte, the others dwords)."""
        a, size = self._gaddr(name)
        if size == 1:
            return self.r8(a)
        if size != 4:
            raise ModelError("%s is a table; use key_down()/key_hit()" % name)
        return self.r32(a)

    def gs(self, name):
        """Signed value of a global."""
        a, size = self._gaddr(name)
        if size == 1:
            v = self.r8(a)
            return v - 256 if v & 0x80 else v
        if size != 4:
            raise ModelError("%s is a table; use key_down()/key_hit()" % name)
        return self.s32(a)

    def setg(self, name, v):
        a, size = self._gaddr(name)
        if size == 1:
            self.w8(a, v)
        elif size == 4:
            self.w32(a, v)
        else:
            raise ModelError("%s is a table; use set_key()" % name)

    def key_down(self, code):
        """KEYS[code]: 1 while the key is held."""
        return self.r8(GLOBAL_ADDR["KEYS"] + (code & 0x7F))

    def key_hit(self, code):
        """KEYS_HIT[code]."""
        return self.r8(GLOBAL_ADDR["KEYS_HIT"] + (code & 0x7F))

    def set_key(self, code, down=1, hit=None):
        self.w8(GLOBAL_ADDR["KEYS"] + (code & 0x7F), 1 if down else 0)
        if hit is not None:
            self.w8(GLOBAL_ADDR["KEYS_HIT"] + (code & 0x7F), 1 if hit else 0)

    # -- other state -----------------------------------------------------------------------------

    def mark_unknown(self, addr, size, why):
        """Record bytes whose value the model cannot predict (once per address, size and reason)."""
        entry = (addr, size, why)
        if entry not in self.unknown:
            self.unknown.append(entry)

    def mark_unknown_global(self, name, why):
        a, size = self._gaddr(name)
        self.mark_unknown(a, size, why)

    def text(self):
        """Everything the program sent to the serial port, as one string."""
        return "".join(self.serial)

    def copy(self):
        c = Machine.__new__(Machine)
        c.mem = bytearray(self.mem)
        c.dac = [list(e) for e in self.dac]
        c.keys = collections.deque(self.keys)
        c.serial = list(self.serial)
        c.sound = list(self.sound)
        c.unknown = list(self.unknown)
        c.halted = self.halted
        return c


def boot_machine(image=None):
    """The state BOOT leaves (DESIGN.md section 5): the image at 0x7C00 (if given), the VGA BIOS ROM at
    0xC0000, FONT_PTR = 0xC8280, BOOT_DRIVE = 0, the BIOS default palette for mode 13h, everything else zero."""
    m = Machine()
    if image is not None:
        image = bytes(image)
        if BOOT_IMAGE_ADDR + len(image) > VGA_ROM_BASE:
            raise ModelError("image of %d bytes does not fit below the VGA ROM" % len(image))
        m.write(BOOT_IMAGE_ADDR, image)
    bios = rom.vga_bios()
    m.write(VGA_ROM_BASE, bios)
    m.setg("FONT_PTR", VGA_ROM_BASE + rom.FONT_OFFSET)
    m.setg("BOOT_DRIVE", 0)
    m.dac = rom.default_palette()
    return m
