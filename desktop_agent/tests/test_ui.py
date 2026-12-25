"""The window and the session behind it. Nothing is shown on screen, and no microphone or model is used."""
import ast
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from agent import settings_file, windows
from agent.assembly import configure
from agent.brain import Brain
from agent.config import Settings
from agent.errors import AgentError
from agent.gate import Risk
from agent.models import ModelError
from agent.registry import TOOLS
from agent.ui import orb, personal, session as session_module, settings as settings_module
from agent.ui.inbox import Inbox
from agent.ui.session import STATES, Event, Session
from agent.ui.settings import SettingsDialog
from agent.ui.window import EchoWindow
from tests.fakes import FakeModel, say, use


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def until(condition, seconds=3):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        if QApplication.instance():
            QApplication.processEvents()
        time.sleep(0.005)


class FakeAssistant:
    """Waits for typed lines like the real one."""
    wake = SimpleNamespace(phrase="hey jarvis")

    def __init__(self, on_typed, keyboard, notify):
        self.mic = SimpleNamespace(muted=False)
        self.on_typed, self.keyboard, self.notify = on_typed, keyboard, notify
        self.confirm = keyboard.wait
        self.fail = None

    def level(self):
        return 0.5

    def run(self):
        self.notify("state", "idle")
        while True:
            if self.fail:
                raise self.fail
            line = self.keyboard.poll()
            if line is not None and not self.on_typed(line):
                return
            time.sleep(0.005)


@pytest.fixture
def start(agent, monkeypatch):
    sessions = []

    def _start(*script, voice=True, settings=None):
        events, opened = [], []
        model = FakeModel(*script)
        monkeypatch.setattr(session_module, "create_brain", lambda a, s: Brain(a, model) if script else None)

        @contextmanager
        def open_voice(agent, settings, respond, on_typed, keyboard, notify, warn):
            opened.append(settings)
            if not voice:
                raise AgentError("No microphone was found.")
            yield FakeAssistant(on_typed, keyboard, notify)
        session = Session(agent, settings or Settings(), events.append, open_voice=open_voice,
                          download_voice=lambda s: opened.append("download"))
        session.events, session.opened = events, opened
        session.said = lambda kind: [e.text for e in events if e.kind == kind]
        session.state = lambda: [(e.text, e.data) for e in events if e.kind == "state"][-1]
        sessions.append(session)
        session.start()
        until(lambda: any(e.kind == "state" and e.data != "Starting" for e in events))
        return session
    yield _start
    for session in sessions:
        session.close()
        assert not session._thread.is_alive()


def confirmation(session):
    until(lambda: session.said("confirm"))
    return [e.data[0] for e in session.events if e.kind == "confirm"][-1]


# --- Requests ---

def test_typed_request_shows_transcript_action_and_state(start, fake_os):
    session = start(use(("open_app", {"app": "notepad"})), say("Notepad is opening."))
    assert session.state() == ("idle", 'Say "Hey Jarvis"')
    session.submit("open notepad")
    until(lambda: session.said("echo") and session.state()[0] == "idle")
    assert session.said("you") == ["open notepad"] and session.said("echo") == ["Notepad is opening."]
    assert session.said("action")[0].startswith("[ok]")
    assert "Open app: notepad" in session.said("current") and session.said("current")[-1] == ""
    assert "thinking" in session.said("state")


def test_private_text_is_not_shown_as_the_current_action(start):
    session = start()
    session.submit("copy my secret plan")
    until(lambda: session.said("echo"))
    assert "Write clipboard" in session.said("current") and not any("secret" in t for t in session.said("current"))


def test_unavailable_ai_shows_the_error_state_until_it_works(start):
    session = start(ModelError("I can't reach Ollama."), say("Hello."))
    session.submit("hi")
    until(lambda: session.state() == ("error", "The AI isn't available"))
    session.submit("hi")
    until(lambda: session.state()[0] == "idle")


def test_without_a_microphone_typing_still_works(start, fake_os):
    session = start(voice=False)
    assert session.state() == ("error", "Voice is off") and "No microphone" in session.said("notice")[0]
    session.submit("volume 40")
    until(lambda: session.said("echo"))
    fake_os.set_volume.assert_called_once()
    session.retry()
    until(lambda: len(session.opened) == 2)


def test_microphone_unplugged_later(start):
    session = start()
    session._assistant.fail = AgentError("Unplugged?")
    until(lambda: session.state()[0] == "error")
    assert session.status()["voice_problem"] and not session.status()["voice"]


# --- Confirmation ---

