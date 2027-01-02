"""Says so when there is a newer version: it asks GitHub for the newest release of the plugin. Trial versions, the
pre-releases on GitHub, count only for people who chose to hear of them.

It asks a little after the start and then every few hours while QGIS is open, sends nothing about the person or the project, and
stays silent when there is no internet. The button on the About page asks at once and always gets an answer."""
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
ASKED = "InterferenceToolkit/update_asked"                # when GitHub answered the last time
TOLD = "InterferenceToolkit/update_told"                  # the version that was told last, and the day
HOURS = 4                                                 # between two questions
LOOK_EVERY = 20 * 60 * 1000                               # ms. A computer that slept asks soon after it wakes up
PATIENCE = 20000                                          # ms for an answer
OFFLINE, BUSY = "No answer. Is there internet?", "GitHub can't answer right now. Try again in an hour."
MOST = 500000                    # bytes, an answer with more than that is something else
WAITING = []


def numbers(version):
    """((1, 17, 0), True, 0). A trial like 1.17.0-trial2 is older than 1.17.0 and trial3: ((1, 17, 0), False, 2)."""
    plain, _, trial = str(version).strip().partition("-")
    try:
        return tuple(int(x) for x in plain.split(".")), not trial, int((re.findall(r"\d+$", trial) or [0])[0])
    except ValueError:
        return ()


def versions(answer):
    """The versions in an answer of GitHub, or None when it is something else, such as the login page of a hotel."""
    try:
        found = json.loads(bytes(answer[:MOST]).decode("utf-8"))
        return [str(x["tag_name"]).strip().lstrip("v") for x in (found if isinstance(found, list) else [found])]
    except (ValueError, KeyError, TypeError):
        return None


def newer(answer, now):
    """The newest version when it is newer than this one, or ''."""
    there = max(versions(answer) or [], key=numbers, default="")
    return there if numbers(there) > numbers(now) and numbers(now) else ""


def trials_wanted():
    return QgsSettings().value(TRIALS, False, type=bool)


def want_trials(on):
    """The choice on the About page. The next question may come at once, as the last one had the other choice."""
    QgsSettings().setValue(TRIALS, bool(on))
    for key in (ASKED, TOLD):
        QgsSettings().remove(key)


def download_page(version):
    return DOWNLOAD if numbers(version)[1] else "https://github.com/%s/releases/tag/v%s" % (REPOSITORY, version)


def first_today(version):
    """True once a day for each version, so that several starts of QGIS don't say the same again and again."""
    line = "%s %s" % (version, datetime.date.today().isoformat())
    if QgsSettings().value(TOLD, "") == line:
        return False
    QgsSettings().setValue(TOLD, line)
    return True


def too_soon():
    try:
        past = datetime.datetime.now() - datetime.datetime.fromisoformat(str(QgsSettings().value(ASKED, "")))
    except ValueError:
        return False
    return datetime.timedelta(0) <= past < datetime.timedelta(hours=HOURS)       # a clock that was wrong doesn't stop it


def look(now, tell, page=None):
    """Ask in the background. tell(version) is called only when there is a newer one."""
    if too_soon() or WAITING:
        return None
    return ask(now, lambda newest, problem: tell(newest) if newest else None, page)


def ask(now, answer, page=None):
    """Ask in any case. answer(version, problem) is always called: the newer version or '', and what went wrong or ''."""
    return Question(page or (TRIALS_PAGE if trials_wanted() else PAGE), now, answer)


def stop():
    """The plugin goes: an answer that comes later has nobody to tell."""
    while WAITING:
        WAITING.pop().drop()


class Question:
    """One question and its answer. WAITING keeps it: a reply and its handler that only know each other are thrown away by Python
    while the answer comes in, and then QGIS crashes."""

    def __init__(self, page, now, answer):
        self.now, self.answer = now, answer
        WAITING.append(self)
        request = QNetworkRequest(QUrl(page))
        request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute, 0)        # 0: never an older answer from the disk
        if hasattr(request, "setTransferTimeout"):
            request.setTransferTimeout(PATIENCE)
        self.reply = QgsNetworkAccessManager.instance().get(request)
        self.reply.finished.connect(self.done)

    def done(self):
        reply = self.reply
        found, problem, body = "", "", bytes(reply.readAll())
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if status is not None:
            QgsSettings().setValue(ASKED, datetime.datetime.now().isoformat(timespec="seconds"))      # without internet it asks again soon
        if reply.error() != QNetworkReply.NetworkError.NoError:
            problem = OFFLINE if status is None else BUSY
        elif versions(body) is None:
            problem = OFFLINE
        else:
            found = newer(body, self.now)
        QTimer.singleShot(0, self.end)        # not now, as the reply is still busy with telling that it is finished
        self.answer(found, problem)

    def end(self):
        if self in WAITING:
            WAITING.remove(self)
            self.reply.deleteLater()

    def drop(self):
        try:
            self.reply.finished.disconnect(self.done)
        except (TypeError, RuntimeError):
            pass
        self.reply.abort()
        self.reply.deleteLater()
