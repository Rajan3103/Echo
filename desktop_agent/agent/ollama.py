"""Finding and downloading Ollama models."""
import json
import threading
from typing import Callable, Optional

import httpx

from .errors import AgentError

DOWNLOAD_PAGE = "https://ollama.com/download"


def models(url: str) -> Optional[list[str]]:
    """The names of the downloaded models, or None if Ollama doesn't answer."""
    try:
        return sorted(str(m["name"]) for m in httpx.get(f"{url.rstrip('/')}/api/tags", timeout=3).json()["models"])
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError):
        return None


def has(found: list[str], model: str) -> bool:
    return (model if ":" in model else f"{model}:latest") in found


def pull(url: str, model: str, report: Callable[[str], None], cancel: threading.Event) -> None:
    """Asks Ollama to download a model. A cancelled download continues where it was the next time."""
    try:
        with httpx.stream("POST", f"{url.rstrip('/')}/api/pull", json={"model": model},
                          timeout=httpx.Timeout(10, read=120)) as response:
            status = ""
            for line in response.iter_lines():
                if cancel.is_set():
                    raise AgentError("The download was cancelled.")
                if not line.strip():
                    continue
                data = json.loads(line)
                if data.get("error"):
                    raise AgentError(f"Ollama couldn't download {model}: {str(data['error'])[:200]}")
                status = str(data.get("status", ""))
                if data.get("total"):
                    report(f"{model}: {data.get('completed', 0) / 1e6:,.0f} of {data['total'] / 1e6:,.0f} MB")
                elif status:
                    report(f"{model}: {status}")
            if status != "success":
                raise AgentError(f"Ollama stopped before {model} was complete. Try again.")
    except (httpx.HTTPError, ValueError) as e:
        raise AgentError(f"The download of {model} stopped: {type(e).__name__}. Is Ollama running?") from e