@pytest.mark.parametrize("voice", [True, False])
@pytest.mark.parametrize("answer, runs", [("yes", 1), ("no", 0), ("yes but later", 0)])
def test_confirmation_from_the_window(start, fake_os, answer, runs, voice):
    session = start(voice=voice)
    session.submit("shutdown")
    session.answer(confirmation(session), answer)
    until(lambda: session.said("echo"))
    assert fake_os.shutdown.call_count == runs, session.said("echo")
    assert "Shut this computer down in 30 seconds" in session.said("confirm")[0] and session.said("confirm_end")


def test_a_queued_yes_is_never_an_answer(start, fake_os):
    session = start()
    session.submit("shutdown")
    session.submit("yes")
    first = confirmation(session)
    time.sleep(0.1)
    fake_os.shutdown.assert_not_called()
    session.answer(first, "no")
    until(lambda: session.said("you") == ["shutdown", "yes"])
    fake_os.shutdown.assert_not_called()


def test_a_late_click_does_not_answer_the_next_confirmation():
    inbox = Inbox()
    first = inbox.open()
    inbox.close()
    inbox.answer(first, "yes")
    inbox.open()
    inbox.answer(first, "yes")
    assert inbox.poll() is None


# --- Stop, emergency stop and mute ---

def test_stop_ends_only_the_current_request(start, agent, fake_os):
    session = start()
    session.submit("shutdown")
    confirmation(session)
    session.stop()
    until(lambda: session.state()[0] == "idle")
    fake_os.shutdown.assert_not_called()
    assert not agent.stop.is_set()
    session.submit("volume 40")
    until(lambda: fake_os.set_volume.called)


def test_stop_interrupts_the_ai(start, agent):
    release = threading.Event()
    session = start(lambda messages: release.wait(3) and say("Too late."), say("Hello."))
    session.submit("tell me a story")
    until(lambda: session.state()[0] == "thinking" and session.brain.model.requests)
    session.stop()
    until(lambda: session.state()[0] == "idle", 1)
    release.set()
    assert "Stopped, as you asked." in session.said("echo")[0] and "/resume" not in session.said("echo")[0]


def test_stop_cancels_a_planned_shutdown(start, agent, fake_os):
    session = start()
    session.submit("shutdown in 10 minutes")
    session.answer(confirmation(session), "yes")
    until(lambda: fake_os.shutdown.called and session.state()[0] == "idle")
    session.stop()
    fake_os.cancel_shutdown.assert_called_once()
    assert not agent.stop.is_set()


@pytest.mark.parametrize("typed", [True, False])
def test_emergency_stop_lasts_until_resume(start, agent, fake_os, typed):
    session = start()
    session.emergency_stop()
    session.stop()  # must not lift it
    session.apply(Settings(voice_volume=0.5))  # nor may new settings
    until(lambda: len(session.opened) == 2 and session.said("state"))
    assert agent.stop.is_set() and session.state() == ("error", "Stopped. Press Resume")
    session.submit("volume 40")
    until(lambda: session.said("echo"))
    fake_os.set_volume.assert_not_called()
    session.submit("/resume") if typed else session.resume()
    until(lambda: session.state()[0] == "idle")
    assert not agent.stop.is_set() and not session.status()["stopped"]


def test_mute(start):
    session = start()
    session.set_muted(True)
    assert session._assistant.mic.muted and session.state() == ("idle", "Microphone muted")
    session.apply(Settings(voice_volume=0.5))
    until(lambda: len(session.opened) == 2 and session.status()["voice"])
    assert session._assistant.mic.muted  # still muted after a restart
    session.set_muted(False)
    assert not session._assistant.mic.muted


# --- Settings and permissions ---

def test_new_settings_are_applied(start, agent, fake_os):
    session = start()
    session.apply(Settings(blocked_tools="set_volume", dry_run=False), download=True)
    until(lambda: len(session.opened) == 3)
    assert session.opened[1] == "download"
    session.submit("volume 40")
    until(lambda: session.said("echo"))
    assert "turned off" in session.said("echo")[0]
    fake_os.set_volume.assert_not_called()


def test_closing_does_not_cancel_a_planned_shutdown(start, fake_os):
    session = start()
    session.submit("shutdown in 10 minutes")
    session.answer(confirmation(session), "yes")
    until(lambda: fake_os.shutdown.called and session.state()[0] == "idle")
    session.close()
    fake_os.cancel_shutdown.assert_not_called()


