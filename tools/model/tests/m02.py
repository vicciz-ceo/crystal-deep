"""SYS (M02): the bootstrap test with the SYS fixture in MAIN's slot (tests/fixtures/README.md).

The fixture calls PUTC, HEX32 (twice), DUMP (three times) and HALT with known values in every register, and
checks that EAX, EBX, ECX, EDX, ESI, EDI, ESP and the direction flag survive each call.
"""
import re

from model.testrun import RawImage

FIXTURE = "tests/fixtures/sys_fixture.hex"
LETTERS = {"a": "EAX", "b": "EBX", "c": "ECX", "d": "EDX", "s": "ESI", "i": "EDI", "p": "ESP (pushes and pops do not balance)",
           "f": "the direction flag (std without cld)"}


def _explain(got_line):
    m = re.search(r" !([abcdsipf]+)\n?$", got_line)
    if m:
        return "The fixture says this call changed: " + ", ".join(LETTERS[c] for c in m.group(1)) + \
               " (SYS must preserve every register except EBP)."
    if got_line.endswith(" ok\n"):
        return "The registers survived, but the text SYS sent before ' ok' is wrong."
    return ""


def images():
    t = RawImage("sys", "SYS runs the SYS fixture: PUTC, HEX32, DUMP and HALT called with known values in all "
                 "registers; every register, ESP and the direction flag must survive each call",
                 parts=("M02",), base=("M00",))
    t.at_hex(0x7E00, FIXTURE)
    dump16 = "00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n"
    calls = [("call 1: PUTC with EAX = 0x11111141 (AL = 'A')", "A ok\n"),
             ("call 2: HEX32 with EAX = 0x0123ABCD", "0123ABCD ok\n"),
             ("call 3: HEX32 with EAX = 0xFEDC5678", "FEDC5678 ok\n"),
             ("call 4: DUMP of 20 bytes at 0x7F80 (a full line, then 4 bytes and a newline)",
              dump16 + "11 22 33 44 \n ok\n"),
             ("call 5: DUMP of 16 bytes at 0x7F80 (exactly one line, no extra newline)", dump16 + " ok\n"),
             ("call 6: DUMP with ECX = 0 (sends nothing)", " ok\n"),
             ("call 7: HALT (a newline, HALT, a newline, then the machine stops)", "\nHALT\n")]
    for hint, text in calls:
        t.expect_text(text, hint=hint, explain=_explain)
    return [t]
