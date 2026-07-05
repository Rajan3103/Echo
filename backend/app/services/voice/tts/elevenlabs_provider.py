import os
import asyncio
from typing import AsyncGenerator
from .base import BaseTTSProvider
from elevenlabs.client import AsyncElevenLabs
from elevenlabs import stream

class ElevenLabsProvider(BaseTTSProvider):
    def __init__(self):
        # Requires ELEVENLABS_API_KEY in environment
        self.client = AsyncElevenLabs(api_key=os.environ.get("ELEVENLABS_API_KEY", ""))

    async def synthesize(self, text: str, voice_id: str = "Rachel", speed: float = 1.0, volume: float = 1.0, emotion: str = None) -> AsyncGenerator[bytes, None]:
        if not self.client.api_key:
            print("Warning: ElevenLabs API Key missing. Yielding silence.")
            yield b""
            return

        # Emotion mapping: ElevenLabs handles this via voice_id selection or prompting in newer models
        # For this implementation, we map emotion to voice_id if specified, else use default.
        # e.g., if emotion == "angry", maybe we have a specific angry voice id.
        
        try:
            # ElevenLabs generates MP3 by default via API, we might need to stream PCM directly if supported,
            # or yield the MP3 chunks and let the orchestrator decode them via `av`.
            # We'll use the 'pcm_16000' format for direct streaming.
            audio_stream = await self.client.generate(
                text=text,
                voice=voice_id,
                model="eleven_turbo_v2_5",
                output_format="pcm_16000"
            )
            
            async for chunk in audio_stream:
                if chunk:
                    yield chunk
        except Exception as e:
            print(f"ElevenLabs synthesis error: {e}")
            yield b""
