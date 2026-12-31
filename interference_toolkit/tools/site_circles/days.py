"""Never more than MAX_SITES sites on a day: where there is room, and how many sites go over several days.

counts = {'yyyy-MM-dd': sites on that day}. Days that had more before this rule stay as they are, they only get
nothing more."""
from qgis.PyQt.QtCore import QDate, QLocale

from ...ui.widgets import counted

MAX_SITES = 5            # fixed by the team: more is too much for one drive test engineer
RULE = '%d sites is the most for one day' % MAX_SITES


def iso(date):
    return date.toString('yyyy-MM-dd')


def title(date):
    form = 'ddd d MMM' if date.year() == QDate.currentDate().year() else 'ddd d MMM yyyy'
    return QLocale(QLocale.Language.English).toString(date, form)


def room(counts, date):
    return max(0, MAX_SITES - counts.get(iso(date), 0))


def next_with_room(counts, date):
    """The first working day after this date, from today on, that can take a site."""
    day = max(date.addDays(1), QDate.currentDate())
    while day.dayOfWeek() > 5 or not room(counts, day):
        day = day.addDays(1)
    return day


def share_out(things, date, counts):
    """[(day, [things])]: as many as fit on this date, the others on the next working days with room."""
    out, left, day = [], list(things), date
    while left:
        n = room(counts, day)
        if n:
            out.append((day, left[:n]))
            left = left[n:]
        if left:
            day = next_with_room(counts, day)
    return out


def question(shares, date, what='site'):
    """What to ask when they do not all fit on the date."""
    total = sum(len(x) for _d, x in shares)
    fit = sum(len(x) for d, x in shares if d == date)
    text = ('%s has room for %d of these %d %ss.' % (title(date), fit, total, what) if fit
            else '%s is full.' % title(date))
    lines = ['%s: %s' % (title(d), counted(len(x), what)) for d, x in shares]
    if len(lines) > 8:
        lines = lines[:7] + ['... until ' + title(shares[-1][0])]
    return '%s %s.\n\nUse the next days with room?\n\n%s' % (text, RULE, '\n'.join(lines))
