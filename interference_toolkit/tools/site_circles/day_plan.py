"""A day as text for the drive test engineer, to paste in a chat or a mail: no program is needed to read it.

The heading is always the same. A layout is three texts with fields in braces: the line of a tracking, the line of a
verification and the end.
The names of the project and the engineer are typed by the person. They may be confidential, so they stay in the settings
of this computer: never write them in a log, a file of the project or this code."""
import html
import json
import re

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QLocale, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QPainter, QTextCursor
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu,
    QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWhatsThis, QWidget,
)

from ...ui.theme import choose, dress, flags, is_dark_theme
from ...ui.widgets import counted, hours_text
from ...site_names import plaid_column
from ..cells_interfered_wedge.core import set_plaid
from .check import COLOR, PREFIX, is_check

SOURCES = 3              # as many known sources are named for each stop, the others are counted
KEPT = 'InterferenceToolkit/day_plan'
NAMES = 'InterferenceToolkit/day_plan_names'             # the engineers that were typed before, the last one first
PLAID = 'InterferenceToolkit/plaid_column'               # of the masterlist, when PLAID is not in its name
COLUMNS = 'InterferenceToolkit/master_columns'           # what the last masterlist has
REGIONS = {'T1': 'NLZ', 'T2': 'NLZ', 'T3': 'NCR', 'T4': 'NCR', 'T5': 'SLZ'}

HEADING = '{project} INTERFERENCE SCHEDULE\n\n{date}\n\n{territory} {region} {dte}'
PARTS = (('tracking', 'Each tracking'), ('check', 'Each verification'), ('end', 'End'))
SHORT = {'tracking': 'TRACKING_{site}_{plaid}_{latitude}, {longitude}',
         'check': 'VERIFICATION_{site}_{plaid}_{source no}_{source name}_{latitude}, {longitude}',
         'end': ''}
LONG_STOP = '{no}. {stop}\n{what to do}\n{visit}\n{why}\n{known sources}\n{last visit}\n{note}\n{map link}'
LONG = {'tracking': LONG_STOP, 'check': LONG_STOP, 'end': '{totals}\n{route link}'}
LAYOUTS = (('short', 'Short, a line for each stop', SHORT), ('long', 'Long, with reasons and links', LONG))
OWN = 'own'

DAY_FIELDS = ('project', 'date', 'weekday', 'territory', 'region', 'dte', 'totals', 'route link')
STOP_FIELDS = ('no', 'site', 'plaid', 'latitude', 'longitude', 'source no', 'source name', 'what to do', 'why',
               'known sources', 'last visit', 'note', 'visit', 'map link', 'stop')
# the line keeps its form when one of these is not known, and everyone sees what to fill in
UNKNOWN = {'site': '[SITE NAME]', 'plaid': '[PLAID]', 'source no': '[SOURCE NO.]', 'source name': '[SOURCE NAME]'}
FIELD_RE = re.compile(r'\{([^{}\n]+)\}')


# ---- what the person chose ----

def read_choice():
    """What was set up on this computer. Anything missing or unreadable is as at the start."""
    out = dict(SHORT, layout='short', project='', dte='')
    try:
        kept = json.loads(QgsSettings().value(KEPT, '') or '{}')
        out.update({k: str(kept[k]) for k in ('project', 'dte') if k in kept})
        for key, _label, parts in LAYOUTS:
            if kept.get('layout') == key:
                out.update(parts, layout=key)
        if kept.get('layout') == OWN:
            out.update({k: str(kept[k]) for k, _label in PARTS}, layout=OWN)
    except (ValueError, TypeError, AttributeError, KeyError):
        pass
    return out


def keep_choice(choice):
    QgsSettings().setValue(KEPT, json.dumps(choice))


def is_set_up():
    return bool(QgsSettings().value(KEPT, ''))


def read_list(key):
    try:
        return [str(x) for x in json.loads(QgsSettings().value(key, '') or '[]')]
    except (ValueError, TypeError):
        return []


def keep_list(key, names):
    QgsSettings().setValue(key, json.dumps(names))


# ---- the text ----

