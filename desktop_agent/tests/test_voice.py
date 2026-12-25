"""The voice conversation with scripted sound. No microphone, speaker or model is used."""
import ast
import json
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

pytest.importorskip("sounddevice")

from agent import text_mode
from agent.action_log import ActionLog
from agent.brain import Brain
from agent.config import Settings
from agent.errors import AgentError
from agent.voice import audio, setup, start, tts
from agent.voice.assistant import VoiceAssistant
from agent.voice.audio import FRAME, AudioError
from agent.voice.listen import Recorder
from tests.fakes import FakeModel, say, use

QUIET, SPEECH, WAKE = 1, 1000, 7777


def frames(kind, count=1):
    return [np.full(FRAME, kind, dtype=np.int16) for _ in range(count)]


def utterance(seconds=0.8):
    """Speech followed by enough silence to end it."""
    return frames(SPEECH, round(seconds / 0.08)) + frames(QUIET, 12)


class FakeMic:
    name, blocked, muted, level = "fake", False, False, 0.0

    def __init__(self, *parts):
        self.frames = [f for part in parts for f in part]
        self.on_read = lambda: None

    def read(self):
        self.on_read()
        if not self.frames:
            raise AudioError("unplugged")  # ends the test
        return self.frames.pop(0)

    def flush(self):
        pass  # what is scripted comes later, so it isn't in the buffer yet

    def waiting_seconds(self):
        return 0.0


class FakeSpeaker:
    """Each answer plays for some checks of the loop."""

    def __init__(self, length=5):
        self.said, self.playbacks, self.length = [], [], length

    def speak(self, text):
        self.said.append(text)
        left = iter(range(self.length))

        class Playback:
            first_sound_at, error, stopped_early = 1.0, None, False
            playing = property(lambda self: next(left, None) is not None)

            def stop(self):
                self.stopped_early = next(left, None) is not None
        self.playbacks.append(Playback())
        return self.playbacks[-1]

    def chime(self):
        pass


class Keys:
    """Push-to-talk held for a number of checks."""
    hotkey = "ctrl+alt+v"

    def __init__(self, checks=0):
        self.checks = checks

    def held(self):
        self.checks -= 1
        return self.checks >= 0

    def pressed(self):
        return False


@pytest.fixture
def recorder():
    recorder = Recorder.__new__(Recorder)
    recorder._vad = SimpleNamespace(reset_states=lambda: None, predict=lambda f, frame_size: float(f[0] == SPEECH))
    recorder.silence_seconds = 0.8
    return recorder


@pytest.fixture
def make(agent, recorder):
    def _make(mic, heard=(), replies=(), **options):
        heard, replies = list(heard), list(replies)
        wake = SimpleNamespace(phrase="hey jarvis", reset=lambda: None, heard=lambda f, while_speaking=False: f[0] == WAKE)
        asked = []
        options.setdefault("speaker", FakeSpeaker())
        options.setdefault("wake", wake)
        options.setdefault("respond", lambda text: asked.append(text) or (replies.pop(0) if replies else "Very well."))
        voice = VoiceAssistant(agent, mic=mic, recorder=recorder,
                               transcriber=SimpleNamespace(transcribe=lambda samples: heard.pop(0)), **options)
        voice.asked = asked
        return voice
    return _make


def run(voice):
    with pytest.raises(AudioError, match="unplugged"):
        voice.run()


# --- Recording ---

def test_records_until_silence_and_keeps_the_first_sound(recorder):
    mic = FakeMic(frames(QUIET, 10), frames(SPEECH, 10), frames(QUIET, 30))
    recording = recorder.record(mic, 5)
    assert recording.speech_seconds == pytest.approx(0.8)
    assert list(recording.samples[::FRAME]) == [QUIET] * 4 + [SPEECH] * 10 + [QUIET] * 10  # 0.8 s of silence
    assert len(mic.frames) == 20


def test_a_pause_inside_a_sentence_does_not_end_it(recorder):
    mic = FakeMic(frames(SPEECH, 5), frames(QUIET, 6), frames(SPEECH, 5), frames(QUIET, 20))
    assert recorder.record(mic, 5).speech_seconds == pytest.approx(0.8)


def test_gives_up_when_nobody_speaks(recorder):
    mic = FakeMic(frames(QUIET, 100))
    assert recorder.record(mic, 2) is None
    assert len(mic.frames) == 75


