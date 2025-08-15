#!/usr/bin/env python3
import json
import sys
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QScrollArea, QFrame, QCheckBox, QLabel, QMessageBox, QShortcut, QProgressBar
)
from PyQt5.QtGui import QKeySequence

APP_NAME = "Tiny Todo"
DATA_DIR = Path.home() / ".local/share/tinytodo"
DATA_FILE = DATA_DIR / "tasks.json"

# ------------------------------ UI Helpers ------------------------------
APP_STYLE = """
QWidget { font-size: 14px; }
QLineEdit { padding: 6px 8px; border: 1px solid #cfcfcf; border-radius: 8px; }
QPushButton { padding: 6px 10px; border-radius: 8px; border: 1px solid #c7c7c7; }
QPushButton:hover { background: #f2f2f2; }
QFrame#card { background: #ffffff; border: 1px solid #e9e9e9; border-radius: 14px; }
QCheckBox { padding: 4px; }
/* Styled like your sample */
QProgressBar { height: 18px; border: 1px solid #dcdcdc; border-radius: 6px; background: #ffffff; text-align: center; font-weight: 600; color: #1b1b1b; }
QProgressBar::chunk { background-color: #a6e3b5; border-radius: 6px; }
"""

# ------------------------------ Task Row ------------------------------
class TaskRow(QFrame):
    def __init__(self, text: str, done: bool, on_changed):
        super().__init__()
        self.on_changed = on_changed
        self.setFrameShape(QFrame.NoFrame)
        self.cb = QCheckBox(text)
        self.cb.setChecked(done)
        self.cb.stateChanged.connect(self._changed)

        row = QHBoxLayout(self)
        row.setContentsMargins(6, 2, 6, 2)
        row.addWidget(self.cb)
        row.addStretch(1)

    def text(self) -> str:
        return self.cb.text()

    def done(self) -> bool:
        return self.cb.isChecked()

    def _changed(self, *_):
        self.on_changed()

# ------------------------------ Section Card ------------------------------
class SectionCard(QFrame):
    def __init__(self, name: str, on_any_change):
        super().__init__()
        self.setObjectName("card")
        self.on_any_change = on_any_change
        self.setFrameShape(QFrame.NoFrame)

        self.title = QLabel(name)
        self.title.setStyleSheet("font-weight: 600; font-size: 16px;")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%p%")
        self.progress.setTextVisible(True)
        self.progress.setFormat("%p%")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)

        # header: Title + progressbar + remove button
        self.remove_btn = QPushButton("✕")
        self.remove_btn.setToolTip("Delete section")
        self.remove_btn.setFixedWidth(28)
        self.remove_btn.clicked.connect(self._remove_self)

        header_top = QHBoxLayout()
        header_top.setContentsMargins(8, 8, 8, 0)
        header_top.addWidget(self.title)
        header_top.addStretch(1)
        header_top.addWidget(self.remove_btn)

        header_bottom = QHBoxLayout()
        header_bottom.setContentsMargins(8, 0, 8, 4)
        header_bottom.addWidget(self.progress)

        # task input row
        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("Add a task to this section and press Enter…")
        self.task_input.returnPressed.connect(self.add_task_from_input)
        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self.add_task_from_input)

        input_row = QHBoxLayout()
        input_row.setContentsMargins(8, 2, 8, 2)
        input_row.addWidget(self.task_input)
        input_row.addWidget(add_btn)

        # action buttons for section
        self.delete_completed_btn = QPushButton("Delete completed")
        self.delete_completed_btn.clicked.connect(self.delete_completed)

        actions = QHBoxLayout()
        actions.setContentsMargins(8, 0, 8, 8)
        actions.addWidget(self.delete_completed_btn)
        actions.addStretch(1)

        # tasks area
        self.tasks_wrap = QFrame()
        self.tasks_layout = QVBoxLayout(self.tasks_wrap)
        self.tasks_layout.setContentsMargins(8, 4, 8, 8)
        self.tasks_layout.setSpacing(4)
        self.tasks_layout.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.addLayout(header_top)
        layout.addLayout(header_bottom)
        layout.addLayout(input_row)
        layout.addWidget(self.tasks_wrap)
        layout.addLayout(actions)

    # ----- tasks management -----
    def add_task_from_input(self):
        text = self.task_input.text().strip()
        if not text:
            return
        self.add_task(text, False)
        self.task_input.clear()

    def add_task(self, text: str, done: bool):
        row = TaskRow(text, done, self.update_progress)
        self.tasks_layout.insertWidget(self.tasks_layout.count() - 1, row)
        self.update_progress()

    def iter_rows(self):
        for i in range(self.tasks_layout.count() - 1):  # ignore stretch
            item = self.tasks_layout.itemAt(i)
            w = item.widget()
            if isinstance(w, TaskRow):
                yield w

    def delete_completed(self):
        to_delete = [w for w in self.iter_rows() if w.done()]
        for w in to_delete:
            w.setParent(None)
            w.deleteLater()
        self.update_progress()

    def update_progress(self):
        total = 0
        done = 0
        for w in self.iter_rows():
            total += 1
            if w.done():
                done += 1
        pct = int((done / total) * 100) if total else 0
        self.progress.setValue(pct)
        self.on_any_change()  # notify parent to save

    def to_dict(self):
        return {
            "name": self.title.text(),
            "tasks": [{"text": w.text(), "done": w.done()} for w in self.iter_rows()],
        }

    def load_tasks(self, tasks):
        for t in tasks:
            self.add_task(t.get("text", ""), bool(t.get("done", False)))
        self.update_progress()

    def _remove_self(self):
        if QMessageBox.question(self, APP_NAME, f"Delete section '{self.title.text()}'?") == QMessageBox.Yes:
            self.setParent(None)
            self.deleteLater()
            self.on_any_change()

