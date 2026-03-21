#!/usr/bin/env python3
"""
RaynOS AI Assistant
Ollama-powered assistant with screen-context hotkey (Super+A).
"""

import sys, os, json, subprocess, threading, base64
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTextEdit, QLineEdit, QScrollArea,
    QFrame, QComboBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation, QRect
from PyQt6.QtGui import QKeySequence, QShortcut, QPixmap, QFont
import urllib.request
import urllib.error
import json as jsonlib

MAGENTA     = "#C026D3"
MAGENTA_DIM = "#86198F"
MAGENTA_GLO = "#E879F9"
BLACK       = "#0A0A0A"
DARK        = "#111111"
CARD        = "#1A1A1A"
CARD2       = "#1E1E1E"
WHITE       = "#FFFFFF"
GREY        = "#888888"
GREY_DIM    = "#333333"

OLLAMA_URL  = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "mistral"
HISTORY_FILE = os.path.expanduser("~/.config/raynos/ai_history.json")

STYLE = f"""
QWidget {{ background: {DARK}; color: {WHITE}; font-family: 'Segoe UI','Ubuntu',sans-serif; }}
QLabel {{ color: {WHITE}; background: transparent; }}
QTextEdit {{
    background: {CARD}; color: {WHITE}; border: none;
    border-radius: 8px; padding: 10px; font-size: 14px; line-height: 1.6;
}}
QLineEdit {{
    background: {CARD}; color: {WHITE};
    border: 1px solid {GREY_DIM}; border-radius: 22px;
    padding: 12px 20px; font-size: 14px;
}}
QLineEdit:focus {{ border-color: {MAGENTA}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: {DARK}; width: 4px; border-radius: 2px;
}}
QScrollBar::handle:vertical {{
    background: {GREY_DIM}; border-radius: 2px;
}}
QComboBox {{
    background: {CARD}; color: {WHITE}; border: 1px solid {GREY_DIM};
    border-radius: 8px; padding: 6px 12px; font-size: 13px;
}}
QComboBox QAbstractItemView {{ background: {CARD2}; color: {WHITE}; }}
"""


class OllamaWorker(QThread):
    token_received = pyqtSignal(str)
    finished       = pyqtSignal()
    error          = pyqtSignal(str)

    def __init__(self, model: str, prompt: str, history: list):
        super().__init__()
        self.model   = model
        self.prompt  = prompt
        self.history = history

    def run(self):
        # Build full prompt with history
        full_prompt = ""
        for msg in self.history[-10:]:
            role = msg.get("role","user")
            content = msg.get("content","")
            if role == "user":
                full_prompt += f"User: {content}\n"
            else:
                full_prompt += f"Assistant: {content}\n"
        full_prompt += f"User: {self.prompt}\nAssistant:"

        payload = jsonlib.dumps({
            "model":  self.model,
            "prompt": full_prompt,
            "stream": True,
        }).encode()

        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                for line in resp:
                    if line:
                        data = jsonlib.loads(line.decode())
                        tok = data.get("response","")
                        if tok:
                            self.token_received.emit(tok)
                        if data.get("done"):
                            break
        except urllib.error.URLError:
            self.error.emit(
                "Cannot reach Ollama. Make sure Ollama is running:\n"
                "  ollama serve"
            )
        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()


class ScreenContextWorker(QThread):
    context_ready = pyqtSignal(str)

    def run(self):
        """Take screenshot, OCR it, return text."""
        try:
            # Take screenshot
            screenshot_path = "/tmp/raynos_screen_ctx.png"
            subprocess.run(
                ["scrot", "-z", screenshot_path],
                check=True, capture_output=True
            )
            # OCR with Tesseract
            result = subprocess.run(
                ["tesseract", screenshot_path, "stdout", "--psm", "3"],
                capture_output=True, text=True, timeout=15
            )
            text = result.stdout.strip()[:2000]  # Cap to 2000 chars
            if text:
                self.context_ready.emit(
                    f"[Screen content detected]\n{text}\n[End screen content]\n\n"
                )
            else:
                self.context_ready.emit("")
        except Exception:
            self.context_ready.emit("")