def test_a_click_is_not_speech(recorder):
    assert recorder.record(FakeMic(frames(SPEECH, 1), frames(QUIET, 100)), 2) is None


def test_endless_sound_is_cut_off(recorder):
    assert len(recorder.record(FakeMic(frames(SPEECH, 1000)), 5).samples) / audio.RATE == pytest.approx(30, abs=0.1)


def test_push_to_talk_records_until_release(recorder):
    mic = FakeMic(frames(SPEECH, 3), frames(QUIET, 20), frames(SPEECH, 100))
    assert len(recorder.record(mic, 5, held=Keys(29).held).samples) == 30 * FRAME  # pauses don't matter


# --- Conversation ---

def test_wake_word_then_request_then_spoken_answer(make):
    voice = make(FakeMic(frames(QUIET, 5), frames(WAKE), utterance(), frames(QUIET, 200)),
                 ["Hey Jarvis, open Chrome."], ["Chrome is opening."])
    run(voice)
    assert voice.asked == ["open Chrome."] and voice.speaker.said == ["Chrome is opening."]


def test_speech_without_the_wake_word_is_never_transcribed(make):
    voice = make(FakeMic(utterance(3), utterance(3)), [])  # transcribing would fail: nothing is scripted
    run(voice)
    assert voice.asked == []


def test_follow_up_needs_no_wake_word_but_ends(make):
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 20), utterance(), frames(QUIET, 100), utterance()),
                 ["open notepad", "close it"])
    run(voice)
    assert voice.asked == ["open notepad", "close it"]


def test_follow_up_can_be_off(make):
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 20), utterance()), ["open notepad"], follow_up_seconds=0)
    run(voice)
    assert voice.asked == ["open notepad"]


@pytest.mark.parametrize("words", ["Stop.", "Never mind.", "That's all.", "Thank you."])
def test_dismissal_ends_the_conversation(make, words):
    voice = make(FakeMic(frames(WAKE), utterance(), utterance()), [words])
    run(voice)
    assert voice.asked == [] and voice.speaker.said == []


def test_push_to_talk_works_without_a_wake_word(make):
    voice = make(FakeMic(frames(SPEECH, 10), frames(QUIET, 200)), ["lock the screen"], wake=None, push_to_talk=Keys(8))
    run(voice)
    assert voice.asked == ["lock the screen"]


def test_typing_still_works(make):
    lines = iter(["volume 40", "exit"])
    typed = []
    voice = make(FakeMic(frames(QUIET, 20)), keyboard=SimpleNamespace(waiting=lambda: False, poll=lambda: next(lines)),
                 on_typed=lambda line: typed.append(line) or line != "exit")
    voice.run()
    assert typed == ["volume 40", "exit"]


# --- Interrupting, and not hearing itself ---

def test_wake_word_interrupts_speech_and_starts_listening(make):
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 3), frames(WAKE), utterance(), frames(QUIET, 200)),
                 ["tell me a story", "open chrome"], speaker=FakeSpeaker(length=50), follow_up_seconds=0)
    run(voice)
    assert voice.speaker.playbacks[0].stopped_early
    assert voice.asked == ["tell me a story", "open chrome"]


def test_push_to_talk_interrupts_speech(make):
    voice = make(FakeMic(frames(QUIET, 50)), speaker=FakeSpeaker(length=50), push_to_talk=Keys(1))
    assert voice.say("A long story.") == "push-to-talk"
    assert voice.speaker.playbacks[0].stopped_early


def test_emergency_stop_silences_it(make, agent):
    mic = FakeMic(frames(QUIET, 50))
    voice = make(mic, speaker=FakeSpeaker(length=50))
    mic.on_read = agent.stop.set
    assert voice.say("A long story.") is None
    assert voice.speaker.playbacks[0].stopped_early


def test_its_own_speech_is_not_heard(make):
    """The microphone picks up Echo's whole answer, and Echo must not react to it."""
    mic = FakeMic(frames(WAKE), utterance(), frames(SPEECH, 25), frames(QUIET, 200))
    voice = make(mic, ["how are you"], speaker=FakeSpeaker(length=25))
    run(voice)
    assert voice.asked == ["how are you"]  # a second transcription would fail: only one is scripted


