"""The first-run setup: microphone test, downloads and permissions."""
import os
import shutil
import threading
from typing import Callable, Mapping, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import autostart, ollama, paths, settings_file
from ..config import Settings
from ..errors import AgentError
from .settings import Choice, PermissionList, audio_names, voice_download_needed
from .theme import AMBER, STYLE

VOICE_MB, MODEL_GB = 210, 1.9  # for the default choices
MICROPHONE_SETTINGS = "ms-settings:privacy-microphone"
_AI = (("Ollama: free, stays on this laptop", "ollama"), ("OpenAI: paid, your requests go to OpenAI", "openai"),
       ("None: direct commands only", "none"))


class MicrophoneTest:
    """Listens on its own thread and reports loudness and problems. Sound stays in memory and is dropped at the end."""
    HEARD = 0.08  # about quiet speech close to the laptop
    SECONDS = 3

    def __init__(self, device: str, speaker: Optional[str], report: Callable[[float, str], None]):
        self._device, self._speaker, self._report = device, speaker, report
        self._stop, self._record = threading.Event(), threading.Event()
        self._thread = threading.Thread(target=self._run, name="microphone test", daemon=True)

    def start(self, after: Optional["MicrophoneTest"] = None) -> None:
        self._after = after
        self._thread.start()

    def record(self) -> None:
        self._record.set()

    def stop(self) -> None:
        self._stop.set()

    def wait(self, seconds: float = 5) -> None:
        self._thread.join(seconds)

    def _run(self) -> None:
        if self._after:
            self._after.wait()
            self._after = None
        try:
            from ..voice import audio
            microphone = audio.Microphone(self._device or None)
        except Exception as e:
            self._report(0, f"!{e}")
            return
        loud, heard = 0, False
        try:
            while not self._stop.is_set():
                if self._record.is_set():
                    self._record.clear()
                    self._play_back(audio, microphone)
                microphone.read()
                loud = loud + 1 if microphone.level > self.HEARD else 0
                heard |= loud >= 3
                if microphone.blocked:
                    self._report(0, "!This microphone only delivers silence. Check its mute switch, and allow desktop apps "
                                    "to use the microphone in the Windows settings.")
                else:
                    self._report(microphone.level, "I can hear you." if heard else "Say something...")
        except Exception as e:
            self._report(0, f"!{e}")
        finally:
            microphone.close()

    def _play_back(self, audio, microphone) -> None:
        import numpy as np
        microphone.flush()
        frames = []
        while len(frames) * audio.FRAME_SECONDS < self.SECONDS and not self._stop.is_set():
            frames.append(microphone.read())
            self._report(microphone.level, "Recording. Say a sentence...")
        self._report(0, "Playing it back...")
        playback = audio.Playback([(np.concatenate(frames), audio.RATE)], audio.find_device(self._speaker, "output"))
        while playback.playing:
            if self._stop.wait(0.05):
                playback.stop()
        microphone.flush()  # don't hear ourselves
        if playback.error:
            raise AgentError(f"The speaker didn't work: {playback.error}")


