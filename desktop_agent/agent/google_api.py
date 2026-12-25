"""Google Calendar and Gmail, through Google's official APIs with the smallest useful access."""
import base64
import html
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.message import EmailMessage
from html.parser import HTMLParser
from typing import Any, Optional
from urllib.parse import quote

import httpx

from .errors import AgentError
from .oauth import Account, Provider

_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
_OFFLINE = {"access_type": "offline", "prompt": "consent"}
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
READ_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
CALENDAR = Provider("google_calendar", "Google Calendar", "google", _AUTH, _TOKEN, (CALENDAR_SCOPE,), _OFFLINE)
GMAIL = Provider("gmail", "Gmail", "google", _AUTH, _TOKEN, (READ_SCOPE, SEND_SCOPE), _OFFLINE)


def _data(response: httpx.Response, title: str) -> dict[str, Any]:
    try:
        data = response.json() if response.content else {}
    except ValueError:
        data = None
    if response.is_success and isinstance(data, dict):
        return data
    error = data.get("error") if isinstance(data, dict) else None
    detail = str(error.get("message", ""))[:300] if isinstance(error, dict) else ""
    if response.is_success:
        raise AgentError(f"{title} sent an unreadable answer.")
    raise AgentError(f"{title} reported an error (HTTP {response.status_code}). {detail}".strip())


@dataclass(frozen=True)
class Event:
    id: str
    title: str
    start: datetime
    end: datetime
    all_day: bool = False
    place: str = ""
    guests: int = 0


def _moment(value: dict[str, str]) -> datetime:
    if "date" in value:
        return datetime.fromisoformat(value["date"])
    return datetime.fromisoformat(value["dateTime"]).astimezone().replace(tzinfo=None)


def _local(moment: datetime) -> str:
    return moment.astimezone().isoformat(timespec="seconds")  # with this laptop's offset on that day


class Calendar:
    """Your main calendar. All times are local."""
    _URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"

    def __init__(self, account: Account):
        self.account = account

    def _call(self, method: str, url: str = _URL, **options: Any) -> dict[str, Any]:
        return _data(self.account.request(method, url, CALENDAR_SCOPE, **options), "Google Calendar")

    def list_events(self, start: datetime, end: datetime) -> list[Event]:
        events, page = [], None
        while True:
            params = {"timeMin": _local(start), "timeMax": _local(end), "singleEvents": "true", "orderBy": "startTime",
                      "maxResults": "250", **({"pageToken": page} if page else {})}
            data = self._call("GET", params=params)
            events += [self._event(e) for e in data.get("items", []) if "start" in e]
            page = data.get("nextPageToken")
            if not page:
                return events

    @staticmethod
    def _event(data: dict[str, Any]) -> Event:
        return Event(data["id"], data.get("summary") or "(no title)", _moment(data["start"]), _moment(data["end"]),
                     "date" in data["start"], data.get("location", ""), len(data.get("attendees", [])))

    def create_event(self, title: str, start: datetime, end: datetime, place: str = "") -> Event:
        body = {"summary": title, "start": {"dateTime": _local(start)}, "end": {"dateTime": _local(end)},
                **({"location": place} if place else {})}
        return self._event(self._call("POST", json=body))

    def update_event(self, event: Event, title: Optional[str] = None, start: Optional[datetime] = None) -> Event:
        body: dict[str, Any] = {"summary": title} if title else {}
        if start:
            body |= {"start": {"dateTime": _local(start), "date": None},
                     "end": {"dateTime": _local(start + (event.end - event.start)), "date": None}}
        return self._event(self._call("PATCH", f"{self._URL}/{quote(event.id, safe='')}", json=body,
                                      params={"sendUpdates": "none"}))

    def delete_event(self, event: Event) -> None:
        self._call("DELETE", f"{self._URL}/{quote(event.id, safe='')}", params={"sendUpdates": "none"})


class _Text(HTMLParser):
    """The readable text of an HTML email. Nothing in it is loaded or run."""

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        self._skip += tag in ("style", "script", "head", "title")
        if tag in ("br", "p", "div", "tr", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head", "title"):
            self._skip = max(0, self._skip - 1)

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _tidy(text: str) -> str:
    return re.sub(r"\s*\n\s*\n\s*", "\n\n", re.sub(r"[ \t\r\u200b\u200c\xa0]+", " ", text)).strip()


@dataclass(frozen=True)
class Email:
    id: str
    sender: str
    subject: str
    date: datetime
    unread: bool
    text: str  # the start of it in a list, all of it when read


class Gmail:
    _URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"

    def __init__(self, account: Account):
        self.account = account

    def _get(self, path: str = "", **params: Any) -> dict[str, Any]:
        return _data(self.account.request("GET", self._URL + path, READ_SCOPE, params=params), "Gmail")

    def list_emails(self, query: str, limit: int) -> list[Email]:
        """query works like the Gmail search box."""
        found = self._get(q=query, maxResults=limit).get("messages", [])
        return [self._email(self._get(f"/{quote(m['id'], safe='')}", format="metadata",
                                      metadataHeaders=["From", "Subject"])) for m in found]

    def read_email(self, query: str) -> Optional[Email]:
        """The newest match in full."""
        found = self._get(q=query, maxResults=1).get("messages", [])
        if not found:
            return None
        data = self._get(f"/{quote(found[0]['id'], safe='')}", format="full")
        email = self._email(data)
        return Email(email.id, email.sender, email.subject, email.date, email.unread, self._body(data) or email.text)

    @staticmethod
    def _email(data: dict[str, Any]) -> Email:
        headers = {h["name"].lower(): h["value"] for h in (data.get("payload") or {}).get("headers", [])}

        def header(name: str) -> str:
            try:
                return str(make_header(decode_header(headers.get(name, ""))))
            except (ValueError, LookupError):
                return headers.get(name, "")
        return Email(data["id"], header("from") or "(unknown)", header("subject") or "(no subject)",
                     datetime.fromtimestamp(int(data.get("internalDate", 0)) / 1000), "UNREAD" in data.get("labelIds", []),
                     html.unescape(data.get("snippet", "")))

    @staticmethod
    def _body(data: dict[str, Any]) -> str:
        texts: dict[str, list[str]] = {"text/plain": [], "text/html": []}

        def visit(part: dict[str, Any]) -> None:
            content = (part.get("body") or {}).get("data")
            if content and part.get("mimeType") in texts and not part.get("filename"):
                raw = base64.urlsafe_b64decode(content + "=" * (-len(content) % 4))
                texts[part["mimeType"]].append(raw.decode("utf-8", "replace"))
            for child in part.get("parts", []):
                visit(child)
        visit(data.get("payload") or {})
        if plain := _tidy("\n".join(texts["text/plain"])):
            return plain
        reader = _Text()
        reader.feed("\n".join(texts["text/html"]))
        return _tidy("".join(reader.parts))

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["To"], message["Subject"] = to, subject  # refuses line breaks, which could add recipients
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        _data(self.account.request("POST", f"{self._URL}/send", SEND_SCOPE, json={"raw": raw}), "Gmail")


def today() -> datetime:
    return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)


def day_after(day: datetime, days: int = 1) -> datetime:
    return day.replace(hour=0, minute=0) + timedelta(days=days)