def test_leftover_echo_is_recognised(make):
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 10), utterance(), frames(QUIET, 200)),
                 ["how are you", "All quiet on the laptop front."], ["All quiet on the laptop front."])
    run(voice)
    assert voice.asked == ["how are you"]


def test_repeating_its_words_is_allowed(make):
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 10), utterance(), frames(QUIET, 200)),
                 ["find my budget", "open your budget report"], ["Shall I open your budget report?"])
    run(voice)
    assert voice.asked[1] == "open your budget report"


def test_saying_its_own_wake_phrase_does_not_interrupt_it(make):
    voice = make(FakeMic(frames(WAKE, 50)), speaker=FakeSpeaker(length=10))
    assert voice.say('Just say "Hey Jarvis" to call me.') is None


# --- Confirmation by voice ---

@pytest.mark.parametrize("heard, runs", [("Yes.", 1), ("yes", 1), ("No.", 0), ("Yes, but later.", 0), ("Yeah maybe", 0), ("", 0)])
def test_spoken_confirmation(make, agent, fake_os, heard, runs):
    voice = make(FakeMic(frames(QUIET, 10), utterance(0.3), frames(QUIET, 200)), [heard])
    agent.ask = voice.confirm
    agent.execute("shutdown_computer")
    assert fake_os.shutdown.call_count == runs
    prompt = voice.speaker.said[0]
    assert "Shut this computer down in 30 seconds" in prompt and "yes" not in prompt.lower()


def test_hearing_the_prompt_itself_is_no_confirmation(make, agent, fake_os):
    voice = make(FakeMic(frames(SPEECH, 5), frames(QUIET, 400)), [], speaker=FakeSpeaker(length=5))
    agent.ask = voice.confirm
    assert agent.execute("sleep_computer").declined
    fake_os.sleep.assert_not_called()


def test_long_actions_must_be_read_and_typed(make, agent, fake_os):
    lines = iter([None, None, "yes"])
    voice = make(FakeMic(utterance(), frames(QUIET, 50)), [],
                 keyboard=SimpleNamespace(waiting=lambda: False, poll=lambda: next(lines, None), clear=lambda: None))
    agent.ask = voice.confirm
    assert agent.execute("type_text", {"text": "x" * 300, "window": "notepad"}).ok
    assert "xxx" not in voice.speaker.said[0]


def test_unplugging_during_a_confirmation_means_no(make, agent, fake_os):
    agent.ask = make(FakeMic(frames(QUIET, 10)), []).confirm
    assert agent.execute("shutdown_computer").declined
    fake_os.shutdown.assert_not_called()


# --- The AI, honesty and logging ---

def test_with_the_ai_brain(make, agent, fake_os):
    brain = Brain(agent, FakeModel(use(("open_app", {"app": "notepad"})), say("Notepad is opening."),
                                   use(("close_app", {"app": "notepad"})), say("Closed Notepad.")))
    voice = make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 10), utterance(), frames(QUIET, 200)),
                 ["Open Notepad.", "Close it."], respond=lambda text: text_mode.answer_speech(agent, brain, text))
    run(voice)
    assert voice.speaker.said == ["Notepad is opening.", "Closed Notepad."]
    fake_os.request_close.assert_called_once()


def test_listeners_learn_that_nothing_happened(agent):
    brain = Brain(agent, FakeModel(say("Chrome awaits you."), say("Which app?")))
    assert text_mode.answer_speech(agent, brain, "open chrome").endswith("No action was taken.")
    assert text_mode.answer_speech(agent, brain, "open it") == "Which app?"


def test_without_the_ai_direct_commands_work(agent, fake_os):
    assert text_mode.answer_speech(agent, None, "Volume 40.") == "Volume set to 40%."
    assert "don't know" in text_mode.answer_speech(agent, None, "Tell me a joke.")


def test_delays_are_logged_without_words(make, tmp_path):
    log = ActionLog(tmp_path / "voice.jsonl")
    run(make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 200)), ["secret plan"], ["Noted."], log=log))
    log.close()
    text = log.path.read_text(encoding="utf-8")
    entry = json.loads(text)
    assert set(entry) == {"time", "trigger", "wake_seconds", "speech_seconds", "silence_seconds", "transcribe_seconds",
                          "think_seconds", "voice_seconds", "total_seconds"}
    assert "secret" not in text and "Noted" not in text


# --- Devices ---

