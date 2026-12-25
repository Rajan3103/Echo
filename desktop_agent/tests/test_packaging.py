"""The installed app: where files go, first-run setup, start on login, the check and removing everything."""
import json
import re
import threading
import winreg
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("PySide6")
from agent import autostart, check, ollama, paths, removal  # noqa: E402
from agent.config import Settings  # noqa: E402
from agent.errors import AgentError  # noqa: E402
from agent.ui import settings as settings_module  # noqa: E402
from agent.ui import welcome  # noqa: E402
from tests.test_ui import app, until  # noqa: E402, F401

ROOT = Path(__file__).parent.parent
TEST_KEY = r"Software\EchoAutomaticTest"


# --- Files ---

def test_from_source_everything_stays_in_the_project():
    assert not paths.FROZEN and paths.HOME == ROOT and paths.apps_file() == ROOT / "apps.json"


def test_your_own_app_list_wins(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "YOUR_APPS", tmp_path / "apps.json")
    assert paths.apps_file() == paths.PROGRAM / "apps.json"
    (tmp_path / "apps.json").write_text("{}")
    assert paths.apps_file() == tmp_path / "apps.json"


def test_no_other_file_decides_where_data_goes():
    for file in (ROOT / "agent").rglob("*.py"):
        if file.name != "paths.py":
            assert "__file__" not in file.read_text(encoding="utf-8"), file


def test_app_and_installer_agree():
    installer = (ROOT / "installer" / "echo.iss").read_text(encoding="utf-8")
    assert installer.count(f'ValueName: "{paths.NAME}"; Flags: uninsdeletevalue') == 2
    assert "EchoDesktopAgentRunning" in installer and "EchoDesktopAgentRunning" in (ROOT / "main.py").read_text(encoding="utf-8")
    assert "PrivilegesRequired=lowest" in installer


# --- Start on login ---

@pytest.fixture
def startup(monkeypatch):
    """The real registry, in a key of its own."""
    monkeypatch.setattr(autostart, "_RUN", TEST_KEY + r"\Run")
    monkeypatch.setattr(autostart, "_APPROVED", TEST_KEY + r"\Approved")
    monkeypatch.setattr(autostart, "available", lambda: True)
    yield
    for key in (r"\Run", r"\Approved", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_KEY + key)
        except FileNotFoundError:
            pass


def test_start_on_login(startup):
    assert not autostart.enabled()
    autostart.set_enabled(True)
    assert autostart.enabled() and autostart._read(autostart._RUN).endswith('\\Echo.exe" --hidden')
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, autostart._APPROVED) as key:  # turned off in Task Manager
        winreg.SetValueEx(key, paths.NAME, 0, winreg.REG_BINARY, b"\x03" + bytes(11))
    assert not autostart.enabled()
    autostart.set_enabled(True)
    assert autostart.enabled()
    autostart.set_enabled(False)
    autostart.set_enabled(False)
    assert not autostart.enabled()


def test_settings_change_start_on_login(app, startup, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings_module, "ollama_models", lambda url: [])
    dialog = settings_module.SettingsDialog(Settings(), lambda *a: pytest.fail("no setting changed"),
                                            save=lambda c: pytest.fail("wrote .env"), environ={})
    dialog.autostart.setChecked(True)
    dialog.save()
    assert autostart.enabled()


# --- Removing everything ---

def test_removal_never_touches_a_source_folder():
    with pytest.raises(AgentError, match="installed app"):
        removal.remove_data()


def test_removal(monkeypatch, tmp_path):
    home = tmp_path / "home"
    done = []
    monkeypatch.setattr(paths, "FROZEN", True)
    for name, path in {"HOME": home, "DATA": home / "data", "LOGS": home / "logs", "MODELS": home / "models",
                       "ENV": home / ".env", "YOUR_APPS": home / "apps.json"}.items():
        monkeypatch.setattr(paths, name, path)
    monkeypatch.setattr(removal, "WindowsVault", lambda: SimpleNamespace(delete_all=lambda: done.append("vault")))
    monkeypatch.setattr(autostart, "set_enabled", done.append)
    removal.remove_data()  # nothing there yet
    for folder in ("data", "models/wake"):
        (home / folder).mkdir(parents=True)
        (home / folder / "x").write_text("x")
    (home / ".env").write_text("x")
    (home / "mine.txt").write_text("x")
    removal.remove_data()
    assert [p.name for p in home.iterdir()] == ["mine.txt"] and done == ["vault", False] * 2
    (home / "mine.txt").unlink()
    removal.remove_data()
    assert not home.exists()


