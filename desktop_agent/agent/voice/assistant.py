"""The voice conversation: wake up, listen, think, speak, listen again."""
import difflib
import queue
import re
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..action_log import ActionLog
from ..console import LineReader
from ..registry import Agent
from .audio import FRAME_SECONDS, AudioError, Microphone, Playback
from .listen import PushToTalk, Recorder, Transcriber, WakeWord
from .tts import Speaker, speakable

# Said to end the conversation, not to be answered
_DISMISSALS = {"stop", "never mind", "nevermind", "cancel", "thats all", "that is all", "thanks", "thank you",
               "goodbye", "bye", "nothing", "be quiet", "quiet", "shut up"}
_WAIT_FOR_COMMAND = 5
_ROOM_ECHO = 0.3  # seconds for the last sound to leave the speakers and the room
_MAX_SPOKEN_ACTION = 120  # a longer one would use up the 15 seconds


def _words(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", "", text.casefold()).split())


@dataclass
class Turn:
    """Seconds spent in each stage of one exchange."""
    trigger: str
    times: dict[str, float] = field(default_factory=dict)


class VoiceAssistant:
    def __init__(self, agent: Agent, respond: Callable[[str], str], mic: Microphone, recorder: Recorder,
                 transcriber: Transcriber, speaker: Optional[Speaker] = None, wake: Optional[WakeWord] = None,
                 push_to_talk: Optional[PushToTalk] = None, keyboard: Optional[LineReader] = None,
                 on_typed: Callable[[str], bool] = lambda line: True,
                 notify: Callable[[str, str], None] = lambda kind, text: None, follow_up_seconds: float = 6,
                 chime: bool = True, log: Optional[ActionLog] = None):
        self.agent = agent
        self.respond = respond  # takes what was said, returns what to say
        self.mic, self.recorder, self.transcriber, self.speaker = mic, recorder, transcriber, speaker
        self.wake, self.push_to_talk, self.keyboard = wake, push_to_talk, keyboard
        self.on_typed = on_typed  # returns False to leave
        # For a display: ("state", idle/listening/thinking/speaking), ("you", what was said) or ("notice", a warning)
        self.notify = notify
        self._playback: Optional[Playback] = None
        self.follow_up_seconds, self.chime, self.log = follow_up_seconds, chime, log
        self._last_spoken = ""
        self._announcements: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._warned_blocked = self._warned_speaker = False
        self._wake_delay = 0.0

    # --- Main loop ---

    def run(self) -> None:
        self._listen_afresh()
        self._show_idle()
        while True:
            trigger = self._wait_for_trigger()
            if trigger is None:
                return
            self._converse(trigger)
            self._listen_afresh()
            self._show_idle()

    def _show_idle(self) -> None:
        ways = []
        if self.wake:
            ways.append(f'say "{self.wake.phrase}"')
        if self.push_to_talk:
            ways.append(f"hold {self.push_to_talk.hotkey}")
        print(f"[{' or '.join([*ways, 'type'])}]", flush=True)
        self.notify("state", "idle")

    def _warn(self, message: str) -> None:
        print(f"Warning: {message}")
        self.notify("notice", message)

    def announce(self, text: str) -> None:
        """Says something unasked, such as a reminder, as soon as nothing else is going on. From any thread."""
        self._announcements.put(text)

    def level(self) -> float:
        """How loud Echo speaks, or else the microphone, from 0 to 1."""
        playback = self._playback
        return playback.level if playback and playback.playing else self.mic.level

    def _wait_for_trigger(self) -> Optional[str]:
        while True:
            if self.keyboard and (line := self.keyboard.poll()) is not None:
                if not self.on_typed(line.strip()):
                    return None
                self._listen_afresh()
                self.notify("state", "idle")
            if not self._announcements.empty():
                if trigger := self.say(self._announcements.get()):
                    return trigger
                self.notify("state", "idle")
            frame = self.mic.read()
            if self.mic.blocked and not self._warned_blocked:
                self._warned_blocked = True
                self._warn("The microphone only delivers silence. Check its mute switch, and Windows Settings > "
                           "Privacy & security > Microphone > Let desktop apps access your microphone.")
            if trigger := self._trigger(frame):
                return trigger

    def _trigger(self, frame) -> Optional[str]:
        if self.mic.muted:
            if self.push_to_talk:
                self.push_to_talk.pressed()  # forget it, or it would count after unmuting
            return None
        if self.push_to_talk and (self.push_to_talk.pressed() or self.push_to_talk.held()):
            return "push-to-talk"
        started = time.monotonic()
        if self.wake and self.wake.heard(frame):
            self._wake_delay = self.mic.waiting_seconds() + time.monotonic() - started
            return "wake word"
        return None

    def _typed_request(self) -> bool:
        return self.keyboard is not None and self.keyboard.waiting()

    def _listen_afresh(self) -> None:
        self.mic.flush()
        if self.wake:
            self.wake.reset()
        if self.push_to_talk:
            self.push_to_talk.pressed()

    def _converse(self, trigger: Optional[str]) -> None:
        while trigger:
            turn = Turn(trigger)
            if trigger == "wake word":
                turn.times["wake"] = self._wake_delay
            text = self._hear(turn)
            if not text or self.mic.muted or _words(text) in _DISMISSALS:
                return
            started = time.monotonic()
            reply = self.respond(text)
            turn.times["think"] = time.monotonic() - started
            trigger = self.say(reply, turn)
            self._report(turn)
            if self.mic.muted or self._typed_request():
                return
            if trigger is None and self.follow_up_seconds and not self.agent.stop.is_set():
                trigger = "follow-up"

    def _hear(self, turn: Turn) -> str:
        """Listens for one utterance and returns its words, or nothing."""
        self.notify("state", "listening")
        held = self.push_to_talk.held if turn.trigger == "push-to-talk" else None
        if turn.trigger == "follow-up":
            print(f"(listening for {self.follow_up_seconds:g} more seconds)", flush=True)
        else:
            print("Listening...", flush=True)
            if self.chime and self.speaker and not held:
                self.speaker.chime()
        wait = self.follow_up_seconds if turn.trigger == "follow-up" else _WAIT_FOR_COMMAND
        recording = self.recorder.record(self.mic, wait, held=held,
                                         give_up=lambda: (
                                             self.agent.stop.is_set() or self.mic.muted or self._typed_request()))
        if recording is None:
            return ""
        self.notify("state", "thinking")
        turn.times["speech"] = recording.speech_seconds
        started = time.monotonic()
        turn.times["silence"] = started - recording.ended_at
        text = self._without_wake_phrase(self.transcriber.transcribe(recording.samples))
        turn.times["transcribe"] = time.monotonic() - started
        turn.times["_ended_at"] = recording.ended_at
        if text and self._is_own_voice(text):
            return ""
        if text:
            print(f"You: {text}", flush=True)
            self.notify("you", text)
        return text

    def _without_wake_phrase(self, text: str) -> str:
        """'Hey Jarvis, open Chrome' -> 'open Chrome'"""
        if not self.wake:
            return text
        words = r"[\s,.!?]*".join(map(re.escape, self.wake.phrase.split()))
        last = re.escape(self.wake.phrase.split()[-1])
        return re.sub(rf"^\s*(?:{words}|{last})\b[\s,.!?]*", "", text, flags=re.IGNORECASE)

    def _is_own_voice(self, text: str) -> bool:
        """A last resort in case the speakers were still audible. Strict, because people do repeat phrases."""
        heard, spoken = _words(text), _words(self._last_spoken)
        return len(heard) > 12 and difflib.SequenceMatcher(None, heard, spoken).ratio() > 0.9

    # --- Speaking ---

    def say(self, text: str, turn: Optional[Turn] = None,
            until: Callable[[], bool] = lambda: False) -> Optional[str]:
        """Speaks, and returns the trigger if you interrupted. Also stops once until() is true.

        Meanwhile the microphone is only checked for the wake word. Nothing heard while Echo speaks is
        recorded or transcribed, so it can't answer itself.
        """
        if not self.speaker or not text.strip():
            return None
        self._last_spoken = speakable(text)
        # If Echo says its own wake phrase, only the key can interrupt
        wake_allowed = self.wake and _words(self.wake.phrase) not in _words(self._last_spoken)
        already_stopped = self.agent.stop.is_set()
        self._listen_afresh()
        started = time.monotonic()
        self.notify("state", "speaking")
        playback = self._playback = self.speaker.speak(text)
        trigger, cut_off = None, False
        try:
            while playback.playing and trigger is None:
                frame = self.mic.read()
                if (cut_off := until() or self._typed_request()) or self.agent.stop.is_set() and not already_stopped:
                    break
                if self.push_to_talk and (self.push_to_talk.pressed() or self.push_to_talk.held()):
                    trigger = "push-to-talk"
                elif wake_allowed and self.wake.heard(frame, while_speaking=True):
                    trigger, self._wake_delay = "wake word", self.mic.waiting_seconds()
        finally:
            playback.stop()
        self._check(playback)
        if turn is not None and playback.first_sound_at:
            turn.times["voice"] = playback.first_sound_at - started
            if "_ended_at" in turn.times:
                turn.times["total"] = playback.first_sound_at - turn.times["_ended_at"]
        if trigger is None and not cut_off:
            for _ in range(round(_ROOM_ECHO / FRAME_SECONDS)):
                self.mic.read()
            self._listen_afresh()
        return trigger

    def _check(self, playback: Playback) -> None:
        if playback.error and not self._warned_speaker:
            self._warned_speaker = True
            self._warn(f"Echo can't speak right now ({playback.error}). Answers are on screen.")

    # --- Delays ---

    def _report(self, turn: Turn) -> None:
        times = {name: round(value, 2) for name, value in turn.times.items() if not name.startswith("_")}
        if self.log:
            # No words, only numbers
            self.log.write(trigger=turn.trigger, **{f"{name}_seconds": value for name, value in times.items()})
        labels = (("silence", "end of speech"), ("transcribe", "transcribe"), ("think", "AI and tools"),
                  ("voice", "start speaking"), ("total", "total"))
        print("  delay: " + ", ".join(f"{label} {times[name]:.1f}s" for name, label in labels if name in times))

    # --- Confirmation ---

    def confirm(self, action: str, seconds: float, stop) -> Optional[str]:
        """Asks out loud and returns the answer as heard or typed. The gate decides what it means."""
        deadline = time.monotonic() + seconds
        print(f"\n  CONFIRM: {action}")
        if self.keyboard:
            self.keyboard.clear()  # keys pressed earlier are no answer
        by_voice = len(action) <= _MAX_SPOKEN_ACTION
        typed: list[str] = []

        def give_up() -> bool:
            line = self.keyboard.poll() if self.keyboard else None
            if line is not None:
                typed.append(line)
            return bool(typed) or stop.is_set() or time.monotonic() >= deadline
        try:
            # The prompt must not contain the word it waits for
            self.say(f"Please confirm. {action}" if by_voice else "Please read the action on screen, and answer there.",
                     until=give_up)
            print(f"  {'Say or type' if by_voice else 'Type'} yes within {max(0, deadline - time.monotonic()):.0f} "
                  "seconds. Anything else means no: ", end="", flush=True)
            self.notify("state", "listening" if by_voice and not self.mic.muted else "thinking")
            while not typed and not give_up():
                if not by_voice or self.mic.muted:
                    self.mic.read()
                    continue
                recording = self.recorder.record(self.mic, seconds, give_up=lambda: give_up() or self.mic.muted)
                if self.mic.muted:
                    continue  # what was said just before muting doesn't count
                if typed or recording is None:
                    break
                answer = self._without_wake_phrase(self.transcriber.transcribe(recording.samples))
                if self._is_own_voice(answer):
                    return None
                print(answer, end="")
                return answer
            return typed[0] if typed else None
        except AudioError:
            return None
        finally:
            print()
            self.notify("state", "thinking")
