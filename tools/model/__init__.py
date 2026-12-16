"""Crystal Deep model: computes every expected value from DESIGN.md (v0.3), never from program bytes.

Import with tools/ on sys.path:

    import sys; sys.path.insert(0, "tools")
    from model.machine import Machine, boot_machine
    from model import modules

machine.py  the Machine (memory, DAC, keyboard queue, serial text, speaker events) and boot_machine()
rom.py      the VGA BIOS ROM, the BIOS 8x8 font and the mode 13h default palette
modules.py  one model function per module entry (ENTRIES, ENTRY_BY_NAME, call())
level.py    the level text format and the LEVEL rules (also a command line: level.py check FILE)
"""
import os as _os
import sys as _sys

_TOOLS = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
if _TOOLS not in _sys.path:
    _sys.path.insert(0, _TOOLS)
