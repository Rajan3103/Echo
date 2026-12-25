"""Microphone, speaker and device selection."""
import queue
import threading
import time
from typing import Callable, Iterable, Optional

import numpy as np
import sounddevice as sd

from ..errors import AgentError
from ..paths import command

RATE = 16_000
FRAME = 1280  # 80 ms, what the wake word model expects
FRAME_SECONDS = FRAME / RATE


_devices_lock = threading.Lock()  # listing devices while PortAudio restarts would crash


def refresh_devices() -> None:
    """Notices devices plugged in or removed since the start. No stream may be open."""
    with _devices_lock:
        sd._terminate()
        sd._initialize()


def device_names(kind: str) -> list[str]:
    """Names to choose from, once each."""
    with _devices_lock:
        api = sd.query_hostapis(sd.default.hostapi if sd.default.hostapi >= 0 else 0)
        names = [sd.query_devices(index)["name"].strip() for index in api["devices"]
                 if _channels(sd.query_devices(index), kind)]
    return list(dict.fromkeys(name for name in names if not name.startswith("Microsoft Sound Mapper")))


def _level(samples: np.ndarray) -> float:
    """Loudness from 0 to 1, for display."""
    return min(1.0, float(np.abs(samples.astype(np.int32)).mean()) / 3000) if len(samples) else 0.0


class AudioError(AgentError):
    """A microphone or speaker problem, worded for the user."""


def _channels(device: dict, kind: str) -> int:
    return device[f"max_{kind}_channels"]


def list_devices() -> str:
    defaults = dict(zip(("input", "output"), sd.default.device))
    lines = []
    for kind, title in (("input", "Microphones (AUDIO_INPUT)"), ("output", "Speakers (AUDIO_OUTPUT)")):
        lines.append(title)
        found = [d for d in sd.query_devices() if _channels(d, kind)]
        for device in found:
            api = sd.query_hostapis(device["hostapi"])["name"]
            mark = "  <- default" if device["index"] == defaults[kind] else ""
            lines.append(f"  {device['index']:>3}  {device['name'].strip()}  [{api}]{mark}")
        if not found:
            lines.append("  none found")
    lines.append("Put a number or part of a name in .env. Numbers can change when devices are plugged in.")
    return "\n".join(lines)


def _works(index: int, kind: str) -> bool:
    check = sd.check_input_settings if kind == "input" else sd.check_output_settings
    try:
        check(device=index, channels=1, dtype="int16", samplerate=RATE if kind == "input" else 22_050)
        return True
    except (sd.PortAudioError, ValueError):
        return False


def find_device(wanted: Optional[str], kind: str) -> int:
    """Finds a device by number or part of its name; None means the Windows default."""
    noun, setting = ("microphone", "AUDIO_INPUT") if kind == "input" else ("speaker", "AUDIO_OUTPUT")
    hint = f"Choose another one in the settings, or run '{command('--list-audio')}' and set {setting} in .env."
    devices = [d for d in sd.query_devices() if _channels(d, kind)]
    if not devices:
        advice = "Plug one in, or turn it on in Windows Settings > System > Sound."
        raise AudioError(f"No {noun} was found. {advice}")
    if wanted:
        if wanted.isdigit():
            candidates = [d for d in devices if d["index"] == int(wanted)]
        else:
            candidates = [d for d in devices if wanted.casefold() in d["name"].casefold()]
        if not candidates:
            raise AudioError(f"No {noun} matches '{wanted}'. {hint}")
    else:
        default = sd.default.device[0 if kind == "input" else 1]
        candidates = [d for d in devices if d["index"] == default] or devices
    # The same device appears once per Windows audio system, and not all of them convert sample rates
    for device in candidates:
        if _works(device["index"], kind):
            return device["index"]
    raise AudioError(f"The {noun} '{candidates[0]['name'].strip()}' can't be used. It may be in use by another app. {hint}")