class MessageBubble(QWidget):
    def __init__(self, text: str, role: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)

        bubble = QLabel()
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        if role == "user":
            bubble.setText(text)
            bubble.setStyleSheet(f"""
                background: {MAGENTA_DIM}; color: white;
                border-radius: 16px 16px 4px 16px;
                padding: 10px 16px; font-size: 14px;
                max-width: 360px;
            """)
            layout.addStretch()
            layout.addWidget(bubble)
        else:
            bubble.setText(text)
            bubble.setStyleSheet(f"""
                background: {CARD}; color: {WHITE};
                border-radius: 16px 16px 16px 4px;
                padding: 10px 16px; font-size: 14px;
                max-width: 360px;
            """)
            layout.addWidget(bubble)
            layout.addStretch()


class AIAssistant(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RaynOS AI Assistant")
        self.setWindowFlags(
            Qt.WindowType.Tool |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.resize(420, 640)
        self._position_right()
        self.setStyleSheet(STYLE)
        self.history = self._load_history()
        self._current_assistant_bubble = None
        self._current_text = ""
        self._setup_ui()
        self._check_ollama()

    def _position_right(self):
        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - 440, screen.height() // 2 - 320)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        header = QWidget()
        header.setFixedHeight(52)
        header.setStyleSheet(f"background: {BLACK}; border-bottom: 1px solid {GREY_DIM};")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(16, 0, 16, 0)

        title = QLabel("✦  RaynOS AI")
        title.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 16px; font-weight: bold;")

        self.model_combo = QComboBox()
        self.model_combo.setFixedWidth(120)
        self._populate_models()

        close_btn = QPushButton("×")
        close_btn.setFixedSize(28, 28)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {GREY};
                border: none; font-size: 18px;
            }}
            QPushButton:hover {{ color: white; }}
        """)
        close_btn.clicked.connect(self.hide)

        h_layout.addWidget(title)
        h_layout.addStretch()
        h_layout.addWidget(self.model_combo)
        h_layout.addWidget(close_btn)
        root.addWidget(header)

        # Screen context bar
        ctx_bar = QWidget()
        ctx_bar.setFixedHeight(34)
        ctx_bar.setStyleSheet(f"background: {CARD}; border-bottom: 1px solid {GREY_DIM};")
        ctx_layout = QHBoxLayout(ctx_bar)
        ctx_layout.setContentsMargins(12, 0, 12, 0)

        ctx_label = QLabel("Screen context:")
        ctx_label.setStyleSheet(f"color: {GREY}; font-size: 12px;")

        self.ctx_btn = QPushButton("Capture (Super+A)")
        self.ctx_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {MAGENTA_GLO};
                border: none; font-size: 12px;
            }}
            QPushButton:hover {{ text-decoration: underline; }}
        """)
        self.ctx_btn.clicked.connect(self._capture_screen)

        self.ctx_status = QLabel("")
        self.ctx_status.setStyleSheet(f"color: {GREY}; font-size: 12px;")

        ctx_layout.addWidget(ctx_label)
        ctx_layout.addWidget(self.ctx_btn)
        ctx_layout.addWidget(self.ctx_status)
        ctx_layout.addStretch()
        root.addWidget(ctx_bar)

        # Chat area
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_container = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setSpacing(8)
        self.chat_layout.setContentsMargins(8, 12, 8, 12)
        self.chat_layout.addStretch()
        self.chat_scroll.setWidget(self.chat_container)
        root.addWidget(self.chat_scroll, 1)

        # Input row
        input_row = QWidget()
        input_row.setFixedHeight(64)
        input_row.setStyleSheet(f"background: {BLACK}; border-top: 1px solid {GREY_DIM};")
        i_layout = QHBoxLayout(input_row)
        i_layout.setContentsMargins(12, 10, 12, 10)
        i_layout.setSpacing(8)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask me anything...")
        self.input.returnPressed.connect(self._send)

        send_btn = QPushButton("→")
        send_btn.setFixedSize(40, 40)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white; border: none;
                border-radius: 20px; font-size: 16px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_GLO}; }}
        """)
        send_btn.clicked.connect(self._send)

        i_layout.addWidget(self.input)
        i_layout.addWidget(send_btn)
        root.addWidget(input_row)

        # Keyboard shortcut
        self._screen_ctx = ""

    def _populate_models(self):
        try:
            result = subprocess.run(
                ["ollama", "list"],
                capture_output=True, text=True, timeout=5
            )
            models = []
            for line in result.stdout.splitlines()[1:]:
                name = line.split()[0]
                if name:
                    models.append(name)
            if models:
                self.model_combo.addItems(models)
                return
        except Exception:
            pass
        self.model_combo.addItems([DEFAULT_MODEL, "llama3", "llama2", "phi3"])

    def _check_ollama(self):
        try:
            req = urllib.request.Request("http://localhost:11434/api/tags")
            urllib.request.urlopen(req, timeout=2)
        except Exception:
            self._add_system_message(
                "Ollama is not running. Start it with:\n\n"
                "  ollama serve\n\n"
                "Then pull a model:\n"
                "  ollama pull mistral"
            )

    def _add_system_message(self, text: str):
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"""
            color: {GREY}; font-size: 13px;
            background: {CARD}; border-radius: 10px;
            padding: 12px; margin: 4px;
        """)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, lbl)

    def _capture_screen(self):
        self.ctx_status.setText("Capturing...")
        self.worker_ctx = ScreenContextWorker()
        self.worker_ctx.context_ready.connect(self._on_ctx_ready)
        self.worker_ctx.start()

    def _on_ctx_ready(self, text: str):
        self._screen_ctx = text
        if text:
            self.ctx_status.setText("✓ Context ready")
            self.ctx_status.setStyleSheet(f"color: #22C55E; font-size: 12px;")
        else:
            self.ctx_status.setText("No text found")
            self.ctx_status.setStyleSheet(f"color: {GREY}; font-size: 12px;")

    def _send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()

        # Add user bubble
        self._add_bubble(text, "user")
        self.history.append({"role": "user", "content": text})

        # Compose prompt with optional screen context
        full_prompt = text
        if self._screen_ctx:
            full_prompt = f"{self._screen_ctx}{text}"
            self._screen_ctx = ""
            self.ctx_status.setText("")

        # Prepare assistant bubble
        self._current_text = ""
        self._current_assistant_bubble = QLabel("▌")
        self._current_assistant_bubble.setWordWrap(True)
        self._current_assistant_bubble.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._current_assistant_bubble.setStyleSheet(f"""
            background: {CARD}; color: {WHITE};
            border-radius: 16px 16px 16px 4px;
            padding: 10px 16px; font-size: 14px;
        """)
        wrapper = QWidget()
        wl = QHBoxLayout(wrapper)
        wl.setContentsMargins(8, 4, 8, 4)
        wl.addWidget(self._current_assistant_bubble)
        wl.addStretch()
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, wrapper)
        self._scroll_bottom()

        # Start streaming
        model = self.model_combo.currentText()
        self.worker = OllamaWorker(model, full_prompt, self.history)
        self.worker.token_received.connect(self._on_token)
        self.worker.finished.connect(self._on_done)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _add_bubble(self, text: str, role: str):
        bubble = MessageBubble(text, role)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)
        self._scroll_bottom()

    def _on_token(self, tok: str):
        self._current_text += tok
        if self._current_assistant_bubble:
            self._current_assistant_bubble.setText(self._current_text + "▌")
        self._scroll_bottom()

    def _on_done(self):
        if self._current_assistant_bubble:
            self._current_assistant_bubble.setText(self._current_text)
        self.history.append({"role": "assistant", "content": self._current_text})
        self._save_history()
        self._current_assistant_bubble = None
        self._current_text = ""

    def _on_error(self, msg: str):
        if self._current_assistant_bubble:
            self._current_assistant_bubble.setText(f"Error: {msg}")
            self._current_assistant_bubble.setStyleSheet(f"""
                background: #3B0000; color: #FCA5A5;
                border-radius: 16px; padding: 10px 16px; font-size: 13px;
            """)

    def _scroll_bottom(self):
        QTimer.singleShot(50, lambda: self.chat_scroll.verticalScrollBar().setValue(
            self.chat_scroll.verticalScrollBar().maximum()
        ))

    def _load_history(self) -> list:
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE) as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    def _save_history(self):
        os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump(self.history[-50:], f)  # Keep last 50 messages


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = AIAssistant()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