# --- Ollama ---

def ollama_says(monkeypatch, *lines, status=200):
    def handler(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "b:1"}, {"name": "a:latest"}]})
        assert json.loads(request.content) == {"model": "m"}
        return httpx.Response(status, text="\n".join(json.dumps(line) for line in lines))
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(ollama, "httpx", SimpleNamespace(**{**vars(httpx), "get": client.get, "stream": client.stream}))


def test_ollama_models(monkeypatch):
    ollama_says(monkeypatch)
    found = ollama.models("http://localhost:11434/")
    assert found == ["a:latest", "b:1"] and ollama.has(found, "a") and not ollama.has(found, "b")


def test_ollama_that_does_not_answer(monkeypatch):
    def refuse(*args, **kwargs):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(ollama, "httpx", SimpleNamespace(**{**vars(httpx), "get": refuse}))
    assert ollama.models("http://x") is None


def test_ollama_download(monkeypatch):
    seen = []
    ollama_says(monkeypatch, {"status": "pulling x", "total": 2_000_000, "completed": 1_000_000}, {"status": "success"})
    ollama.pull("http://x", "m", seen.append, threading.Event())
    assert seen == ["m: 1 of 2 MB", "m: success"]


@pytest.mark.parametrize("lines, message", [
    ([{"error": "no such model"}], "no such model"), ([{"status": "pulling"}], "before m was complete"), ([], "before m")])
def test_ollama_download_problems(monkeypatch, lines, message):
    ollama_says(monkeypatch, *lines)
    with pytest.raises(AgentError, match=message):
        ollama.pull("http://x", "m", lambda t: None, threading.Event())


def test_ollama_download_can_be_cancelled(monkeypatch):
    ollama_says(monkeypatch, {"status": "success"})
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(AgentError, match="cancelled"):
        ollama.pull("http://x", "m", lambda t: None, cancel)


# --- First-run setup ---

class FakeTest:
    running = []

    def __init__(self, device, speaker, report):
        self.device, self.report = device, report

    def start(self, after=None):
        FakeTest.running.append(self.device)
        self.report(0.5, "I can hear you.")

    def stop(self):
        if self.device in FakeTest.running:
            FakeTest.running.remove(self.device)

    def wait(self, seconds=5):
        pass


@pytest.fixture
def wizard(app, monkeypatch, startup):  # noqa: F811
    FakeTest.running = []
    monkeypatch.setattr(welcome, "MicrophoneTest", FakeTest)
    monkeypatch.setattr(welcome, "audio_names", lambda kind: ["Headset"])
    state = SimpleNamespace(missing=True, models=None, saved=[])
    monkeypatch.setattr(welcome, "voice_download_needed", lambda settings: state.missing)
    monkeypatch.setattr(ollama, "models", lambda url: state.models)

    def make(settings=Settings()):
        made = welcome.SetupWizard(settings, save=lambda changes: state.saved.append(changes) or settings)
        made.state = state
        return made
    return make


def test_setup_from_start_to_end(wizard):
    w = wizard()
    assert not w.back.isEnabled()
    w.next.click()
    until(lambda: w.microphone_status.text() == "I can hear you.")
    assert w.level.value() == 50
    w.device.setCurrentText("Headset")
    assert FakeTest.running == ["Headset"]
    w.next.click()
    assert FakeTest.running == []  # the microphone is only on where you test it
    w.ai.setCurrentIndex(w.ai.findData("none"))
    w.next.click()
    w.permissions.boxes["open_app"].setCurrentText("Ask first")
    w.permissions.boxes["send_email"].setCurrentText("Off")
    w.autostart.setChecked(True)
    w.next.click()
    assert "only types" in w.summary.text() and "No AI" in w.summary.text() and not autostart.enabled()
    w.next.click()
    assert w.state.saved == [{"audio_input": "Headset", "ai_provider": "none", "ask_first_tools": "open_app",
                              "blocked_tools": "send_email"}]
    assert autostart.enabled() and w.result() == w.DialogCode.Accepted


def test_skipping_everything_still_finishes_the_setup(wizard):
    w = wizard()
    for _ in range(w.pages.count()):
        w.next.click()
    assert w.state.saved == [{}] and not autostart.enabled()


