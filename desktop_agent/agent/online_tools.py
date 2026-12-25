"""Tools for web search, Google Calendar, Gmail and Spotify. A service that isn't set up raises NotSetUp."""
import re
from datetime import timedelta
from typing import Literal, Optional

from pydantic import Field, field_validator, model_validator

from .errors import AgentError
from .gate import Risk, visible
from .google_api import Event, day_after, today
from .memory_tools import ok
from .registry import Args, Context, Plan, ToolResult, tool
from .when import describe, parse_when


# --- Web search ---

class LookUpArgs(Args):
    query: str = Field(min_length=1, max_length=400)


@tool("web_search", LookUpArgs, read_only=True, risk=Risk.LOW, untrusted="websites")
def web_search(args: LookUpArgs, ctx: Context) -> ToolResult:
    """Look something up on the web and read the results. Use it for news, prices and other current facts."""
    results = ctx.services.search.search(args.query)
    if not results:
        return ok("The search found nothing.")
    return ok("\n\n".join(f"{r.title}\n{r.url}\n{r.text}" for r in results), count=len(results))


# --- Calendar ---

def _line(event: Event) -> str:
    if event.all_day:
        when = f"{event.start:%A} {event.start.day} {event.start:%B}, all day"
    else:
        when = f"{describe(event.start)} to {event.end:%H:%M}"
    return f"{when}: {event.title}" + (f" ({event.place})" if event.place else "")


class EventsArgs(Args):
    day: Optional[str] = Field(None, max_length=40, description="First day, e.g. 'tomorrow' or 'friday'. Default: today")
    days: int = Field(1, ge=1, le=31, description="How many days, e.g. 7 for a week")


@tool("list_events", EventsArgs, read_only=True, risk=Risk.LOW, untrusted="the calendar", secret_output=True)
def list_events(args: EventsArgs, ctx: Context) -> ToolResult:
    """Read the user's Google Calendar."""
    start = parse_when(args.day, past_ok=True).replace(hour=0, minute=0) if args.day else today()
    events = ctx.services.calendar.list_events(start, day_after(start, args.days))
    span = f"{start:%A} {start.day} {start:%B}" + (f" and the {args.days - 1} day(s) after" if args.days > 1 else "")
    if not events:
        return ok(f"Nothing is on the calendar for {span}.")
    return ok("\n".join(map(_line, events)), count=len(events))


class CreateEventArgs(Args):
    title: str = Field(min_length=1, max_length=200)
    start: str = Field(min_length=1, max_length=60, description="The user's own words, e.g. 'friday at 3pm'")
    minutes: int = Field(60, ge=5, le=1440, description="How long it takes")
    place: str = Field("", max_length=200)


@tool("create_event", CreateEventArgs, risk=Risk.LOW, persists=True, secret_args=frozenset({"title", "place"}),
      secret_output=True)
def create_event(args: CreateEventArgs, ctx: Context) -> ToolResult:
    """Add an event to the user's Google Calendar. It can't invite anyone."""
    start = parse_when(args.start)
    event = ctx.services.calendar.create_event(args.title, start, start + timedelta(minutes=args.minutes), args.place)
    return ok(f"Added to your calendar. {_line(event)}")


class FindEventArgs(Args):
    event: str = Field(min_length=1, max_length=200, description="Words from its title")
    day: Optional[str] = Field(None, max_length=40, description="The day it is on, if known")


def _find_event(args: FindEventArgs, ctx: Context) -> Event:
    start = parse_when(args.day, past_ok=True).replace(hour=0, minute=0) if args.day else today()
    events = ctx.services.calendar.list_events(start, day_after(start, 1 if args.day else 60))
    wanted = args.event.casefold()
    found = [e for e in events if e.title.casefold() == wanted] or [e for e in events if wanted in e.title.casefold()]
    if len(found) == 1:
        return found[0]
    if found:
        raise AgentError(f"{len(found)} events match in that time, for example on {describe(found[0].start)} and on "
                         f"{describe(found[1].start)}. Which day?")
    raise AgentError(f"No event matching '{args.event}' was found {'that day' if args.day else 'in the next 60 days'}.")


def _guests(event: Event) -> str:
    return f" Its {event.guests} guest(s) won't be told." if event.guests else ""


class UpdateEventArgs(FindEventArgs):
    new_title: Optional[str] = Field(None, min_length=1, max_length=200)
    new_start: Optional[str] = Field(None, min_length=1, max_length=60, description="e.g. 'friday at 4pm'")

    @model_validator(mode="after")
    def _something(self):
        if not (self.new_title or self.new_start):
            raise ValueError("give new_title or new_start")
        return self


def _plan_update(args: UpdateEventArgs, ctx: Context) -> Plan:
    event = _find_event(args, ctx)
    start = parse_when(args.new_start) if args.new_start else None
    changes = ([f"rename it to {visible(args.new_title)}"] if args.new_title else []) + (
        [f"move it to {describe(start)}"] if start else [])
    return Plan(f"Change the event {visible(_line(event))}: {' and '.join(changes)}.{_guests(event)}", (event, start))


@tool("update_event", UpdateEventArgs, risk=Risk.CHANGE, plan=_plan_update,
      secret_args=frozenset({"event", "new_title"}), secret_output=True)
