"""The settings screen. It edits .env, so the console uses the same settings."""
import os
import threading
from typing import Any, Callable, Mapping, Optional

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QLabel, QLineEdit, QMessageBox, QScrollArea, QSizePolicy, QTabWidget, QVBoxLayout, QWidget)

from .. import autostart, ollama, paths, settings_file
from ..config import Settings
from ..errors import AgentError
from ..gate import Risk
from ..registry import TOOLS
from .personal import ConnectionsTab, MemoryTab
from .theme import AMBER, MUTED, STYLE

_PIPER_VOICES = ("en_GB-alan-medium", "en_GB-alba-medium", "en_US-amy-medium", "en_US-lessac-medium", "en_US-ryan-medium")
_ALLOW, _ASK, _OFF = "Allow", "Ask first", "Off"


class Choice(QComboBox):
    """A drop-down with the arrow that style sheets take away."""

    def __init__(self, **options):
        super().__init__(**options)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event) -> None:
        event.ignore()  # scrolling past must not change a setting

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(MUTED), 1.5))
        x, y = self.width() - 16, self.height() / 2
        painter.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


def audio_names(kind: str) -> list[str]:
    try:
        from ..voice import audio
        return audio.device_names(kind)
    except Exception:  # no voice packages or no sound system
        return []


def windows_voices() -> list[str]:
    try:
        import win32com.client
        return [v.GetAttribute("Name") for v in win32com.client.Dispatch("SAPI.SpVoice").GetVoices()]
    except Exception:
        return []


def ollama_models(url: str) -> list[str]:
    return ollama.models(url) or []


def voice_download_needed(settings: Settings) -> bool:
    try:
        from ..voice import setup
        return bool(setup.missing(settings)) or (
            settings.tts_engine == "piper" and not setup.piper_path(settings.piper_voice).exists())
    except (ImportError, AgentError):
        return False


def permission_changes(choices: Mapping[str, str]) -> dict[str, str]:
    """Risky tools always ask, so only a stricter choice than the default is written down."""
    ask = sorted(n for n, choice in choices.items() if choice == _ASK and TOOLS[n].risk is Risk.LOW)
    return {"ask_first_tools": ",".join(ask),
            "blocked_tools": ",".join(sorted(n for n, choice in choices.items() if choice == _OFF))}


class PermissionList(QScrollArea):
    """One row per tool."""

    def __init__(self, settings: Settings, environ: Mapping[str, str] = os.environ):
        super().__init__(widgetResizable=True)
        self.boxes: dict[str, QComboBox] = {}
        rows = QWidget()
        form = QFormLayout(rows)
        form.setContentsMargins(0, 0, 8, 0)
        for tool in TOOLS.values():
            box = Choice()
            box.addItems([_ALLOW, _ASK, _OFF] if tool.risk is Risk.LOW else [_ASK, _OFF])
            if tool.name in settings.blocked_tools:
                box.setCurrentText(_OFF)
            elif tool.name in settings.ask_first_tools:
                box.setCurrentText(_ASK)
            box.setEnabled(not {"ASK_FIRST_TOOLS", "BLOCKED_TOOLS"} & set(environ))
            label = QLabel(tool.name.replace("_", " ").capitalize())
            label.setToolTip(tool.description)
            box.setAccessibleName(label.text())
            self.boxes[tool.name] = box
            form.addRow(label, box)
        self.setWidget(rows)
        self._before = {"ask_first_tools": ",".join(sorted(settings.ask_first_tools)),
                        "blocked_tools": ",".join(sorted(settings.blocked_tools))}

    def changes(self) -> dict[str, str]:
        now = permission_changes({name: box.currentText() for name, box in self.boxes.items()})
        return {name: value for name, value in now.items() if value != self._before[name]}