def bare(name):
    """The name as it is kept: without the @ that someone typed."""
    return name.strip().lstrip('@\uff20').strip()


def at_name(name):
    """The name in the plan: with one @, for a mention in the chat."""
    name = bare(one_line(name))
    return '@' + name if name else ''


def one_line(text, most=200):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= most else text[:most].rstrip() + '...'


def fill(layout, values):
    """The layout with its fields filled in. An empty field takes the sign behind it along, and a line of which all
    fields are empty is left out. A word in braces that is no field stays as it is."""
    out = []
    for line in layout.split('\n'):
        names = [n for n in (m.strip().lower() for m in FIELD_RE.findall(line)) if n in values]
        if names and not any(values[n] for n in names) and not re.sub(r'[\W_]', '', FIELD_RE.sub('', line)):
            continue
        cut = False                           # did an empty field leave a sign at the end?
        done, at = '', 0
        for m in FIELD_RE.finditer(line):
            name = m.group(1).strip().lower()
            if name not in values:
                continue
            done += line[at:m.start()] + values[name]
            at = m.end()
            if not values[name]:
                at += re.match(r'[\s_,]*', line[at:]).end()
            cut = not values[name] and at == len(line)
        done += line[at:]
        out.append(done.rstrip(' _,') if cut else done)
    return '\n'.join(out).strip()


def day_values(date, stops, km, hours, link, choice):
    english = QLocale(QLocale.Language.English)
    checks = sum(1 for r in stops if is_check(r['site']))
    kinds = [counted(n, what) for n, what in ((len(stops) - checks, 'tracking'), (checks, 'verification')) if n]
    totals = ' and '.join(kinds)
    if km >= 1:
        totals += '. About %.0f km between the stops, %s of driving' % (km, hours_text(hours))
    codes = sorted({r['territory'] for r in stops} - {''})
    return {'project': one_line(choice['project']), 'dte': at_name(choice['dte']),
            'date': english.toString(date, 'MMMM d, yyyy'), 'weekday': english.toString(date, 'dddd'),
            'territory': '/'.join(codes), 'region': '/'.join(dict.fromkeys(REGIONS[c] for c in codes if c in REGIONS)),
            'totals': totals,
            'route link': 'Whole route:\n' + link([r['center'] for r in stops]) if len(stops) > 1 else ''}


def stop_values(number, r, link):
    checks = is_check(r['site'])
    what = 'VERIFICATION: check if this source is still active'
    why = known = last = ''
    if checks:
        known = one_line(', '.join(w for w in r['known'][0] if w not in r['site'])) if r['known'] else ''
    else:
        what = 'TRACKING: drive the roads within %s m' % format(int(round(r['radius'], -1)), ',') if r['radius'] else 'TRACKING'
        cells = sum(v[0] for v in r['bcf_info'].values())
        sites = sum(1 for v in r['bcf_info'].values() if v[0])
        if cells:
            why = 'Why: %s%s, up to %d days in the week' % (
                counted(cells, 'interfered cell'), ' at %d sites' % sites if sites > 1 else '',
                max(v[1] for v in r['bcf_info'].values()))
        if r['known']:
            lines = ['Known sources inside: %d' % len(r['known'])]
            lines += ['  - ' + one_line(', '.join(words), 90) for words in r['known'][:SOURCES] if words]
            if len(r['known']) > SOURCES:
                lines.append('  - and %d more' % (len(r['known']) - SOURCES))
            known = '\n'.join(lines)
    if r['earlier']:
        visit = r['earlier'][-1]
        last = 'Last visit: %s%s' % (visit.get('logged') or visit.get('date', ''),
                                     ', ' + one_line(visit['note']) if visit.get('note') else '')
    name = one_line(r['site'][len(PREFIX):] if checks else r['site'])
    return {'no': str(number), 'stop': name, 'site': one_line(r['site_name']) or UNKNOWN['site'],
            'plaid': one_line(r['plaid']) or UNKNOWN['plaid'],
            'latitude': '%.6f' % r['center'].y(), 'longitude': '%.6f' % r['center'].x(),
            'source no': one_line(r['source'][0]) or UNKNOWN['source no'],
            'source name': one_line(r['source'][1]) or UNKNOWN['source name'], 'what to do': what, 'why': why,
            'known sources': known, 'last visit': last, 'note': 'Note: ' + one_line(r['note']) if r['note'] else '',
            'visit': r['visit'] if r['visit'] != 'Planned' else '', 'map link': link([r['center']])}


