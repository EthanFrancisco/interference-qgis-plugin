"""How much fits on a day: where there is room, and how many stops go over several days.

A full day is TRACKINGS trackings or VERIFICATIONS verifications, and a mixed day shares it: a tracking takes 1/5 of the
day and a verification 1/7. A day off takes nothing. loads = {'yyyy-MM-dd': how much of the day is taken}, in parts of FULL,
so that the sums are exact. Days that had more before this rule stay as they are, they only get nothing more."""
from qgis.PyQt.QtCore import QDate, QLocale

from ...ui.widgets import counted
from .check import is_check
from .daysoff import iso, off, working_days

TRACKINGS = 5            # fixed by the team: more is too much for one drive test engineer
VERIFICATIONS = 7        # "around 7", said the team
FULL = TRACKINGS * VERIFICATIONS
TRACK, CHECK = FULL // TRACKINGS, FULL // VERIFICATIONS
RULE = 'A full day is %d trackings or %d verifications' % (TRACKINGS, VERIFICATIONS)


def cost(name):
    """How much of a day the stop with this name takes."""
    return CHECK if is_check(name) else TRACK


def title(date):
    form = 'ddd d MMM' if date.year() == QDate.currentDate().year() else 'ddd d MMM yyyy'
    return QLocale(QLocale.Language.English).toString(date, form)


def room(loads, date, part=TRACK):
    """How many more trackings fit on this day, or verifications with part=CHECK."""
    return 0 if off(date) else max(0, FULL - loads.get(iso(date), 0)) // part


def add(loads, date, part=TRACK):
    loads[iso(date)] = loads.get(iso(date), 0) + part


def next_with_room(loads, date, part=TRACK):
    """The first working day after this date, from today on, that can take a stop."""
    day = max(date.addDays(1), QDate.currentDate())
    week = working_days()
    while day.dayOfWeek() not in week or not room(loads, day, part):
        day = day.addDays(1)
    return day


def share_out(things, date, loads, part=lambda thing: TRACK):
    """[(day, [things])]: as many as fit on this date, the others on the next working days with room."""
    loads, out = dict(loads), {}
    for thing in things:
        size = part(thing)
        day = date if room(loads, date, size) else next_with_room(loads, date, size)
        add(loads, day, size)
        out.setdefault(iso(day), (day, []))[1].append(thing)
    return [out[d] for d in sorted(out)]


def left(loads, date):
    """What still fits, in words."""
    a, b = room(loads, date), room(loads, date, CHECK)
    if not b:
        return 'full'
    return 'room for ' + (counted(a, 'tracking') + ' or ' if a else '') + counted(b, 'verification')


def why_not(loads, date):
    """Why this day does not take the stop: it is a day off, or it has not enough room."""
    name = off(date)
    if name:
        return '%s is a day off%s.' % (title(date), '' if name == 'Day off' else ' (%s)' % name)
    if room(loads, date, CHECK):
        return '%s only has %s. %s.' % (title(date), left(loads, date), RULE)
    return '%s is full. %s.' % (title(date), RULE)


def too_much(names):
    """What to say about a day with these stops when it is more than a full day, or ''."""
    checks = sum(1 for n in names if is_check(n))
    tracks = len(names) - checks
    if tracks * TRACK + checks * CHECK <= FULL:
        return ''
    return ' and '.join(counted(n, what) for n, what in ((tracks, 'tracking'), (checks, 'verification')) if n)


def question(shares, date, loads, what='site'):
    """What to ask when they do not all fit on the date."""
    total = sum(len(x) for _d, x in shares)
    fit = sum(len(x) for d, x in shares if d == date)
    text = ('%s has room for %d of these %d %ss. %s.' % (title(date), fit, total, what, RULE) if fit
            else why_not(loads, date))
    lines = ['%s: %s' % (title(d), counted(len(x), what)) for d, x in shares]
    if len(lines) > 8:
        lines = lines[:7] + ['... until ' + title(shares[-1][0])]
    return '%s\n\nUse the next days with room?\n\n%s' % (text, '\n'.join(lines))
