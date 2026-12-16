"""The VGA BIOS ROM of v86 0.4.0 and what the model takes from it (DESIGN.md sections 4, 5, 10)."""
import base64
import os
import re

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V86 = os.path.join(_ROOT, "vendor", "v86@0.4.0")
BINARIES_JS = os.path.join(V86, "build", "binaries.js")
VGABIOS_BIN = os.path.join(V86, "bios", "vgabios.bin")

FONT_OFFSET = 0x8280          # int 10h AX=1130h BH=03h returns C000:8280 in v86 0.4.0
ROM_BASE = 0xC0000

_cache = {}


def _embedded_vgabios():
    """The base64 string bound to the export 'vgabios' of build/binaries.js, decoded."""
    with open(BINARIES_JS, "r", encoding="latin-1") as f:
        text = f.read()
    export = re.search(r"export\s*\{([^}]*)\}", text)
    if not export:
        raise RuntimeError("binaries.js has no export list")
    var = None
    for part in export.group(1).split(","):
        bits = part.split()
        if len(bits) == 3 and bits[1] == "as" and bits[2] == "vgabios":
            var = bits[0]
        elif len(bits) == 1 and bits[0] == "vgabios":
            var = "vgabios"
    if var is None:
        raise RuntimeError("binaries.js does not export 'vgabios'")
    m = re.search(r'(?<![\w$])%s\s*=\s*\w+\(\s*"([A-Za-z0-9+/=]+)"\s*\)' % re.escape(var), text)
    if not m:
        raise RuntimeError("binaries.js: no base64 string bound to %r" % var)
    return base64.b64decode(m.group(1))


def vga_bios():
    """The VGA BIOS ROM bytes embedded in vendor/v86@0.4.0/build/binaries.js.

    Checked against vendor/v86@0.4.0/bios/vgabios.bin (they must be identical)."""
    if "rom" not in _cache:
        rom = _embedded_vgabios()
        with open(VGABIOS_BIN, "rb") as f:
            ref = f.read()
        if rom != ref:
            raise RuntimeError("binaries.js vgabios differs from bios/vgabios.bin")
        _cache["rom"] = rom
    return _cache["rom"]


def font8x8():
    """1,024 bytes: characters 0-127, 8 bytes each (row 0 first, bit 7 = leftmost pixel)."""
    return vga_bios()[FONT_OFFSET:FONT_OFFSET + 1024]


# The 16 EGA colours that start the 256-colour table, then the first grey ramp entries.
_EGA16 = [(0, 0, 0), (0, 0, 42), (0, 42, 0), (0, 42, 42), (42, 0, 0), (42, 0, 42), (42, 21, 0), (42, 42, 42),
          (21, 21, 21), (21, 21, 63), (21, 63, 21), (21, 63, 63), (63, 21, 21), (63, 21, 63), (63, 63, 21),
          (63, 63, 63)]
_GREY_START = [(0, 0, 0), (5, 5, 5), (8, 8, 8), (11, 11, 11)]


def default_palette_offset():
    """ROM offset of the 256-colour table the BIOS loads for mode 13h.

    The ROM holds several palette tables (64-entry EGA tables too). The 256-colour one is the only place
    where the 16 EGA colours are followed by a grey ramp (0, 5, 8, 11, ...) and 768 bytes of 6-bit values."""
    rom = vga_bios()
    prefix = bytes(v for rgb in _EGA16 + _GREY_START for v in rgb)
    hits = []
    i = rom.find(prefix)
    while i >= 0:
        if i + 768 <= len(rom) and max(rom[i:i + 768]) <= 63:
            hits.append(i)
        i = rom.find(prefix, i + 1)
    if len(hits) != 1:
        raise RuntimeError("expected one 256-colour palette table in the VGA BIOS, found %r" % (hits,))
    return hits[0]


def default_palette():
    """256 entries [r, g, b] (6-bit DAC values): the table the BIOS loads for mode 13h."""
    if "pal" not in _cache:
        o = default_palette_offset()
        rom = vga_bios()
        _cache["pal"] = [[rom[o + 3 * i], rom[o + 3 * i + 1], rom[o + 3 * i + 2]] for i in range(256)]
    return [list(e) for e in _cache["pal"]]


def canvas_rgb(v6):
    """The 8-bit value v86 shows for a 6-bit DAC value: (v << 2) | (v & 1) * 3."""
    return (v6 << 2) | ((v6 & 1) * 3)