def update_event(args: UpdateEventArgs, ctx: Context) -> ToolResult:
    """Rename or move an event in the user's Google Calendar."""
    event, start = ctx.target
    return ok(f"Changed. {_line(ctx.services.calendar.update_event(event, args.new_title, start))}")


def _plan_delete(args: FindEventArgs, ctx: Context) -> Plan:
    event = _find_event(args, ctx)
    return Plan(f"Delete the event {visible(_line(event))}.{_guests(event)}", event)


@tool("delete_event", FindEventArgs, risk=Risk.DELETE, plan=_plan_delete, secret_args=frozenset({"event"}),
      secret_output=True)
def delete_event(args: FindEventArgs, ctx: Context) -> ToolResult:
    """Delete an event from the user's Google Calendar."""
    ctx.services.calendar.delete_event(ctx.target)
    return ok(f"Deleted from your calendar: {ctx.target.title}")


# --- Gmail ---

class EmailsArgs(Args):
    search: str = Field("in:inbox", min_length=1, max_length=300, description=(
        "Like the Gmail search box: 'is:unread', 'from:ana', 'subject:invoice newer_than:7d'"))
    limit: int = Field(5, ge=1, le=10)


@tool("list_emails", EmailsArgs, read_only=True, risk=Risk.LOW, untrusted="emails", secret_output=True)
def list_emails(args: EmailsArgs, ctx: Context) -> ToolResult:
    """List the newest emails in the user's Gmail that match a search."""
    emails = ctx.services.gmail.list_emails(args.search, args.limit)
    if not emails:
        return ok("No emails match.")
    return ok("\n".join(f"{'Unread. ' if e.unread else ''}{describe(e.date)}, from {e.sender}: {e.subject}. {e.text[:150]}"
                        for e in emails), count=len(emails))


class ReadEmailArgs(Args):
    search: str = Field(min_length=1, max_length=300, description="Like the Gmail search box, e.g. 'from:ana subject:lunch'")


@tool("read_email", ReadEmailArgs, read_only=True, risk=Risk.LOW, untrusted="emails", secret_output=True)
def read_email(args: ReadEmailArgs, ctx: Context) -> ToolResult:
    """Read the newest email that matches a search, in full."""
    email = ctx.services.gmail.read_email(args.search)
    if email is None:
        raise AgentError("No email matches.")
    return ok(f"From {email.sender}, {describe(email.date)}\nSubject: {email.subject}\n\n{email.text}")


class SendEmailArgs(Args):
    to: str = Field(max_length=254, description="One full email address. Ask the user if you don't know it")
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=10_000)

    @field_validator("to")
    @classmethod
    def _one_address(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._%+'-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z0-9-]{2,}", value.strip()):
            raise ValueError("must be one full email address, such as ana@example.com")
        return value.strip()

    @field_validator("subject")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("must be one line of plain text")
        return value


@tool("send_email", SendEmailArgs, risk=Risk.MESSAGE, sends_data=True,
      plan=lambda args, ctx: Plan(f"Send an email to {args.to}, subject {visible(args.subject)}, text {visible(args.body)}"),
      secret_args=frozenset({"subject", "body"}))
def send_email(args: SendEmailArgs, ctx: Context) -> ToolResult:
    """Send an email from the user's Gmail. The user always has to confirm it."""
    ctx.services.gmail.send(args.to, args.subject, args.body)
    return ok(f"Email sent to {args.to}.")


# --- Spotify ---

class PlayArgs(Args):
    query: str = Field(min_length=1, max_length=200, description="e.g. 'Take Five' or 'jazz classics'")
    kind: Literal["track", "album", "artist", "playlist"] = "track"


@tool("spotify_play", PlayArgs, risk=Risk.LOW)
def spotify_play(args: PlayArgs, ctx: Context) -> ToolResult:
    """Find something on Spotify and play it."""
    if not ctx.services.spotify.play(args.query, args.kind):
        raise AgentError(f"Spotify found no {args.kind} for '{args.query}'.")
    # The real title is left out: whoever uploaded it chose it, and this text goes to the AI
    return ok(f"Playing Spotify's best {args.kind} match for '{args.query}'.")


class ControlArgs(Args):
    action: Literal["pause", "resume", "next", "previous"]


@tool("spotify_control", ControlArgs, risk=Risk.LOW)
def spotify_control(args: ControlArgs, ctx: Context) -> ToolResult:
    """Pause, resume or skip on Spotify, on whichever device it plays."""
    ctx.services.spotify.control(args.action)
    return ok({"pause": "Spotify is paused.", "resume": "Spotify is playing again.", "next": "Skipped to the next track.",
               "previous": "Went back to the previous track."}[args.action])


@tool("spotify_now_playing", read_only=True, risk=Risk.LOW, untrusted="Spotify")
def spotify_now_playing(args: Args, ctx: Context) -> ToolResult:
    """See what Spotify is playing."""
    now = ctx.services.spotify.now_playing()
    if now is None:
        return ok("Nothing is playing on Spotify.")
    return ok(f"{'Playing' if now.playing else 'Paused'}: {now.title}" + (f" by {now.artist}" if now.artist else ""))
