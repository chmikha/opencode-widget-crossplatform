#!/usr/bin/env python3
"""OpenCode floating widget — cross-platform (PySide6)."""
import sys, json, urllib.request, base64, threading
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                                QTextEdit, QLineEdit, QPushButton, QLabel)
from PySide6.QtCore import Qt, Signal, QObject

SERVER = "http://127.0.0.1:49374"

class Worker(QObject):
    reply = Signal(str)
    def send(self, text):
        def run():
            try:
                data = json.dumps({"parts":[{"type":"text","text":text}]}).encode()
                req = urllib.request.Request(SERVER + "/api/session/prompt", data=data,
                    headers={"Content-Type":"application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.reply.emit(r.read().decode(errors="replace"))
            except Exception as e:
                self.reply.emit(f"[error: {e}]")
        threading.Thread(target=run, daemon=True).start()

class Widget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OpenCode")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(420, 520)
        layout = QVBoxLayout(self); layout.setContentsMargins(12,12,12,12); layout.setSpacing(8)
        self.header = QLabel("⠿  OpenCode"); self.header.setStyleSheet("color:#4ade80;font-weight:bold;font-size:13px;")
        layout.addWidget(self.header)
        self.chat = QTextEdit(); self.chat.setReadOnly(True)
        self.chat.setStyleSheet("background:rgba(255,255,255,0.06);color:#e6e6e6;border:1px solid rgba(255,255,255,0.18);border-radius:10px;padding:8px;")
        layout.addWidget(self.chat,1)
        row = QHBoxLayout()
        self.entry = QLineEdit(); self.entry.setPlaceholderText("Message OpenCode… (Enter to send)")
        self.entry.setStyleSheet("background:rgba(255,255,255,0.08);color:#ffffff;border:1px solid rgba(255,255,255,0.22);border-radius:10px;padding:7px 9px;")
        self.entry.returnPressed.connect(self.on_send)
        row.addWidget(self.entry,1)
        self.mic = QPushButton("🎤"); self.mic.setFixedWidth(40)
        self.mic.setStyleSheet("background:rgba(255,255,255,0.12);color:#e6e6e6;border:1px solid rgba(255,255,255,0.22);border-radius:10px;")
        row.addWidget(self.mic)
        layout.addLayout(row)
        self.setStyleSheet("QWidget { background: rgba(20,22,30,0.55); border:1px solid rgba(255,255,255,0.28); border-radius:18px; }")
        self._drag=None
        self.header.mousePressEvent=self._hp; self.header.mouseMoveEvent=self._hm
        self.worker=Worker(); self.worker.reply.connect(self.on_reply)

    def _hp(self,e):
        if e.button()==Qt.LeftButton: self._drag=e.globalPosition().toPoint()-self.frameGeometry().topLeft()
    def _hm(self,e):
        if self._drag is not None and e.buttons()&Qt.LeftButton: self.move(e.globalPosition().toPoint()-self._drag)

    def on_send(self):
        t=self.entry.text().strip()
        if not t: return
        self.chat.append(f"You: {t}")
        self.entry.clear()
        self.worker.send(t)

    def on_reply(self, text):
        self.chat.append(f"OpenCode: {text}")

if __name__=="__main__":
    app=QApplication(sys.argv); w=Widget(); w.show(); sys.exit(app.exec())