def test_permissions(agent, fake_os):
    configure(agent, Settings(ask_first_tools="set_volume, open_app", blocked_tools="lock_screen"))
    assert agent.execute("set_volume", {"level": 10}).declined
    assert not agent.execute("lock_screen").ok
    fake_os.lock.assert_not_called()
    assert "lock_screen" not in [s["function"]["name"] for s in agent.schemas()]
    with pytest.raises(AgentError, match="lock_scren"):
        configure(agent, Settings(blocked_tools="lock_scren"))


def test_openai_still_asks_before_reading_the_clipboard(agent):
    configure(agent, Settings(ai_provider="openai", openai_api_key="sk-x", ask_first_tools="read_clipboard"))
    assert all("OpenAI" in agent.also_confirm[name] for name in ("read_clipboard", "list_emails", "read_email"))


def test_saving_keeps_the_rest_of_the_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# my comment\nMAX_STEPS=5\nVOICE_VOLUME=0.7\n", encoding="utf-8")
    saved = settings_file.save({"voice_volume": "0.4", "openai_api_key": "sk-a#b 'c\" d", "audio_input": "Mic (Ü)"}, env, {})
    assert saved == Settings.load(env, {}) and saved.voice_volume == 0.4 and saved.max_steps == 5
    assert saved.openai_api_key.get_secret_value() == "sk-a#b 'c\" d" and saved.audio_input == "Mic (Ü)"
    assert env.read_text(encoding="utf-8").startswith("# my comment")
    assert [p.name for p in tmp_path.iterdir()] == [".env"]


@pytest.mark.parametrize("changes", [
    {"voice_volume": "7"}, {"ai_provider": "openai"}, {"openai_model": "x\nDRY_RUN=false"}, {"openai_model": "${PATH}"}])
def test_bad_settings_leave_the_file_alone(tmp_path, changes):
    env = tmp_path / ".env"
    env.write_text("MAX_STEPS=5\n", encoding="utf-8")
    with pytest.raises(AgentError):
        settings_file.save(changes, env, {})
    assert env.read_text(encoding="utf-8") == "MAX_STEPS=5\n" and [p.name for p in tmp_path.iterdir()] == [".env"]


@pytest.fixture
def dialog(app, monkeypatch):
    monkeypatch.setattr(settings_module, "audio_names", lambda kind: ["Headset"])
    monkeypatch.setattr(settings_module, "windows_voices", lambda: ["Microsoft Zira"])
    monkeypatch.setattr(settings_module, "ollama_models", lambda url: ["llama3:8b"])
    monkeypatch.setattr(settings_module, "voice_download_needed", lambda settings: False)

    def _dialog(settings=Settings(), environ={}, save=None):
        result = []
        d = SettingsDialog(settings, lambda *args: result.append(args), save=save or (lambda c: c), environ=environ)
        d.result_list = result
        return d
    return _dialog


def test_unchanged_settings_write_nothing(dialog):
    d = dialog(Settings(ask_first_tools="open_app", audio_input="gone"), save=lambda c: pytest.fail("wrote"))
    assert d.changes() == {}
    d.save()


def test_changed_settings(dialog):
    d = dialog()
    d._fields["audio_input"][0].setCurrentText("Headset")
    d.ollama_model.setCurrentText("mistral")
    d.key.setText("sk-new")
    d.permissions["open_app"].setCurrentText("Ask first")
    d.permissions["shutdown_computer"].setCurrentText("Off")
    until(lambda: d.ollama_model.findText("llama3:8b") >= 0)  # found in the background
    expected = {"audio_input": "Headset", "ollama_model": "mistral", "openai_api_key": "sk-new",
                "ask_first_tools": "open_app", "blocked_tools": "shutdown_computer"}
    assert d.changes() == expected
    d.save()
    assert d.result_list == [(expected, False)]


def test_risky_tools_cannot_be_set_to_allow(dialog):
    d = dialog()
    for name, tool in TOOLS.items():
        options = [d.permissions[name].itemText(i) for i in range(d.permissions[name].count())]
        assert ("Allow" in options) == (tool.risk is Risk.LOW), name


def test_the_saved_key_is_never_shown(dialog):
    d = dialog(Settings(openai_api_key="sk-old"))
    assert d.key.text() == "" and "sk-old" not in d.key.placeholderText() and d.key.echoMode() == d.key.EchoMode.Password


def test_environment_variables_lock_their_field(dialog):
    d = dialog(environ={"TTS_ENGINE": "piper"})
    assert not d._fields["tts_engine"][0].isEnabled()


def test_a_save_problem_is_shown(dialog):
    def save(changes):
        raise AgentError("disk full")
    d = dialog(save=save)
    d.key.setText("x")
    d.save()
    assert d._error.text() == "disk full" and d.result_list == []


# --- The window ---