@pytest.fixture
def devices(monkeypatch):
    def _set(*names, working=None, default=0):
        found = [{"index": i, "name": n, "hostapi": 0, "max_input_channels": 1, "max_output_channels": 0} for i, n in enumerate(names)]
        monkeypatch.setattr(audio.sd, "query_devices", lambda index=None: found if index is None else found[index])
        monkeypatch.setattr(audio.sd, "query_hostapis", lambda index: {"name": "MME"})
        monkeypatch.setattr(audio.sd, "default", SimpleNamespace(device=(default, -1)))

        def check(device, **_):
            if working is not None and device not in working:
                raise audio.sd.PortAudioError("no")
        monkeypatch.setattr(audio.sd, "check_input_settings", check)
    return _set


def test_choosing_a_device(devices):
    devices("Laptop mic", "USB Headset", "USB Headset", working={0, 2}, default=0)
    assert audio.find_device(None, "input") == 0
    assert audio.find_device("headset", "input") == 2  # the first one can't record at the needed rate
    assert audio.find_device("0", "input") == 0
    assert "USB Headset" in audio.list_devices() and "none found" in audio.list_devices()


def test_device_problems_are_explained(devices):
    devices("Laptop mic", working=set())
    with pytest.raises(AudioError, match="in use by another app"):
        audio.find_device(None, "input")
    with pytest.raises(AudioError, match="No microphone matches 'headset'.*--list-audio"):
        audio.find_device("headset", "input")
    devices()
    with pytest.raises(AudioError, match="No microphone was found. Plug one in"):
        audio.Microphone()


def test_unplugged_and_muted_microphones(devices, monkeypatch):
    devices("Laptop mic")
    monkeypatch.setattr(audio.sd, "InputStream", Mock())
    mic = audio.Microphone()
    for _ in range(40):
        mic._receive(np.zeros((FRAME, 1), dtype=np.int16), None, None, None)
        mic.read()
    assert mic.blocked
    mic.STALLED_AFTER = 0.01
    with pytest.raises(AudioError, match="unplugged"):
        mic.read()


def test_playback_stops_quickly(monkeypatch):
    playing = threading.Event()
    stream = Mock()
    stream.write.side_effect = lambda block: (playing.set(), threading.Event().wait(0.01))
    monkeypatch.setattr(audio.sd, "OutputStream", Mock(return_value=stream))
    playback = audio.Playback([(np.zeros(22_050 * 60, dtype=np.int16), 22_050)], 0)
    assert playing.wait(1)
    playback.stop()
    assert not playback.playing and stream.abort.called and stream.write.call_count < 100


# --- Speech and setup ---

def test_volume_applies_to_speech(monkeypatch):
    monkeypatch.setattr(tts, "find_device", lambda wanted, kind: 0)
    monkeypatch.setattr(tts, "Playback", lambda chunks, *args: list(chunks))
    voice = SimpleNamespace(synthesize=lambda text: iter([(np.array([1000], dtype=np.int16), 16_000)]))
    (samples, rate), = tts.Speaker(voice, volume=0.5).speak("Hi.")
    assert samples.dtype == np.int16 and samples[0] == 500 and rate == 16_000


def test_speakable():
    assert tts.speakable("Saved C:\\Users\\me\\My Files\\a.png, see https://www.x.com/a?b") == "Saved a.png, see x.com"
    assert tts.speakable("**Bold** `code`\n- x") == "Bold code - x"
    assert tts.speakable("word " * 500).endswith("The rest is on screen.")
    assert tts.sentences("Hi there. Done! ... ") == ["Hi there.", "Done!"]


def test_piper_problems_fall_back_to_windows(monkeypatch, capsys):
    monkeypatch.setattr(start, "PiperVoice", Mock(side_effect=FileNotFoundError("model")))
    speaker = Mock()
    monkeypatch.setattr(start, "Speaker", speaker)
    start._speaker(Settings())
    assert isinstance(speaker.call_args.args[0], tts.WindowsVoice) and "Windows voice" in capsys.readouterr().err


def test_missing_models_are_explained(agent, monkeypatch, tmp_path):
    monkeypatch.setattr(setup, "MODELS", tmp_path)
    with pytest.raises(AgentError, match="--setup-voice"):
        start.run(agent, None, Settings())


def test_custom_wake_word_path(tmp_path):
    assert setup.wake_model_path("hey_jarvis").name == "hey_jarvis_v0.1.onnx"
    assert setup.wake_model_path(str(tmp_path / "hey_echo.onnx")) == tmp_path / "hey_echo.onnx"
    with pytest.raises(AgentError):
        setup.wake_model_path("hey_echo")


