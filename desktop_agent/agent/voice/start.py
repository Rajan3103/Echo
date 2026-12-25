"""Puts the voice parts together, replacing what is missing where possible."""
import sys
from contextlib import contextmanager
from typing import Callable, Iterator, Optional

from .. import paths, text_mode
from ..action_log import DEFAULT_PATH, ActionLog
from ..brain import Brain
from ..config import Settings
from ..console import LineReader
from ..errors import AgentError
from ..registry import Agent
from . import setup
from .assistant import VoiceAssistant
from .audio import Microphone
from .listen import PushToTalk, Recorder, Transcriber, WakeWord
from .tts import PiperVoice, Speaker, WindowsVoice


def _warn(message: object) -> None:
    print(f"Warning: {message}", file=sys.stderr)


def _speaker(settings: Settings, warn: Callable[[object], None] = _warn) -> Optional[Speaker]:
    voice = None
    if settings.tts_engine == "piper":
        try:
            voice = PiperVoice(setup.piper_path(settings.piper_voice))
        except Exception as e:
            warn(f"Piper isn't available, so Echo uses a Windows voice. ({type(e).__name__}: {e})")
    try:
        return Speaker(voice or WindowsVoice(settings.windows_voice), settings.audio_output, settings.voice_volume)
    except AgentError as e:
        warn(f"{e} Echo will answer on screen only.")
        return None


@contextmanager
def open_voice(agent: Agent, settings: Settings, respond: Callable[[str], str], on_typed: Callable[[str], bool],
               keyboard: LineReader, notify: Callable[[str, str], None] = lambda kind, text: None,
               warn: Callable[[object], None] = _warn) -> Iterator[VoiceAssistant]:
    """Opens the microphone and loads the models. Raises AgentError if voice can't work at all."""
    if missing := setup.missing(settings):
        raise AgentError(f"Voice models are missing ({', '.join(p.name for p in missing)}). "
                         f"Download them in the settings (Save asks), or with: {paths.command('--setup-voice')}")
    mic = Microphone(settings.audio_input)  # first, because nothing works without it
    voice_log = ActionLog(DEFAULT_PATH.with_name("voice.jsonl"))
    push_to_talk = None
    try:
        print("Loading voice models...", flush=True)
        wake = WakeWord(setup.wake_model_path(settings.wake_word), setup.MODELS / "wake", settings.wake_threshold)
        try:
            push_to_talk = PushToTalk(settings.push_to_talk_hotkey)
        except AgentError as e:
            warn(f"{e} Set PUSH_TO_TALK_HOTKEY in .env to another one.")
        yield VoiceAssistant(
            agent, respond, mic,
            Recorder(setup.MODELS / "wake" / "silero_vad.onnx", settings.silence_seconds),
            Transcriber(setup.whisper_path(settings.whisper_model), settings.whisper_device, settings.whisper_language),
            speaker=_speaker(settings, warn), wake=wake, push_to_talk=push_to_talk, keyboard=keyboard,
            on_typed=on_typed, notify=notify,
            follow_up_seconds=settings.follow_up_seconds, chime=settings.voice_chime, log=voice_log)
    finally:
        if push_to_talk:
            push_to_talk.close()
        mic.close()
        voice_log.close()


def run(agent: Agent, brain: Optional[Brain], settings: Settings,
        on_ready: Callable[[VoiceAssistant], None] = lambda assistant: None) -> None:
    """Voice in the console. Runs until you leave. Raises AgentError if voice can't work at all."""
    with open_voice(agent, settings, lambda text: text_mode.answer_speech(agent, brain, text),
                    lambda line: text_mode.handle_line(agent, brain, line), LineReader()) as assistant:
        agent.ask = assistant.confirm
        on_ready(assistant)
        print(f"Microphone: {assistant.mic.name}. Audio is processed on this laptop and never saved.")
        assistant.run()
