"""Module test definitions: tools/model/tests/<id lowercase>.py, each with  def images(): return [TestImage, ...].

    from model import tests
    tests.module_ids()        ['D01', 'M00', 'M02', 'T01', ...] (every module that has a test file)
    tests.load('M21')         the module object, or None
    tests.images('M21')       the list of images (raises if there is no test file)
Optional in a test file:  def precheck(path): return [problem, ...]   (static checks before any image is run,
for example D01's level rules; path is the module's src file).
"""
import importlib
import os

_DIR = os.path.dirname(os.path.abspath(__file__))


def module_ids():
    ids = []
    for f in sorted(os.listdir(_DIR)):
        if f.endswith(".py") and f != "__init__.py" and f[0] in "mtd" and f[1:-3].isdigit():
            ids.append(f[:-3].upper())
    return ids


def load(module_id):
    if module_id.upper() not in module_ids():
        return None
    return importlib.import_module("model.tests.%s" % module_id.lower())


def images(module_id):
    mod = load(module_id)
    if mod is None:
        raise KeyError("no test file tools/model/tests/%s.py" % module_id.lower())
    return list(mod.images())
