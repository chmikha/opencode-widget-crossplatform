#!/usr/bin/env python3
"""OpenCode floating widget — cross-platform (PySide6)."""
import base64, json, os, subprocess, sys, tempfile, threading, time
import urllib.request, urllib.error
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel, QComboBox, QDialog, QCheckBox, QFileDialog,
    QListWidget, QScrollArea)
from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtGui import QKeySequence, QShortcut

DEFAULT_SERVER = "http://127.0.0.1:49374"
AGENTS = ["build", "plan", "general", "explore", "kolin", "raphael", "ultra"]
STATE = os.path.expanduser("~/.local/share/opencode/widget/state.json")
SERVICE = os.path.expanduser("~/.config/opencode/service.json")
CONFIG = os.path.expanduser("~/.config/opencode/opencode.json")


def capture(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout or ""
    except Exception:
        return ""


def server_url():
    env = os.environ.get("OPENCODE_SERVER")
    if env:
        return env.rstrip("/")
    out = capture(["opencode", "service", "status"])
    url = next((l.strip() for l in out.splitlines() if l.strip().startswith("http")), None)
    if not url:
        capture(["opencode", "service", "start"])
        time.sleep(2)
        out = capture(["opencode", "service", "status"])
        url = next((l.strip() for l in out.splitlines() if l.strip().startswith("http")), None)
    return (url or DEFAULT_SERVER).rstrip("/")


def load_password():
    try:
        with open(SERVICE) as f:
            return json.load(f).get("password", "")
    except Exception:
        return ""


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(d):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, "w") as f:
            json.dump(d, f)
    except Exception:
        pass


