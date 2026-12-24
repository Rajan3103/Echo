from app.db.session import async_session_maker
from app.services.tools.engine import ToolExecutionEngine
from tests.conftest import API


def _tools(client, headers):
    response = client.get(f"{API}/tools", headers=headers)
    assert response.status_code == 200, response.text
    return {t["name"]: t for t in response.json()}


def test_list_tools(client, auth):
    assert client.get(f"{API}/tools").status_code == 401
    tools = _tools(client, auth)
    assert tools["calculator"]["requires_permission"] is False
    assert tools["calculator"]["is_allowed"] is True
    assert tools["terminal"]["risk_level"] == "HIGH"
    assert tools["terminal"]["requires_permission"] is True
    assert tools["terminal"]["is_allowed"] is False


def test_grant_and_revoke_are_per_user_and_enforced(client, auth, new_user):
    other = new_user()
    user_id = client.get(f"{API}/users/me", headers=auth).json()["id"]

    def engine_allows():
        async def check():
            async with async_session_maker() as db:
                return await ToolExecutionEngine(db, user_id)._check_permission("terminal", "HIGH")
        return client.portal.call(check)

    assert engine_allows() is False
    for _ in range(2):  # granting twice is harmless
        response = client.post(f"{API}/tools/terminal/grant", headers=auth)
        assert response.json() == {"tool_name": "terminal", "is_granted": True}
    assert _tools(client, auth)["terminal"]["is_allowed"] is True
    assert _tools(client, other)["terminal"]["is_allowed"] is False
    assert engine_allows() is True

    response = client.post(f"{API}/tools/terminal/revoke", headers=auth)
    assert response.json() == {"tool_name": "terminal", "is_granted": False}
    assert _tools(client, auth)["terminal"]["is_allowed"] is False
    assert engine_allows() is False


def test_grant_rejects_unknown_and_low_risk_tools(client, auth):
    assert client.post(f"{API}/tools/nope/grant", headers=auth).status_code == 404
    assert client.post(f"{API}/tools/calculator/revoke", headers=auth).status_code == 400
