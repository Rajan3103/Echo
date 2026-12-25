"""Runs Echo on a background thread and reports to the window. Knows nothing about the window toolkit."""
import threading
import time
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Callable, Optional

from .. import text_mode
from ..assembly import configure, create_brain
from ..brain import Brain
from ..config import Settings
from ..errors import AgentError
from ..registry import Agent, ToolResult
from ..reminders import ReminderClock
from .inbox import Inbox

IDLE, LISTENING, THINKING, SPEAKING, ERROR = STATES = ("idle", "listening", "thinking", "speaking", "error")
_AI_SETTINGS = ("ai_provider", "ollama_url", "ollama_model", "ollama_context_tokens", "ollama_think", "openai_api_key",
                "openai_model", "max_steps", "model_timeout_seconds", "request_timeout_seconds", "history_turns")
_LABELS = {LISTENING: "Listening", THINKING: "Thinking", SPEAKING: "Speaking"}


@dataclass(frozen=True)
class Event:
    """kind is one of:

    state       text is one of STATES, data the words under the orb
    you, echo, action, notice, reminder   a line of the transcript
    current     what Echo is doing, or nothing
    confirm     text is the exact action, data (id, seconds)
    confirm_end
    status      something in Session.status() changed
    quit        you asked to leave
    """
    kind: str
    text: str = ""
    data: Any = None


def _open_voice(*args, **kwargs):
    from ..voice import audio, start
    time.sleep(0.3)  # the last sound may still be ending
    audio.refresh_devices()  # finds a microphone plugged in since the last try
    return start.open_voice(*args, **kwargs)


def _download_voice(settings: Settings) -> None:
    from ..voice import setup
    setup.download(settings)


def describe(tool: str, arguments: dict[str, Any]) -> str:
    """open_app {'app': 'chrome'} -> 'Open app: chrome'"""
    values = ", ".join(str(value) for value in arguments.values() if value is not None)
    return tool.replace("_", " ").capitalize() + (f": {values}" if values else "")


