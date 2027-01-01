"""A day as text for the drive test engineer, to paste in a chat or a mail: no program is needed to read it."""
from qgis.PyQt.QtCore import QLocale

from ...ui.widgets import counted, hours_text
from .check import PREFIX, is_check

SOURCES = 3              # as many known sources are named for each stop, the others are counted


def one_line(text, most=200):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= most else text[:most].rstrip() + '...'


def stop_text(number, r, link):
    """One stop: what to do there, why, and a link to it."""
    checks = is_check(r['site'])
    cells = sum(v[0] for v in r['bcf_info'].values())
    sites = sum(1 for v in r['bcf_info'].values() if v[0])
    worst = max([v[1] for v in r['bcf_info'].values()] or [0])
    lines = ['%d. %s' % (number, one_line(r['site'][len(PREFIX):] if checks else r['site']))]
    if checks:
        lines.append('VERIFICATION: check if this source is still active')
    else:
        lines.append('TRACKING: drive the roads within %s m' % format(int(round(r['radius'], -1)), ',') if r['radius'] else 'TRACKING')
        if cells:
            lines.append('Why: %s%s, up to %d days in the week' % (
                counted(cells, 'interfered cell'), ' at %d sites' % sites if sites > 1 else '', worst))
        known = r['known']
        if known:
            lines.append('Known sources inside: %d' % len(known))
            lines += ['  - ' + one_line(', '.join(words), 90) for words in known[:SOURCES] if words]
            if len(known) > SOURCES:
                lines.append('  - and %d more' % (len(known) - SOURCES))
    if checks and r['known']:                 # its address and what was last known about it
        words = [w for w in max(r['known'], key=lambda w: sum(x in r['site'] for x in w)) if w not in r['site']]
        if words:
            lines.append(one_line(', '.join(words)))
    if r['earlier']:
        last = r['earlier'][-1]
        lines.append('Last visit: %s%s' % (last.get('logged') or last.get('date', ''),
                                           ', ' + one_line(last['note']) if last.get('note') else ''))
    if r['note']:
        lines.append('Note: ' + one_line(r['note']))
    if r['visit'] != 'Planned':
        lines.append(r['visit'])
    lines.append(link([r['center']]))
    return '\n'.join(lines)


def text(date, stops, km, hours, link):
    """stops = the records of the day in visiting order, with known (sources), earlier (visits) and radius."""
    checks = sum(1 for r in stops if is_check(r['site']))
    kinds = [counted(n, what) for n, what in ((len(stops) - checks, 'tracking'), (checks, 'verification')) if n]
    head = 'DRIVE TEST, ' + QLocale(QLocale.Language.English).toString(date, 'dddd d MMMM yyyy')
    about = ' and '.join(kinds)
    if km >= 1:
        about += '. About %.0f km between the stops, %s of driving' % (km, hours_text(hours))
    parts = [head + '\n' + about] + [stop_text(n, r, link) for n, r in enumerate(stops, 1)]
    if len(stops) > 1:
        parts.append('Whole route:\n' + link([r['center'] for r in stops]))
    return '\n\n'.join(parts)