# ------------------------------ Main Widget ------------------------------
class TodoWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(420)
        self.resize(460, 600)

        self.save_debounce = QTimer(self)
        self.save_debounce.setSingleShot(True)
        self.save_debounce.timeout.connect(self._save)

        # Global section input
        self.section_input = QLineEdit()
        self.section_input.setPlaceholderText("Add a section (e.g., Work, Study) and press Enter…")
        self.section_input.returnPressed.connect(self.add_section_from_input)
        self.add_section_btn = QPushButton("Add Section")
        self.add_section_btn.clicked.connect(self.add_section_from_input)

        top = QHBoxLayout()
        top.addWidget(self.section_input)
        top.addWidget(self.add_section_btn)

        # Scroll area that holds sections
        self.sections_wrap = QFrame()
        self.sections_layout = QVBoxLayout(self.sections_wrap)
        self.sections_layout.setContentsMargins(6, 6, 6, 6)
        self.sections_layout.setSpacing(10)
        self.sections_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.sections_wrap)

        # Shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.focus_section_input)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)
        root.addLayout(top)
        root.addWidget(scroll)

        self.load()
        self.focus_section_input()

        # Global style (kept last so it applies after widgets exist)
        self.setStyleSheet(APP_STYLE)

    def focus_section_input(self):
        self.section_input.setFocus()

    # ----- sections management -----
    def add_section_from_input(self):
        name = self.section_input.text().strip()
        if not name:
            return
        self.add_section(name)
        self.section_input.clear()

    def add_section(self, name: str):
        card = SectionCard(name, self.schedule_save)
        self.sections_layout.insertWidget(self.sections_layout.count() - 1, card)
        self.schedule_save()
        return card

    def iter_sections(self):
        for i in range(self.sections_layout.count() - 1):
            w = self.sections_layout.itemAt(i).widget()
            if isinstance(w, SectionCard):
                yield w

    # ----- save/load -----
    def schedule_save(self):
        self.save_debounce.start(250)

    def _save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "sections": [s.to_dict() for s in self.iter_sections()],
            "geometry": bytes(self.saveGeometry()).hex(),
            "version": 2,
        }
        DATA_FILE.write_text(json.dumps(data, indent=2))

    def load(self):
        try:
            if DATA_FILE.exists():
                data = json.loads(DATA_FILE.read_text())
                sections = data.get("sections")
                if sections is None and "tasks" in data:
                    # migrate v1 -> v2 (single list to a default section)
                    sections = [{"name": "My Tasks", "tasks": data.get("tasks", [])}]
                for s in sections or []:
                    card = self.add_section(s.get("name", "Section"))
                    card.load_tasks(s.get("tasks", []))
                geom_hex = data.get("geometry")
                if isinstance(geom_hex, str):
                    try:
                        self.restoreGeometry(bytes.fromhex(geom_hex))
                    except Exception:
                        pass
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, f"Failed to load: {e}")

    def closeEvent(self, event):
        self._save()
        super().closeEvent(event)

# ------------------------------ main ------------------------------
def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    w = TodoWidget()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()