from alembic import command

from tests.conftest import API


def test_app_starts_without_redis(client):
    assert client.get("/").status_code == 200
    assert client.get(f"{API}/health").json()["status"] == "ok"


def test_openapi_includes_users_and_tools(client):
    paths = client.get(f"{API}/openapi.json").json()["paths"]
    assert f"{API}/users/me" in paths
    assert f"{API}/tools" in paths


def test_migrations_match_models(client, alembic_config):
    # Raises if autogenerate would produce any further change
    command.check(alembic_config)
