"""The orb: FloatingOrb.tsx redrawn, with a look for each state."""
import math
import time
from dataclasses import dataclass, fields
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from .theme import STATE_COLORS, color


@dataclass
class Look:
    """What differs between the states. Changes fade from one to the next."""
    ring_seconds: float  # per turn; 0 stands still
    breath_seconds: float
    dim: float  # opacity at the low and high point of a breath
    bright: float
    second_ring: float = 0  # opacity of a ring turning the other way
    ripples: float = 0  # opacity of circles moving through the glow
    reach: float = 0  # how much loudness enlarges the core


# Idle has the timings of FloatingOrb.tsx
LOOKS = {
    "idle": Look(10, 4, 0.5, 0.8),
    "listening": Look(5, 2.5, 0.8, 1, ripples=0.6, reach=0.9),
    "thinking": Look(1.6, 1.4, 0.75, 1, second_ring=1),
    "speaking": Look(6, 2, 0.85, 1, ripples=0.8, reach=1.1),
    "error": Look(0, 3, 0.6, 0.85),
}
_BOX = 96  # w-24 h-24: everything below is measured in the original's pixels


class Orb(QWidget):
    def __init__(self, level: Callable[[], float] = lambda: 0.0, parent=None):
        super().__init__(parent)
        self._get_level = level
        self.state = "idle"
        self._look = Look(**vars(LOOKS["idle"]))
        self._color = QColor(STATE_COLORS["idle"])
        self._level = self._breath = self._ring = self._ripple = 0.0
        self._last = time.monotonic()
        self.setMinimumSize(120, 120)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.set_state("idle")

    def set_state(self, state: str) -> None:
        self.state = state
        self.setAccessibleName(f"Echo is {state}")
        self._timer.setInterval(50 if state in ("idle", "error") else 25)  # saves battery while waiting

    def showEvent(self, event) -> None:
        self._last = time.monotonic()
        self._timer.start()

    def hideEvent(self, event) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        now = time.monotonic()
        self.advance(min(0.2, now - self._last))
        self._last = now
        self.update()

    def advance(self, seconds: float) -> None:
        target, ease = LOOKS[self.state], 1 - math.exp(-seconds * 6)
        for name in (f.name for f in fields(Look) if not f.name.endswith("_seconds")):
            setattr(self._look, name, getattr(self._look, name) + (getattr(target, name) - getattr(self._look, name)) * ease)
        goal = QColor(STATE_COLORS[self.state])
        self._color = QColor.fromRgbF(*(a + (b - a) * ease for a, b in zip(self._color.getRgbF()[:3], goal.getRgbF()[:3])))
        self._level += (self._get_level() - self._level) * (1 - math.exp(-seconds * 14))
        self._breath = (self._breath + seconds / target.breath_seconds) % 1
        if target.ring_seconds:
            self._ring = (self._ring + 360 * seconds / target.ring_seconds) % 360
        self._ripple = (self._ripple + seconds / 1.8) % 1

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        unit = min(self.width(), self.height()) / (_BOX * 1.6)  # room for the glow around the box
        painter.scale(unit, unit)
        self._paint(painter)

    def _paint(self, painter: QPainter) -> None:
        look, tone = self._look, self._color.name()
        wave = (1 - math.cos(2 * math.pi * self._breath)) / 2
        painter.setOpacity(look.dim + (look.bright - look.dim) * wave)
        scale = 1 + 0.1 * wave
        painter.scale(scale, scale)
        painter.setPen(Qt.PenStyle.NoPen)
        center = QPointF(0, 0)
        loud = min(1.0, self._level * 1.5) * look.reach

        # Outer glow: bg-echo-blue/20 blur-xl
        glow = QRadialGradient(center, 68)
        for at, opacity in ((0, 0.26), (0.45, 0.2), (0.75, 0.07), (1, 0)):
            glow.setColorAt(at, color(tone, opacity * (1 + loud)))
        painter.setBrush(glow)
        painter.drawEllipse(center, 68, 68)

        # Ripples run outwards while speaking and inwards while listening
        if look.ripples > 0.02:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for offset in (0, 0.5):
                along = (self._ripple + offset) % 1
                distance = 1 - along if self.state == "listening" else along
                strength = look.ripples * math.sin(math.pi * along) * (0.25 + 0.75 * min(1.0, loud))
                painter.setPen(QPen(color(tone, strength), 1.2))
                painter.drawEllipse(center, 18 + 44 * distance, 18 + 44 * distance)

        # Middle ring: border-echo-blue/30, and /80 on its top quarter
        painter.setBrush(Qt.BrushStyle.NoBrush)
        box = QRectF(-40, -40, 80, 80)
        painter.setPen(QPen(color(tone, 0.3), 1.2))
        painter.drawEllipse(box)
        painter.setPen(QPen(color(tone, 0.8), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(box, round((45 - self._ring) * 16), 90 * 16)
        if look.second_ring > 0.02:
            painter.setPen(QPen(color(tone, 0.7 * look.second_ring), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for start in (0, 180):
                painter.drawArc(QRectF(-31, -31, 62, 62), round((start + self._ring * 0.7) * 16), 70 * 16)

        # Core: w-8 h-8 with shadow-[0_0_20px]
        radius = 16 * (1 + 0.45 * loud)
        shadow = QRadialGradient(center, radius + 20)
        shadow.setColorAt(radius / (radius + 20) * 0.9, color(tone, 0.6))
        shadow.setColorAt(1, color(tone, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow)
        painter.drawEllipse(center, radius + 20, radius + 20)
        core = QRadialGradient(center, radius)
        core.setColorAt(0, QColor(tone).lighter(135))
        core.setColorAt(0.7, QColor(tone))
        core.setColorAt(1, QColor(tone))
        painter.setBrush(core)
        painter.drawEllipse(center, radius, radius)


def tray_icon(state: str, muted: bool = False, size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 64, size / 64)
    tone = STATE_COLORS[state]
    painter.setPen(QPen(color(tone, 0.8), 5))
    painter.drawEllipse(5, 5, 54, 54)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color(tone))
    painter.drawEllipse(18, 18, 28, 28)
    if muted:
        painter.setPen(QPen(QColor(STATE_COLORS["error"]), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(10, 54, 54, 10)
    painter.end()
    return QIcon(pixmap)
