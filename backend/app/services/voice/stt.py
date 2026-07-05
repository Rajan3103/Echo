import numpy as np
from faster_whisper import WhisperModel
import asyncio
from concurrent.futures import ThreadPoolExecutor

class SpeechToText:
    _instance = None

    def __init__(self):
        # Use a small fast model for real-time inference
        # Run on CPU for compatibility unless CUDA is specifically configured
        self.model = WhisperModel("tiny.en", device="cpu", compute_type="int8")
        self.executor = ThreadPoolExecutor(max_workers=2)

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _transcribe(self, audio_data: np.ndarray) -> str:
        # audio_data is expected to be 16kHz mono float32
        segments, info = self.model.transcribe(
            audio_data, 
            beam_size=1, 
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        text = "".join(segment.text for segment in segments)
        return text.strip()

    async def transcribe_async(self, audio_data: np.ndarray) -> str:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.executor, self._transcribe, audio_data)