@pytest.fixture
def window(app):
    status = {"voice": True, "voice_problem": "", "muted": False, "stopped": False, "dry_run": False}
    calls = []
    fake = SimpleNamespace(muted=False, level=lambda: 0.3, status=lambda: status, answers=calls,
                           answer=lambda *a: calls.append(("answer", *a)), submit=lambda t: calls.append(("submit", t)),
                           stop=lambda: calls.append("stop"), resume=lambda: calls.append("resume"), retry=lambda: None,
                           set_muted=lambda m: calls.append(("mute", m)))
    w = EchoWindow(fake)
    w.fake_status, w.calls = status, calls
    w.show()
    yield w
    w.hide()
    w.deleteLater()


def test_always_on_top_and_never_takes_the_focus(window):
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


@pytest.mark.parametrize("state", STATES)
def test_every_state_can_be_drawn(window, state):
    window.handle(Event("state", state, "Label"))
    window.orb.advance(0.1)
    assert window.state_label.text() == "Label" and window.orb.state == state
    image = window.orb.grab().toImage()
    core = image.pixelColor(image.width() // 2, image.height() // 2)
    assert core.alpha() > 100 and not orb.tray_icon(state).isNull()


def test_transcript_is_plain_text(window):
    window.handle(Event("you", "<b>hi</b><img src='http://x/y.png'>"))
    window.handle(Event("echo", "Hello."))
    assert window.transcript.toPlainText() == "You  <b>hi</b><img src='http://x/y.png'>\nEcho  Hello."


def test_confirm_click(window):
    window.input.setText("half a requ")
    window.toggle_compact()
    window.handle(Event("confirm", "Shut down.", (7, 15)))
    assert window.card.isVisible() and window.card._action.toPlainText() == "Shut down."
    QTest.mouseClick(window.card.confirm, Qt.MouseButton.LeftButton)  # too soon to be meant
    assert window.calls == []
    until(window.card.confirm.isEnabled)
    for key in (Qt.Key.Key_Return, Qt.Key.Key_Space):
        QTest.keyClick(window, key)
        QTest.keyClick(window.card, key)
    assert window.calls == []
    QTest.mouseClick(window.card.confirm, Qt.MouseButton.LeftButton)
    assert window.calls == [("answer", 7, "yes")]
    window.handle(Event("confirm_end"))
    assert not window.card.isVisible() and window.input.text() == "half a requ"


def test_typing_and_cancel_during_a_confirmation(window):
    window.handle(Event("confirm", "Shut down.", (7, 15)))
    window.input.setText("yes")
    QTest.keyClick(window.input, Qt.Key.Key_Return)
    QTest.mouseClick(window.card.cancel, Qt.MouseButton.LeftButton)
    window.close()  # hiding the question means no
    assert window.calls == [("answer", 7, "yes"), ("answer", 7, "no"), ("answer", 7, "no")]
    window.handle(Event("confirm_end"))
    window.input.setText("hello")
    QTest.keyClick(window.input, Qt.Key.Key_Return)
    assert window.calls[-1] == ("submit", "hello")


def test_long_actions_fit_above_the_buttons(window):
    window.handle(Event("confirm", "x " * 4000, (1, 15)))
    QApplication.processEvents()
    card = window.card
    assert card._action.geometry().bottom() < card.confirm.geometry().top()
    assert card._action.verticalScrollBar().maximum() > 0


def test_mute_stop_and_resume_buttons(window):
    QTest.mouseClick(window.mute, Qt.MouseButton.LeftButton)
    QTest.mouseClick(window.stop, Qt.MouseButton.LeftButton)
    window.fake_status.update(stopped=True)
    window.handle(Event("status"))
    assert window.resume.isVisible() and not window.stop.isVisible()
    QTest.mouseClick(window.resume, Qt.MouseButton.LeftButton)
    assert window.calls == [("mute", True), "stop", "resume"]


def test_closing_only_hides(window):
    hidden = []
    window.hidden_by_user.connect(lambda: hidden.append(True))
    window.close()
    assert not window.isVisible() and hidden and not window.orb._timer.isActive()


def test_click_on_the_orb_makes_it_small_and_back(window):
    corner = window.geometry().bottomRight()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.orb.geometry().center())
    assert window.width() == 150 and window.geometry().bottomRight() == corner and not window._body.isVisible()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(75, 75))
    assert window._body.isVisible()


# --- Safety ---

