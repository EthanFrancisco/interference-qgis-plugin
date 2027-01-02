"""The names of the weeks, like 2026WK51, as the team counts them: WK01 begins on January 1, WK02 on the next Monday.

Everything that names a week asks here. Until 1.16.1 it was the calendar week (ISO), which is one lower all year when January 1 is
a Friday, Saturday or Sunday, as in 2027."""
import datetime
import re

WEEK = datetime.timedelta(7)
MONTHS = "january february march april may june july august september october november december".split()
MONTHS = {name: n + 1 for n, full in enumerate(MONTHS) for name in (full, full[:3])}


def read_day(text, form):
    """datetime.strptime() that knows the English months everywhere. In a QGIS in German it would only know "Dez" and not "Dec"."""
    if "%b" in form or "%B" in form:
        found = re.search("[A-Za-z]+", text)
        month = MONTHS.get(found.group(0).lower()) if found else None
        if month is None:
            raise ValueError("no month in %r" % text)
        text = "%s%02d%s" % (text[:found.start()], month, text[found.end():])
        form = form.replace("%b", "%m").replace("%B", "%m")
    return datetime.datetime.strptime(text, form)


def say(day, form):
    """A day like QDate.toString(form) writes it, but with English names and the digits 0 to 9 on every computer. Dates
    are written and read this way in the circles, so QDate.toString(form), which follows the computer, is not for this plugin."""
    from qgis.PyQt.QtCore import QDate, QLocale
    return QLocale(QLocale.Language.English).toString(QDate(day.year, day.month, day.day) if isinstance(day, datetime.date) else day, form)


def monday_of(day):
    return day - datetime.timedelta(day.weekday())


def week_name(day):
    """The week of a date. The days from Monday to Sunday stay together, so a week over New Year needs one name: the one of
    its last day. Change that here if the team wants it in another way."""
    if hasattr(day, "toPyDate"):
        day = day.toPyDate()
    last = monday_of(day) + datetime.timedelta(6)
    return "%dWK%02d" % (last.year, (last - monday_of(datetime.date(last.year, 1, 1))).days // 7 + 1)


def first_day(week):
    """The Monday of a week, None when it is not like 2026WK52."""
    found = re.fullmatch(r"(\d{4})WK(\d\d)", str(week or ""))
    if not found or not 1 <= int(found.group(2)) <= 54 or not 1 < int(found.group(1)) < 9999:
        return None
    return monday_of(datetime.date(int(found.group(1)), 1, 1)) + WEEK * (int(found.group(2)) - 1)


def week_number(week):
    """Weeks since some fixed one, so that weeks can be subtracted. None when it is not like 2026WK52."""
    monday = first_day(week)
    return None if monday is None else monday.toordinal() // 7


def from_calendar(week):
    """The name of a week that was written down as a calendar week."""
    try:
        return week_name(datetime.datetime.strptime(str(week) + "-1", "%GWK%V-%u").date())
    except ValueError:
        return week


def set_week(layer, name, week):
    """Keep the week in this property of a layer, with a mark that it is not a calendar week."""
    layer.setCustomProperty(name, week)
    layer.setCustomProperty(name + "_counted", "1")


def get_week(layer, name):
    week = str(layer.customProperty(name) or "")
    return week if layer.customProperty(name + "_counted") else from_calendar(week)
