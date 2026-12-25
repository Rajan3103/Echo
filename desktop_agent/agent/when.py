"""Understands times such as 'in 10 minutes', 'at 5pm', 'tomorrow at 9' or '2026-12-31T15:00'. Local time throughout."""
import re
from datetime import datetime, timedelta
from typing import Optional

from .errors import AgentError

_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
           "december"]
_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty five": 45, "half an": 0.5}
_WORD_TIMES = {"noon": 12, "midday": 12, "midnight": 0, "morning": 9, "afternoon": 15, "evening": 19, "night": 20}

_AMOUNT = rf"\d+(?:\.\d+)?|{'|'.join(sorted(_NUMBERS, key=len, reverse=True))}"
_RELATIVE = rf"in\s+(?P<amount>{_AMOUNT})\s*(?P<unit>minute|min|hour|day|week)s?(?:\s+time)?"
_CLOCK = (r"(?:at\s+)?(?P<hour>\d{1,2})(?:[:.](?P<minute>\d{2}))?\s*(?P<half>am|pm|a\.m\.|p\.m\.)?(?:\s+o'?clock)?(?![\d-])"
          r"|(?:at\s+|in\s+the\s+|this\s+)?(?P<word>noon|midday|midnight|morning|afternoon|evening|night)")
_MONTH = "|".join(f"{m}|{m[:3]}" for m in _MONTHS)
_DAY = (r"(?:on\s+)?(?:(?P<named>today|tonight|tomorrow)|(?:next\s+|this\s+)?(?P<weekday>" + "|".join(_DAYS) + r")"
        rf"|(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})|(?:the\s+)?(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<month>{_MONTH})\b"
        rf"|(?P<month2>{_MONTH})\s+(?P<day2>\d{{1,2}})(?:st|nd|rd|th)?\b)")


def describe(moment: datetime) -> str:
    return f"{moment:%A} {moment.day} {moment:%B} at {moment:%H:%M}"


def _day(match: re.Match, now: datetime) -> datetime:
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if named := match["named"]:
        return today + timedelta(days=named == "tomorrow")
    if weekday := match["weekday"]:
        return today + timedelta(days=(_DAYS.index(weekday) - now.weekday()) % 7 or 7)
    if match["iso"]:
        return datetime.fromisoformat(match["iso"])
    month = next(i for i, m in enumerate(_MONTHS, 1) if m.startswith((match["month"] or match["month2"])[:3]))
    day = today.replace(day=1, month=month)
    day = day.replace(day=int(match["day"] or match["day2"]))
    return day if day >= today else day.replace(year=day.year + 1)


def parse_when(text: str, now: Optional[datetime] = None, *, past_ok: bool = False) -> datetime:
    """Raises AgentError if the time is unclear or already over."""
    now = now or datetime.now()
    words = " ".join(text.lower().strip().rstrip(".!?").replace(",", " ").split())
    unclear = AgentError(f"I don't understand the time '{text}'. Try 'in 10 minutes', 'tomorrow at 9' or '2026-12-31 15:00'.")
    try:
        if match := re.fullmatch(_RELATIVE, words):
            amount = _NUMBERS.get(match["amount"]) or float(match["amount"])
            unit = {"min": "minute"}.get(match["unit"], match["unit"])
            return (now + timedelta(**{f"{unit}s": amount})).replace(microsecond=0)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}.*", words):
            moment = datetime.fromisoformat(words.upper())
            if moment.tzinfo:
                moment = moment.astimezone().replace(tzinfo=None)
        else:
            moment = _spoken(words, now)
    except (ValueError, OverflowError):
        raise unclear from None
    if moment is None:
        raise unclear
    if moment <= now and not past_ok:
        raise AgentError(f"{describe(moment)} has already passed.")
    return moment


def _spoken(words: str, now: datetime) -> Optional[datetime]:
    day = re.search(rf"(?<!\S){_DAY}(?!\S)", words)
    rest = (words[:day.start()] + " " + words[day.end():]).strip() if day else words
    clock = re.fullmatch(_CLOCK, rest) if rest else None
    if rest and not clock or not rest and not day:
        return None
    date = _day(day, now) if day else now.replace(hour=0, minute=0, second=0, microsecond=0)
    if clock is None:
        return date.replace(hour=20 if day["named"] == "tonight" else 9)
    if clock["word"]:
        moment = date.replace(hour=_WORD_TIMES[clock["word"]])
        return moment + timedelta(days=1) if not day and moment <= now else moment
    hour, minute, half = int(clock["hour"]), int(clock["minute"] or 0), (clock["half"] or "")[:1]
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "p" else 0)
    moment = date.replace(hour=hour, minute=minute)
    vague = not half and 1 <= hour <= 12 and not clock["minute"]
    if day:
        # 'tomorrow at 5' means the afternoon, 'tomorrow at 9' the morning
        return moment + timedelta(hours=12) if vague and (hour <= 6 or day["named"] == "tonight" and hour < 12) else moment
    if vague and moment <= now < moment + timedelta(hours=12) and hour < 12:
        return moment + timedelta(hours=12)  # 'at 5' is the next 5 o'clock
    return moment if moment > now else moment + timedelta(days=1)


def split_reminder(text: str) -> tuple[str, str]:
    """'at 5 to call Ana' or 'to call Ana at 5' -> ('call Ana', 'at 5')"""
    text = " ".join(text.strip().rstrip(".!").split())
    if match := re.match(r"(?:to|that|about)\s+(.+)", text, re.IGNORECASE):
        words = match[1].split(" ")
        for start in range(1, len(words)):  # the longest ending that is a time
            when = " ".join(words[start:])
            try:
                parse_when(when, past_ok=True)
            except AgentError:
                continue
            return " ".join(words[:start]), when
    for separator in re.finditer(r"\s+(?:to|that|about)\s+", text, re.IGNORECASE):
        try:
            parse_when(text[:separator.start()], past_ok=True)
        except AgentError:
            continue
        return text[separator.end():], text[:separator.start()]
    raise AgentError("When should I remind you, and of what? For example: remind me at 5pm to call Ana")