def test_no_local_server():
    """The only listener is the sign-in one: on 127.0.0.1, with a token, and gone afterwards (see test_online.py)."""
    folder = Path(windows.__file__).parent
    for file in [*folder.rglob("*.py"), folder.parent / "main.py"]:
        if file.name == "oauth.py":
            text = file.read_text(encoding="utf-8")
            assert text.count(" _Server(") == 2 and '_Server(("127.0.0.1", 0)' in text
            continue
        tree = ast.parse(file.read_text(encoding="utf-8"))
        modules = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        modules |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {m.split(".")[0] for m in modules} & {"socket", "socketserver", "http", "asyncio", "websockets",
                                                        "fastapi", "flask", "uvicorn", "aiohttp"}, file
        assert not {"PySide6.QtNetwork", "PySide6.QtWebSockets"} & modules, file


def test_tools_cannot_see_or_type_into_echos_own_window(monkeypatch):
    monkeypatch.setattr(windows.win32gui, "GetForegroundWindow", lambda: 5)
    monkeypatch.setattr(windows.win32process, "GetWindowThreadProcessId", lambda handle: (1, os.getpid()))
    assert windows.WindowsOS.foreground_window(windows.WindowsOS.__new__(windows.WindowsOS)) is None


# --- Memory, reminders and connections ---

def test_memory_tab(app, dialog, agent, monkeypatch):
    memory = agent.context.services.memory
    memory.add_fact("I like tea")
    memory.set_preference("units", "metric")
    memory.add_routine("work mode", ["mute"])
    deleted = []
    tab = personal.MemoryTab(memory, lambda: deleted.append(1))
    tab.reload()
    assert [tab.list.item(i).text() for i in range(3)] == ["Preference: units: metric", "Fact: I like tea", "Routine: work mode: mute"]
    tab.list.item(1).setSelected(True)
    QTest.mouseClick(tab.delete, Qt.MouseButton.LeftButton)
    assert memory.facts() == [] and tab.list.count() == 2 and deleted == [1]
    for answer, left in (("No", 2), ("Yes", 0)):
        monkeypatch.setattr(personal.QMessageBox, "question",
                            lambda *a, _answer=answer: getattr(personal.QMessageBox.StandardButton, _answer))
        QTest.mouseClick(tab.delete_all, Qt.MouseButton.LeftButton)
        assert len(memory.items()) == left == tab.list.count()
    assert "Nothing yet" in tab.message.text()


class FakeConnections:
    def __init__(self):
        self.on, self.apps, self.search = set(), [], SimpleNamespace(connect=lambda provider, key: self._search(provider, key))

    def _search(self, provider, key):
        if key != "good":
            raise AgentError("The key may be wrong.")
        self.on.add("web_search")

    def connected(self, name):
        return name in self.on

    def client_id(self, app):
        return ""

    def save_app(self, app, client_id, secret=""):
        if not client_id:
            raise AgentError("Enter the client ID first.")
        self.apps.append((app, client_id, secret))

    def connect(self, name, cancel):
        if not cancel.wait(0.05):
            self.on.add(name)

    def disconnect(self, name):
        self.on.discard(name)
        return "Removed."


def test_connections_tab(app):
    connections = FakeConnections()
    tab = personal.ConnectionsTab(connections)
    assert {label.text() for label in tab.status.values()} == {"Not set up"}
    tab.buttons["gmail"].click()
    assert "client ID first" in tab.message.text()
    tab.google_id.setText("id")
    tab.google_secret.setText("secret")
    tab.buttons["gmail"].click()
    assert not tab.buttons["spotify"].isEnabled()  # one sign-in at a time
    until(lambda: tab.status["gmail"].text() == "Connected")
    assert connections.apps == [("google", "id", "secret")] and tab.google_secret.text() == ""
    tab.search_key.setText("bad")
    tab.buttons["web_search"].click()
    until(lambda: "wrong" in tab.message.text())
    tab.buttons["gmail"].click()
    assert tab.status["gmail"].text() == "Not set up"


def test_reminders_reach_the_window_and_the_voice(start, agent):
    session = start()
    said = []
    session._assistant.announce = said.append
    agent.context.services.memory.add_reminder("stretch", datetime.now())
    until(lambda: session.said("reminder"))
    assert session.said("reminder") == ["Reminder: stretch."] == said


def test_a_reminder_shows_the_hidden_window(window):
    window.hide()
    window.handle(Event("reminder", "Reminder: stretch."))
    assert window.isVisible() and "stretch" in window.transcript.toPlainText()


def test_routine_by_name_in_the_window(start, agent, fake_os):
    agent.context.services.memory.add_routine("work mode", ["volume 20"])
    session = start(say("unused"))  # with an AI, which isn't needed for this
    session.submit("work mode")
    until(lambda: session.said("echo"))
    fake_os.set_volume.assert_called_once_with(20)
