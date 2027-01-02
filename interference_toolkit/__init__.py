"""Interference Toolkit: one QGIS plugin that holds the interference team's tools."""
import gc
import sys
import types


def keep_older():
    """Versions up to 1.17.0-trial4 left calls behind in the circle layers of the open project when they were updated. QGIS closed
    when Python had cleaned them up and a circle changed. Holding on to them until QGIS closes prevents that. Newer versions
    take their calls back, so a copy of them is not held: each one is about 3,500 objects."""
    held = sys.__dict__.setdefault("_interference_toolkit_older", [])    # there also after the next update
    known = set(map(id, held))
    calls, circles = [], False
    for f in gc.get_objects():
        if type(f) is types.FunctionType and id(f) not in known:
            # Python up to 3.10 empties a function that it cleans up, and f.__code__ of an empty one closes QGIS
            code = next((x for x in gc.get_referents(f) if type(x) is types.CodeType), None)
            if code and code.co_name == "<lambda>" and "interference_toolkit" in code.co_filename:
                calls.append(f)
                circles = circles or "forget_circle" in code.co_names
    if circles:
        held.extend(calls)


def classFactory(iface):
    # After an update without a restart, QGIS still has modules of the old version in memory, and old and new
    # code would run together. Forget them all, so that everything is read from the new files.
    keep_older()
    for name in [n for n in sys.modules if n.startswith(__name__ + ".")]:
        del sys.modules[name]
    from .plugin import InterferenceToolkit
    return InterferenceToolkit(iface)