def test_only_setup_can_use_the_network_or_write_files():
    folder = Path(audio.__file__).parent
    for file in folder.glob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        imports = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imports |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and not n.level}
        calls = {getattr(n.func, "attr", getattr(n.func, "id", "")) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        if file.name != "setup.py":
            assert not imports & {"httpx", "requests", "socket", "urllib", "http", "huggingface_hub", "wave"}, file
            assert not calls & {"open", "write_bytes", "tofile", "save"}, file


# --- Mute, and answering in the window ---

def test_muted_microphone_triggers_nothing(make):
    mic = FakeMic(frames(WAKE), utterance(), frames(QUIET, 20))
    mic.muted = True
    voice = make(mic, [], push_to_talk=Keys(5))
    run(voice)
    assert voice.asked == []


def test_muting_while_speaking_discards_the_recording(make):
    mic = FakeMic(frames(WAKE), utterance(), frames(QUIET, 200))
    mic.on_read = lambda: setattr(mic, "muted", len(mic.frames) < 215)
    voice = make(mic, [])  # transcribing would fail
    run(voice)
    assert voice.asked == []


def test_a_click_answers_while_the_prompt_is_still_spoken(make, agent, fake_os):
    voice = make(FakeMic(frames(QUIET, 300)), [], speaker=FakeSpeaker(length=100),
                 keyboard=SimpleNamespace(waiting=lambda: False, poll=lambda: "yes", clear=lambda: None))
    agent.ask = voice.confirm
    assert agent.execute("shutdown_computer").ok
    assert voice.speaker.playbacks[0].stopped_early


def test_a_yes_said_just_before_muting_does_not_count(make, agent, fake_os):
    mic = FakeMic(frames(QUIET, 8), utterance(0.3), frames(QUIET, 30))
    mic.on_read = lambda: setattr(mic, "muted", len(mic.frames) <= 31)
    agent.ask = make(mic, []).confirm
    assert agent.execute("shutdown_computer").declined
    fake_os.shutdown.assert_not_called()


def test_muting_really_turns_the_microphone_off(monkeypatch):
    stream = SimpleNamespace(active=True)
    stream.stop, stream.start = lambda: setattr(stream, "active", False), lambda: setattr(stream, "active", True)
    monkeypatch.setattr(audio, "find_device", lambda wanted, kind: 0)
    monkeypatch.setattr(audio.sd, "query_devices", lambda index: {"name": "Mic"})
    monkeypatch.setattr(audio.sd, "InputStream", lambda **options: stream)
    mic = audio.Microphone()
    mic._frames.put(frames(SPEECH)[0])
    mic.muted = True
    assert not mic.read().any() and not stream.active and mic.level == 0
    mic.muted = False
    mic._frames.put(frames(SPEECH)[0])
    assert mic.read().any() and stream.active and mic.level > 0


def test_states_are_reported_for_the_display(make):
    seen = []
    run(make(FakeMic(frames(WAKE), utterance(), frames(QUIET, 200)), ["hello"], follow_up_seconds=0,
             notify=lambda kind, text: seen.append(text)))
    assert seen == ["idle", "listening", "thinking", "hello", "speaking", "idle"]


def test_a_typed_request_ends_speaking_and_listening(make):
    typed = []
    mic = FakeMic(frames(WAKE), utterance(), frames(QUIET, 60))
    lines = ["volume 40"]
    ready = lambda: len(mic.frames) < 50 and bool(lines)
    voice = make(mic, ["tell me a story"], speaker=FakeSpeaker(length=50), on_typed=lambda line: typed.append(line) or False,
                 keyboard=SimpleNamespace(waiting=ready, poll=lambda: lines.pop() if ready() else None))
    voice.run()
    assert typed == ["volume 40"] and voice.speaker.playbacks[0].stopped_early and len(mic.frames) > 40


def test_announcements_are_spoken_when_nothing_else_goes_on(make):
    voice = make(FakeMic(frames(QUIET, 30), frames(WAKE), utterance(), frames(QUIET, 200)), ["hello"])
    voice.announce("Reminder: stretch.")
    run(voice)
    assert voice.speaker.said == ["Reminder: stretch.", "Very well."]