def whole(heading, body):
    return '\n\n'.join(p for p in (heading, body) if p)


def text(date, stops, km, hours, link, choice):
    """(the heading, the rest, a card for each stop). stops = the records of the day in visiting order, with what day_writer() of the Schedule adds to them."""
    day = day_values(date, stops, km, hours, link, choice)
    rows = [fill(choice['check' if is_check(r['site']) else 'tracking'], dict(day, **stop_values(n, r, link)))
            for n, r in enumerate(stops, 1)]
    between = '\n\n' if any('\n' in row for row in rows) else '\n'
    cards = [card_of(r, row, choice) for r, row in zip(stops, rows) if row]
    return fill(HEADING, day), whole(between.join(row for row in rows if row), fill(choice['end'], day)), cards


def card_of(r, row, choice):
    """(is it a verification, its title, [(what the line says, is it unknown)], the line itself)."""
    checks = is_check(r['site'])
    title = one_line(r['site_name']) or 'No site name'
    if choice['check' if checks else 'tracking'] != SHORT['check' if checks else 'tracking']:
        return checks, title, [(row, False)], row           # another layout: what it gives is what counts
    parts = [('PLAID ' + one_line(r['plaid']) if r['plaid'] else 'No PLAID', not r['plaid'])]
    if checks:
        parts += [('Source ' + one_line(r['source'][0]) if r['source'][0] else 'No source number', not r['source'][0]),
                  (one_line(r['source'][1]) or 'No source name', not r['source'][1])]
    return checks, title, parts, row                         # the place is in the line, nobody reads it here


def line_of(record, choice):
    """The line of one stop, for under its picture. A longer layout has no such line, then it is the short one."""
    values = dict.fromkeys(DAY_FIELDS, '')
    values.update(stop_values(1, record, lambda _points: ''))
    line = fill(choice['tracking'], values)
    return line if line and '\n' not in line else fill(SHORT['tracking'], values)


def no_plaid(stops=(), problem=''):
    """Why there is no PLAID, in a few words."""
    names = read_list(COLUMNS)
    if problem:
        return problem
    if not names:
        return 'choose the masterlist in the block diagram of Wedges.'
    if plaid_column(names, QgsSettings().value(PLAID, '') or '') is None:
        return 'no column of the masterlist has PLAID in its name. Options has a button to choose it.'
    why = list(dict.fromkeys(r['unsure'] for r in stops if r.get('unsure')))
    return '. '.join(w.rstrip('.') for w in why[:3]) + ('' if why and why[0].endswith('?') and len(why) == 1 else '.') if why else (
        'the masterlist has none for these sites.')


def missing(stops, choice, problem=''):
    """What the layout asks for and the files do not have, and why, as lines, or ''."""
    asked = {n.strip().lower() for part in (HEADING, choice['tracking'], choice['check']) for n in FIELD_RE.findall(part)}
    checks = [r for r in stops if is_check(r['site'])]
    gone = [r for r in stops if not r['plaid'] and r['site_name']]
    out = [why for name, why, empty in (
        ('territory', 'No territory: choose T1 to T5 at the top of the panel, or run the wedges once.', not any(r['territory'] for r in stops)),
        ('plaid', 'PLAID: ' + no_plaid(gone, problem), gone),
        ('site', 'Site: a source has none in the sources file.', any(not r['site_name'] for r in stops)),
        ('source no', 'Source number: a source has none.', any(not r['source'][0] for r in checks)),
        ('source name', 'Source name: a source has none.', any(not r['source'][1] for r in checks)))
        if name in asked and empty]
    return '\n'.join(out)


# ---- the window ----

