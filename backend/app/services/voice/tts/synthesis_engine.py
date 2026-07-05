import re
from typing import AsyncGenerator
from .elevenlabs_provider import ElevenLabsProvider
from .piper_provider import PiperProvider
from .coqui_provider import CoquiProvider

class SynthesisEngine:
    _instance = None

    def __init__(self):
        self.providers = {
            "elevenlabs": ElevenLabsProvider(),
            "piper": PiperProvider(),
            "coqui": CoquiProvider()
        }
        
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _parse_emotion(self, text: str):
        """
        Parses emotion tags like <happy> or [angry] from the LLM output.
        Returns (cleaned_text, emotion)
        """
        emotion = "neutral"
        # Look for <emotion> tag at the start or anywhere
        match = re.search(r'<(happy|angry|sad|excited|scared|neutral)>', text, re.IGNORECASE)
        if match:
            emotion = match.group(1).lower()
            text = text.replace(match.group(0), "")
        
        return text.strip(), emotion

    async def generate_audio(self, text: str, provider_name: str = "elevenlabs", voice_id: str = "Rachel", speed: float = 1.0, volume: float = 1.0) -> AsyncGenerator[bytes, None]:
        """
        Orchestrates TTS generation: Parses emotion, selects provider, and yields audio chunks.
        """
        text, emotion = self._parse_emotion(text)
        
        provider = self.providers.get(provider_name)
        if not provider:
            print(f"Provider {provider_name} not found, falling back to Piper.")
            provider = self.providers.get("piper")
            
        print(f"Synthesizing [{emotion}] with {provider_name} at {speed}x speed.")
        
        async for chunk in provider.synthesize(text, voice_id=voice_id, speed=speed, volume=volume, emotion=emotion):
            yield chunk
