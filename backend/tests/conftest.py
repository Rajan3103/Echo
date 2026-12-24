import os
import tempfile
import uuid
from pathlib import Path

# Must be set before anything imports app.core.config.
# Set TEST_DATABASE_URL to an EMPTY database to run against Postgres instead of SQLite.
_tmp = tempfile.TemporaryDirectory(prefix="echo-tests-", ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", f"sqlite+aiosqlite:///{Path(_tmp.name).as_posix()}/test.db"
)
# Nothing listens on port 1: the tests must not depend on Redis or Chroma
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
os.environ["CHROMADB_URL"] = "http://127.0.0.1:1"
os.environ["OPENAI_API_KEY"] = ""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
API = "/api/v1"
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def alembic_config():
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return config


@pytest.fixture(scope="session")
def client(alembic_config):
    """The real app, run through its startup hook on a database built by the migrations."""
    command.upgrade(alembic_config, "head")
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def new_user(client):
    """Registers and logs in a fresh user, returning their auth headers."""
    def _new_user():
        email = f"{uuid.uuid4().hex}@example.com"
        response = client.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD})
        assert response.status_code == 200, response.text
        response = client.post(f"{API}/auth/login", data={"username": email, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}
    return _new_user


@pytest.fixture
def auth(new_user):
    return new_user()
