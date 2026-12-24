"""The Ollama and OpenAI clients, with HTTP mocked."""
import httpx
import pytest

from agent import models
from agent.config import Settings
from agent.errors import AgentError
from agent.models import ModelError, OllamaModel, OpenAIModel, ToolCall, create_model

TOOLS = [{"type": "function", "function": {"name": "open_app", "description": "d", "parameters": {"type": "object"}}}]
MESSAGES = [
    {"role": "user", "content": "open chrome"},
    {"role": "assistant", "content": "", "tool_calls": [ToolCall("call_1", "open_app", {"app": "chrome"})]},
    {"role": "tool", "call_id": "call_1", "name": "open_app", "content": "{}"},
]


@pytest.fixture
def http(monkeypatch):
    class Http:
        status, body, error, sent = 200, {}, None, None

        def post(self, url, json, headers, timeout):
            self.sent = {"url": url, "json": json, "headers": headers, "timeout": timeout}
            if self.error:
                raise self.error
            return httpx.Response(self.status, **({"text": self.body} if isinstance(self.body, str) else {"json": self.body}))
    fake = Http()
    monkeypatch.setattr(models.httpx, "post", fake.post)
    return fake


@pytest.fixture(params=["ollama", "openai"])
def model(request):
    return OllamaModel("http://localhost:11434/", "m", 8192) if request.param == "ollama" else OpenAIModel("sk-secret", "m")


def test_ollama_round_trip(http):
    http.body = {"message": {"role": "assistant", "content": "<think>hm</think>", "tool_calls": [
        {"function": {"name": "open_app", "arguments": {"app": "word"}}}]}}
    reply = OllamaModel("http://localhost:11434/", "m", 8192, think=False).chat("sys", MESSAGES, TOOLS, 9)
    assert reply.tool_calls == [ToolCall("call_0", "open_app", {"app": "word"})] and reply.text == ""
    body = http.sent["json"]
    assert http.sent["url"] == "http://localhost:11434/api/chat" and http.sent["timeout"] == 9
    assert body["stream"] is False and body["think"] is False and body["options"]["num_ctx"] == 8192
    assert body["messages"] == [
        {"role": "system", "content": "sys"}, {"role": "user", "content": "open chrome"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"type": "function", "function": {"name": "open_app", "arguments": {"app": "chrome"}}}]},
        {"role": "tool", "tool_name": "open_app", "content": "{}"},
    ]


@pytest.mark.parametrize("content, is_call", [
    ('{"name": "open_app", "arguments": {"app": "x"}}', True),
    ('<tool_call>\n{"name": "open_app", "arguments": {"app": "x"}}\n</tool_call>', True),
    ('{"name": "rm", "arguments": {}}', False), ("Hello.", False), ("42", False),
])
def test_ollama_call_written_as_text(http, content, is_call):
    http.body = {"message": {"content": content}}
    reply = OllamaModel("http://x", "m", 8192).chat("s", MESSAGES, TOOLS, 9)
    assert bool(reply.tool_calls) == is_call and bool(reply.text) != is_call


def test_openai_round_trip(http):
    http.body = {"status": "completed", "output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [{"type": "output_text", "text": "One moment."}]},
        {"type": "function_call", "call_id": "c9", "name": "open_app", "arguments": '{"app": "word"}'},
        {"type": "function_call", "call_id": "c10", "name": "open_app", "arguments": '{"app": '},
    ]}
    reply = OpenAIModel("sk-secret", "m").chat("sys", MESSAGES, TOOLS, 9)
    assert reply.text == "One moment."
    assert reply.tool_calls == [ToolCall("c9", "open_app", {"app": "word"}), ToolCall("c10", "open_app", '{"app": ')]
    body = http.sent["json"]
    assert http.sent["headers"] == {"Authorization": "Bearer sk-secret"}
    assert body["instructions"] == "sys" and body["store"] is False
    assert body["tools"] == [{"type": "function", "strict": False, "name": "open_app", "description": "d",
                              "parameters": {"type": "object"}}]
    assert body["input"] == [
        {"role": "user", "content": "open chrome"},
        {"type": "function_call", "call_id": "call_1", "name": "open_app", "arguments": '{"app": "chrome"}'},
        {"type": "function_call_output", "call_id": "call_1", "output": "{}"},
    ]


@pytest.mark.parametrize("error", [httpx.ReadTimeout("x"), httpx.ConnectError("x")])
def test_network_errors(http, model, error):
    http.error = error
    with pytest.raises(ModelError):
        model.chat("s", MESSAGES, TOOLS, 9)


@pytest.mark.parametrize("status, body", [(500, "<html>"), (200, "nonsense"), (400, {"error": "bad"}), (429, {"error": {"message": "slow down"}})])
def test_bad_responses(http, model, status, body):
    http.status, http.body = status, body
    with pytest.raises(ModelError):
        model.chat("s", MESSAGES, TOOLS, 9)


def test_helpful_messages(http):
    http.status, http.body = 404, {"error": "not found"}
    with pytest.raises(ModelError, match="ollama pull m"):
        OllamaModel("http://x", "m", 8192).chat("s", MESSAGES, TOOLS, 9)
    http.status = 401
    with pytest.raises(ModelError, match="API key") as error:
        OpenAIModel("sk-secret", "m").chat("s", MESSAGES, TOOLS, 9)
    assert "sk-secret" not in str(error.value)


# --- Settings ---

def _load(tmp_path, text, **environ):
    path = tmp_path / ".env"
    path.write_text(text)
    return Settings.load(path, environ)


def test_provider_comes_from_env_file(tmp_path):
    assert isinstance(create_model(_load(tmp_path, "")), OllamaModel)
    assert isinstance(create_model(_load(tmp_path, "AI_PROVIDER=OpenAI\nOPENAI_API_KEY=sk-1")), OpenAIModel)
    assert create_model(_load(tmp_path, "AI_PROVIDER=none")) is None


def test_env_file_values(tmp_path):
    settings = _load(tmp_path, "MAX_STEPS=3\nOLLAMA_THINK=\nOLLAMA_MODEL=a", OLLAMA_MODEL="b")
    assert (settings.max_steps, settings.ollama_think, settings.ollama_model) == (3, None, "b")


@pytest.mark.parametrize("text", ["AI_PROVIDER=magic", "MAX_STEPS=0", "AI_PROVIDER=openai", "OLLAMA_URL=file:///x",
                                  "OPENAI_API_KEY=sk-secret\nMAX_STEPS=many"])
def test_bad_settings_are_explained_without_the_key(tmp_path, text):
    with pytest.raises(AgentError) as error:
        _load(tmp_path, text)
    assert "sk-secret" not in str(error.value)


def test_example_file_is_valid(tmp_path):
    from agent.config import DEFAULT_PATH
    assert _load(tmp_path, DEFAULT_PATH.with_name(".env.example").read_text()).ai_provider == "ollama"
