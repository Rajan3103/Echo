"""Sign-ins and keys, in the Windows Credential Manager. Windows encrypts them for your user account."""
import json
from typing import Any, Optional, Protocol

import pywintypes
import win32cred

from . import paths
from .errors import AgentError

# Apart, so that uninstalling the app keeps the sign-ins of a copy you run from source
_PREFIX = "Echo Desktop Agent (installed)/" if paths.FROZEN else "Echo Desktop Agent/"
_NOT_FOUND = 1168
_MAX_BYTES = 2560


class Vault(Protocol):
    def get(self, name: str) -> Optional[dict[str, Any]]: ...
    def set(self, name: str, value: dict[str, Any]) -> None: ...
    def delete(self, name: str) -> None: ...


class WindowsVault:
    def get(self, name: str) -> Optional[dict[str, Any]]:
        try:
            blob = win32cred.CredRead(_PREFIX + name, win32cred.CRED_TYPE_GENERIC)["CredentialBlob"]
            value = json.loads(blob.decode("utf-16-le"))
        except pywintypes.error as e:
            if e.winerror == _NOT_FOUND:
                return None
            raise AgentError(f"Windows Credential Manager can't be read: {e.strerror}") from e
        except ValueError:
            return None  # changed by something else: treat it as not set up
        return value if isinstance(value, dict) else None

    def set(self, name: str, value: dict[str, Any]) -> None:
        text = json.dumps(value)
        if len(text.encode("utf-16-le")) > _MAX_BYTES:
            raise AgentError("That is too long for the Windows Credential Manager.")
        try:
            win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": _PREFIX + name, "UserName": "Echo",
                                 "CredentialBlob": text, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE})
        except pywintypes.error as e:
            raise AgentError(f"Windows Credential Manager refused to save it: {e.strerror}") from e

    def delete(self, name: str) -> None:
        try:
            win32cred.CredDelete(_PREFIX + name, win32cred.CRED_TYPE_GENERIC)
        except pywintypes.error as e:
            if e.winerror != _NOT_FOUND:
                raise AgentError(f"Windows Credential Manager refused to delete it: {e.strerror}") from e

    def delete_all(self) -> None:
        try:
            found = win32cred.CredEnumerate(_PREFIX + "*", 0)
        except pywintypes.error as e:
            if e.winerror == _NOT_FOUND:
                return
            raise AgentError(f"Windows Credential Manager can't be read: {e.strerror}") from e
        for entry in found:
            self.delete(entry["TargetName"].removeprefix(_PREFIX))
