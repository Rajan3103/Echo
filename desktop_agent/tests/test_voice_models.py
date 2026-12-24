"""The real models on synthetic speech, with the network blocked. Skipped until --setup-voice was run."""
import socket

import numpy as np
import pytest

pytest.importorskip("openwakeword")
pytest.importorskip("faster_whisper")

from agent.config import Settings
from agent.voice import setup
from agent.voice.assistant import VoiceAssistant
from agent.voice.audio import FRAME, RATE, AudioError
from agent.voice.listen import Recorder, Transcriber, WakeWord
from agent.voice.tts import PiperVoice, WindowsVoice

SETTINGS = Settings()
pytestmark = pytest.mark.skipif(
    bool(setup.missing(SETTINGS)) or not setup.piper_path(SETTINGS.piper_voice).exists(), reason="voice models not downloaded")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("voice tried to use the network")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture(scope="module")
def parts():
    helpers = setup.MODELS / "wake"
    return (WakeWord(setup.wake_model_path("hey_jarvis"), helpers, 0.5), Recorder(helpers / "silero_vad.onnx", 0.8),
            Transcriber(setup.whisper_path(SETTINGS.whisper_model)))


@pytest.fixture(scope="module")
def speech():
    voices = {"piper": PiperVoice(setup.piper_path(SETTINGS.piper_voice)), "windows": WindowsVoice()}

    def _speech(text, voice="piper"):
        chunks = list(voices[voice].synthesize(text))
        samples, rate = np.concatenate([c for c, _ in chunks]), chunks[0][1]
        count = int(len(samples) * RATE / rate)
        return np.interp(np.arange(count) * rate / RATE, np.arange(len(samples)), samples).astype(np.int16)
    return _speech


def pause(seconds):
    # Faint noise, like a quiet room
    return np.random.default_rng(1).integers(-20, 20, int(seconds * RATE), dtype=np.int16)


class SoundMic:
    name, blocked, muted = "synthetic", False, False

    def __init__(self, *sounds):
        self._sound, self._at = np.concatenate(sounds), 0

    def read(self):
        frame = self._sound[self._at:self._at + FRAME]
        self._at += FRAME
        if len(frame) < FRAME:
            raise AudioError("end")
        return frame

    def flush(self):
        pass

    def waiting_seconds(self):
        return 0.0


@pytest.mark.parametrize("voice", ["piper", "windows"])
def test_whole_chain(agent, parts, speech, voice):
    wake, recorder, transcriber = parts
    heard = []
    mic = SoundMic(pause(2), speech("The weather is nice today.", voice), pause(2),
                   speech("Hey Jarvis, open Chrome and set the volume to twenty percent.", voice), pause(2),
                   speech("Now close it.", voice), pause(8))
    assistant = VoiceAssistant(agent, lambda text: heard.append(text.lower().rstrip(".")) or "", mic, recorder, transcriber, wake=wake)
    with pytest.raises(AudioError):
        assistant.run()
    assert len(heard) == 2
    assert "open chrome" in heard[0] and "20" in heard[0] and "jarvis" not in heard[0]
    assert heard[1] == "now close it"


@pytest.mark.parametrize("word, expected", [("Yes.", True), ("No.", False)])
def test_spoken_yes_and_no(agent, fake_os, parts, speech, word, expected):
    wake, recorder, transcriber = parts
    agent.ask = VoiceAssistant(agent, str, SoundMic(pause(1), speech(word), pause(16)), recorder, transcriber, wake=wake).confirm
    assert agent.execute("shutdown_computer").ok is expected


def test_noise_is_not_speech(parts):
    _, recorder, transcriber = parts
    assert recorder.record(SoundMic(pause(10)), 5) is None
    assert transcriber.transcribe(pause(2)) == ""
