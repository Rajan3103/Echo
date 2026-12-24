import pytest
from pydantic import ValidationError

from agent.apps import App, AppCatalog


def test_shipped_allowlist_loads(catalog):
    assert catalog.get("vscode").name == "VS Code"
    assert catalog.website("Gmail") == "https://mail.google.com"


@pytest.mark.parametrize("fields", [
    {"exe": "cmd.exe"}, {"exe": "C:\\Windows\\System32\\cmd.exe"}, {"exe": "x.exe", "processes": ["PowerShell.exe"]},
    {"exe": "x.exe /c calc"}, {"exe": "x.bat"}, {"exe": "..\\x.exe"}, {}, {"exe": "x.exe", "aumid": "X"},
    {"exe": "x.exe", "arguments": "--flag"},
])
def test_bad_allowlist_entries_are_rejected(fields):
    with pytest.raises(ValidationError):
        App(**{"name": "X", "processes": ["x.exe"], **fields})


def test_duplicate_names_are_rejected():
    app = App(name="X", exe="x.exe", processes=["x.exe"])
    with pytest.raises(ValueError, match="two apps"):
        AppCatalog([app, app], {})