class Api:
    def __init__(self):
        self.base = server_url()
        self.pw = load_password()

    def _h(self):
        tok = base64.b64encode(f"opencode:{self.pw}".encode()).decode()
        return {"Authorization": "Basic " + tok}

    def get(self, path):
        try:
            req = urllib.request.Request(self.base + path, headers=self._h())
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or b"null")
        except Exception:
            return None

    def post(self, path, body):
        try:
            req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                headers={**self._h(), "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b"null")
        except Exception as e:
            return {"error": str(e)}


class Signals(QObject):
    reply = Signal(str)
    stt = Signal(str)
    stt_err = Signal(str)


class Widget(QWidget):
    def __init__(self):
        super().__init__()
        st = load_state()
        self.sid = st.get("sid") or ""
        self.model = st.get("model") or "default"
        self.agent = st.get("agent") or "build"
        self.cwd = st.get("dir") or os.path.expanduser("~")
        self.minimal = False
        self.stt_lang = st.get("stt_lang", "en-US")
        self.api = Api()
        self.sig = Signals()
        self.sig.reply.connect(self._append_ai)
        self.sig.stt.connect(self._insert_text)
        self.sig.stt_err.connect(lambda m: self.status(f"STT: {m}"))

        self.setWindowTitle("OpenCode")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(st.get("w", 430), st.get("h", 600))

        root = QVBoxLayout(self); root.setContentsMargins(12, 12, 12, 12); root.setSpacing(6)
        self.panel = QWidget(); self.panel.setObjectName("panel")
        lay = QVBoxLayout(self.panel); lay.setContentsMargins(8, 8, 8, 8); lay.setSpacing(6)
        root.addWidget(self.panel)

        head_row = QHBoxLayout()
        self.header = QLabel("⠿  ⚡ OpenCode")
        self.header.setStyleSheet("color:#4ade80;font-weight:bold;font-size:13px;padding:2px;")
        self.header.mousePressEvent = self._hp; self.header.mouseMoveEvent = self._hm
        head_row.addWidget(self.header, 1)
        self.settings_btn = QPushButton("⚙"); self.settings_btn.setFixedWidth(32)
        self.settings_btn.clicked.connect(self.open_settings)
        head_row.addWidget(self.settings_btn)
        self.header_w = QWidget(); self.header_w.setLayout(head_row)
        lay.addWidget(self.header_w)

        toolbar = QHBoxLayout()
        self.model_box = QComboBox(); self.model_box.currentTextChanged.connect(self._set_model)
        self.agent_box = QComboBox(); self.agent_box.addItems(AGENTS)
        self.agent_box.setCurrentText(self.agent); self.agent_box.currentTextChanged.connect(self._set_agent)
        toolbar.addWidget(self.model_box, 1); toolbar.addWidget(self.agent_box)
        self.dir_btn = QPushButton("📁"); self.dir_btn.clicked.connect(self._pick_dir)
        toolbar.addWidget(self.dir_btn)
        self.toolbar_w = QWidget(); self.toolbar_w.setLayout(toolbar)
        lay.addWidget(self.toolbar_w)

        self.chat = QTextEdit(); self.chat.setReadOnly(True)
        lay.addWidget(self.chat, 1)

        self.status_lbl = QLabel(""); self.status_lbl.setStyleSheet("color:#8b8f98;font-size:11px;")
        lay.addWidget(self.status_lbl)

        row = QHBoxLayout()
        self.entry = QLineEdit(); self.entry.setPlaceholderText("Message OpenCode… (Enter to send)")
        self.entry.returnPressed.connect(self.on_send)
        row.addWidget(self.entry, 1)
        self.mic = QPushButton("🎤"); self.mic.setFixedWidth(40); self.mic.clicked.connect(self.on_mic)
        row.addWidget(self.mic)
        self.row_w = QWidget(); self.row_w.setLayout(row)
        lay.addWidget(self.row_w)

        self._drag = None
        self._rec_proc = None
        self._recording = False
        self._load_models()
        self._style()
        self._wire_shortcuts()
        self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")

    # --- style ---
    def _style(self):
        self.setStyleSheet("""
        QWidget#panel { background: rgba(20,22,30,0.55); border:1px solid rgba(255,255,255,0.28); border-radius:18px; }
        QTextEdit { background: rgba(255,255,255,0.06); color:#e6e6e6; border:1px solid rgba(255,255,255,0.18); border-radius:12px; padding:8px; }
        QLineEdit { background: rgba(255,255,255,0.08); color:#fff; border:1px solid rgba(255,255,255,0.22); border-radius:10px; padding:7px 9px; }
        QPushButton { background: rgba(255,255,255,0.12); color:#e6e6e6; border:1px solid rgba(255,255,255,0.22); border-radius:10px; padding:4px 8px; }
        QPushButton:hover { background: rgba(255,255,255,0.20); }
        QComboBox { background: rgba(255,255,255,0.10); color:#e6e6e6; border:1px solid rgba(255,255,255,0.22); border-radius:10px; padding:2px 6px; }
        QLabel { color:#e6e6e6; }
        """)
        self.chat.setStyleSheet("background:rgba(255,255,255,0.06);color:#e6e6e6;border:1px solid rgba(255,255,255,0.18);border-radius:12px;padding:8px;")
        self.entry.setStyleSheet("background:rgba(255,255,255,0.08);color:#fff;border:1px solid rgba(255,255,255,0.22);border-radius:10px;padding:7px 9px;")

    def _wire_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+M"), self, self.on_mic)
        QShortcut(QKeySequence("Ctrl+0"), self, self.toggle_minimal)
        QShortcut(QKeySequence("Ctrl+N"), self, self.new_chat)
        QShortcut(QKeySequence("Ctrl+K"), self, lambda: self.chat.clear())

    # --- drag ---
    def _hp(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _hm(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    # --- models ---
    def _load_models(self):
        out = capture(["opencode", "models"])
        models = [l.strip() for l in out.splitlines() if l.strip()]
        self.model_box.clear(); self.model_box.addItem("default")
        if models:
            self.model_box.addItems(models)
        if self.model in models:
            self.model_box.setCurrentText(self.model)

    def _set_model(self, t):
        self.model = t or "default"; self._save(); self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")

    def _set_agent(self, t):
        self.agent = t or "build"; self._save(); self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Working directory", self.cwd)
        if d:
            self.cwd = d; self._save(); self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")

    # --- send / receive ---
    def on_send(self):
        text = self.entry.text().strip()
        if not text:
            return
        self.chat.append(f"You: {text}")
        self.entry.clear()
        self.status("Working…")
        threading.Thread(target=self._send, args=(text,), daemon=True).start()

    def _send(self, text):
        body = {"parts": [{"type": "text", "text": text}], "agent": self.agent, "model": self.model}
        res = self.api.post("/api/session/prompt", body)
        if isinstance(res, dict) and res.get("error"):
            self.sig.reply.emit(f"[error: {res['error']}]"); return
        reply = ""
        if isinstance(res, dict):
            for p in res.get("parts", []):
                if p.get("type") == "text":
                    reply += p.get("text", "")
            reply = reply or json.dumps(res)[:2000]
        else:
            reply = str(res)
        self.sig.reply.emit(reply)

    def _append_ai(self, text):
        self.chat.append(f"OpenCode: {text}")
        self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")
        self._speak(text)

    # --- voice ---
    def on_mic(self):
        if self._recording:
            self._stop_rec(); return
        self._recording = True; self.mic.setText("⏹"); self.status("Listening…")
        threading.Thread(target=self._record, daemon=True).start()

    def _stop_rec(self):
        if self._rec_proc:
            try: self._rec_proc.terminate()
            except Exception: pass
        self._rec_proc = None; self._recording = False
        self.mic.setText("🎤")

    def _record(self):
        fd, path = tempfile.mkstemp(suffix=".wav"); os.close(fd)
        try:
            proc = subprocess.Popen(["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._rec_proc = proc; proc.wait()
        except Exception as e:
            self.sig.stt_err.emit(str(e)); self._stop_rec(); return
        self._rec_proc = None; self._recording = False
        self.mic.setText("🎤"); self.status("Transcribing…")
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            with sr.AudioFile(path) as src:
                audio = r.record(src)
            text = r.recognize_google(audio, language=self.stt_lang)
            self.sig.stt.emit(text + " ")
        except Exception as e:
            self.sig.stt_err.emit(str(e))
        finally:
            try: os.remove(path)
            except Exception: pass

    def _insert_text(self, t):
        self.entry.setText(self.entry.text() + t); self.entry.setFocus()
        self.status(f"📁 {os.path.basename(self.cwd)} · {self.model} · {self.agent}")

    def _speak(self, text):
        if not text:
            return
        try:
            import edge_tts  # noqa
        except Exception:
            return
        def run():
            try:
                fd, path = tempfile.mkstemp(suffix=".mp3"); os.close(fd)
                subprocess.run(["edge-tts", "-t", text[:800], "--write-media", path, "--no-progress"],
                    capture_output=True, timeout=60)
                for player in (["gst-play-1.0", "-q", path], ["afplay", path], ["start", "", path]):
                    try:
                        subprocess.Popen(player); break
                    except Exception:
                        continue
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    # --- settings ---
    def open_settings(self):
        d = QDialog(self); d.setWindowTitle("Settings")
        inner = QWidget(); f = QFormLayout(inner)
        mcp = QCheckBox("Enable MCP servers")
        plugins = QCheckBox("Enable plugins")
        minimal = QCheckBox("Minimalist mode")
        mcp.toggled.connect(self._toggle_mcp); plugins.toggled.connect(self._toggle_plugins)
        minimal.toggled.connect(lambda on: self.set_minimal(on))
        for w in (mcp, plugins, minimal):
            f.addRow(w)
        lang = QComboBox()
        for code, label in [("en-US","English"),("fr-FR","French"),("ar-SA","Arabic")]:
            lang.addItem(label, code)
        idx = lang.findData(self.stt_lang)
        if idx >= 0: lang.setCurrentIndex(idx)
        lang.currentIndexChanged.connect(lambda i: setattr(self, "stt_lang", lang.itemData(i)) or self._save())
        f.addRow("Voice language", lang)
        sc = QScrollArea(); sc.setWidget(inner); sc.setWidgetResizable(True)
        sc.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollBar:vertical { background: rgba(255,255,255,0.10); width: 12px; border-radius: 6px; }"
                         "QScrollBar::handle:vertical { background: rgba(255,255,255,0.45); border-radius: 6px; min-height: 24px; }"
                         "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }")
        inner.setMinimumHeight(500)
        lay = QVBoxLayout(d); lay.addWidget(sc)
        d.resize(320, 400); d.exec()

    def _toggle_mcp(self, on):
        try:
            with open(CONFIG) as f: data = json.load(f)
            for _, c in (data.get("mcp") or {}).items():
                if isinstance(c, dict): c["enabled"] = bool(on)
            with open(CONFIG, "w") as f: json.dump(data, f, indent=2)
        except Exception: pass

    def _toggle_plugins(self, on):
        pdir = os.path.expanduser("~/.config/opencode/plugins")
        try:
            for n in os.listdir(pdir):
                p = os.path.join(pdir, n)
                if not os.path.isfile(p): continue
                if on and n.endswith(".disabled"): os.rename(p, p[:-9])
                elif not on and n.endswith(".js"): os.rename(p, p + ".disabled")
        except Exception: pass

    def set_minimal(self, on):
        self.minimal = bool(on)
        for w in (self.header_w, self.toolbar_w, self.chat, self.status_lbl):
            w.setVisible(not self.minimal)
        self.resize(300, 56) if self.minimal else self.resize(430, 600)

    def toggle_minimal(self):
        self.set_minimal(not self.minimal)

    def new_chat(self):
        self.chat.clear(); self.sid = ""

    # --- misc ---
    def status(self, t):
        self.status_lbl.setText(t)

    def _save(self):
        g = self.geometry()
        save_state({"sid": self.sid, "model": self.model, "agent": self.agent, "dir": self.cwd,
                    "w": g.width(), "h": g.height(), "x": g.x(), "y": g.y(), "stt_lang": self.stt_lang})


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Widget(); w.show(); sys.exit(app.exec())
