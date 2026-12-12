#!/usr/bin/env python3
"""OpenCode floating widget — cross-platform (PySide6)."""
import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                                QTextEdit, QLineEdit, QPushButton, QLabel)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont

class Widget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OpenCode")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(420, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Header / drag handle
        self.header = QLabel("⠿  OpenCode")
        self.header.setStyleSheet("color:#4ade80; font-weight:bold; font-size:13px;")
        layout.addWidget(self.header)

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setStyleSheet("background:rgba(255,255,255,0.06); color:#e6e6e6; border:1px solid rgba(255,255,255,0.18); border-radius:10px; padding:8px;")
        layout.addWidget(self.chat, 1)

        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Message OpenCode…")
        self.entry.setStyleSheet("background:rgba(255,255,255,0.08); color:#ffffff; border:1px solid rgba(255,255,255,0.22); border-radius:10px; padding:7px 9px;")
        row.addWidget(self.entry, 1)
        self.mic = QPushButton("🎤")
        self.mic.setFixedWidth(40)
        self.mic.setStyleSheet("background:rgba(255,255,255,0.12); color:#e6e6e6; border:1px solid rgba(255,255,255,0.22); border-radius:10px;")
        row.addWidget(self.mic)
        layout.addLayout(row)

        self.setStyleSheet("QWidget { background: rgba(20,22,30,0.55); border:1px solid rgba(255,255,255,0.28); border-radius:18px; }")

        # drag handling
        self._drag_pos = None
        self.header.mousePressEvent = self._header_press
        self.header.mouseMoveEvent = self._header_move

    def _header_press(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _header_move(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Widget()
    w.show()
    sys.exit(app.exec())