def _label(text: str, name: str = "hint") -> QLabel:
    label = QLabel(text, objectName=name, wordWrap=True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def _button(text: str, clicked: Callable[[], object], name: str = "") -> QPushButton:
    button = QPushButton(text, objectName=name)
    button.setAutoDefault(False)
    button.clicked.connect(lambda _checked=False: clicked())
    return button


class SetupWizard(QDialog):
    _heard = Signal(object, float, str)
    _progress = Signal(str)
    _finished = Signal(str, str)  # what, problem
    _models = Signal(object)

    def __init__(self, settings: Settings, *, save: Callable[[Mapping[str, str]], Settings] = settings_file.save):
        super().__init__()
        self.settings, self._save = settings, save
        self._test: Optional[MicrophoneTest] = None
        self._cancel = threading.Event()
        self._busy = ""
        self._found: Optional[list[str]] = None
        self.setWindowTitle("Welcome to Echo")
        self.setStyleSheet(STYLE)
        self.resize(600, 600)
        self.pages = QStackedWidget()
        for title, build in (("Welcome to Echo", self._welcome), ("1. Microphone", self._microphone),
                             ("2. Voice files and AI", self._downloads), ("3. Permissions", self._permissions),
                             ("Ready", self._ready)):
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setSpacing(12)
            layout.addWidget(_label(title, "state"))
            build(layout)
            self.pages.addWidget(page)
        self.error = _label("")
        self.error.setStyleSheet(f"color: {AMBER};")
        row = QHBoxLayout()
        self.back = _button("Back", lambda: self._go(-1))
        self.next = _button("Next", lambda: self._go(1), "primary")
        row.addStretch()
        row.addWidget(self.back)
        row.addWidget(self.next)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.error)
        layout.addLayout(row)
        self._heard.connect(self._show_level)
        self._progress.connect(self.download_status.setText)
        self._finished.connect(self._download_ended)
        self._models.connect(self._show_models)
        self._ticker = QTimer(self, interval=500)
        self._ticker.timeout.connect(self._show_size)
        self.finished.connect(lambda _result: self._close())
        self._go(0)

    # --- Pages ---

    def _welcome(self, layout: QVBoxLayout) -> None:
        layout.addWidget(_label("Echo controls this laptop when you ask it to, by voice or by typing. This setup takes a few "
                                "minutes, plus downloads. You can skip any step and change everything later in the settings."))
        layout.addWidget(_label("Good to know:\n\n"
                                "•  Sound is processed on this laptop. It is never saved or sent.\n"
                                "•  Typing, sending email, deleting and shutdown always ask you first.\n"
                                f"•  {self.settings.emergency_stop_hotkey.title()} stops everything, in any app.\n"
                                "•  Closing the window only hides it. To quit, right-click the icon in the system tray."))
        layout.addStretch()

    def _microphone(self, layout: QVBoxLayout) -> None:
        self.device = Choice()
        self.device.setAccessibleName("Microphone")
        self.device.addItem("Windows default", "")
        for name in audio_names("input"):
            self.device.addItem(name, name)
        saved = self.settings.audio_input or ""
        if self.device.findData(saved) < 0:
            self.device.addItem(saved, saved)
        self.device.setCurrentIndex(self.device.findData(saved))
        self.device.currentIndexChanged.connect(lambda _index: self._listen())
        self.level = QProgressBar(maximum=100, textVisible=False)
        self.level.setAccessibleName("Loudness")
        self.microphone_status = _label("")
        self.record = _button("Record 3 seconds and play them back", lambda: self._test and self._test.record())
        layout.addWidget(_label("Choose your microphone and say something. The bar should move."))
        for widget in (self.device, self.level, self.microphone_status, self.record,
                       _button("Open the Windows microphone settings", lambda: os.startfile(MICROPHONE_SETTINGS))):
            layout.addWidget(widget)
        layout.addWidget(_label("No microphone? Click Next. Typing always works."))
        layout.addStretch()

    def _downloads(self, layout: QVBoxLayout) -> None:
        self.voice_status = _label("")
        self.get_voice = _button(f"Download voice files (about {VOICE_MB} MB)", self._download_voice)
        self.ai = Choice()
        self.ai.setAccessibleName("AI")
        for title, value in _AI:
            self.ai.addItem(title, value)
        self.ai.setCurrentIndex(self.ai.findData(self.settings.ai_provider))
        self.ai.currentIndexChanged.connect(lambda _index: self._show_downloads())
        self.ai_status = _label("")
        self.key = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Saved. Type a new one to replace it" if self.settings.openai_api_key else "API key: sk-...")
        self.get_ollama = _button("Open the Ollama download page", lambda: os.startfile(ollama.DOWNLOAD_PAGE))
        self.look_again = _button("Look again", self._find_models)
        self.get_model = _button(f"Download {self.settings.ollama_model} (about {MODEL_GB} GB)"
                                 if self.settings.ollama_model == Settings().ollama_model
                                 else f"Download {self.settings.ollama_model}", self._download_model)
        self.download_status = _label("")
        self.bar = QProgressBar(minimum=0, maximum=0, textVisible=False)
        self.stop_download = _button("Cancel download", self._cancel_download)
        for widget in (_label("Voice", "current"), self.voice_status, self.get_voice, _label("AI", "current"), self.ai,
                       self.ai_status, self.key, self.get_ollama, self.look_again, self.get_model):
            layout.addWidget(widget)
        layout.addStretch()
        for widget in (self.download_status, self.bar, self.stop_download):
            layout.addWidget(widget)

    def _permissions(self, layout: QVBoxLayout) -> None:
        self.autostart = QCheckBox("Start Echo when I sign in to Windows (hidden, in the system tray)")
        self.autostart.setEnabled(autostart.available())
        self.autostart.setChecked(autostart.available() and autostart.enabled())
        layout.addWidget(self.autostart)
        layout.addWidget(_label("What may Echo do? Tools without 'Allow' always ask you first. They can only be turned off."))
        self.permissions = PermissionList(self.settings)
        layout.addWidget(self.permissions, 1)

    def _ready(self, layout: QVBoxLayout) -> None:
        self.summary = _label("")
        layout.addWidget(self.summary)
        layout.addWidget(_label("Try:\n\n•  Open Notepad\n•  Set the volume to 30\n•  Remind me in 10 minutes to stretch\n"
                                "•  /help for all direct commands\n\nWeb search, Google Calendar, Gmail and Spotify need their own "
                                "setup: Settings > Connections."))
        layout.addStretch()

    # --- Moving around ---

    def _go(self, step: int) -> None:
        if step and self.pages.currentIndex() == self.pages.count() - 1 and step > 0:
            self._finish()
            return
        self.pages.setCurrentIndex(self.pages.currentIndex() + step)
        index = self.pages.currentIndex()
        self.error.setText("")
        if index == 1:
            self._listen()
        else:
            self._stop_listening()
        if index == 2:
            self._show_downloads()
            self._find_models()
        if index == self.pages.count() - 1:
            self._summarise()
        self.next.setText("Start Echo" if index == self.pages.count() - 1 else "Next")
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.back.setEnabled(self.pages.currentIndex() > 0 and not self._busy)
        self.next.setEnabled(not self._busy)

    def changes(self) -> dict[str, str]:
        wanted = {"audio_input": self.device.currentData(), "ai_provider": self.ai.currentData(), **self.permissions.changes()}
        if self.key.text().strip():
            wanted["openai_api_key"] = self.key.text().strip()
        now = {"audio_input": self.settings.audio_input or "", "ai_provider": self.settings.ai_provider}
        return {name: value for name, value in wanted.items() if value != now.get(name)}

    def _finish(self) -> None:
        try:
            self.settings = self._save(self.changes())  # also when nothing changed: it marks the setup as done
            if autostart.available() and self.autostart.isChecked() != autostart.enabled():
                autostart.set_enabled(self.autostart.isChecked())
        except AgentError as e:
            self.error.setText(str(e))
            return
        self.accept()

    def _summarise(self) -> None:
        voice = "Voice files are missing, so Echo only types for now." if voice_download_needed(self.settings) else \
            f'Voice is ready: say "{self.settings.wake_word.replace("_", " ").title()}", or hold {self.settings.push_to_talk_hotkey.title()}.'
        ai = {"none": "No AI: Echo only understands direct commands.", "openai": "AI: OpenAI."}.get(self.ai.currentData())
        if ai is None:
            ai = "AI: Ollama is ready." if self._has_model() else \
                "The AI isn't ready yet. Until Ollama and its model are there, start commands with /, such as /volume 30."
        self.summary.setText(f"{voice}\n{ai}")

    def _close(self) -> None:
        self._stop_listening()
        self._cancel.set()
        self._ticker.stop()
        if self._test:
            self._test.wait()  # Echo needs the microphone next

    # --- Microphone ---

    def _listen(self) -> None:
        old = self._test
        self._stop_listening()
        self.microphone_status.setText("Opening the microphone...")
        test = MicrophoneTest(self.device.currentData(), self.settings.audio_output,
                              lambda level, text: self._emit(self._heard, test, level, text))
        self._test = test
        test.start(after=old)

    def _stop_listening(self) -> None:
        if self._test:
            self._test.stop()

    @staticmethod
    def _emit(signal, *values) -> None:
        try:
            signal.emit(*values)
        except RuntimeError:
            pass  # the window is gone

    def _show_level(self, test: MicrophoneTest, level: float, text: str) -> None:
        if test is not self._test:
            return  # from the microphone chosen before
        self.level.setValue(round(level * 100))
        self.microphone_status.setText(text.removeprefix("!"))
        self.microphone_status.setStyleSheet(f"color: {AMBER};" if text.startswith("!") else "")
        self.record.setEnabled(not text.startswith("!"))

    # --- Downloads ---

    def _has_model(self) -> bool:
        return self._found is not None and ollama.has(self._found, self.settings.ollama_model)

    def _find_models(self) -> None:
        self.ai_status.setText("Looking for Ollama...")
        url = self.settings.ollama_url
        threading.Thread(target=lambda: self._emit(self._models, ollama.models(url)), daemon=True).start()

    def _show_models(self, found: Optional[list[str]]) -> None:
        self._found = found
        self._show_downloads()

    def _show_downloads(self) -> None:
        missing = voice_download_needed(self.settings)
        self.voice_status.setText("The wake word, speech recognition and Echo's voice. They run on this laptop."
                                  if missing else "The voice files are ready.")
        self.get_voice.setVisible(missing)
        provider, running, ready = self.ai.currentData(), self._found is not None, self._has_model()
        self.key.setVisible(provider == "openai")
        self.get_ollama.setVisible(provider == "ollama" and not running)
        self.look_again.setVisible(provider == "ollama" and not ready)
        self.get_model.setVisible(provider == "ollama" and running and not ready)
        self.ai_status.setText({
            "openai": f"Needs an API key from platform.openai.com. It is stored unencrypted in {paths.ENV}.",
            "none": "Echo understands fixed commands such as 'open chrome', but no free sentences.",
        }.get(provider) or ("Ollama is ready." if ready else "Ollama is running, but the AI model is missing." if running else
                            "Ollama isn't running. Install it, start it, then click 'Look again'."))
        for widget in (self.get_voice, self.get_model, self.ai):
            widget.setEnabled(not self._busy)
        for widget in (self.bar, self.stop_download):
            widget.setVisible(bool(self._busy))
        self._update_buttons()

    def _start(self, what: str, work: Callable[[], None]) -> None:
        self._busy = what
        self._cancel.clear()
        self.download_status.setText("Starting...")
        self._show_downloads()

        def run():
            problem = ""
            try:
                work()
            except Exception as e:
                problem = str(e) if isinstance(e, AgentError) else f"{type(e).__name__}: {e}"
            self._emit(self._finished, what, problem)
        threading.Thread(target=run, name=what, daemon=True).start()

    def _download_voice(self) -> None:
        free = shutil.disk_usage(paths.HOME.anchor).free
        if free < 1e9:
            self.download_status.setText(f"Only {free / 1e6:,.0f} MB are free on {paths.HOME.anchor} Free up 1 GB first.")
            return
        from ..voice import setup
        self._size_before = setup.downloaded_bytes()
        self._ticker.start()
        self._start("voice", lambda: setup.download(self.settings, lambda text: None))

    def _show_size(self) -> None:
        from ..voice import setup
        done = max(0, setup.downloaded_bytes() - self._size_before) / 1e6
        self.download_status.setText(f"{done:,.0f} of about {VOICE_MB} MB")

    def _download_model(self) -> None:
        self._start("model", lambda: ollama.pull(self.settings.ollama_url, self.settings.ollama_model,
                                                 lambda text: self._emit(self._progress, text), self._cancel))

    def _cancel_download(self) -> None:
        self._cancel.set()
        if self._busy == "voice":  # it can't be interrupted midway, so it ends by itself in the background
            self._download_ended("voice", "Cancelled. A file that has already started may still finish.")

    def _download_ended(self, what: str, problem: str) -> None:
        if self._busy != what:
            return
        self._busy = ""
        self._ticker.stop()
        self.download_status.setText(problem or "Done.")
        self._show_downloads()
        if what == "model":
            self._find_models()
