"""A day as text for the drive test engineer, to paste in a chat or a mail: no program is needed to read it.

The heading is always the same. A layout is three texts with fields in braces: the line of a tracking, the line of a
verification and the end.
The names of the project and the engineer are typed by the person. They may be confidential, so they stay in the settings
of this computer: never write them in a log, a file of the project or this code."""
import json
import re

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QLocale, Qt, QTimer
from qgis.PyQt.QtGui import QTextCursor
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPlainTextEdit,
    QInputDialog, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ...ui.widgets import counted, hours_text
from ..cells_interfered_wedge.core import DEFAULT_COLS, Table, set_plaid
from .check import PREFIX, is_check

SOURCES = 3              # as many known sources are named for each stop, the others are counted
KEPT = 'InterferenceToolkit/day_plan'
NAMES = 'InterferenceToolkit/day_plan_names'             # the engineers that were typed before, the last one first
PLAID = 'InterferenceToolkit/plaid_column'               # of the masterlist, when it is not called PLAID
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
    return {'project': one_line(choice['project']), 'dte': one_line(choice['dte']),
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
    """(the heading, the rest). stops = the records of the day in visiting order, with what day_writer() of the Schedule adds to them."""
    day = day_values(date, stops, km, hours, link, choice)
    rows = [fill(choice['check' if is_check(r['site']) else 'tracking'], dict(day, **stop_values(n, r, link)))
            for n, r in enumerate(stops, 1)]
    between = '\n\n' if any('\n' in row for row in rows) else '\n'
    return fill(HEADING, day), whole(between.join(row for row in rows if row), fill(choice['end'], day))


def line_of(record, choice):
    """The line of one stop, for under its picture. A longer layout has no such line, then it is the short one."""
    values = dict.fromkeys(DAY_FIELDS, '')
    values.update(stop_values(1, record, lambda _points: ''))
    line = fill(choice['tracking'], values)
    return line if line and '\n' not in line else fill(SHORT['tracking'], values)


def no_plaid():
    """Why there is no PLAID."""
    names = read_list(COLUMNS)
    if not names:
        return 'Run the wedges once, then the PLAID comes from the masterlist.'
    if Table(names, []).col(DEFAULT_COLS['m_plaid']) is None:
        return 'The masterlist has no column %s: choose the column, then run the wedges once more.' % DEFAULT_COLS['m_plaid']
    return 'The masterlist of the last run has no PLAID for these sites.'


def missing(stops, choice):
    """What the layout asks for and the layers do not have, and why, as lines, or ''."""
    asked = {n.strip().lower() for part in (HEADING, choice['tracking'], choice['check']) for n in FIELD_RE.findall(part)}
    checks = [r for r in stops if is_check(r['site'])]
    out = [why for name, why, empty in (
        ('territory', 'No territory: choose T1 to T5 at the top of the panel, or run the wedges once.', not any(r['territory'] for r in stops)),
        ('plaid', '[PLAID]: ' + no_plaid(), any(not r['plaid'] for r in stops)),
        ('site', '[SITE NAME]: no site was found for the source. Choose the column of the sources that has it.', any(not r['site_name'] for r in stops)),
        ('source no', '[SOURCE NO.]: the source has no Source Number.', any(not r['source'][0] for r in checks)),
        ('source name', '[SOURCE NAME]: the source has no Source Name.', any(not r['source'][1] for r in checks)))
        if name in asked and empty]
    return '\n'.join(out)


# ---- the window ----

class EditPlan(QDialog):
    """Names and layout on the left, the text itself on the right."""

    def __init__(self, day, write, lacks, parent=None, sites=None):
        """day = its date as text. write(choice) -> (heading, stops), lacks(choice) -> what the layers do not have.
        sites() -> (columns of the sources, the one with the site), sites(column) -> write and lacks with that one."""
        super().__init__(parent)
        self.setWindowTitle('Edit the day plan of ' + day)
        self.write, self.lacks, self.sites, self.filling = write, lacks, sites, False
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
        self.add.setMenu(self.menu)
        self.menu.aboutToShow.connect(self.list_fields)
        self.last = self.boxes['tracking']
        self.head = QLabel()                  # always the same, so it is not a box
        self.head.setTextFormat(Qt.TextFormat.PlainText)
        self.head.setWordWrap(True)
        self.box = QPlainTextEdit()
        self.gaps = QLabel()
        self.gaps.setWordWrap(True)
        note = QLabel('You can also type in the box. That is for this copy only: a change of the names or the layout writes it again.')
        note.setWordWrap(True)
        self.buttons = QDialogButtonBox()
        self.copy = self.buttons.addButton('Copy', QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.addButton('Close', QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        # the boxes of the layout are only there when asked for, and scroll: this fits a small screen
        side = QWidget()
        left, right, both, layout = QVBoxLayout(side), QVBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        self.side = QScrollArea()
        self.side.setWidget(side)
        self.side.setWidgetResizable(True)
        self.side.setFrameShape(QFrame.Shape.NoFrame)
        self.change = QPushButton('Change the layout')
        self.change.setCheckable(True)
        self.change.toggled.connect(self.side.setVisible)
        kind = QHBoxLayout()
        kind.addWidget(self.layouts, 1)
        kind.addWidget(self.change)
        form = QFormLayout()
        for label, w in (('Project name', self.project), ('DTE name', who), ('Layout', kind)):
            form.addRow(label, w)
        layout.addLayout(form)
        for key, label in PARTS:
            left.addWidget(QLabel(label))
            self.boxes[key].setMinimumHeight(54)
            left.addWidget(self.boxes[key], 3)
        left.addWidget(self.add)
        self.pick = QPushButton('Choose the PLAID column...')
        self.pick.clicked.connect(self.choose_plaid)
        self.pick_site = QPushButton()
        self.pick_site.setToolTip('Which column of the sources has the site of each source')
        self.pick_site.clicked.connect(self.choose_site)
        self.name_site()
        for w in (QLabel('This is copied'), self.head, self.box, self.gaps, self.pick, self.pick_site, note):
            right.addWidget(w)
        self.box.setMinimumHeight(70)
        both.addWidget(self.side, 1)
        both.addLayout(right, 1)
        layout.addLayout(both, 1)
        self.side.setVisible(False)
        layout.addWidget(self.buttons)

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
        self.box.textChanged.connect(lambda: self.copy.setEnabled(bool(self.box.toPlainText().strip())))
        self.setSizeGripEnabled(True)
        room = (parent.screen() if parent is not None else QApplication.primaryScreen()).availableGeometry()
        self.resize(min(720, room.width() * 9 // 10), min(480, room.height() * 8 // 10))
        self.refresh()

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
        name, sure = QInputDialog.getItem(self, 'PLAID', 'Which column of the masterlist has the PLAID?', names, 0, False)
        if sure and name:
            QgsSettings().setValue(PLAID, name)
            set_plaid(name)
            self.gaps.setText('The PLAID comes from the column %s. Run the wedges once more to read it.' % name)

    def name_site(self):
        names, now = self.sites() if self.sites is not None else ([], '')
        self.pick_site.setVisible(bool(names))
        self.pick_site.setText('Site of a verification: %s...' % (now or 'choose the column'))

    def choose_site(self):
        """Another column of the sources has the site. It is used at once and next time."""
        names, now = self.sites()
        name, sure = QInputDialog.getItem(self, 'Site of a verification', 'Which column of the sources has the site?', names,
                                          max(0, names.index(now) if now in names else 0), False)
        if sure and name:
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
                    project=self.project.text().strip(), dte=self.dte.currentText().strip())

    def refresh(self):
        self.wait.stop()
        choice = self.choice()
        cursor = QTextCursor(self.box.document())        # as typed, so that Ctrl+Z brings own words back
        cursor.select(QTextCursor.SelectionType.Document)
        heading, stops = self.write(choice)
        self.head.setText(heading)
        cursor.insertText(stops)
        self.gaps.setText(self.lacks(choice))
        self.gaps.setVisible(bool(self.gaps.text()))
        self.pick.setVisible('PLAID' in self.gaps.text() and bool(read_list(COLUMNS)))

    def accept(self):
        if self.wait.isActive():
            self.refresh()
        choice = self.choice()
        keep_choice(choice)
        if choice['dte']:
            keep_list(NAMES, ([choice['dte']] + [n for n in read_list(NAMES) if n != choice['dte']])[:30])
        super().accept()
