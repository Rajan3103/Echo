from abc import ABC, abstractmethod
from typing import AsyncGenerator

class BaseTTSProvider(ABC):
    @abstractmethod
    async def synthesize(self, text: str, voice_id: str, speed: float = 1.0, volume: float = 1.0, emotion: str = None) -> AsyncGenerator[bytes, None]:
        """
        Synthesize text to raw PCM audio bytes.
        Should yield chunks of PCM audio (typically 16kHz, 24kHz or 48kHz depending on provider).
        """
        pass
        # Satisfy the abstract method requirement for async generators
        yield b"" 
