"""Add circles for a pasted list of sites, with a date per line if there is one."""
import re
from datetime import datetime

from qgis.PyQt.QtCore import QDate, Qt, QTimer
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from . import days as day_rule

DATES = ('%m-%d-%Y', '%m/%d/%Y', '%m/%d/%y', '%m-%d-%y', '%Y-%m-%d', '%Y/%m/%d', '%d-%b-%Y', '%d-%b-%y', '%d %b %Y')
HEADINGS = {'site', 'site name', 'sites', 'bcf', 'bcf name', 'name', 'date', 'planned date', 'drive test date'}
LOOKS_LIKE_DATE = re.compile(r'\d{1,4}[-/. ][A-Za-z\d]{1,9}[-/. ]\d{2,4}$')
MOST = 300          # lines, a list is for some weeks and not for the whole network


def read_date(text):
    for form in DATES:
        try:
            d = datetime.strptime(text, form)
            return QDate(d.year, d.month, d.day)
        except ValueError:
            pass
    return None


def is_heading(line, find):
    """The column names, copied from Excel together with the sites."""
    cells = [' '.join(re.split(r'[\s_]+', c.strip(' "').lower())) for c in re.split('[\t,;]', line)]
    return any(c in HEADINGS for c in cells) and not any(find(c) for c in re.split('[\t,;]', line) if c.strip())


def read_list(text, find):
    """[(text, site, date, unread)] for the sites in the list.

    find(text) gives a site or None. A line is one name, or columns from Excel
    of which one is the name, or several names with commas between them.
    date is None when the line has none, unread is a date that can't be read."""
    out = []
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if lines and is_heading(lines[0], find):
        lines = lines[1:]
    for line in lines[:MOST]:
        site = find(line)
        if site is not None:
            out.append((line, site, None, ''))
            continue
        columns = '\t' in line
        cells = [c.strip().strip('"') for c in re.split('\t' if columns else '[,;]', line)]
        date, unread, sites, others = None, '', [], []
        for cell in filter(None, cells):
            site = find(cell)
            if site is not None:
                if site not in [s for _t, s in sites]:
                    sites.append((cell, site))
            elif LOOKS_LIKE_DATE.match(cell):
                date = date or read_date(cell)
                unread = '' if date else unread or cell
            else:
                others.append(cell)
        out += [(t, s, date, unread) for t, s in sites]
        if others and not (columns and sites):       # other columns are not sites
            out += [(t, None, date, unread) for t in (others[:1] if columns else others)]
    return out


class PasteList(QDialog):
    """The list on top, what will happen with it below."""

    def __init__(self, find, planned, day, date_format, parent=None, radius=None):
        """find(text) -> site or None. planned = {site name: date text}. A site is (layer id, feature id, name).
        radius(site) -> metres of its circle."""
        super().__init__(parent)
        self.setWindowTitle('Add circles from a list')
        self.find, self.planned, self.day = find, planned, day
        self.form, self.radius = date_format, radius
        self.new = []           # [(site, QDate)]
        note = QLabel('Paste site names or BCF names, one per line or as columns from Excel. Write dates like '
                      '%s. A line without a date gets %s, or the next day with room. %s.'
                      % (date_format.upper(), day.toString(date_format), day_rule.RULE))
        note.setWordWrap(True)
        self.box = QPlainTextEdit()
        self.box.setPlaceholderText('SITE A\t01-05-2027\nSITE B\t01-06-2027')
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['Site', 'Date', 'What happens'])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sum = QLabel()
        self.sum.setWordWrap(True)
        self.buttons = QDialogButtonBox()
        self.add = self.buttons.addButton('Add circles', QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.addButton('Close', QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        for w, stretch in ((note, 0), (self.box, 1), (self.table, 2), (self.sum, 0), (self.buttons, 0)):
            layout.addWidget(w, stretch)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(200)
        self.wait.timeout.connect(self.preview)
        self.box.textChanged.connect(self.wait.start)
        self.resize(520, 520)
        self.preview()

    def accept(self):
        self.preview()          # the last letters may still be waiting
        if self.new:
            super().accept()

    def preview(self):
        self.wait.stop()
        text = self.box.toPlainText()
        self.new, rows, seen, loads = [], [], set(), {}
        for name, day in self.planned.items():
            day_rule.add(loads, QDate.fromString(day, self.form), day_rule.cost(name))
        today = QDate.currentDate()
        fresh = []              # (row, site, date or None) of the new circles
        for given, site, date, unread in read_list(text, self.find):
            if site is None:
                rows.append((given, '', 'Not found', True))
            elif site[2] in seen:
                rows.append((site[2], '', 'Twice in the list, only the first counts', False))
            elif site[2] in self.planned:
                rows.append((site[2], self.planned[site[2]], 'Has a circle already, stays as it is', False))
            elif unread:
                rows.append((site[2], unread, 'Date not understood, use ' + self.form.upper(), True))
            else:
                fresh.append((len(rows), site, date))
                rows.append(None)
            if site is not None:
                seen.add(site[2])
        placed, full = {}, 0
        for n, site, date in sorted(fresh, key=lambda x: x[2] is None):      # lines with a date have the first right to it
            wanted = date or self.day
            show = lambda d: d.toString(self.form) + d.toString(' (ddd)')
            if day_rule.room(loads, wanted):
                more = ', the date has passed' if wanted < today else ''
            else:
                there, wanted = wanted, day_rule.next_with_room(loads, wanted)
                if date is not None:
                    full += 1
                    rows[n] = (site[2], show(there), 'Not added, that day is %s. %s has room' % (
                        'off' if day_rule.off(there) else 'full', day_rule.title(wanted)), True)
                    continue
                more = ', %s is %s' % (day_rule.title(there), 'off' if day_rule.off(there) else 'full')
            day_rule.add(loads, wanted)
            placed[n] = (site, wanted)
            rows[n] = (site[2], show(wanted), 'New circle' + (', %d m' % self.radius(site) if self.radius else '') + more, False)
        self.new = [placed[n] for n in sorted(placed)]
        self.table.setRowCount(len(rows))
        for i, (name, when, what, wrong) in enumerate(rows):
            for c, t in enumerate((name, when, what)):
                item = QTableWidgetItem(t)
                if wrong:
                    item.setForeground(QColor('#e53935'))
                self.table.setItem(i, c, item)
        self.table.resizeColumnsToContents()
        parts = []
        if full:
            parts.append('%d of the sites %s on a full day or a day off and will not be added. Give %s another date.'
                         % (full, 'is' if full == 1 else 'are', 'it' if full == 1 else 'them'))
        if len([x for x in text.splitlines() if x.strip()]) > MOST:
            parts.append('Only the first %d lines are read.' % MOST)
        self.sum.setText(' '.join(parts))
        self.sum.setVisible(bool(parts))
        n = len(self.new)
        self.add.setText('Add circles' if not n else 'Add 1 circle' if n == 1 else 'Add %d circles' % n)
        self.add.setEnabled(n > 0)
