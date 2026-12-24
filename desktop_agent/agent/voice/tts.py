"""Local text to speech: Piper, or the voices built into Windows."""
import re
from pathlib import Path
from typing import Iterator, Optional, Protocol

import numpy as np

from .audio import Chunk, Playback, find_device

_MAX_SPOKEN = 600


class Voice(Protocol):
    def synthesize(self, text: str) -> Iterator[Chunk]: ...


class PiperVoice:
    def __init__(self, model: Path):
        try:
            import piper_tts as piper
        except ImportError:
            import piper  # the name before 1.9
        self._voice = piper.PiperVoice.load(model)

    def synthesize(self, text: str) -> Iterator[Chunk]:
        for chunk in self._voice.synthesize(text):
            yield np.frombuffer(chunk.audio_int16_bytes, dtype=np.int16), chunk.sample_rate


class WindowsVoice:
    RATE = 22_050

    def __init__(self, name: Optional[str] = None):
        self._name = name

    def synthesize(self, text: str) -> Iterator[Chunk]:
        import win32com.client
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        if self._name:
            for candidate in voice.GetVoices():
                if self._name.casefold() in candidate.GetDescription().casefold():
                    voice.Voice = candidate
                    break
        stream = win32com.client.Dispatch("SAPI.SpMemoryStream")
        stream.Format.Type = 22  # 22 kHz, 16 bit, mono
        voice.AudioOutputStream = stream
        voice.Speak(text, 16)  # 16: plain text, never XML markup
        yield np.frombuffer(bytes(stream.GetData()), dtype=np.int16), self.RATE


def speakable(text: str) -> str:
    """Turns an answer for the screen into something pleasant to hear."""
    text = re.sub(r"[A-Za-z]:\\(?:[^\\\n]+\\)*([^\\\n]+)", r"\1", text)  # only the file name of a path
    text = re.sub(r"https?://(?:www\.)?([^/\s]+)\S*", r"\1", text)
    text = " ".join(re.sub(r"[*_#`|\[\]<>]", " ", text).split())
    if len(text) > _MAX_SPOKEN:
        text = text[:_MAX_SPOKEN].rsplit(" ", 1)[0] + ". The rest is on screen."
    return text


def sentences(text: str) -> list[str]:
    """Speaking sentence by sentence makes the first sound come sooner."""
    return [part for part in re.split(r"(?<=[.!?])\s+", text) if re.search(r"\w", part)]


class Speaker:
    def __init__(self, voice: Voice, device: Optional[str] = None, volume: float = 1):
        self._voice = voice
        self._volume = volume
        self._device = find_device(device, "output")

    @staticmethod
    def _prepare_thread() -> None:
        import pythoncom
        pythoncom.CoInitialize()

    def speak(self, text: str) -> Playback:
        chunks = (((samples * self._volume).astype(np.int16), rate) for sentence in sentences(speakable(text))
                  for samples, rate in self._voice.synthesize(sentence))
        return Playback(chunks, self._device, self._prepare_thread)

    def chime(self) -> Playback:
        """A short, soft tone: Echo is listening."""
        rate = 22_050
        t = np.arange(int(rate * 0.12)) / rate
        tone = np.sin(2 * np.pi * 880 * t) * np.hanning(len(t)) * 3000 * self._volume
        return Playback([(tone.astype(np.int16), rate)], self._device)
