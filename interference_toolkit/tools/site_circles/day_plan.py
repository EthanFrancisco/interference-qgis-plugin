"""A day as text for the drive test engineer, to paste in a chat or a mail: no program is needed to read it.

A layout is four texts with fields in braces: the top, the line of a tracking, the line of a verification and the end.
The names of the project and the engineer are typed by the person. They may be confidential, so they stay in the settings
of this computer: never write them in a log, a file of the project or this code."""
import json
import re

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QLocale, QTimer
from qgis.PyQt.QtGui import QTextCursor
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QPlainTextEdit,
    QInputDialog, QPushButton, QVBoxLayout, QWidget,
)

from ...ui.widgets import counted, hours_text
from ..cells_interfered_wedge.core import set_plaid
from .check import PREFIX, is_check

SOURCES = 3              # as many known sources are named for each stop, the others are counted
KEPT = 'InterferenceToolkit/day_plan'
NAMES = 'InterferenceToolkit/day_plan_names'             # the engineers that were typed before, the last one first
PLAID = 'InterferenceToolkit/plaid_column'               # of the masterlist, when it is not called PLAID
COLUMNS = 'InterferenceToolkit/master_columns'           # what the last masterlist has
REGIONS = {'T1': 'NLZ', 'T2': 'NLZ', 'T3': 'NCR', 'T4': 'NCR', 'T5': 'SLZ'}

PARTS = (('top', 'Top'), ('tracking', 'Each tracking'), ('check', 'Each verification'), ('end', 'End'))
SHORT = {'top': '{project} INTERFERENCE SCHEDULE\n\n{date}\n\n{territory} {region} {dte}',
         'tracking': 'TRACKING_{site}_{plaid}_{latitude}, {longitude}',
         'check': 'VERIFICATION_{site}_{plaid}_{source no}_{source name}_{latitude}, {longitude}',
         'end': ''}
LONG_STOP = '{no}. {stop}\n{what to do}\n{visit}\n{why}\n{known sources}\n{last visit}\n{note}\n{map link}'
LONG = {'top': 'DRIVE TEST, {weekday} {date}\n{totals}', 'tracking': LONG_STOP, 'check': LONG_STOP, 'end': '{route link}'}
LAYOUTS = (('short', 'Short, a line for each stop', SHORT), ('long', 'Long, with reasons and links', LONG))
OWN = 'own'

DAY_FIELDS = ('project', 'date', 'weekday', 'territory', 'region', 'dte', 'totals', 'route link')
STOP_FIELDS = ('no', 'site', 'plaid', 'latitude', 'longitude', 'source no', 'source name', 'what to do', 'why',
               'known sources', 'last visit', 'note', 'visit', 'map link', 'stop')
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
    return {'no': str(number), 'stop': name, 'site': one_line(r['site_name']), 'plaid': one_line(r['plaid']),
            'latitude': '%.6f' % r['center'].y(), 'longitude': '%.6f' % r['center'].x(),
            'source no': one_line(r['source'][0]), 'source name': one_line(r['source'][1]), 'what to do': what, 'why': why,
            'known sources': known, 'last visit': last, 'note': 'Note: ' + one_line(r['note']) if r['note'] else '',
            'visit': r['visit'] if r['visit'] != 'Planned' else '', 'map link': link([r['center']])}


def text(date, stops, km, hours, link, choice):
    """stops = the records of the day in visiting order, with what day_writer() of the Schedule adds to them."""
    day = day_values(date, stops, km, hours, link, choice)
    rows = [fill(choice['check' if is_check(r['site']) else 'tracking'], dict(day, **stop_values(n, r, link)))
            for n, r in enumerate(stops, 1)]
    between = '\n\n' if any('\n' in row for row in rows) else '\n'
    parts = [fill(choice['top'], day), between.join(row for row in rows if row), fill(choice['end'], day)]
    return '\n\n'.join(p for p in parts if p)


def line_of(record, choice):
    """The line of one stop, for under its picture. A longer layout has no such line, then it is the short one."""
    values = dict.fromkeys(DAY_FIELDS, '')
    values.update(stop_values(1, record, lambda _points: ''))
    line = fill(choice['tracking'], values)
    return line if line and '\n' not in line else fill(SHORT['tracking'], values)


def missing(stops, choice):
    """What the layout asks for and the layers do not have, as one line, or ''."""
    asked = {n.strip().lower() for key in ('top', 'tracking', 'check') for n in FIELD_RE.findall(choice[key])}
    checks = [r for r in stops if is_check(r['site'])]
    gaps = [what for name, what, empty in (
        ('territory', 'the territory', not any(r['territory'] for r in stops)),
        ('plaid', 'the PLAID', any(not r['plaid'] for r in stops)),
        ('source no', 'the source number', any(not r['source'][0] for r in checks)),
        ('source name', 'the source name', any(not r['source'][1] for r in checks))) if name in asked and empty]
    return ('Not found for every stop, so left out: %s.%s' % (', '.join(gaps), ' The PLAID comes from the masterlist, when '
            'the wedges are run.' if 'the PLAID' in gaps else '')) if gaps else ''


# ---- the window ----

class EditPlan(QDialog):
    """Names and layout on the left, the text itself on the right."""

    def __init__(self, day, write, lacks, parent=None):
        """day = its date as text. write(choice) -> the text of the day, lacks(choice) -> what the layers do not have."""
        super().__init__(parent)
        self.setWindowTitle('Edit the day plan of ' + day)
        self.write, self.lacks, self.filling = write, lacks, False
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
        self.box = QPlainTextEdit()
        self.gaps = QLabel()
        self.gaps.setWordWrap(True)
        note = QLabel('You can also type here. That is for this copy only, and a change on the left writes the text again.')
        note.setWordWrap(True)
        self.buttons = QDialogButtonBox()
        self.copy = self.buttons.addButton('Copy', QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.addButton('Close', QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        side = QWidget()
        left, right, both, layout = QVBoxLayout(side), QVBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        left.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        for label, w in (('Project name', self.project), ('DTE name', who), ('Layout', self.layouts)):
            form.addRow(label, w)
        left.addLayout(form)
        for key, label in PARTS:
            left.addWidget(QLabel(label))
            left.addWidget(self.boxes[key], 5 if key == 'top' else 3)
        left.addWidget(self.add)
        self.pick = QPushButton('Choose the PLAID column...')
        self.pick.clicked.connect(self.choose_plaid)
        for w in (QLabel('This is copied'), self.box, self.gaps, self.pick, note):
            right.addWidget(w)
        both.addWidget(side, 1)
        both.addLayout(right, 1)
        layout.addLayout(both)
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
        self.resize(900, 600)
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
        cursor.insertText(self.write(choice))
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
