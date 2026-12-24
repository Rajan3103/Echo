"""Wake word, push-to-talk, recording until silence, and transcription. All local."""
import re
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .audio import FRAME_SECONDS, RATE, Microphone


class WakeWord:
    # More sensitive while Echo speaks, because its voice partly covers yours. Its own voice scores near 0,
    # and a mistake only cuts an answer short.
    WHILE_SPEAKING = 0.2

    def __init__(self, model: Path, helpers: Path, threshold: float):
        import onnxruntime
        from openwakeword.model import Model
        onnxruntime.disable_telemetry_events()
        self.phrase = re.sub(r"_v[\d.]+$", "", model.stem).replace("_", " ")  # hey_jarvis_v0.1 -> hey jarvis
        self._threshold = threshold
        self._model = Model(wakeword_models=[str(model)], inference_framework="onnx",
                            melspec_model_path=str(helpers / "melspectrogram.onnx"),
                            embedding_model_path=str(helpers / "embedding_model.onnx"))

    def heard(self, frame: np.ndarray, while_speaking: bool = False) -> bool:
        threshold = min(self.WHILE_SPEAKING, self._threshold) if while_speaking else self._threshold
        if max(self._model.predict(frame).values()) < threshold:
            return False
        self.reset()  # or the same words would count again
        return True

    def reset(self) -> None:
        self._model.reset()


class PushToTalk:
    """A key combination that works in any app, held down while talking."""

    def __init__(self, hotkey: str):
        import threading

        from ..emergency import parse_hotkey, start_hotkey
        modifiers, key = parse_hotkey(hotkey)
        self.hotkey = hotkey
        self._keys = [key] + [code for bit, code in ((1, 0x12), (2, 0x11), (4, 0x10), (8, 0x5B)) if modifiers & bit]
        self._pressed = threading.Event()
        self.close = start_hotkey(hotkey, self._pressed.set, "push-to-talk")

    def held(self) -> bool:
        import win32api
        return all(win32api.GetAsyncKeyState(key) & 0x8000 for key in self._keys)

    def pressed(self) -> bool:
        """True once per press, even if it was too short to be seen as held."""
        was = self._pressed.is_set()
        self._pressed.clear()
        return was


@dataclass
class Recording:
    samples: np.ndarray
    speech_seconds: float
    ended_at: float  # when the last speech was heard


class Recorder:
    MAX_SECONDS = 30
    SPEECH = 0.5
    MIN_SPEECH_FRAMES = 2

    def __init__(self, vad_model: Path, silence_seconds: float):
        from openwakeword.vad import VAD
        self._vad = VAD(str(vad_model))
        self.silence_seconds = silence_seconds

    def record(self, mic: Microphone, wait_seconds: float, *, held: Optional[Callable[[], bool]] = None,
               give_up: Callable[[], bool] = lambda: False) -> Optional[Recording]:
        """Records one utterance. Returns None if nobody spoke within wait_seconds.

        With held (push-to-talk), it records until the key is released instead of until silence.
        """
        self._vad.reset_states()
        frames: list[np.ndarray] = []
        before: deque = deque(maxlen=4)  # the first sound of a word comes before it is recognised as speech
        speech = silence = waited = 0
        ended_at = time.monotonic()
        while len(frames) * FRAME_SECONDS < self.MAX_SECONDS:
            if give_up():
                return None
            frame = mic.read()
            is_speech = float(self._vad.predict(frame, frame_size=640)) >= self.SPEECH
            if is_speech:
                speech += 1
                silence = 0
                ended_at = time.monotonic()
            if frames or is_speech or held:
                if not frames:
                    frames.extend(before)
                frames.append(frame)
            else:
                before.append(frame)
                waited += 1
                if waited * FRAME_SECONDS >= wait_seconds:
                    return None
            if held:
                if not held():
                    break
            elif frames and not is_speech:
                silence += 1
                if silence * FRAME_SECONDS >= self.silence_seconds:
                    if speech >= self.MIN_SPEECH_FRAMES:
                        break
                    waited += len(frames)  # a click or a cough: keep waiting
                    frames, speech, silence = [], 0, 0
                    if waited * FRAME_SECONDS >= wait_seconds:
                        return None
        if speech < self.MIN_SPEECH_FRAMES:
            return None
        return Recording(np.concatenate(frames), speech * FRAME_SECONDS, ended_at)


class Transcriber:
    def __init__(self, model: Path, device: str = "cpu", language: str = "en"):
        from faster_whisper import WhisperModel
        self._language = language
        # local_files_only: never looks anything up online
        self._model = WhisperModel(str(model), device=device, local_files_only=True,
                                   compute_type="int8" if device == "cpu" else "int8_float16")
        self.transcribe(np.zeros(RATE, dtype=np.int16))  # the first run is slow, so get it over with

    def transcribe(self, samples: np.ndarray) -> str:
        segments, _ = self._model.transcribe(
            samples.astype(np.float32) / 32768, language=self._language, beam_size=1,
            condition_on_previous_text=False, without_timestamps=True)
        # Whisper invents words such as "you" for noise, but then doubts there was speech
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.6).strip()