class Microphone:
    """Delivers 80 ms frames of 16 kHz mono audio. Frames only ever live in memory."""

    STALLED_AFTER = 3  # seconds without any audio

    def __init__(self, device: Optional[str] = None):
        self.index = find_device(device, "input")
        self.name = sd.query_devices(self.index)["name"].strip()
        self._frames: queue.Queue = queue.Queue(maxsize=int(60 / FRAME_SECONDS))
        self._silent_frames = 0  # completely digital silence, which a working microphone never delivers
        self.blocked = False
        self.muted = False  # may be set from any thread; read() then turns the microphone off
        self.level = 0.0
        try:
            self._stream = sd.InputStream(samplerate=RATE, blocksize=FRAME, channels=1, dtype="int16",
                                          device=self.index, callback=self._receive)
            self._stream.start()
        except sd.PortAudioError as e:
            raise AudioError(f"The microphone '{self.name}' couldn't be opened. Check Windows Settings > Privacy & "
                             f"security > Microphone, and whether another app is using it. ({e.args[0]})") from e

    def _receive(self, data, _frames, _time, _status) -> None:
        try:
            self._frames.put_nowait(data[:, 0].copy())
        except queue.Full:
            pass  # nobody is listening right now

    def read(self) -> np.ndarray:
        if self.muted:
            if self._stream.active:
                self._stream.stop()
            self.flush()
            self.level = 0.0
            time.sleep(FRAME_SECONDS)
            return np.zeros(FRAME, dtype=np.int16)
        if not self._stream.active:
            try:
                self._stream.start()
            except sd.PortAudioError:
                raise AudioError(f"The microphone '{self.name}' can't be turned on again. Was it unplugged?") from None
        try:
            frame = self._frames.get(timeout=self.STALLED_AFTER)
        except queue.Empty:
            raise AudioError(f"The microphone '{self.name}' stopped responding. Was it unplugged?") from None
        self._silent_frames = 0 if frame.any() else self._silent_frames + 1
        self.blocked = self._silent_frames * FRAME_SECONDS >= 3
        self.level = _level(frame)
        return frame

    def waiting_seconds(self) -> float:
        """How far behind the live sound the reader is."""
        return self._frames.qsize() * FRAME_SECONDS

    def flush(self) -> None:
        """Forgets everything heard so far."""
        while True:
            try:
                self._frames.get_nowait()
            except queue.Empty:
                return

    def close(self) -> None:
        self._stream.close(ignore_errors=True)


Chunk = tuple[np.ndarray, int]  # 16-bit samples and their rate


class Playback:
    """Sound being played in the background."""

    def __init__(self, chunks: Iterable[Chunk], device: int, prepare_thread: Callable[[], None] = lambda: None):
        self.first_sound_at: Optional[float] = None
        self.error: Optional[Exception] = None
        self.level = 0.0
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._play, args=(chunks, device, prepare_thread), daemon=True)
        self._thread.start()

    def _play(self, chunks: Iterable[Chunk], device: int, prepare_thread: Callable[[], None]) -> None:
        stream = None
        try:
            prepare_thread()
            for samples, rate in chunks:
                if stream is None:
                    stream = sd.OutputStream(samplerate=rate, channels=1, dtype="int16", device=device)
                    stream.start()
                block = rate // 20  # 50 ms, so that stopping is quick
                for start in range(0, len(samples), block):
                    if self._stopped.is_set():
                        stream.abort()  # drops what is already buffered
                        return
                    self.first_sound_at = self.first_sound_at or time.monotonic()
                    self.level = _level(samples[start:start + block])
                    stream.write(samples[start:start + block])
                if self._stopped.is_set():
                    return
            if stream is not None:
                stream.stop()  # waits for the end of the sound
        except Exception as e:
            self.error = e
        finally:
            if stream is not None:
                stream.close(ignore_errors=True)

    @property
    def playing(self) -> bool:
        return self._thread.is_alive()

    def stop(self) -> None:
        self._stopped.set()
        self._thread.join(2)
