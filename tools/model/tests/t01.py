"""TESTRUN (T01): two images that together use every op (DESIGN.md section 10, Bootstrap order).

Image 'ops': SET, SETB, FILL, COPY with DUMPs, CALL of a routine that records its registers (REC), CALL of
routines that break the rules (BAD: ESP, DF and x87 together; BAD_ESP, BAD_DF, BAD_X87, BAD_ESP_UP: one rule each,
so a TESTRUN that checks only one or two of the three conditions fails) and the recovery (BAD twice: equal ESP in
both C! lines), CALL of SYS entries, BLIT, IDPAL, SYNC with screenshots, a SYNC that waits, END. Image 'badop': the
unknown op 0x2A. REC and the BAD routines are hand-typed fixtures (tests/fixtures).
"""
import layout
from model.testrun import Breaks, TestImage

SCRATCH = layout.TABLES["SCRATCH_FIXTURE"]            # 0x5900
BACKBUF = layout.TABLES["BACKBUF"]
REC_AT, BAD_AT = 0xA700, 0xA740
BAD_ESP_AT, BAD_DF_AT, BAD_X87_AT, BAD_UP_AT = 0xA750, 0xA760, 0xA770, 0xA780


def rec_model(m, regs):
    """REC stores EAX, EBX, ECX, EDX, ESI, EDI as dwords at 0x5900..0x5914."""
    for i, r in enumerate(("eax", "ebx", "ecx", "edx", "esi", "edi")):
        m.w32(SCRATCH + 4 * i, regs[r])


def bad_model(m, regs):
    """BAD leaves one value on the x87 stack, sets the direction flag and returns with ESP 4 lower."""
    return Breaks(esp=-4, df=True, x87=1)


def _fixtures(t):
    t.put_hex_file("tests/fixtures/rec.hex", REC_AT)
    t.put_hex_file("tests/fixtures/bad.hex", BAD_AT)
    t.put_hex_file("tests/fixtures/bad_esp.hex", BAD_ESP_AT)
    t.put_hex_file("tests/fixtures/bad_df.hex", BAD_DF_AT)
    t.put_hex_file("tests/fixtures/bad_x87.hex", BAD_X87_AT)
    t.put_hex_file("tests/fixtures/bad_esp_up.hex", BAD_UP_AT)
    t.model_routine(REC_AT, rec_model, "REC (fixture)")
    t.model_routine(BAD_AT, bad_model, "BAD (fixture)")
    t.model_routine(BAD_ESP_AT, lambda m, regs: Breaks(esp=-4), "BAD_ESP (fixture: ESP 4 lower only)")
    t.model_routine(BAD_DF_AT, lambda m, regs: Breaks(df=True), "BAD_DF (fixture: direction flag only)")
    t.model_routine(BAD_X87_AT, lambda m, regs: Breaks(x87=1), "BAD_X87 (fixture: one x87 value only)")
    t.model_routine(BAD_UP_AT, lambda m, regs: Breaks(esp=4), "BAD_ESP_UP (fixture: ESP 4 higher only)")


