import uuid

from tests.conftest import API, PASSWORD


def _register(client, email, password=PASSWORD):
    return client.post(
        f"{API}/auth/register", json={"email": email, "password": password, "full_name": "Ada"}
    )


def _login(client, email, password=PASSWORD):
    return client.post(f"{API}/auth/login", data={"username": email, "password": password})


def _email():
    return f"{uuid.uuid4().hex}@example.com"


def test_register(client):
    email = _email()
    response = _register(client, email)
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == email
    assert body["is_active"] is True
    assert "password" not in response.text


def test_register_rejects_duplicate_and_invalid_email(client):
    email = _email()
    assert _register(client, email).status_code == 200
    assert _register(client, email).status_code == 400
    assert _register(client, "not-an-email").status_code == 422


def test_login_token_works(client):
    email = _email()
    _register(client, email)
    response = _login(client, email)
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = client.get(f"{API}/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_login_rejects_bad_credentials(client):
    email = _email()
    _register(client, email)
    assert _login(client, email, "wrong").status_code == 400
    assert _login(client, _email()).status_code == 400


def test_repeated_logins_and_refresh(client):
    # Logins in the same second must not produce identical refresh tokens
    email = _email()
    _register(client, email)
    responses = [_login(client, email) for _ in range(3)]
    assert [r.status_code for r in responses] == [200, 200, 200]
    tokens = [r.json()["refresh_token"] for r in responses]
    assert len(set(tokens)) == 3
    response = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens[0]})
    assert response.status_code == 200


def test_users_me_requires_auth_and_updates(client, auth):
    assert client.get(f"{API}/users/me").status_code == 401
    response = client.patch(f"{API}/users/me", headers=auth, json={"full_name": "Grace"})
    assert response.status_code == 200
    assert client.get(f"{API}/users/me", headers=auth).json()["full_name"] == "Grace"
