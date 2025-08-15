#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QScrollArea, QFrame, QCheckBox, QLabel, QMessageBox, QShortcut
)
from PyQt5.QtGui import QKeySequence

APP_NAME = "Tiny Todo"
DATA_DIR = Path.home() / ".local/share/tinytodo"
DATA_FILE = DATA_DIR / "tasks.json"

class TaskRow(QFrame):
    def __init__(self, text: str, done: bool, on_changed):
        super().__init__()
        self.on_changed = on_changed
        self.setFrameShape(QFrame.NoFrame)
        self.cb = QCheckBox(text)
        self.cb.setChecked(done)
        self.cb.stateChanged.connect(self._changed)
        self.cb.installEventFilter(self)

        # Style: slightly larger and compact
        self.cb.setStyleSheet("QCheckBox { font-size: 14px; }")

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

    # Allow pressing Delete to toggle/remove via parent actions
    def eventFilter(self, obj, event):
        return super().eventFilter(obj, event)

class TodoWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)  # always on top
        self.setWindowFlag(Qt.WindowCloseButtonHint, True)
        self.setMinimumWidth(320)
        self.resize(340, 420)

        self.save_debounce = QTimer(self)
        self.save_debounce.setSingleShot(True)
        self.save_debounce.timeout.connect(self._save)

        # Top input row
        self.input = QLineEdit()
        self.input.setPlaceholderText("Add a task and press Enter…")
        self.input.returnPressed.connect(self.add_task_from_input)

        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self.add_task_from_input)

        top = QHBoxLayout()
        top.addWidget(self.input)
        top.addWidget(add_btn)

        # Buttons
        clear_done_btn = QPushButton("Delete completed")
        clear_done_btn.clicked.connect(self.delete_completed)
        clear_all_btn = QPushButton("Clear all")
        clear_all_btn.clicked.connect(self.clear_all)

        btns = QHBoxLayout()
        btns.addWidget(clear_done_btn)
        btns.addWidget(clear_all_btn)

        # Scroll area for tasks
        self.tasks_wrap = QFrame()
        self.tasks_layout = QVBoxLayout(self.tasks_wrap)
        self.tasks_layout.setContentsMargins(6, 6, 6, 6)
        self.tasks_layout.setSpacing(4)
        self.tasks_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.tasks_wrap)

        # Shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.focus_input)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save)

        # Layout
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.addLayout(top)
        root.addWidget(scroll)
        root.addLayout(btns)

        self.load()
        self.focus_input()

    def focus_input(self):
        self.input.setFocus()

    def add_task_from_input(self):
        text = self.input.text().strip()
        if not text:
            return
        self.add_task(text, False)
        self.input.clear()

    def add_task(self, text: str, done: bool):
        # Insert above the stretch (at index count-1)
        row = TaskRow(text, done, self.schedule_save)
        self.tasks_layout.insertWidget(self.tasks_layout.count() - 1, row)
        self.schedule_save()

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
        self.schedule_save()

    def clear_all(self):
        if QMessageBox.question(self, APP_NAME, "Clear all tasks? This cannot be undone.") == QMessageBox.Yes:
            for w in list(self.iter_rows()):
                w.setParent(None)
                w.deleteLater()
            self.schedule_save()

    def serialize(self):
        return {
            "tasks": [{"text": w.text(), "done": w.done()} for w in self.iter_rows()],
            "geometry": [int(x) for x in self.saveGeometry().toHex().data().decode("ascii")]  # marker
        }

    def schedule_save(self):
        self.save_debounce.start(250)

    def _save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "tasks": [{"text": w.text(), "done": w.done()} for w in self.iter_rows()],
            "geometry": bytes(self.saveGeometry()).hex(),
        }
        DATA_FILE.write_text(json.dumps(data, indent=2))

    def load(self):
        try:
            if DATA_FILE.exists():
                data = json.loads(DATA_FILE.read_text())
                for t in data.get("tasks", []):
                    self.add_task(t.get("text", ""), bool(t.get("done", False)))
                # restore geometry if available
                geom_hex = data.get("geometry")
                if isinstance(geom_hex, str):
                    try:
                        self.restoreGeometry(bytes.fromhex(geom_hex))
                    except Exception:
                        pass
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, f"Failed to load tasks: {e}")

    # When closing, ensure we save one last time
    def closeEvent(self, event):
        self._save()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    w = TodoWidget()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
