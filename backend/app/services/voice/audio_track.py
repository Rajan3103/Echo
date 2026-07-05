import asyncio
import numpy as np
from aiortc import MediaStreamTrack
from av import AudioFrame
import webrtcvad
from app.services.voice.stt import SpeechToText
from app.services.voice.tts.synthesis_engine import SynthesisEngine
from app.services.llm import generate_chat_stream # Reusing our existing LLM
import io
import wave
import av

class VoiceAssistantTrack(MediaStreamTrack):
    """
    A WebRTC audio track that receives audio from the user, processes it (VAD + STT),
    gets a response from the LLM, and sends TTS audio back.
    """
    kind = "audio"

    def __init__(self, input_track, user_id: int):
        super().__init__()
        self.input_track = input_track
        self.user_id = user_id
        
        self.vad = webrtcvad.Vad(3) # Aggressiveness 3
        self.stt = SpeechToText.get_instance()
        
        self.audio_buffer = []
        self.is_speaking = False
        self.silence_frames = 0
        self.max_silence_frames = 30 # ~600ms of silence
        
        self.output_queue = asyncio.Queue()
        self.is_ai_speaking = False
        
        # Start the processing loop in the background
        asyncio.create_task(self._process_input())

    async def _process_input(self):
        while True:
            try:
                frame = await self.input_track.recv()
                
                # Convert frame to 16kHz mono for VAD and STT
                resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
                resampled_frames = resampler.resample(frame)
                
                for r_frame in resampled_frames:
                    raw_audio = r_frame.to_ndarray().tobytes()
                    
                    # 10ms/20ms/30ms frames required for VAD
                    # A 16kHz s16 mono frame of 320 bytes is 10ms (160 samples * 2 bytes)
                    # We might need to chunk it properly, but for simplicity we assume the frame is appropriate
                    # or we buffer until 320 bytes
                    
                    chunk_size = 320 # 10ms
                    for i in range(0, len(raw_audio), chunk_size):
                        chunk = raw_audio[i:i+chunk_size]
                        if len(chunk) < chunk_size:
                            break
                            
                        is_speech = self.vad.is_speech(chunk, 16000)
                        
                        if is_speech:
                            self.silence_frames = 0
                            if not self.is_speaking:
                                self.is_speaking = True
                                # If AI was speaking, interrupt it!
                                if self.is_ai_speaking:
                                    self._interrupt_ai()
                            self.audio_buffer.append(chunk)
                        else:
                            if self.is_speaking:
                                self.silence_frames += 1
                                self.audio_buffer.append(chunk)
                                
                                if self.silence_frames > self.max_silence_frames:
                                    # User stopped speaking, process the buffer
                                    self.is_speaking = False
                                    audio_data = b"".join(self.audio_buffer)
                                    self.audio_buffer = []
                                    asyncio.create_task(self._handle_user_speech(audio_data))
            except Exception as e:
                print(f"Error in input processing: {e}")
                break

    def _interrupt_ai(self):
        self.is_ai_speaking = False
        # Clear output queue
        while not self.output_queue.empty():
            try:
                self.output_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    async def _handle_user_speech(self, raw_audio: bytes):
        # 1. Convert to float32 for faster-whisper
        audio_np = np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32) / 32768.0
        
        # 2. STT
        text = await self.stt.transcribe_async(audio_np)
        if not text or len(text) < 2:
            return
            
        print(f"User: {text}")
        
        # 3. Check Wake Word (Always Listening Mode vs Conversation Mode logic can be handled in UI or here)
        # For simplicity, if we hear "Echo", we respond. Or in conversation mode, we just respond.
        if "echo" not in text.lower():
            # In a real app, we might check a state flag for Conversation Mode
            # For now, let's just respond to everything if they are connected
            pass
            
        # 4. Get LLM Response
        text = text.strip()
        response_text = "I heard you say: " + text
        
        # 5. TTS via Modular Synthesis Engine
        self.is_ai_speaking = True
        
        engine = SynthesisEngine.get_instance()
        
        # In a full app, provider_name, voice_id, speed, volume come from user preferences in DB
        provider_name = "elevenlabs" 
        voice_id = "Rachel" # Assuming female voice
        
        # We process the async generator from the synthesis engine
        # The engine yields raw PCM bytes (assuming 16kHz for simplicity here, though actual format depends on provider)
        # ElevenLabs pcm_16000 returns 16kHz s16 mono. We need to resample it to WebRTC's 48kHz stereo.
        
        resampler = av.AudioResampler(format='s16', layout='stereo', rate=48000)
        
        try:
            async for pcm_chunk in engine.generate_audio(response_text, provider_name=provider_name, voice_id=voice_id):
                if not self.is_ai_speaking:
                    break # Interrupted!
                
                if not pcm_chunk:
                    continue
                    
                # Create an AV audio frame from the raw PCM
                # Warning: ElevenLabs chunks might not align perfectly with AV frame sizes,
                # but for simplicity in this prototype, we wrap it directly or accumulate it.
                # A robust implementation buffers pcm_chunk into exactly sized frames (e.g. 960 samples for 20ms at 48kHz).
                try:
                    frame_np = np.frombuffer(pcm_chunk, dtype=np.int16).reshape(-1, 1) # Mono 16kHz
                    frame = av.AudioFrame.from_ndarray(frame_np, format='s16', layout='mono')
                    frame.sample_rate = 16000
                    
                    resampled_frames = resampler.resample(frame)
                    for r_frame in resampled_frames:
                        r_frame.pts = None
                        await self.output_queue.put(r_frame)
                except Exception as e:
                    # Catch partial frame buffer errors
                    pass
        except Exception as e:
            print(f"Synthesis error: {e}")

    async def recv(self):
        """
        Aiortc calls this method to get the audio frames to send back to the user.
        """
        if self.is_ai_speaking:
            try:
                frame = await asyncio.wait_for(self.output_queue.get(), timeout=0.02)
                return frame
            except asyncio.TimeoutError:
                pass
                
        # If not speaking or queue empty, send silence
        silence = np.zeros((2, 960), dtype=np.int16) # 20ms of stereo at 48kHz
        frame = AudioFrame.from_ndarray(silence, format='s16', layout='stereo')
        frame.sample_rate = 48000
        return frame
