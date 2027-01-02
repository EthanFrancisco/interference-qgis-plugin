"""Says so when there is a newer version: it asks GitHub for the newest release of the plugin. Trial versions, the
pre-releases on GitHub, count only for people who chose to hear of them.

It asks at most once a day, sends nothing about the person or the project, and stays silent when there is no internet or no
release that it may see."""
import datetime
import json
import re

from qgis.core import QgsNetworkAccessManager, QgsSettings
from qgis.PyQt.QtCore import QTimer, QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

REPOSITORY = "EthanFrancisco/interference-qgis-plugin"
PAGE = "https://api.github.com/repos/%s/releases/latest" % REPOSITORY
TRIALS_PAGE = "https://api.github.com/repos/%s/releases?per_page=10" % REPOSITORY      # the page above leaves trials out
DOWNLOAD = "https://github.com/%s/releases/latest" % REPOSITORY
TRIALS = "InterferenceToolkit/update_trials"
ASKED = "InterferenceToolkit/update_asked"
MOST = 500000                    # bytes, an answer with more than that is something else
WAITING = []


def numbers(version):
    """((1, 17, 0), True, 0). A trial like 1.17.0-trial2 is older than 1.17.0 and trial3: ((1, 17, 0), False, 2)."""
    plain, trial, _ = str(version).strip().partition("-")
    try:
        return tuple(int(x) for x in plain.split(".")), not trial, int((re.findall(r"\d+$", trial) or [0])[0])
    except ValueError:
        return ()


def newer(answer, now):
    """The newest version when it is newer than this one, or ''."""
    try:
        found = json.loads(bytes(answer[:MOST]).decode("utf-8"))
        names = [str(x["tag_name"]).strip().lstrip("v") for x in (found if isinstance(found, list) else [found])]
    except (ValueError, KeyError, TypeError):
        return ""
    there = max(names, key=numbers, default="")
    return there if numbers(there) > numbers(now) and numbers(now) else ""


def trials_wanted():
    return QgsSettings().value(TRIALS, False, type=bool)


def want_trials(on):
    """The choice in the menu. The next question may come at once, as the one of today had the other choice."""
    QgsSettings().setValue(TRIALS, bool(on))
    QgsSettings().remove(ASKED)


def download_page(version):
    return DOWNLOAD if numbers(version)[1] else "https://github.com/%s/releases/tag/v%s" % (REPOSITORY, version)


def look(now, tell, page=None):
    """Ask the page in the background. tell(version) is called only when there is a newer one."""
    page, today = (TRIALS_PAGE if trials_wanted() else PAGE) if page is None else page, datetime.date.today().isoformat()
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
