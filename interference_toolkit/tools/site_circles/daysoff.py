"""Days without drive tests: the national holidays, the days that someone marked as off, and the days of the week that
the person does not work.

The marks are kept on this computer, for every project. A holiday can be switched off for a day that is worked."""
import json

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QDate

from ...weeks import say

WEEK = 'InterferenceToolkit/working_days'  # '1,2,3' = Monday to Wednesday
KEY = 'InterferenceToolkit/days_off'       # {'yyyy-MM-dd': 1 = off, 0 = worked, although it is a holiday}
# the same date each year
FIXED = {'01-01': "New Year's Day", '04-09': 'Araw ng Kagitingan', '05-01': 'Labor Day', '06-12': 'Independence Day',
         '08-21': 'Ninoy Aquino Day', '11-01': "All Saints' Day", '11-30': 'Bonifacio Day', '12-08': 'Immaculate Conception',
         '12-25': 'Christmas Day', '12-30': 'Rizal Day', '12-31': 'Last day of the year'}
# only for the year in which they were proclaimed. Add those of a new year here (2027: Proclamation 1427)
EXTRA = {'2027-02-06': 'Chinese New Year', '2027-11-02': "All Souls' Day", '2027-12-24': 'Christmas Eve'}


def iso(date):
    return say(date, 'yyyy-MM-dd')


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return QDate(year, month, day + 1)


def holiday(date):
    """The name of a national holiday, or ''. Holidays that get their date later, such as Eid, are not known here."""
    name = FIXED.get(say(date, 'MM-dd')) or EXTRA.get(iso(date))
    if name:
        return name
    if date.month() == 8 and date.dayOfWeek() == 1 and date.day() > 24:
        return 'National Heroes Day'
    if date.month() in (3, 4):
        return {-3: 'Maundy Thursday', -2: 'Good Friday', -1: 'Black Saturday'}.get(easter(date.year()).daysTo(date), '')
    return ''


def marks():
    try:
        found = json.loads(QgsSettings().value(KEY, '') or '{}')
        return found if isinstance(found, dict) else {}
    except (ValueError, TypeError):
        return {}


def off(date, known=None):
    """Why nothing is planned on this day: the name of the holiday, 'Day off', or ''."""
    mark = (marks() if known is None else known).get(iso(date))
    if mark is None:
        return holiday(date)
    return (holiday(date) or 'Day off') if mark else ''


def working_days():
    """The days of the week that are worked, 1 = Monday. There is always one."""
    found = {int(x) for x in str(QgsSettings().value(WEEK, '') or '').split(',') if x in tuple('1234567')}
    return found or {1, 2, 3, 4, 5, 6}


def set_working_days(days):
    QgsSettings().setValue(WEEK, ','.join(str(d) for d in sorted(days)))


def works(date):
    return date.dayOfWeek() in working_days()


def week_to_plan(today):
    """The Monday of this week, or of the next one when no working day is left in this one."""
    over = max(working_days()) < today.dayOfWeek()
    return today.addDays(1 - today.dayOfWeek() + (7 if over else 0))


def set_off(dates, on):
    """Mark these days as off, or as worked."""
    found, old = marks(), iso(QDate.currentDate().addDays(-60))
    for date in dates:
        found.pop(iso(date), None)
        if on != bool(holiday(date)):         # a holiday is off without a mark
            found[iso(date)] = int(on)
    QgsSettings().setValue(KEY, json.dumps({d: v for d, v in sorted(found.items()) if d >= old}))
