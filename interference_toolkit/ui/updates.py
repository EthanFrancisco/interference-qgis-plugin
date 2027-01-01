"""Says so when there is a newer version. Switched off: PAGE is empty, so nothing is ever asked.

PAGE would be the address of a tiny page that holds only the newest version, such as {"version": "1.17.0"}. It is asked at
most once a day, sends nothing about the person or the project, and stays silent when there is no internet."""
import datetime
import json

from qgis.core import QgsNetworkAccessManager, QgsSettings
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

PAGE = ""
ASKED = "InterferenceToolkit/update_asked"
MOST = 2000                      # bytes, a page with more than that is something else


def numbers(version):
    try:
        return tuple(int(x) for x in str(version).strip().split("."))
    except ValueError:
        return ()


def newer(answer, now):
    """The newest version when it is newer than this one, or ''."""
    try:
        there = json.loads(bytes(answer[:MOST]).decode("utf-8"))["version"]
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return ""
    return str(there) if numbers(there) > numbers(now) and numbers(now) else ""


def look(now, tell, page=None):
    """Ask the page in the background. tell(version) is called only when there is a newer one."""
    page, today = PAGE if page is None else page, datetime.date.today().isoformat()
    if not page or QgsSettings().value(ASKED, "") == today:
        return None
    QgsSettings().setValue(ASKED, today)
    reply = QgsNetworkAccessManager.instance().get(QNetworkRequest(QUrl(page)))

    def done():
        found = newer(bytes(reply.readAll()), now) if reply.error() == QNetworkReply.NetworkError.NoError else ""
        reply.deleteLater()
        if found:
            tell(found)
    reply.finished.connect(done)
    return reply