class SettingsDialog(QDialog):
    _found_models = Signal(list)

    def __init__(self, settings: Settings, on_saved: Callable[[Settings, bool], None], parent: Optional[QWidget] = None,
                 *, save: Callable[[Mapping[str, str]], Settings] = settings_file.save,
                 environ: Mapping[str, str] = os.environ, memory: Any = None, connections: Any = None,
                 on_deleted: Callable[[], None] = lambda: None):
        super().__init__(parent)
        self._settings, self._on_saved, self._save_file, self._environ = settings, on_saved, save, environ
        self._fields: dict[str, tuple[QWidget, Callable[[], str], str]] = {}  # setting -> widget, reader, value at start
        self.setWindowTitle("Echo settings")
        self.setStyleSheet(STYLE)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.resize(660, 620)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._microphone_tab(), "Microphone")
        self.tabs.addTab(self._voice_tab(), "Voice")
        self.tabs.addTab(self._ai_tab(), "AI model")
        self.tabs.addTab(self._permissions_tab(), "Permissions")
        if memory is not None:
            self.memory_tab = MemoryTab(memory, on_deleted)
            self.tabs.addTab(self.memory_tab, "Memory")
        if connections is not None:
            self.connections_tab = ConnectionsTab(connections)
            self.finished.connect(lambda _result: self.connections_tab.cancel())
            self.tabs.addTab(self.connections_tab, "Connections")
        self._error = QLabel(wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self._error.setStyleSheet(f"color: {AMBER};")
        self._error.hide()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addWidget(self._error)
        layout.addWidget(buttons)
        self._found_models.connect(self._show_models)
        self._search_models()

    # --- Building blocks ---

    def _form(self) -> tuple[QWidget, QFormLayout]:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(16, 16, 16, 16)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        return page, form

    @staticmethod
    def _hint(text: str) -> QLabel:
        label = QLabel(text, objectName="hint", wordWrap=True)
        label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        return label

    def _register(self, name: str, widget: QWidget, read: Callable[[], str]) -> QWidget:
        self._fields[name] = (widget, read, read())
        if name.upper() in self._environ:
            widget.setEnabled(False)
            widget.setToolTip(f"Set by the Windows environment variable {name.upper()}, which takes precedence")
        return widget

    def _choice(self, name: str, options: list[tuple[str, str]], editable: bool = False) -> QComboBox:
        box, value = Choice(editable=editable), str(getattr(self._settings, name) or "")
        if value not in (v for _, v in options):
            options = [*options, (value, value)]
        for label, option in options:
            box.addItem(label, option)
        box.setCurrentIndex(box.findData(value))

        def read() -> str:
            index = box.findText(box.currentText())
            return box.itemData(index) if index >= 0 else box.currentText().strip()
        return self._register(name, box, read)

    def _text(self, name: str) -> QLineEdit:
        line = QLineEdit(str(getattr(self._settings, name) or ""))
        return self._register(name, line, lambda: line.text().strip())

    def _number(self, name: str, low: float, high: float, step: float, suffix: str = "") -> QDoubleSpinBox:
        box = QDoubleSpinBox(minimum=low, maximum=high, singleStep=step, suffix=suffix, decimals=2 if step < 0.1 else 1,
                             buttonSymbols=QDoubleSpinBox.ButtonSymbols.NoButtons)
        box.setValue(getattr(self._settings, name))
        return self._register(name, box, lambda: f"{box.value():g}")

    def _check(self, name: str, text: str) -> QCheckBox:
        box = QCheckBox(text, checked=getattr(self._settings, name))
        return self._register(name, box, lambda: str(box.isChecked()).lower())

    # --- Tabs ---

    def _microphone_tab(self) -> QWidget:
        page, form = self._form()
        form.addRow("Microphone", self._choice("audio_input", [("Windows default", "")] + [
            (n, n) for n in audio_names("input")]))
        form.addRow("Wake word", self._choice("wake_word", [
            ("Hey Jarvis", "hey_jarvis"), ("Alexa", "alexa"), ("Hey Mycroft", "hey_mycroft")]))
        form.addRow("Wake threshold", self._number("wake_threshold", 0.1, 0.95, 0.05))
        form.addRow("", self._hint("Lower reacts more easily, higher has fewer false alarms."))
        form.addRow("Push to talk", self._text("push_to_talk_hotkey"))
        form.addRow("Pause that ends a request", self._number("silence_seconds", 0.3, 5, 0.1, " s"))
        form.addRow("Keep listening after an answer", self._number("follow_up_seconds", 0, 30, 1, " s"))
        form.addRow("", self._hint("0 turns follow-ups off. Audio is processed on this laptop and never saved."))
        return page

    def _voice_tab(self) -> QWidget:
        page, form = self._form()
        form.addRow("Engine", self._choice("tts_engine", [("Piper (more natural)", "piper"), ("Windows", "windows")]))
        form.addRow("Piper voice", self._choice("piper_voice", [(v, v) for v in _PIPER_VOICES], editable=True))
        form.addRow("Windows voice", self._choice("windows_voice", [("Windows default", "")] + [
            (v, v) for v in windows_voices()]))
        form.addRow("Speaker", self._choice("audio_output", [("Windows default", "")] + [
            (n, n) for n in audio_names("output")]))
        form.addRow("Volume", self._number("voice_volume", 0.05, 1, 0.05))
        form.addRow("", self._hint("A quieter voice makes it easier to interrupt Echo."))
        form.addRow("", self._check("voice_chime", "Play a tone when Echo starts listening"))
        return page

    def _ai_tab(self) -> QWidget:
        page, form = self._form()
        form.addRow("AI", self._choice("ai_provider", [
            ("Ollama (free, on this laptop)", "ollama"), ("OpenAI (paid, online)", "openai"),
            ("None, direct commands only", "none")]))
        self.ollama_model = self._choice("ollama_model", [], editable=True)
        form.addRow("Ollama model", self.ollama_model)
        form.addRow("Ollama address", self._text("ollama_url"))
        self._ollama_hint = self._hint("Looking for Ollama...")
        form.addRow("", self._ollama_hint)
        form.addRow("OpenAI model", self._text("openai_model"))
        self.key = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Saved. Type a new one to replace it" if self._settings.openai_api_key else "sk-...")
        self._register("openai_api_key", self.key, lambda: self.key.text().strip())
        form.addRow("OpenAI API key", self.key)
        form.addRow("", self._hint("With OpenAI, your requests and the tool results, such as window titles and file names, "
                                   f"are sent to OpenAI. The key is stored unencrypted in {paths.ENV}."))
        return page

    def _permissions_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(self._check("dry_run", "Dry run: only show what would happen"))
        self.autostart = QCheckBox("Start Echo when I sign in to Windows", enabled=autostart.available(),
                                   checked=autostart.available() and autostart.enabled())
        if not autostart.available():
            self.autostart.setToolTip("Only in the installed app")
        layout.addWidget(self.autostart)
        layout.addWidget(self._hint("Tools without 'Allow' always need your confirmation, such as sending email, deleting, typing and "
                                    "shutdown. They can only be turned off."))
        self.permission_list = PermissionList(self._settings, self._environ)
        self.permissions = self.permission_list.boxes
        layout.addWidget(self.permission_list)
        return page

    # --- Ollama's models, looked up in the background ---

    def _search_models(self) -> None:
        url = self._settings.ollama_url

        def search():
            models = ollama_models(url)
            try:
                self._found_models.emit(models)
            except RuntimeError:
                pass  # the dialog was closed
        threading.Thread(target=search, daemon=True).start()

    def _show_models(self, models: list[str]) -> None:
        typed = self.ollama_model.currentText()
        for model in models:
            if self.ollama_model.findText(model) < 0:
                self.ollama_model.addItem(model, model)
        self.ollama_model.setCurrentText(typed)
        self._ollama_hint.setText(f"Ollama is running with {len(models)} model(s)." if models else
                                  "Ollama isn't running, or has no models. Get one with: ollama pull qwen2.5:3b")

    # --- Saving ---

    def changes(self) -> dict[str, str]:
        changed: dict[str, Any] = {name: read() for name, (widget, read, before) in self._fields.items()
                                   if read() != before and widget.isEnabled()}
        return changed | self.permission_list.changes()

    def save(self) -> None:
        changes = self.changes()
        try:
            if autostart.available() and self.autostart.isChecked() != autostart.enabled():
                autostart.set_enabled(self.autostart.isChecked())
        except AgentError as e:
            self._error.setText(str(e))
            self._error.show()
            return
        if not changes:
            self.accept()
            return
        try:
            if hotkey := changes.get("push_to_talk_hotkey"):
                from ..emergency import parse_hotkey
                parse_hotkey(hotkey)
            settings = self._save_file(changes)
        except AgentError as e:
            self._error.setText(str(e))
            self._error.show()
            return
        download = voice_download_needed(settings) and QMessageBox.question(
            self, "Echo", "These settings need voice files that aren't on this laptop yet. Download them now?"
        ) == QMessageBox.StandardButton.Yes
        self._on_saved(settings, download)
        self.accept()
