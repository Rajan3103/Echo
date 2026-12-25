"""Shows what works on this laptop. Changes nothing, and records nothing."""
import importlib
from typing import Callable, Iterator

from . import ollama, paths
from .config import Settings
from .errors import AgentError
from .services import TITLES, Connections, Services

OK, MISSING, BROKEN = "ok", "--", "!!"
_PARTS = ("PySide6.QtWidgets", "sounddevice", "onnxruntime", "openwakeword.model", "openwakeword.vad", "faster_whisper",
          "ctranslate2", "win32com.client", "win32timezone", "pycaw.pycaw", "screen_brightness_control", "PIL.ImageGrab")
_SPOKEN = "The quick brown fox jumps over the lazy dog."


def _parts() -> Iterator[tuple[str, str]]:
    failed = []
    for name in _PARTS:
        try:
            importlib.import_module(name)
        except Exception as e:
            failed.append(f"{name} ({type(e).__name__}: {e})")
    yield (BROKEN, f"Program parts don't load: {'; '.join(failed)}") if failed else (OK, "All program parts load")


def _windows() -> Iterator[tuple[str, str]]:
    from .windows import WindowsOS
    system = WindowsOS()
    system.prepare_thread()
    for title, read in (("Volume", system.get_volume), ("Brightness", system.get_brightness)):
        try:
            read()
            yield OK, f"{title} control"
        except Exception as e:
            yield MISSING, f"{title} control: {e}"


def _voice(settings: Settings) -> Iterator[tuple[str, str]]:
    from .voice import audio, setup
    for kind, title, wanted in (("input", "Microphone", settings.audio_input), ("output", "Speaker", settings.audio_output)):
        try:
            index = audio.find_device(wanted, kind)
            yield OK, f"{title}: {audio.sd.query_devices(index)['name'].strip()}"
        except Exception as e:
            yield MISSING, f"{title}: {e}"
    if missing := setup.missing(settings):
        yield MISSING, f"Voice files missing: {', '.join(p.name for p in missing)}. Get them with: {paths.command('--setup-voice')}"
        return
    import numpy as np

    from .voice.listen import Recorder, Transcriber, WakeWord
    from .voice.tts import PiperVoice, WindowsVoice
    wake = WakeWord(setup.wake_model_path(settings.wake_word), setup.MODELS / "wake", settings.wake_threshold)
    Recorder(setup.MODELS / "wake" / "silero_vad.onnx", settings.silence_seconds)
    wake.heard(np.zeros(audio.FRAME, dtype=np.int16))
    yield OK, f'Wake word "{wake.phrase}" loads'
    voice, name = WindowsVoice(settings.windows_voice), "Windows"
    if settings.tts_engine == "piper":
        if setup.piper_path(settings.piper_voice).exists():
            voice, name = PiperVoice(setup.piper_path(settings.piper_voice)), "Piper"
        else:
            yield MISSING, "Piper voice file missing, so Echo uses a Windows voice"
    chunks = list(voice.synthesize(_SPOKEN))
    samples, rate = np.concatenate([c for c, _ in chunks]).astype(np.float32), chunks[0][1]
    at = np.arange(0, len(samples), rate / audio.RATE)
    heard = Transcriber(setup.whisper_path(settings.whisper_model), settings.whisper_device, settings.whisper_language
                        ).transcribe(np.interp(at, np.arange(len(samples)), samples).astype(np.int16))
    good = "brown fox" in heard.lower()
    yield (OK if good else BROKEN), f"{name} speaks and Whisper understands it" + ("" if good else f", but heard: {heard!r}")


def _ai(settings: Settings) -> Iterator[tuple[str, str]]:
    if settings.ai_provider == "none":
        yield MISSING, "AI: turned off, direct commands only"
    elif settings.ai_provider == "openai":
        yield OK, f"AI: OpenAI, {settings.openai_model}. The key is saved; this check doesn't use it"
    else:
        found = ollama.models(settings.ollama_url)
        if found is None:
            yield MISSING, f"AI: Ollama doesn't answer at {settings.ollama_url}. Get it from {ollama.DOWNLOAD_PAGE}, or start it"
        elif not ollama.has(found, settings.ollama_model):
            yield MISSING, f"AI: Ollama runs, but needs: ollama pull {settings.ollama_model}"
        else:
            yield OK, f"AI: Ollama, {settings.ollama_model}"


def _services(services: Services, connections: Connections) -> Iterator[tuple[str, str]]:
    yield OK, f"Memory: {len(services.memory.items())} items"
    for name, title in TITLES.items():
        yield (OK, f"{title}: connected") if connections.connected(name) else (MISSING, f"{title}: not set up")


def run(services: Services, connections: Connections, show: Callable[[str], None] = print) -> int:
    """Returns 1 if Echo itself is broken, not if something optional is missing."""
    show(f"Your data: {paths.HOME}")
    broken = False
    try:
        settings = Settings.load()
    except AgentError as e:
        show(f"[{BROKEN}] {e} Correct {paths.ENV}")
        settings, broken = Settings(), True
    for title, part in (("Program", _parts), ("Windows", _windows), ("Voice", lambda: _voice(settings)),
                        ("AI", lambda: _ai(settings)), ("Services", lambda: _services(services, connections))):
        try:
            for mark, text in part():
                broken |= mark == BROKEN
                show(f"[{mark}] {text}")
        except Exception as e:
            broken = True
            show(f"[{BROKEN}] {title}: {type(e).__name__}: {e}")
    show("Something is broken, see !! above." if broken else "Echo itself is fine. -- marks what is optional and not ready.")
    return int(broken)
