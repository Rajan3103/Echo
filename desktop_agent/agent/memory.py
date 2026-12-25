"""What Echo remembers, in a SQLite file on this laptop."""
import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Optional

from .action_log import _PATTERNS
from .errors import AgentError
from .when import describe

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "echo.db"
KINDS = ("preference", "fact", "reminder", "routine")
REPEATS = ("once", "daily", "weekdays", "weekly")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY, text TEXT NOT NULL UNIQUE COLLATE NOCASE, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, text TEXT NOT NULL, due TEXT NOT NULL, repeat TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS routines (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, steps TEXT NOT NULL);
"""
_TABLES = {"preference": "preferences", "fact": "facts", "reminder": "reminders", "routine": "routines"}
_SECRET = re.compile(r"\b(password|passcode|passphrase|pin|pin code|api key|secret key|otp|cvv)\b\s*(number\s*)?(is|=|:)",
                     re.IGNORECASE)


@dataclass(frozen=True)
class Item:
    """One remembered thing, in words."""
    kind: str
    id: int
    label: str  # what it is called when you want to delete it
    text: str


@dataclass(frozen=True)
class Reminder:
    id: int
    text: str
    due: datetime
    repeat: str = "once"

    def next_due(self, now: datetime) -> Optional[datetime]:
        due = self.due
        while self.repeat != "once" and (due <= now or self.repeat == "weekdays" and due.weekday() > 4):
            due += timedelta(days=7 if self.repeat == "weekly" else 1)
        return due if self.repeat != "once" else None


def words(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def refuse_secrets(*texts: str) -> None:
    if any(_SECRET.search(t) or any(p.search(t) for p in _PATTERNS) for t in texts):
        raise AgentError("That looks like a password or key. My memory isn't encrypted, so a password manager is the "
                         "right place for it. I haven't saved it.")


class Memory:
    def __init__(self, path: Path = DEFAULT_PATH):
        self.path = path

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """A connection per use, because tools, the window and the reminder clock run on different threads."""
        db = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.path, timeout=5)
            db.execute("PRAGMA secure_delete = ON")  # overwrites what you delete
            db.executescript(_SCHEMA)
            with db:
                yield db
        except (sqlite3.Error, OSError) as e:
            raise AgentError(f"The memory file {self.path} can't be used: {e}") from e
        finally:
            if db is not None:
                db.close()

    # --- Saving ---

    def add_fact(self, text: str) -> None:
        refuse_secrets(text)
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO facts (text, created) VALUES (?, ?)",
                       (text, datetime.now().isoformat(timespec="seconds")))

    def set_preference(self, name: str, value: str) -> None:
        refuse_secrets(value, f"{name}: {value}")
        with self._db() as db:
            db.execute("INSERT INTO preferences (name, value) VALUES (?, ?) "
                       "ON CONFLICT (name) DO UPDATE SET value = excluded.value", (name, value))

    def add_reminder(self, text: str, due: datetime, repeat: str = "once") -> None:
        refuse_secrets(text)
        with self._db() as db:
            db.execute("INSERT INTO reminders (text, due, repeat) VALUES (?, ?, ?)", (text, due.isoformat(), repeat))

    def add_routine(self, name: str, steps: list[str]) -> None:
        refuse_secrets(name, *steps)
        with self._db() as db:
            if db.execute("SELECT 1 FROM routines WHERE name = ?", (name,)).fetchone():
                raise AgentError(f"There already is a routine called '{name}'. Forget it first to replace it.")
            db.execute("INSERT INTO routines (name, steps) VALUES (?, ?)", (name, json.dumps(steps)))

    # --- Reading ---

    def preferences(self) -> dict[str, str]:
        with self._db() as db:
            return dict(db.execute("SELECT name, value FROM preferences ORDER BY name"))

    def facts(self) -> list[str]:
        """Newest first."""
        with self._db() as db:
            return [row[0] for row in db.execute("SELECT text FROM facts ORDER BY id DESC")]

    def reminders(self) -> list[Reminder]:
        with self._db() as db:
            rows = db.execute("SELECT id, text, due, repeat FROM reminders ORDER BY due").fetchall()
        return [Reminder(i, text, datetime.fromisoformat(due), repeat) for i, text, due, repeat in rows]

    def routines(self) -> dict[str, list[str]]:
        with self._db() as db:
            return {name: json.loads(steps) for name, steps in db.execute("SELECT name, steps FROM routines ORDER BY name")}

    def items(self, kind: Optional[str] = None) -> list[Item]:
        """Everything, for viewing and deleting."""
        with self._db() as db:
            found = [Item("preference", i, name, f"{name}: {value}")
                     for i, name, value in db.execute("SELECT id, name, value FROM preferences ORDER BY name")]
            found += [Item("fact", i, text, text) for i, text in db.execute("SELECT id, text FROM facts ORDER BY id")]
            for i, text, due, repeat in db.execute("SELECT id, text, due, repeat FROM reminders ORDER BY due"):
                again = "" if repeat == "once" else f" ({repeat})"
                found.append(Item("reminder", i, text, f"{text}, {describe(datetime.fromisoformat(due))}{again}"))
            for i, name, steps in db.execute("SELECT id, name, steps FROM routines ORDER BY name"):
                found.append(Item("routine", i, name, f"{name}: {'; '.join(json.loads(steps))}"))
        return [item for item in found if kind in (None, item.kind)]

    def find(self, wanted: str, kind: Optional[str] = None) -> Item:
        """The one item meant by these words. Raises if there is none, or more than one."""
        query = words(wanted)
        items = self.items(kind)
        for matches in (lambda i: words(i.label) == query, lambda i: query and query in words(i.text),
                        lambda i: query and set(query.split()) <= set(words(i.text).split())):
            found = [item for item in items if matches(item)]
            if len(found) == 1:
                return found[0]
            if found:
                raise AgentError("Which one? " + "; ".join(f"{i.kind} '{i.text}'" for i in found[:5]))
        raise AgentError(f"I don't remember anything matching '{wanted}'.")

    # --- Deleting ---

    def delete(self, item: Item) -> bool:
        with self._db() as db:
            return db.execute(f"DELETE FROM {_TABLES[item.kind]} WHERE id = ?", (item.id,)).rowcount == 1

    def clear(self, kind: Optional[str] = None) -> int:
        with self._db() as db:
            return sum(db.execute(f"DELETE FROM {table}").rowcount
                       for name, table in _TABLES.items() if kind in (None, name))

    # --- Due reminders ---

    def claim(self, reminder: Reminder, now: datetime) -> bool:
        """Takes a due reminder off the list, or moves a repeating one on. False if somebody else did."""
        with self._db() as db:
            again = reminder.next_due(now)
            same = (reminder.id, reminder.due.isoformat())
            if again:
                changed = db.execute("UPDATE reminders SET due = ? WHERE id = ? AND due = ?", (again.isoformat(), *same))
            else:
                changed = db.execute("DELETE FROM reminders WHERE id = ? AND due = ?", same)
            return changed.rowcount == 1
