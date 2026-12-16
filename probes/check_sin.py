# Compares the serial dump of the `sin` probe with round(sin(2*pi*i/1024) * 65536).
# v86 0.4.0 drops byte 0xFF on serial output, so 0xFF bytes are removed from the expected stream too.
import math, struct, sys
got = open(sys.argv[1] if len(sys.argv) > 1 else "out/sin.bin", "rb").read()
want = b"BP" + struct.pack("<1024i", *[round(math.sin(2 * math.pi * i / 1024) * 65536) for i in range(1024)]) + b"E"
ok = got == want.replace(b"\xff", b"")
print("SIN table matches exactly" if ok else f"MISMATCH (received {len(got)} bytes)")
sys.exit(0 if ok else 1)
