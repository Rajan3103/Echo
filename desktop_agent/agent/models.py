"""Language model clients. Both speak one neutral message format, so the brain can't tell them apart.

Messages are dicts with a role:
  user       content
  assistant  content, tool_calls (a list of ToolCall)
  tool       call_id, name, content
"""
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

import httpx

from .config import Settings
from .errors import AgentError


class ModelError(AgentError):
    """The model couldn't be reached or gave an unusable answer."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: Any  # not validated yet: whatever the model sent


@dataclass(frozen=True)
class ModelReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class Model(Protocol):
    def chat(self, system: str, messages: list[dict], tools: list[dict], timeout: float) -> ModelReply: ...


def _post(url: str, body: dict, headers: dict, timeout: float, unreachable: str) -> httpx.Response:
    try:
        return httpx.post(url, json=body, headers=headers, timeout=timeout)
    except httpx.TimeoutException:
        raise ModelError("The model took too long to answer.") from None
    except httpx.HTTPError:
        raise ModelError(unreachable) from None


def _json(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ModelError(f"The model server sent an unreadable answer (HTTP {response.status_code}).")
    return data


def _arguments(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value or "{}")
        except json.JSONDecodeError:
            return value  # reported to the model as invalid
    return {} if value is None else value


class OllamaModel:
    def __init__(self, url: str, model: str, context_tokens: int, think: Optional[bool] = None):
        self.url, self.model, self.context_tokens, self.think = url.rstrip("/"), model, context_tokens, think

    def chat(self, system: str, messages: list[dict], tools: list[dict], timeout: float) -> ModelReply:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *map(self._message, messages)],
            "tools": tools,
            "stream": False,
            # Ollama defaults to 4k tokens on small GPUs and silently drops what doesn't fit
            "options": {"num_ctx": self.context_tokens, "temperature": 0.3},
        }
        if self.think is not None:
            body["think"] = self.think
        response = _post(f"{self.url}/api/chat", body, {}, timeout,
                         f"I can't reach Ollama at {self.url}. Is it installed and running?")
        if response.status_code == 404:
            raise ModelError(f"Ollama doesn't have the model '{self.model}'. Run: ollama pull {self.model}")
        data = _json(response)
        if response.status_code != 200:
            raise ModelError(f"Ollama reported an error: {str(data.get('error'))[:300]}")
        message = data.get("message")
        if not isinstance(message, dict):
            raise ModelError("Ollama sent an answer without a message.")
        calls = []
        for index, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function") or {}
            calls.append(ToolCall(f"call_{index}", str(function.get("name")), _arguments(function.get("arguments"))))
        text = re.sub(r"<think>.*?</think>", "", message.get("content") or "", flags=re.DOTALL).strip()
        if not calls and (call := self._call_written_as_text(text, tools)):
            return ModelReply("", [call])
        return ModelReply(text, calls)

    @staticmethod
    def _message(message: dict) -> dict:
        if message["role"] == "tool":
            return {"role": "tool", "tool_name": message["name"], "content": message["content"]}
        result = {"role": message["role"], "content": message["content"]}
        if message.get("tool_calls"):
            result["tool_calls"] = [
                {"type": "function", "function": {
                    "name": call.name, "arguments": call.arguments if isinstance(call.arguments, dict) else {}}}
                for call in message["tool_calls"]]
        return result

    @staticmethod
    def _call_written_as_text(text: str, tools: list[dict]) -> Optional[ToolCall]:
        """Small models sometimes answer with the JSON of a tool call instead of making it."""
        text = re.sub(r"^(<tool_call>|```(json)?)\s*|\s*(</tool_call>|```)$", "", text.strip())
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        names = {tool["function"]["name"] for tool in tools}
        if isinstance(data, dict) and set(data) == {"name", "arguments"} and data["name"] in names:
            return ToolCall("call_0", data["name"], _arguments(data["arguments"]))
        return None


class OpenAIModel:
    """Uses the Responses API, which current OpenAI models require for tool calling."""
    URL = "https://api.openai.com/v1/responses"

    def __init__(self, api_key: str, model: str):
        self._api_key, self.model = api_key, model

    def chat(self, system: str, messages: list[dict], tools: list[dict], timeout: float) -> ModelReply:
        body = {
            "model": self.model,
            "instructions": system,
            "input": [item for message in messages for item in self._items(message)],
            "tools": [{"type": "function", "strict": False, **tool["function"]} for tool in tools],
            "store": False,
        }
        response = _post(self.URL, body, {"Authorization": f"Bearer {self._api_key}"}, timeout,
                         "I can't reach OpenAI. Is the internet connection working?")
        if response.status_code == 401:
            raise ModelError("OpenAI rejected the API key. Check OPENAI_API_KEY in .env.")
        data = _json(response)
        if response.status_code != 200:
            error = data.get("error")
            detail = error.get("message") if isinstance(error, dict) else error
            raise ModelError(f"OpenAI reported an error (HTTP {response.status_code}): {str(detail)[:300]}")
        if data.get("status") not in (None, "completed"):
            raise ModelError("OpenAI's answer was cut short.")
        text, calls = [], []
        for item in data.get("output") or []:
            if item.get("type") == "function_call":
                calls.append(ToolCall(str(item.get("call_id")), str(item.get("name")), _arguments(item.get("arguments"))))
            elif item.get("type") == "message":
                text += [part.get("text") or part.get("refusal") or "" for part in item.get("content") or []]
        return ModelReply("".join(text).strip(), calls)

    @staticmethod
    def _items(message: dict) -> list[dict]:
        if message["role"] == "tool":
            return [{"type": "function_call_output", "call_id": message["call_id"], "output": message["content"]}]
        items = [{"role": message["role"], "content": message["content"]}] if message["content"] else []
        return items + [{"type": "function_call", "call_id": call.id, "name": call.name,
                         "arguments": json.dumps(call.arguments)} for call in message.get("tool_calls") or []]


def create_model(settings: Settings) -> Optional[Model]:
    if settings.ai_provider == "ollama":
        return OllamaModel(settings.ollama_url, settings.ollama_model,
                           settings.ollama_context_tokens, settings.ollama_think)
    if settings.ai_provider == "openai":
        return OpenAIModel(settings.openai_api_key.get_secret_value(), settings.openai_model)
    return None
