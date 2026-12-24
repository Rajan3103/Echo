import json

import pytest

from app.services import llm, memory_service
from tests.conftest import API


@pytest.fixture
def llm_calls(monkeypatch):
    """Replaces only the Ollama network call; records the messages each turn sends."""
    calls = []

    async def fake_ollama(messages, model="llama3"):
        calls.append(messages)
        for part in ("reply ", str(len(calls))):
            yield "data: " + json.dumps({"content": part}) + "\n\n"

    async def no_memories(user_id, query, limit=5):
        return []

    monkeypatch.setattr(llm, "stream_ollama", fake_ollama)
    monkeypatch.setattr(memory_service, "search_memories", no_memories)
    return calls


def _conversation(client, auth, **fields):
    response = client.post(f"{API}/chat/conversations", headers=auth, json=fields)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _send(client, auth, conv_id, message, provider="ollama"):
    response = client.post(
        f"{API}/chat/stream",
        headers=auth,
        json={"conversation_id": conv_id, "message": message, "provider": provider, "model": "llama3"},
    )
    assert response.status_code == 200, response.text
    return response.text


def _messages(client, auth, conv_id):
    response = client.get(f"{API}/chat/conversations/{conv_id}/messages", headers=auth)
    assert response.status_code == 200
    return [(m["role"], m["content"]) for m in response.json()]


def test_chat_streams_and_saves_reply(client, auth, llm_calls):
    conv_id = _conversation(client, auth)
    body = _send(client, auth, conv_id, "hello")
    assert body.endswith("data: [DONE]\n\n")
    expected = [("user", "hello"), ("assistant", "reply 1")]
    assert _messages(client, auth, conv_id) == expected

    listed = client.get(f"{API}/chat/conversations", headers=auth)
    assert listed.status_code == 200
    assert [(m["role"], m["content"]) for m in listed.json()[0]["messages"]] == expected


def test_llm_gets_latest_20_messages_oldest_first(client, auth, llm_calls):
    conv_id = _conversation(client, auth)
    for i in range(1, 13):
        _send(client, auth, conv_id, f"question {i}")

    # 12 questions + 11 replies are stored when the last call is made
    sent = [m["content"] for m in llm_calls[-1]]
    stored = [content for _, content in _messages(client, auth, conv_id)]
    assert len(stored) == 24
    assert sent == stored[3:23]
    assert sent[-1] == "question 12"


def test_system_prompt_used_without_memories(client, auth, llm_calls):
    conv_id = _conversation(client, auth, system_prompt="Be brief.")
    _send(client, auth, conv_id, "hi")
    assert llm_calls[0][0] == {"role": "system", "content": "Be brief."}


def test_chat_works_when_chroma_is_down(client, auth, llm_calls, monkeypatch):
    monkeypatch.undo()  # real memory search, against a closed port

    async def fake_ollama(messages, model="llama3"):
        yield 'data: {"content": "still here"}\n\n'

    monkeypatch.setattr(llm, "stream_ollama", fake_ollama)
    conv_id = _conversation(client, auth)
    _send(client, auth, conv_id, "hi")
    assert _messages(client, auth, conv_id)[-1] == ("assistant", "still here")


def test_provider_error_is_reported_and_not_saved(client, auth, llm_calls):
    conv_id = _conversation(client, auth)
    body = _send(client, auth, conv_id, "hi", provider="openai")
    assert "OpenAI API key not configured" in body
    assert _messages(client, auth, conv_id) == [("user", "hi")]


def test_conversations_are_private(client, auth, new_user, llm_calls):
    conv_id = _conversation(client, auth)
    other = new_user()
    assert client.get(f"{API}/chat/conversations/{conv_id}/messages", headers=other).status_code == 404
    response = client.post(
        f"{API}/chat/stream", headers=other, json={"conversation_id": conv_id, "message": "hi"}
    )
    assert response.status_code == 404
