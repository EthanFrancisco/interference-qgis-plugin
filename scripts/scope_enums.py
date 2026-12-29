"""Rewrites short Qt enum names (Qt.AlignRight) to full ones (Qt.AlignmentFlag.AlignRight), which QGIS 4 needs and
QGIS 3 also accepts. Run it with the Python of a QGIS 4 install.      scope_enums.py FILE_OR_FOLDER...
"""
import ast
import enum
import pathlib
import sys

import qgis.core
import qgis.gui
from qgis.PyQt import QtCore, QtGui, QtWidgets

CLASSES = {}
for module in (QtCore, QtGui, QtWidgets, qgis.core, qgis.gui):
    for name in dir(module):
        CLASSES.setdefault(name, getattr(module, name))


def full(cls, short):
    """The name of the enum in cls that has this member, or None when the short name still works."""
    if cls is None or hasattr(cls, short):
        return None
    for name in dir(cls):
        kind = getattr(cls, name, None)
        if isinstance(kind, enum.EnumMeta) and short in kind.__members__:
            return name
    return None


for root in sys.argv[1:]:
    root = pathlib.Path(root)
    for path in sorted(root.rglob("*.py")) if root.is_dir() else [root]:
        text = path.read_text(encoding="utf-8")
        lines, changes = text.encode().splitlines(keepends=True), []
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                kind = full(CLASSES.get(node.value.id), node.attr)
                if kind:
                    changes.append((node.end_lineno - 1, node.end_col_offset - len(node.attr.encode()), kind))
        for line, col, kind in sorted(set(changes), reverse=True):
            lines[line] = lines[line][:col] + kind.encode() + b"." + lines[line][col:]
        if changes:
            path.write_bytes(b"".join(lines))
            print("%s: %d" % (path, len(set(changes))))
