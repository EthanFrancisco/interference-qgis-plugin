"""A copy of the schedule beside the project, and the window to bring circles back.

The visit state and the note of a circle are kept in the QGIS project, so they
are lost when QGIS stops before the project is saved, or when the circle is
removed. This copy is written at each change. A circle that was removed stays
in it for a year.
"""
import datetime
import json
import os
import sqlite3
from urllib.parse import quote

from qgis.core import QgsProject
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

SUFFIX = '_schedule_copy.json'
KEEP_DAYS = 365
COMPARED = ('date', 'visit', 'note', 'earlier')


def copy_path():
    """The copy of this project, or '' when the project was never saved."""
    project = QgsProject.instance()
    if not project.homePath() or not project.baseName():
        return ''
    return os.path.join(project.homePath(), project.baseName() + SUFFIX)


def read(path):
    """site -> what is known of its circle."""
    try:
        with open(path, encoding='utf-8') as f:
            sites = json.load(f)['circles']
        return {k: v for k, v in sites.items() if isinstance(v, dict)}
    except FileNotFoundError:
        return {}
    except (ValueError, KeyError, TypeError, AttributeError):
        try:
            os.replace(path, path + '.damaged')
        except OSError:
            pass
        return {}


def write(path, sites):
    """In one go, so a crash halfway leaves the older copy as it was."""
    part = path + '.part'
    with open(part, 'w', encoding='utf-8') as f:
        json.dump({'about': 'Safety copy of the schedule, made by Interference Toolkit', 'circles': sites},
                  f, ensure_ascii=False, indent=1)
    os.replace(part, path)


def record(states, removed=False, only_new=False):
    """Put the circles in the copy. Returns '' or what went wrong; the schedule goes on without a copy."""
    path = copy_path()
    if not path or not states:
        return ''
    try:
        sites = read(path)
        before = dict(sites)
        today = datetime.date.today()
        for site, state in states.items():
            if only_new and site in sites:
                continue
            sites[site] = dict(state, removed=today.isoformat() if removed else '')
        if sites == before:
            return ''
        oldest = (today - datetime.timedelta(days=KEEP_DAYS)).isoformat()
        write(path, {k: v for k, v in sites.items() if not v.get('removed') or v['removed'] >= oldest})
        return ''
    except OSError as e:
        return str(e)


def differences(states, unreadable):
    """[(site, copy, why, lost)] for each circle in the copy that the project does not have like that."""
    path = copy_path()
    found = []
    for site, kept in (read(path) if path else {}).items():
        now = states.get(site)
        removed = kept.get('removed')
        if site in unreadable:
            found.append((site, kept, 'Cannot be read', not removed))
        elif now is None:
            found.append((site, kept, 'Removed ' + removed if removed else 'Not in the project', not removed))
        elif any(now[k] != kept.get(k, '') for k in COMPARED):
            was = ['other earlier visits' if k == 'earlier' else str(now[k] or 'no note')
                   for k in COMPARED if now[k] != kept.get(k, '')]
            found.append((site, kept, 'Now: ' + ', '.join(was), True))
    found.sort(key=lambda x: x[0])
    found.sort(key=lambda x: x[1].get('removed') or '', reverse=True)     # the last ones removed first
    found.sort(key=lambda x: not x[3])
    return found


def is_damaged(path):
    """True when SQLite cannot use this file any more."""
    if not os.path.isfile(path):
        return False
    try:
        db = sqlite3.connect('file:' + quote(path.replace('\\', '/')) + '?mode=ro', uri=True, timeout=2)
        try:
            return db.execute('PRAGMA quick_check(1)').fetchone()[0] != 'ok'
        finally:
            db.close()
    except sqlite3.DatabaseError as e:
        # busy, or a folder that cannot be opened, is not a damaged file. Older
        # versions of SQLite call a damaged one "disk I/O error"
        return not any(x in str(e) for x in ('locked', 'busy', 'unable to open'))


class BringBack(QDialog):
    """The circles of the copy that differ from the project, with a tick for each."""

    def __init__(self, found, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Bring back circles')
        self.found = found
        self.keep = False
        lost = sum(1 for x in found if x[3])
        note = QLabel('Tick the circles to bring back as they are in the safety copy.' if found else
                      'The safety copy has nothing that the project does not have.')
        note.setWordWrap(True)
        heads = ['Site', 'Date', 'Visit', 'Note', 'Why']
        self.table = QTableWidget(len(found), len(heads))
        self.table.setHorizontalHeaderLabels(heads)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for i, (site, kept, why, is_lost) in enumerate(found):
            for c, text in enumerate((site, kept.get('date', ''), kept.get('visit', ''), kept.get('note', ''), why)):
                item = QTableWidgetItem(str(text))
                if c == 0:
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Checked if is_lost else Qt.CheckState.Unchecked)
                self.table.setItem(i, c, item)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
        buttons = QDialogButtonBox()
        if found:
            buttons.addButton('Bring back', QDialogButtonBox.ButtonRole.AcceptRole)
        if lost:
            keep = buttons.addButton('Keep the project as it is', QDialogButtonBox.ButtonRole.ActionRole)
            keep.setToolTip('Stop reporting these. They stay in this list as removed for a year')
            keep.clicked.connect(self.keep_project)
        buttons.addButton('Close', QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        for w in (note, self.table, buttons):
            layout.addWidget(w)
        self.resize(640, 380)

    def keep_project(self):
        self.keep = True
        self.reject()

    def ticked(self):
        return [(site, kept) for i, (site, kept, _why, _lost) in enumerate(self.found)
                if self.table.item(i, 0).checkState() == Qt.CheckState.Checked]