def ops_image():
    t = TestImage("ops", "every TESTRUN op: SET, SETB, FILL, COPY, DUMP, CALL (with registers, with a rule-breaking "
                  "routine), BLIT, IDPAL, SYNC, END", parts=("T01",))
    _fixtures(t)
    s = SCRATCH

    t.case("FILL and DUMP: clear 256 bytes, fill 32 of them, dump (a full line and more)")
    t.fill(s, 0x00, 0x100)
    t.fill(s, 0xA5, 32)
    t.dump(s, 32)
    t.case("SET stores a dword, SETB only the low byte, SET works at an odd address")
    t.set(s + 4, 0x12345678)
    t.setb(s + 8, 0x1AB)
    t.set(s + 0x11, 0xCAFEBABE)
    t.dump(s, 24)
    t.case("COPY moves bytes (a count of 0 is not specified by DESIGN.md: TESTRUN may loop 2^32 times, so it is never used)")
    t.copy(s + 0x20, s, 24)
    t.dump(s + 0x20, 24)
    t.case("a large FILL and its edges (0x5A00-0x5CFF)")
    t.fill(0x5D00, 0x00, 16)
    t.fill(0x5A00, 0x3C, 0x300)
    t.dump(0x59F8, 16)
    t.dump(0x5CF8, 16)
    t.case("DUMP lengths: 0, 1, 16, 17 bytes")
    t.dump(s, 0)
    t.dump(s, 1)
    t.dump(s, 16)
    t.dump(s, 17)
    t.case("CALL sets EAX = ESI = b and EBX = ECX = c, EDX = EDI = 0 (REC records them)")
    t.call(REC_AT, 0x12345678, 0x9ABCDEF0, note="REC")
    t.dump(s, 24, label="registers REC saw: EAX, EBX, ECX, EDX, ESI, EDI")
    t.case("CALL of SYS entries with registers")
    t.call("M02.HEX32", 0xDEADBEEF)
    t.call("M02.PUTC", 0x0A)
    t.call("M02.DUMP", s, 4)
    t.case("CALL of routines that each break exactly one rule: a C! line naming that fault, and TESTRUN's own recovery")
    t.call(BAD_ESP_AT, note="BAD_ESP: ESP 4 lower, DF clear, x87 empty")
    t.call(BAD_DF_AT, note="BAD_DF: only the direction flag set")
    t.call(BAD_X87_AT, note="BAD_X87: only one value left on the x87 stack")
    t.call(BAD_UP_AT, note="BAD_ESP_UP: ESP 4 higher")
    t.case("CALL of a routine that breaks all three (BAD), twice in a row: equal ESP in both C! lines (TESTRUN restores its own "
           "stack); a REC call after each shows the recovery")
    t.call(BAD_AT, note="BAD")
    t.call(REC_AT, 0x0BADF00D, 0x600DCAFE, note="REC again: TESTRUN must have restored ESP, cld and fninit")
    t.dump(s, 24, label="registers REC saw after the recovery")
    t.call(BAD_AT, note="BAD again: the same ESP in the C! line as the first time")
    t.call(BAD_ESP_AT, note="BAD_ESP once more: no stray DF or x87 left over from BAD")
    t.case("BLIT: BACKBUF all colour 7 to the screen; a screenshot with the default palette")
    t.fill(BACKBUF, 7, 64000)
    t.blit()
    t.sync(screenshot=True)
    t.case("a pattern in BACKBUF made with SET, COPY and FILL; IDPAL; a screenshot with exact indices")
    for k in range(64):
        t.set(BACKBUF + 4 * k, (4 * k) | ((4 * k + 1) << 8) | ((4 * k + 2) << 16) | ((4 * k + 3) << 24))
    n = 1
    while n < 128:
        t.copy(BACKBUF + 320 * n, BACKBUF, 320 * n)
        n *= 2
    t.copy(BACKBUF + 320 * 128, BACKBUF, 320 * 72)
    t.fill(BACKBUF + 320 * 10 + 100, 200, 50)
    t.fill(BACKBUF + 320 * 50 + 300, 0x2A, 60)
    t.fill(BACKBUF + 320 * 199 + 300, 0xFF, 20)
    t.idpal()
    t.blit()
    t.sync(screenshot=True)
    t.case("SYNC waits for the runner: sync 3 makes the runner pause 300 ms before it answers")
    t.sync(wait_ms=300)
    t.sync()
    t.expect_gap(3, 4, 300, 150)
    t.end()
    return t


def badop_image():
    t = TestImage("badop", "an unknown op: TESTRUN sends OP? and the op, then SYS.HALT", parts=("T01",))
    t.case("a DUMP, then op 0x2A")
    t.fill(SCRATCH, 0x5A, 8)
    t.dump(SCRATCH, 8)
    t.bad_op(0x2A)
    return t


def images():
    return [ops_image(), badop_image()]