def test_closing_the_setup_saves_nothing(wizard):
    w = wizard()
    w.next.click()
    w.reject()
    assert w.state.saved == [] and FakeTest.running == []


def test_a_save_problem_keeps_the_setup_open(wizard):
    w = wizard()
    w._save = lambda changes: (_ for _ in ()).throw(AgentError("AI_PROVIDER=openai needs OPENAI_API_KEY"))
    for _ in range(w.pages.count()):
        w.next.click()
    assert "OPENAI_API_KEY" in w.error.text() and w.result() == 0


def test_downloads(wizard, monkeypatch):
    from agent.voice import setup
    w = wizard()
    go = threading.Event()

    def download(settings, report):
        assert go.wait(3)
        w.state.missing = False
    monkeypatch.setattr(setup, "download", download)
    w.next.click()
    w.next.click()
    until(lambda: "isn't running" in w.ai_status.text())
    assert not w.get_ollama.isHidden() and w.get_model.isHidden()
    w.get_voice.click()
    assert not w.next.isEnabled() and not w.back.isEnabled() and not w.stop_download.isHidden()
    go.set()
    until(lambda: w.next.isEnabled())
    assert "ready" in w.voice_status.text() and w.get_voice.isHidden()

    w.state.models = []
    w.look_again.click()
    until(lambda: not w.get_model.isHidden())
    monkeypatch.setattr(ollama, "pull", lambda *a: (_ for _ in ()).throw(AgentError("disk full")))
    w.get_model.click()
    until(lambda: w.download_status.text() == "disk full")
    monkeypatch.setattr(ollama, "pull", lambda url, model, report, cancel: setattr(w.state, "models", [model]))
    w.get_model.click()
    until(lambda: w.ai_status.text() == "Ollama is ready.")
    w._summarise()
    assert "Voice is ready" in w.summary.text() and "Ollama is ready" in w.summary.text()


@pytest.mark.parametrize("levels, blocked, expected", [
    ([0.0] * 5, False, "Say something..."), ([0.5] * 5, False, "I can hear you."), ([0.0] * 5, True, "!This microphone")])
def test_microphone_test(monkeypatch, levels, blocked, expected):
    from agent.voice import audio
    seen, left = [], list(levels)
    test = welcome.MicrophoneTest("", None, lambda level, text: seen.append(text))

    class Fake:
        level = 0.0

        def __init__(self, device):
            self.blocked = blocked

        def read(self):
            self.level = left.pop(0)
            if not left:
                test.stop()

        def close(self):
            seen.append("closed")
    monkeypatch.setattr(audio, "Microphone", Fake)
    test.start()
    test.wait()
    assert seen[-2].startswith(expected) and seen[-1] == "closed"


def test_microphone_test_without_a_microphone(monkeypatch):
    from agent.voice import audio

    def missing(device):
        raise audio.AudioError("No microphone was found.")
    monkeypatch.setattr(audio, "Microphone", missing)
    seen = []
    test = welcome.MicrophoneTest("", None, lambda level, text: seen.append(text))
    test.start()
    test.wait()
    assert seen == ["!No microphone was found."]


# --- The check ---

def test_check(monkeypatch, services):
    connections = SimpleNamespace(connected=lambda name: name == "gmail")
    monkeypatch.setattr(check, "_parts", lambda: [(check.OK, "parts")])
    monkeypatch.setattr(check, "_windows", lambda: [])
    monkeypatch.setattr(check, "_voice", lambda settings: [(check.MISSING, "Voice files missing")])
    monkeypatch.setattr(ollama, "models", lambda url: None)
    shown = []
    assert check.run(services, connections, shown.append) == 0  # optional things don't count as broken
    text = "\n".join(shown)
    assert "[ok] Gmail: connected" in text and "[--] Spotify: not set up" in text and "Ollama doesn't answer" in text

    def crash(settings):
        raise RuntimeError("bad file")
    monkeypatch.setattr(check, "_voice", crash)
    assert check.run(services, connections, shown.append) == 1 and "[!!] Voice: RuntimeError: bad file" in shown


# --- The documentation ---

def test_readme_lists_every_tool_and_option():
    from agent.registry import TOOLS
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert not [name for name in TOOLS if f"`{name}`" not in readme]
    options = re.findall(r'add_argument\("(--[\w-]+)"(?!.*SUPPRESS)', (ROOT / "main.py").read_text(encoding="utf-8"))
    assert not [option for option in options if option not in readme]
