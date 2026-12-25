"""Downloads the voice models once. The only part of voice that uses the network, and it sends no audio."""
from pathlib import Path
from typing import Callable

import httpx

from .. import paths
from ..config import Settings
from ..errors import AgentError

MODELS = paths.MODELS
_WAKE_URL = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
_HELPERS = ("melspectrogram.onnx", "embedding_model.onnx", "silero_vad.onnx")
READY_MADE = {"hey_jarvis": "hey_jarvis_v0.1.onnx", "alexa": "alexa_v0.1.onnx", "hey_mycroft": "hey_mycroft_v0.1.onnx"}


def wake_model_path(name: str) -> Path:
    """A ready-made name, or the path to your own .onnx file."""
    if name in READY_MADE:
        return MODELS / "wake" / READY_MADE[name]
    path = Path(name)
    if path.suffix != ".onnx":
        raise AgentError(f"WAKE_WORD must be one of {', '.join(READY_MADE)}, or the path to an .onnx file.")
    return path if path.is_absolute() else MODELS.parent / path


def whisper_path(name: str) -> Path:
    return Path(name) if Path(name).is_absolute() else MODELS / "whisper" / name


def piper_path(name: str) -> Path:
    return MODELS / "piper" / f"{name}.onnx"


def missing(settings: Settings) -> list[Path]:
    """Files voice can't work without. Piper isn't listed, because Windows voices can replace it."""
    needed = [MODELS / "wake" / name for name in _HELPERS]
    needed += [wake_model_path(settings.wake_word), whisper_path(settings.whisper_model) / "model.bin"]
    return [path for path in needed if not path.exists()]


def downloaded_bytes() -> int:
    """Everything in the models folder, including unfinished files, to show progress."""
    total = 0
    for file in MODELS.rglob("*"):
        try:
            total += file.stat().st_size if file.is_file() else 0
        except OSError:
            pass  # just renamed
    return total


def _download(url: str, target: Path, report: Callable[[str], None]) -> None:
    if target.exists():
        return
    report(f"Downloading {target.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    with httpx.stream("GET", url, follow_redirects=True, timeout=60) as response:
        response.raise_for_status()
        with part.open("wb") as file:
            for data in response.iter_bytes():
                file.write(data)
    part.replace(target)  # so that a broken download never looks complete


def download(settings: Settings, report: Callable[[str], None] = print) -> None:
    names = [*_HELPERS, *([READY_MADE[settings.wake_word]] if settings.wake_word in READY_MADE else [])]
    try:
        for name in names:
            _download(_WAKE_URL + name, MODELS / "wake" / name, report)
        whisper = whisper_path(settings.whisper_model)
        if not (whisper / "model.bin").exists():
            report(f"Downloading Whisper {settings.whisper_model}")
            from faster_whisper import download_model
            download_model(settings.whisper_model, output_dir=str(whisper))
        if settings.tts_engine == "piper" and not piper_path(settings.piper_voice).exists():
            report(f"Downloading Piper voice {settings.piper_voice}")
            try:
                from piper_tts.download_voices import download_voice
            except ImportError:
                from piper.download_voices import download_voice
            (MODELS / "piper").mkdir(parents=True, exist_ok=True)
            download_voice(settings.piper_voice, MODELS / "piper")
    except Exception as e:
        raise AgentError(f"The download failed: {type(e).__name__}: {e}") from e
    report("Voice is ready.")