TRACK_COLOR = '#1565c0'
TIP = ('<b>Copy</b> puts the text on the clipboard, ready to paste in your chat.<br><br>'
       '<b>Edit as text</b>: type in the text. That is for this copy only.<br><br>'
       'Click the <b>card on top</b> for another DTE or project name.<br><br>'
       '<b>Options</b>: the names, the layout of the lines and the columns that are used. They are kept for the next time.'
       '<br><br>The names stay on this computer.')


ROOMY, TIGHT, NAME = 0, 1, 2
GAPS = {ROOMY: 5, TIGHT: 3, NAME: 2}
TWO_COLUMNS = 560         # narrower than this, two columns break every line
TWO_NAMES = 380


class Name(QLabel):
    """A name on one line. Without the room it ends in dots, and the tooltip of the card has all of it."""

    def __init__(self, text):
        super().__init__(text)
        self.setTextFormat(Qt.TextFormat.PlainText)
        font = self.font()
        font.setBold(True)
        self.setFont(font)
        self.setStyleSheet('font-weight: bold;')

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.rect(), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                         self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width()))


class Card(QFrame):
    """One stop, with the color of what is done there."""

    def __init__(self, number, card, dark):
        super().__init__()
        checks, title, parts, line = card
        color, warn = COLOR if checks else TRACK_COLOR, '#ffb74d' if dark else '#a34700'
        self.setObjectName('stop')
        edge = QFrame()
        edge.setFixedWidth(4)
        edge.setStyleSheet('background: %s; border: none; border-radius: 2px;' % color)
        self.setToolTip(html.escape(line).replace('\n', '<br>'))
        name = Name('%d. %s' % (number, title))
        self.words = ('Verification', 'Verify') if checks else ('Tracking', 'Track')
        self.kind = kind = QLabel(self.words[0])
        kind.setStyleSheet('background: %s; color: white; border-radius: 4px; padding: 1px 6px;' % color)
        info = QLabel(' &nbsp;&middot;&nbsp; '.join(
            '<span style="color:%s"><b>%s</b></span>' % (warn, html.escape(t)) if unknown else html.escape(t).replace('\n', '<br>')
            for t, unknown in parts))
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setWordWrap(True)
        info.setObjectName('tag')
        self.info, self.edges = info, QHBoxLayout(self)
        both, top, layout = self.edges, QHBoxLayout(), QVBoxLayout()
        top.addWidget(name, 1)
        top.addWidget(kind)
        both.setContentsMargins(5, 6, 8, 6)
        both.addWidget(edge)
        both.addLayout(layout, 1)
        layout.setSpacing(2)
        layout.addLayout(top)
        layout.addWidget(info)

    def set_form(self, form, columns):
        """ROOMY, TIGHT, or NAME: only the name, the rest is in the tooltip."""
        edge = 6 if form == ROOMY else 2
        self.edges.setContentsMargins(5, edge, 8, edge)
        self.info.setVisible(form != NAME)
        self.kind.setText(self.words[columns - 1])


class HeadCard(QFrame):
    """The heading of the plan as a card. A click on it shows the boxes with the names."""

    def __init__(self, clicked):
        super().__init__()
        self.clicked = clicked
        self.setObjectName('stop')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip('Click to change the names')
        self.setAccessibleName('Heading of the plan. Press Enter to change the names')
        edge = QFrame()
        edge.setFixedWidth(4)
        edge.setStyleSheet('background: #7cb342; border: none; border-radius: 2px;')
        self.words, more = QLabel(), QLabel('Change')
        self.words.setWordWrap(True)
        more.setObjectName('tag')
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 6, 8, 6)
        layout.addWidget(edge)
        layout.addWidget(self.words, 1)
        layout.addWidget(more)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked()
        else:
            super().keyPressEvent(event)


