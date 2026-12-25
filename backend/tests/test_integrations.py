"""Services that aren't connected say so. They never return invented data."""
import pytest

from app.services.tools.base import IntegrationNotSetUp
from app.services.tools.registry import ToolRegistry
from tests.conftest import API


@pytest.mark.parametrize("name, arguments", [
    ("read_email", {}), ("send_email", {"recipient": "a@example.com", "subject": "x", "body": "x"}),
    ("organize_email", {"email_id": "1", "action": "archive"}), ("list_events", {}),
    ("create_event", {"title": "x", "start_time": "2026-07-20T14:00:00Z", "end_time": "2026-07-20T15:00:00Z"}),
    ("update_delete_event", {"event_id": "mock_event_1", "action": "delete"}), ("spotify", {"action": "play"}),
])
def test_tools_say_they_are_not_set_up(client, name, arguments):
    tool = ToolRegistry.get_instance().get_tool(name)
    assert "use_mock" not in tool.parameters.model_fields
    with pytest.raises(IntegrationNotSetUp, match="isn't set up"):
        client.portal.call(lambda: tool().execute(**arguments))


@pytest.mark.parametrize("method, path, body", [
    ("GET", "email/inbox", None), ("POST", "email/summarize", {}), ("GET", "calendar/agenda", None),
    ("GET", "calendar/briefing", None), ("POST", "calendar/free-time", {"intent": "lunch"}),
    ("POST", "calendar/schedule", {"intent": "lunch"}),
])
def test_api_says_it_is_not_set_up(client, method, path, body):
    response = client.request(method, f"{API}/{path}", json=body)
    assert response.status_code == 503 and "isn't set up" in response.json()["detail"]


def test_sending_email_needs_approval():
    assert ToolRegistry.get_instance().get_tool("send_email").risk_level == "HIGH"


def test_web_search_is_the_real_one():
    """A mock with the same name used to replace it."""
    assert ToolRegistry.get_instance().get_tool("web_search").__module__.endswith("research_tools")
