"""Says so when there is a newer version: it asks GitHub for the newest release of the plugin.

It asks at most once a day, sends nothing about the person or the project, and stays silent when there is no internet or no
release that it may see."""
import datetime
import json

from qgis.core import QgsNetworkAccessManager, QgsSettings
from qgis.PyQt.QtCore import QTimer, QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

REPOSITORY = "EthanFrancisco/interference-qgis-plugin"
PAGE = "https://api.github.com/repos/%s/releases/latest" % REPOSITORY
DOWNLOAD = "https://github.com/%s/releases/latest" % REPOSITORY
ASKED = "InterferenceToolkit/update_asked"
MOST = 500000                    # bytes, an answer with more than that is something else
WAITING = []


def numbers(version):
    """((1, 17, 0), True). A trial like 1.17.0-trial2 is older than 1.17.0: ((1, 17, 0), False)."""
    plain, trial, _ = str(version).strip().partition("-")
    try:
        return tuple(int(x) for x in plain.split(".")), not trial
    except ValueError:
        return ()


def newer(answer, now):
    """The newest version when it is newer than this one, or ''."""
    try:
        there = str(json.loads(bytes(answer[:MOST]).decode("utf-8"))["tag_name"]).strip().lstrip("v")
    except (ValueError, KeyError, TypeError):
        return ""
    return there if numbers(there) > numbers(now) and numbers(now) else ""


def look(now, tell, page=None):
    """Ask the page in the background. tell(version) is called only when there is a newer one."""
    page, today = PAGE if page is None else page, datetime.date.today().isoformat()
    if not page or QgsSettings().value(ASKED, "") == today:
        return None
    return Question(page, now, tell)


class Question:
    """One question and its answer. WAITING keeps it: a reply and its handler that only know each other are thrown away by Python
    while the answer comes in, and then QGIS crashes."""

    def __init__(self, page, now, tell):
        self.now, self.tell = now, tell
        WAITING.append(self)
        self.reply = QgsNetworkAccessManager.instance().get(QNetworkRequest(QUrl(page)))
        self.reply.finished.connect(self.done)

    def done(self):
        reply = self.reply
        if reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) is not None:
            QgsSettings().setValue(ASKED, datetime.date.today().isoformat())      # without internet it asks again at the next start
        found = newer(bytes(reply.readAll()), self.now) if reply.error() == QNetworkReply.NetworkError.NoError else ""
        QTimer.singleShot(0, self.end)        # not now, as the reply is still busy with telling that it is finished
        if found:
            self.tell(found)

    def end(self):
        self.reply.deleteLater()
        if self in WAITING:
            WAITING.remove(self)