class Session:
    def __init__(self, agent: Agent, settings: Settings, emit: Callable[[Event], None], *, use_ai: bool = True,
                 dry_run: bool = False, open_voice: Callable[..., AbstractContextManager] = _open_voice,
                 download_voice: Callable[[Settings], None] = _download_voice):
        self.agent, self.settings, self._emit = agent, settings, emit
        self._use_ai, self._dry_run = use_ai, dry_run
        self._open_voice, self._download_voice = open_voice, download_voice
        self.inbox = Inbox()
        self.brain: Optional[Brain] = create_brain(agent, settings) if use_ai else None
        self.muted = False
        self._assistant: Any = None
        self._answer_channel = self.inbox.wait
        # Guards the four flags below, which the window, the hotkey and Echo's own thread all use
        self._lock = threading.RLock()
        self._busy = False
        self._stopping = False  # the Stop button: only ends the current request
        self._latched = False  # the emergency stop: lasts until resume()
        self._pending: Optional[tuple[Settings, bool]] = None
        self._problem = ""  # shown while idle
        self._voice_problem = ""
        self._leave = self.inbox.leaving
        self._closing = False
        self._thread = threading.Thread(target=self._main, name="echo", daemon=True)
        agent.ask = self._ask
        agent.on_action = self._on_action
        services = agent.context.services
        self._reminders = ReminderClock(services.memory, self._remind) if services else None

    # --- Called by the window, from any thread ---

    def start(self) -> None:
        self._thread.start()
        if self._reminders:
            self._reminders.start()

    def forget_conversation(self) -> None:
        """After something was deleted in the settings, it must not live on in the conversation."""
        if self.brain:
            self.brain.reset()

    def _remind(self, text: str) -> None:
        self._emit(Event("reminder", text))
        with self._lock:
            if self._assistant:
                self._assistant.announce(text)

    def submit(self, line: str) -> None:
        if line.strip():
            self.inbox.submit(line.strip())

    def answer(self, confirmation: int, text: str) -> None:
        self.inbox.answer(confirmation, text)

    def set_muted(self, muted: bool) -> None:
        """Turns the microphone off and on."""
        with self._lock:
            self.muted = muted
            if self._assistant:
                self._assistant.mic.muted = muted
            self._refresh()

    def stop(self) -> None:
        """Ends the current request, speech and waiting requests. Also cancels a shutdown Echo started."""
        with self._lock:
            self.inbox.forget_requests()
            self._stopping = True
            if self.brain and not self._latched:
                self.brain.stop_message = "Stopped, as you asked."
            self.agent.emergency_stop()
            if not self._busy:
                self._finish()

    def emergency_stop(self) -> None:
        """Like stop(), but nothing runs until resume()."""
        with self._lock:
            self.inbox.forget_requests()
            self._latched = True
            if self.brain:
                self.brain.stop_message = "Emergency stop. I won't do anything until you press Resume."
            self.agent.emergency_stop()
            self._refresh()

    def resume(self) -> None:
        with self._lock:
            self._latched = False
            self._stopping = False
            self.agent.resume()
            self._refresh()

    def apply(self, settings: Settings, download: bool = False) -> None:
        """Restarts Echo with new settings. The conversation goes on unless the AI changed."""
        with self._lock:
            self._pending = (settings, download)
            self._leave_now()

    def retry(self) -> None:
        self.apply(self._pending[0] if self._pending else self.settings)

    def close(self) -> None:
        with self._lock:
            self._closing = True
            if self._reminders:
                self._reminders.stop()
            self._leave_now()
        if self._thread.is_alive():
            self._thread.join(3)

    def _leave_now(self) -> None:
        # Unlike stop(), this leaves a planned shutdown alone
        self._leave.set()
        if self._busy:
            self._stopping = True
            self.agent.stop.set()

    def status(self) -> dict[str, Any]:
        return {"voice": self._assistant is not None, "voice_problem": self._voice_problem, "muted": self.muted,
                "stopped": self._latched, "dry_run": self.agent.dry_run}

    def level(self) -> float:
        assistant = self._assistant
        return assistant.level() if assistant else 0.0

    # --- State ---

    def _set_state(self, state: str, label: str = "") -> None:
        with self._lock:
            self._busy = True
            self._emit(Event("state", state, label or _LABELS[state]))

    def _finish(self) -> None:
        """Back to waiting. Only here does the Stop button wear off."""
        with self._lock:
            self._busy = False
            if not self.agent.stop.is_set():
                self._latched = False  # /resume was typed
            if self._stopping:
                self._stopping = False
                if not self._latched:
                    self.agent.resume()
            self._emit(Event("current"))
            self._refresh()

    def _refresh(self) -> None:
        self._emit(Event("status"))
        if self._latched:
            self._emit(Event("state", ERROR, "Stopped. Press Resume"))
        elif not self._busy:
            if self._problem or self._voice_problem:
                self._emit(Event("state", ERROR, self._problem or self._voice_problem))
            elif self._assistant and self.muted:
                self._emit(Event("state", IDLE, "Microphone muted"))
            elif self._assistant and self._assistant.wake:
                self._emit(Event("state", IDLE, f'Say "{self._assistant.wake.phrase.title()}"'))
            else:
                self._emit(Event("state", IDLE, "Type a request"))

    def _notify(self, kind: str, text: str) -> None:
        """From the voice assistant."""
        if kind == "state":
            self._finish() if text == IDLE else self._set_state(text)
        else:
            self._emit(Event(kind, text))

    def _notice(self, message: object) -> None:
        self._emit(Event("notice", str(message)))

    def _on_action(self, tool: str, arguments: dict[str, Any], result: Optional[ToolResult]) -> None:
        self._emit(Event("current", "" if result else describe(tool, arguments)))

    def _ask(self, action: str, seconds: float, stop: threading.Event) -> Optional[str]:
        """The confirmation channel. The gate decides what the answer means."""
        confirmation = self.inbox.open()
        self._emit(Event("confirm", action, (confirmation, seconds)))
        try:
            return self._answer_channel(action, seconds, stop)
        finally:
            self.inbox.close()
            self._emit(Event("confirm_end"))

    # --- Echo's thread ---

    def _main(self) -> None:
        while not self._closing:
            with self._lock:
                self._leave.clear()
                pending, self._pending = self._pending, None
            self._set_state(THINKING, "Starting")
            self._problem = self._voice_problem = ""
            if pending:
                self._configure(*pending)
            self._run_voice()
            if not self._leave.is_set():  # voice doesn't work, but typing still does
                self._finish()
                while self._typed(self.inbox.poll() or ""):
                    time.sleep(0.05)

    def _configure(self, settings: Settings, download: bool) -> None:
        try:
            configure(self.agent, settings, use_ai=self._use_ai, dry_run=self._dry_run)
        except AgentError as e:
            self._notice(e)
            return
        if self._use_ai and any(getattr(settings, name) != getattr(self.settings, name) for name in _AI_SETTINGS):
            # A new conversation: the old one may not be meant for the other AI provider
            self.brain = create_brain(self.agent, settings)
        self.settings = settings
        if download:
            self._set_state(THINKING, "Downloading voice")
            try:
                self._download_voice(settings)
            except (AgentError, ImportError) as e:
                self._notice(e)

    def _run_voice(self) -> None:
        try:
            with self._open_voice(self.agent, self.settings, self._respond, self._typed, self.inbox,
                                  notify=self._notify, warn=self._notice) as assistant:
                with self._lock:
                    assistant.mic.muted = self.muted
                    self._assistant = assistant
                self._answer_channel = self._by_voice
                assistant.run()
        except ImportError as e:
            self._notice(f"Voice needs more packages ({e.name}). Run: python -m pip install -r requirements-voice.txt")
        except Exception as e:
            reason = str(e) if isinstance(e, AgentError) else f"{type(e).__name__}: {e}"
            self._voice_problem = "Voice is off"
            self._notice(f"Voice is off: {reason} You can still type.")
        finally:
            self._answer_channel = self.inbox.wait
            with self._lock:
                self._assistant = None

    def _by_voice(self, action: str, seconds: float, stop: threading.Event) -> Optional[str]:
        return self._assistant.confirm(action, seconds, stop)

    def _typed(self, line: str) -> bool:
        """Handles one typed line. Returns False once Echo's thread should leave."""
        if self._leave.is_set():
            return False
        if not line:
            return True
        if line.lower() in ("exit", "quit", "/exit", "/quit"):
            self._emit(Event("quit"))
            return True
        self._emit(Event("you", line))
        self._set_state(THINKING)
        try:
            if self.brain and not line.startswith("/") and line.lower() != "help":
                self._respond(line)
            else:
                text_mode.handle_line(self.agent, self.brain, line, lambda text: self._emit(Event("echo", text)))
        except Exception as e:
            self._notice(f"That request failed: {type(e).__name__}: {e}")
        self._finish()
        return not self._leave.is_set()

    def _respond(self, text: str) -> str:
        """Answers a request in the transcript and returns what to say aloud."""
        if self._stopping:
            return ""
        self._set_state(THINKING)
        answer = text_mode.reply(self.agent, self.brain, text)
        for line in text_mode.action_lines(answer):
            self._emit(Event("action", line))
        self._emit(Event("echo", answer.text))
        self._problem = "The AI isn't available" if answer.failed else ""
        return "" if self._stopping else text_mode.spoken(answer)
