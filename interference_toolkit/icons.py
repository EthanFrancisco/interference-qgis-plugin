"""The pictures of the tools. The website, the wiki and the docs use the same files, so change them only here, in icons/."""
import os

from qgis.PyQt.QtGui import QIcon

FOLDER = os.path.join(os.path.dirname(__file__), "icons")


def tool_icon(name):
    """The icon of a tool, by the name of its folder in tools/."""
    return QIcon(os.path.join(FOLDER, name + ".svg"))