class CardList(QScrollArea):
    """The cards of a day, all in view: with less room they get tighter, then stand in two columns. It scrolls only when even
    the names do not fit."""

    def __init__(self):
        super().__init__()
        self.setObjectName('pages')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inside = QWidget()
        inside.setObjectName('win')
        self.grid = QGridLayout(inside)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.cards, self.form, self.columns = [], None, 1
        self.setWidget(inside)

    def set_cards(self, cards):
        for old in self.cards:
            old.hide()
            old.deleteLater()
        self.cards, self.form = cards, None
        for card in cards:
            card.setParent(self.widget())
            card.show()
        self.fit()

    def height_of(self, form, columns, width):
        """How high the cards are in this form."""
        gap = GAPS[form]
        wide = (width - gap * (columns - 1)) // columns
        for card in self.cards:
            card.set_form(form, columns)
            card.edges.activate()
        high = [max(c.heightForWidth(wide), c.minimumSizeHint().height()) for c in self.cards]
        return sum(max(high[n:n + columns]) + gap for n in range(0, len(high), columns)) - gap if high else 0

    def fit(self):
        width, room = self.width(), self.height()
        forms = [(ROOMY, 1), (TIGHT, 1), (TIGHT, 2), (NAME, 1), (NAME, 2)]
        for form, columns in forms:
            if columns == 2 and width < (TWO_COLUMNS if form != NAME else TWO_NAMES):
                continue
            fits = self.height_of(form, columns, width) <= room
            last = form, columns
            if fits:
                break
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if fits else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if last == (self.form, self.columns):
            return
        while self.grid.count():
            self.grid.takeAt(0)
        self.form, self.columns = last
        self.grid.setSpacing(GAPS[self.form])
        for n, card in enumerate(self.cards):
            self.grid.addWidget(card, n // self.columns, n % self.columns)
        for n in range(2):
            self.grid.setColumnStretch(n, int(n < self.columns))
        for n in range(self.grid.rowCount() + 1):
            self.grid.setRowStretch(n, 0)
        self.grid.setRowStretch((len(self.cards) + self.columns - 1) // self.columns, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


class EditPlan(QDialog):
    """The stops as cards, and a button to copy them. The text and the options are there when asked for."""

    def __init__(self, day, write, lacks, parent=None, sites=None):
        """day = its date as text. write(choice) -> (heading, stops, cards), lacks(choice) -> what the layers do not have.
        sites() -> (columns of the sources, the one with the site), sites(column) -> write and lacks with that one."""
        super().__init__(parent)
        dress(self)
        self.setWindowTitle('Day plan of ' + day)
        self.write, self.lacks, self.sites, self.filling, self.made = write, lacks, sites, False, ''
        self.busy, self.look_up = False, lambda: None        # the page sets look_up
        self.project, self.dte = QLineEdit(), QComboBox()
        self.dte.setEditable(True)
        self.dte.addItems(read_list(NAMES))
        for line in (self.project, self.dte.lineEdit()):
            line.setPlaceholderText('Kept on this computer only')
        self.forget = QPushButton('Remove')
        self.forget.setToolTip('Take this name off the list')
        self.forget.clicked.connect(self.forget_name)
        who = QHBoxLayout()
        who.addWidget(self.dte, 1)
        who.addWidget(self.forget)
        self.layouts = QComboBox()
        for key, label, _parts in LAYOUTS:
            self.layouts.addItem(label, key)
        self.layouts.addItem('My own', OWN)
        self.boxes = {key: QPlainTextEdit() for key, _label in PARTS}
        self.add = QPushButton('Add a field')
        self.add.setToolTip('Put a word in braces where the cursor is. The plugin fills it in')
        self.menu = QMenu(self)
        self.menu.setObjectName('ticks')
        self.add.setMenu(self.menu)
        self.menu.aboutToShow.connect(self.list_fields)
        self.last = self.boxes['tracking']
        self.pick_site = QPushButton()
        self.pick_site.setToolTip('Which column of the sources has the site of each source')
        self.pick_site.clicked.connect(self.choose_site)
        self.name_site()

        # the heading is always the same, so it is not a box
        self.head = QLabel()
        self.head.setTextFormat(Qt.TextFormat.PlainText)
        self.head.hide()
        self.title = HeadCard(self.head_clicked)
        self.scroll = CardList()
        self.box = QPlainTextEdit()
        self.views = QStackedWidget()
        self.views.addWidget(self.scroll)
        self.views.addWidget(self.box)
        self.views.setMinimumHeight(70)

        self.gaps = QLabel()
        self.gaps.setWordWrap(True)
        self.pick = QPushButton('Choose the PLAID column...')
        self.pick.clicked.connect(self.choose_plaid)
        self.pick.setVisible(bool(read_list(COLUMNS)))
        self.hint = QFrame()
        self.hint.setObjectName('hint')
        self.dark = is_dark_theme()
        self.hint.setStyleSheet('#hint { background: %s; border-radius: 4px; } QLabel { color: %s; }'
                                % (('#4a3415', '#ffe0b2') if self.dark else ('#fff1d6', '#5c2f00')))
        line = QHBoxLayout(self.hint)
        line.setContentsMargins(8, 5, 8, 5)
        line.addWidget(self.gaps, 1)

        self.change, self.as_text, self.about = QPushButton('Options'), QPushButton('Edit as text'), QPushButton('?')
        for b in (self.change, self.as_text):
            b.setCheckable(True)
        self.change.toggled.connect(self.show_options)
        self.as_text.toggled.connect(self.show_text)
        self.about.setObjectName('help')
        self.about.setToolTip('What is this?')
        self.about.clicked.connect(lambda checked=False: QWhatsThis.showText(self.about.mapToGlobal(self.about.rect().topLeft()), TIP, self))
        self.copy, close = QPushButton('Copy'), QPushButton('Close')
        self.copy.setObjectName('primary')
        self.copy.setDefault(True)
        self.copy.clicked.connect(self.accept)
        close.clicked.connect(self.reject)
        foot = QHBoxLayout()
        for w in (self.change, self.as_text, self.about):
            w.setAutoDefault(False)
            foot.addWidget(w)
        foot.addStretch(1)
        foot.addWidget(self.copy)
        foot.addWidget(close)

        # the options scroll: this fits a small screen
        side = QWidget()
        side.setObjectName('win')
        left, both, layout = QVBoxLayout(side), QHBoxLayout(), QVBoxLayout(self)
        left.setContentsMargins(0, 0, 6, 0)
        self.side = QScrollArea()
        self.side.setObjectName('pages')
        self.side.setWidget(side)
        self.side.setWidgetResizable(True)
        self.side.setFrameShape(QFrame.Shape.NoFrame)
        left.addWidget(QLabel('Layout of the lines'))
        left.addWidget(self.layouts)
        for key, label in PARTS:
            left.addWidget(QLabel(label))
            self.boxes[key].setMinimumHeight(54)
            left.addWidget(self.boxes[key], 3)
        left.addWidget(self.add)
        left.addWidget(self.pick)
        left.addWidget(self.pick_site)
        self.names = QWidget()
        self.form = QFormLayout(self.names)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.addRow('Project name', self.project)
        self.form.addRow('DTE name', who)
        layout.addWidget(self.names)
        layout.addWidget(self.title)
        both.addWidget(self.side, 1)
        both.addWidget(self.views, 1)
        layout.addLayout(both, 1)
        layout.addWidget(self.hint)
        layout.addLayout(foot)

        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(150)
        self.wait.timeout.connect(self.refresh)
        choice = read_choice()
        self.project.setText(choice['project'])
        self.dte.setEditText(choice['dte'])
        self.name_typed()
        self.layouts.setCurrentIndex(self.layouts.findData(choice['layout']))
        self.show_parts(choice)
        self.layouts.currentIndexChanged.connect(self.layout_chosen)
        self.project.textChanged.connect(lambda _text: self.wait.start())
        self.dte.editTextChanged.connect(self.name_typed)
        for w in self.boxes.values():
            w.textChanged.connect(self.typed)
            w.cursorPositionChanged.connect(self.cursor_moved)
        self.box.textChanged.connect(self.box_typed)
        self.asked = not (choice['project'] and choice['dte'])      # the boxes are there until both names are known
        self.show_options(False)
        (self.copy if not self.asked else self.dte if choice['project'] else self.project).setFocus()
        self.setSizeGripEnabled(True)
        room = (parent.screen() if parent is not None else QApplication.primaryScreen()).availableGeometry()
        self.given = QSize(min(640, room.width() * 9 // 10), min(460, room.height() * 8 // 10))
        self.resize(self.given)
        self.refresh()
        self.grow()

    def grow(self):
        """As high as the whole day needs, up to the screen. A size that someone chose stays."""
        room = self.screen().availableGeometry()
        most = room.height() - 48                        # the title bar of the window
        own = self.size() != self.given
        self.ensurePolished()
        others = self.hold(most)
        self.layout().activate()
        if own:
            self.scroll.fit()
            return
        need = self.scroll.height_of(ROOMY, 1, self.card_width())
        if not self.side.isHidden():
            need = max(need, self.side.widget().sizeHint().height())
        self.given = QSize(self.width(), max(min(others + need, most), min(400, most), self.minimumHeight()))
        self.resize(self.given)
        self.layout().activate()
        self.scroll.form = None
        self.scroll.fit()
        if self.isVisible() and self.frameGeometry().bottom() > room.bottom():
            self.move(self.x(), max(room.top(), self.y() - self.frameGeometry().bottom() + room.bottom()))

    def hold(self, most):
        """The window can't be made so small that a name is out of view, unless the screen is too small for them."""
        names = self.scroll.height_of(NAME, 1, self.card_width())
        self.scroll.form = None                          # height_of() tried another form
        layout, least = self.layout(), max(self.views.minimumHeight(), self.side_least())
        side = 0 if self.side.isHidden() else self.side.sizeHint().height()
        others = max(layout.totalHeightForWidth(self.width()) - max(self.views.sizeHint().height(), side, least),
                     layout.totalMinimumSize().height() - least)
        self.views.setMinimumHeight(max(70, min(names, most - others)))
        own = self.size() != self.given
        self.setMinimumHeight(others + max(self.views.minimumHeight(), self.side_least()))
        if not own:
            self.given = self.size()                     # that may have pushed the window
        return others

    def card_width(self):
        """Also before the window is shown, when nothing has its place yet."""
        sides = self.layout().contentsMargins()
        width = self.width() - sides.left() - sides.right()
        return width if self.side.isHidden() else (width - self.layout().spacing()) // 2

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible() and event.size().width() != event.oldSize().width():
            self.hold(self.screen().availableGeometry().height() - 48)     # the hint may need another line
            self.scroll.fit()

    def side_least(self):
        return 0 if self.side.isHidden() else self.side.minimumSizeHint().height()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.grow)                  # the real widths are known now

    def show_options(self, on):
        own = self.isVisible() and self.size() != self.given
        self.side.setVisible(on)
        self.names.setVisible(on or self.asked)
        if self.isVisible():
            self.layout().activate()
            if not own:
                self.given = self.size()                 # the options may have pushed the window
            self.grow()

    def head_clicked(self):
        """The boxes with the names, for another DTE, or away again."""
        if self.change.isChecked():
            return self.dte.setFocus()
        self.asked = not self.asked
        self.show_options(False)
        if self.asked:
            self.dte.setFocus()
            self.dte.lineEdit().selectAll()

    def show_text(self, on):
        """The cards or the text. Going back to the cards drops what was typed, and the button says so."""
        self.views.setCurrentIndex(int(on))
        if not on:
            self.refresh()
        self.box_typed()

    def box_typed(self):
        text = self.box.toPlainText()
        self.copy.setEnabled(bool(text.strip()))
        self.as_text.setText('Edit as text' if not self.as_text.isChecked() else
                             'Show as list' if text == self.made else 'Undo my typing')

    def name_typed(self, *_args):
        self.forget.setEnabled(self.dte.findText(self.dte.currentText().strip()) >= 0)
        self.wait.start()

    def forget_name(self):
        at = self.dte.findText(self.dte.currentText().strip())
        if at >= 0:
            self.dte.removeItem(at)
            self.dte.setEditText('')
            keep_list(NAMES, [self.dte.itemText(i) for i in range(self.dte.count())])
            kept = read_choice()
            if kept['dte'] not in read_list(NAMES) and is_set_up():
                keep_choice(dict(kept, dte=''))

    def choose_plaid(self):
        """The masterlist calls its PLAID something else. The next run reads it."""
        names = read_list(COLUMNS)
        name = choose(self, 'PLAID', 'Which column of the masterlist has the PLAID?', names)
        if name:
            QgsSettings().setValue(PLAID, name)
            set_plaid(name)
            self.look_up()

    def looking(self, on):
        """The masterlist is being read: the window can be used meanwhile."""
        self.busy = on
        if on:
            self.gaps.setText('Looking up the PLAIDs in the masterlist...')
            self.hint.show()

    def looked_up(self, write, lacks):
        """The names of the masterlist are there. What someone typed stays."""
        self.busy, self.write, self.lacks = False, write, lacks
        self.pick.setVisible(bool(read_list(COLUMNS)))
        self.name_site()
        if self.box.toPlainText() == self.made:
            self.refresh()
        else:
            self.show_gaps()
        self.grow()

    def show_gaps(self):
        if not self.busy:
            self.gaps.setText(self.lacks(self.choice()))
            self.hint.setVisible(bool(self.gaps.text()))

    def name_site(self):
        names, now = self.sites() if self.sites is not None else ([], '')
        self.pick_site.setVisible(bool(names))
        self.pick_site.setText('Site of a verification: %s...' % (now or 'choose the column'))

    def choose_site(self):
        """Another column of the sources has the site. It is used at once and next time."""
        names, now = self.sites()
        name = choose(self, 'Site of a verification', 'Which column of the sources has the site?', names,
                      names.index(now) if now in names else 0)
        if name:
            self.write, self.lacks = self.sites(name)
            self.name_site()
            self.refresh()

    def plan(self):
        """All that is copied."""
        return whole(self.head.text(), self.box.toPlainText().strip())

    def show_parts(self, parts):
        self.filling = True
        for key, w in self.boxes.items():
            w.setPlainText(parts[key])
        self.filling = False

    def layout_chosen(self, *_args):
        for key, _label, parts in LAYOUTS:
            if key == self.layouts.currentData():
                self.show_parts(parts)
        self.wait.start()

    def typed(self):
        """A changed layout is the person's own."""
        if not self.filling:
            self.layouts.setCurrentIndex(self.layouts.findData(OWN))
            self.wait.start()

    def cursor_moved(self):
        if not self.filling:
            self.last = self.sender() or self.last

    def list_fields(self):
        self.menu.clear()
        stop = self.last in (self.boxes['tracking'], self.boxes['check'])
        for name in (STOP_FIELDS if stop else ()) + DAY_FIELDS:
            self.menu.addAction(name, lambda n=name: self.add_field(n))

    def add_field(self, name):
        self.last.insertPlainText('{%s}' % name)
        self.last.setFocus()

    def choice(self):
        return dict({k: w.toPlainText() for k, w in self.boxes.items()}, layout=self.layouts.currentData(),
                    project=self.project.text().strip(), dte=bare(self.dte.currentText()))

    def refresh(self):
        self.wait.stop()
        choice = self.choice()
        cursor = QTextCursor(self.box.document())        # as typed, so that Ctrl+Z brings own words back
        cursor.select(QTextCursor.SelectionType.Document)
        heading, self.made, cards = self.write(choice)
        self.head.setText(heading)
        first, *others = [x for x in heading.split('\n') if x] or ['']
        self.title.words.setText('<b>%s</b><br>%s' % (html.escape(first), ' &nbsp;&middot;&nbsp; '.join(map(html.escape, others))))
        cursor.insertText(self.made)
        self.scroll.set_cards([Card(n, card, self.dark) for n, card in enumerate(cards, 1)])
        self.show_gaps()

    def accept(self):
        if self.wait.isActive():
            self.refresh()
        choice = self.choice()
        keep_choice(choice)
        if choice['dte']:
            keep_list(NAMES, ([choice['dte']] + [n for n in read_list(NAMES) if n != choice['dte']])[:30])
        super().accept()
