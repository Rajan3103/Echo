"""The small always-on-top window."""
import time
from typing import Any, Callable, Optional

from PySide6.QtCore import QPoint, QRectF, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QGuiApplication, QLinearGradient, QPainter, QPen, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from .orb import Orb
from .session import ERROR, Event, Session
from .theme import DARK, DARKER, STYLE, TRANSCRIPT_COLORS, color

_FULL, _COMPACT = (348, 600), (150, 150)
_CLICK_DELAY_MS = 700  # so that a click meant for something else can't confirm
_NAMES = {"you": "You  ", "echo": "Echo  ", "action": "", "notice": "Note  ", "reminder": ""}


def _button(text: str, tip: str, clicked: Callable[[], None], name: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setToolTip(tip)
    button.setAccessibleName(tip if name == "icon" else text)
    button.setAutoDefault(False)
    button.clicked.connect(lambda _checked=False: clicked())
    return button


class ConfirmCard(QFrame):
    """Shows the exact action. Can only be answered with the mouse or by typing yes, never by a stray Enter or space."""

    def __init__(self, on_answer: Callable[[int, str], None]):
        super().__init__(objectName="confirm")
        self._on_answer = on_answer
        self.id: Optional[int] = None
        self._deadline = 0.0
        self._title = QLabel("Confirm", objectName="confirmTitle")
        self._action = QPlainTextEdit(readOnly=True)  # plain, so that the text can't hide or format anything
        self._action.setAccessibleName("Action to confirm")
        self._action.setFixedHeight(82)
        self.cancel = _button("Cancel", "Don't do it", lambda: self._answer("no"))
        self.confirm = _button("Confirm", "Do exactly this, once", lambda: self._answer("yes"), "primary")
        for button in (self.cancel, self.confirm):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.addWidget(self._title)
        layout.addWidget(self._action)
        row = QHBoxLayout()
        row.addWidget(self.cancel)
        row.addWidget(self.confirm)
        layout.addLayout(row)
        self._countdown = QTimer(self, interval=200)
        self._countdown.timeout.connect(self._update_title)
        self._enable = QTimer(self, singleShot=True, interval=_CLICK_DELAY_MS)
        self._enable.timeout.connect(lambda: self.confirm.setEnabled(True))
        self.hide()

    def open(self, action: str, confirmation: int, seconds: float) -> None:
        self.id, self._deadline = confirmation, time.monotonic() + seconds
        self._action.setPlainText(action)
        self.confirm.setEnabled(False)
        self._enable.start()
        self._countdown.start()
        self._update_title()
        self.show()

    def close_card(self) -> None:
        self.id = None
        self._countdown.stop()
        self._enable.stop()
        self.hide()

    def _update_title(self) -> None:
        self._title.setText(f"Confirm within {max(0, round(self._deadline - time.monotonic()))} s")

    def _answer(self, text: str) -> None:
        if self.id is not None:
            self._on_answer(self.id, text)


class EchoWindow(QWidget):
    settings_wanted = Signal()
    hidden_by_user = Signal()

    def __init__(self, session: Session, memory: Optional[QSettings] = None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.session = session
        self._memory = memory  # where the window was last time
        self._compact = False
        self._drag: Optional[QPoint] = None
        self._dragged = False
        self._draft = ""
        self._current = ""
        self._label = "Starting"
        self.setWindowTitle("Echo")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)  # never takes the keyboard from your work
        self.setStyleSheet(STYLE)
        self._build()
        self._resize(_FULL)
        self._restore_position()

    def _build(self) -> None:
        layout = self._layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 14)
        layout.setSpacing(8)

        self._header = QWidget()
        header = QHBoxLayout(self._header)
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(QLabel("ECHO", objectName="title"))
        self.badge = QLabel("DRY RUN", objectName="badge")
        self.badge.setToolTip("Nothing really happens")
        header.addWidget(self.badge)
        header.addStretch()
        header.addWidget(_button("\uE713", "Settings", self.settings_wanted.emit, "icon"))
        header.addWidget(_button("\uE73F", "Show only the orb", self.toggle_compact, "icon"))
        header.addWidget(_button("\uE8BB", "Hide. Echo stays in the system tray", self.close, "icon"))
        layout.addWidget(self._header)

        self.orb = Orb(self.session.level)
        self.orb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)  # the window handles clicks and dragging
        layout.addWidget(self.orb, 1)

        self._body = QWidget()
        body = QVBoxLayout(self._body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        self.state_label = QLabel(self._label, objectName="state", alignment=Qt.AlignmentFlag.AlignCenter)
        self.current_label = QLabel("", objectName="current", alignment=Qt.AlignmentFlag.AlignCenter)
        for label in (self.state_label, self.current_label):
            label.setTextFormat(Qt.TextFormat.PlainText)
        self.transcript = QPlainTextEdit(readOnly=True)
        self.transcript.setMaximumBlockCount(500)
        self.transcript.setAccessibleName("Transcript")
        self.transcript.setMinimumHeight(70)
        self.card = ConfirmCard(self.session.answer)
        self.input = QLineEdit(placeholderText="Type a request")
        self.input.setAccessibleName("Request")
        self.input.returnPressed.connect(self._submit)
        for widget in (self.state_label, self.current_label, self.transcript, self.card, self.input):
            body.addWidget(widget)
        body.setStretchFactor(self.transcript, 1)
        row = QHBoxLayout()
        self.mute = _button("Mute mic", "Turn the microphone off", self._toggle_mute)
        self.mute.setCheckable(True)
        self.retry = _button("Retry voice", "Look for the microphone again", self.session.retry)
        self.stop = _button("Stop", "Stop speaking and acting. Also cancels a planned shutdown", self.session.stop)
        self.resume = _button("Resume", "Allow actions again", self.session.resume, "primary")
        for button in (self.mute, self.retry, self.stop, self.resume):
            row.addWidget(button)
        body.addLayout(row)
        layout.addWidget(self._body, 3)
        self._show_status()

    # --- What Echo reports ---

    def handle(self, event: Event) -> None:
        if event.kind == "state":
            self._label = event.data
            self.orb.set_state(event.text)
            self._show_label()
        elif event.kind in _NAMES:
            self._add_line(event.kind, event.text)
            if event.kind == "reminder":
                self.show()
                self.raise_()
        elif event.kind == "current":
            self._current = event.text
            self._show_current()
        elif event.kind == "status":
            self._show_status()
        elif event.kind == "confirm":
            self._open_card(event.text, *event.data)
        elif event.kind == "confirm_end":
            self._close_card()

    def _show_label(self) -> None:
        self.state_label.setText("Waiting for your answer" if self.card.id is not None else self._label)
        self.orb.setToolTip(self._label)

    def _show_current(self) -> None:
        metrics = QFontMetrics(self.current_label.font())
        line = " ".join(self._current.split())
        self.current_label.setText(metrics.elidedText(line, Qt.TextElideMode.ElideRight, self.width() - 50))
        self.current_label.setToolTip("")

    def _add_line(self, kind: str, text: str) -> None:
        at_end = self.transcript.verticalScrollBar().value() >= self.transcript.verticalScrollBar().maximum() - 4
        cursor = QTextCursor(self.transcript.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.transcript.document().isEmpty():
            cursor.insertBlock()
        style = QTextCharFormat()
        style.setForeground(QColor(TRANSCRIPT_COLORS[kind]))
        if _NAMES[kind]:
            style.setFontWeight(600)
            cursor.insertText(_NAMES[kind], style)
            style.setFontWeight(400)
        cursor.insertText(text, style)  # plain text: nothing in it is treated as HTML
        if at_end:
            self._scroll_down()

    def _scroll_down(self) -> None:
        self.transcript.verticalScrollBar().setValue(self.transcript.verticalScrollBar().maximum())

    def _show_status(self) -> None:
        status = self.session.status()
        self.badge.setVisible(status["dry_run"])
        self.mute.setChecked(status["muted"])
        self.mute.setText("Unmute mic" if status["muted"] else "Mute mic")
        self.mute.setVisible(not status["voice_problem"])
        self.mute.setEnabled(status["voice"] or status["muted"])
        self.retry.setVisible(bool(status["voice_problem"]))
        self.stop.setVisible(not status["stopped"])
        self.resume.setVisible(status["stopped"])

    # --- Confirmation ---

    def _open_card(self, action: str, confirmation: int, seconds: float) -> None:
        self._draft = self.input.text()
        self.input.clear()  # what you were typing is no answer
        self.input.setPlaceholderText("Or type yes")
        if self._compact:
            self.toggle_compact()
        self.card.open(action, confirmation, seconds)
        self._show_label()
        self.show()
        self.raise_()
        QTimer.singleShot(0, self._scroll_down)  # once the card has taken its space

    def _close_card(self) -> None:
        self.card.close_card()
        self.input.setPlaceholderText("Type a request")
        self.input.setText(self._draft)
        self._draft = ""
        self._show_label()

    # --- Your input ---

    def _submit(self) -> None:
        text = self.input.text()
        self.input.clear()
        if self.card.id is not None:
            self.session.answer(self.card.id, text)
        else:
            self.session.submit(text)

    def _toggle_mute(self) -> None:
        self.session.set_muted(not self.session.muted)

    # --- Size and position ---

    def toggle_compact(self) -> None:
        if not self._compact and self.card.id is not None:
            return  # the question must stay visible
        self._compact = not self._compact
        self._header.setVisible(not self._compact)
        self._body.setVisible(not self._compact)
        margins = (0, 0, 0, 0) if self._compact else (14, 10, 14, 14)
        self._layout.setContentsMargins(*margins)
        self._resize(_COMPACT if self._compact else _FULL)
        self.setToolTip("Click to open" if self._compact else "")
        self.update()

    def _resize(self, size: tuple[int, int]) -> None:
        """Keeps the bottom right corner where it is, and the window on the screen."""
        corner = self.geometry().bottomRight()
        self.setFixedSize(*size)
        self.move(corner - QPoint(size[0] - 1, size[1] - 1))
        self._keep_on_screen()

    def _keep_on_screen(self) -> None:
        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.move(max(area.left(), min(self.x(), area.right() - self.width() + 1)),
                  max(area.top(), min(self.y(), area.bottom() - self.height() + 1)))

    def _restore_position(self) -> None:
        corner = self._memory.value("corner") if self._memory else None
        if not isinstance(corner, QPoint):
            corner = QGuiApplication.primaryScreen().availableGeometry().bottomRight() - QPoint(32, 32)  # bottom-8 right-8
        self.move(corner - QPoint(self.width() - 1, self.height() - 1))
        self._keep_on_screen()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag, self._dragged = event.globalPosition().toPoint() - self.pos(), False

    def mouseMoveEvent(self, event) -> None:
        if self._drag is not None:
            target = event.globalPosition().toPoint() - self._drag
            if self._dragged or (target - self.pos()).manhattanLength() >= QApplication.startDragDistance():
                self._dragged = True
                self.move(target)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag is None:
            return
        self._drag = None
        if self._dragged:
            self._keep_on_screen()
            if self._memory:
                self._memory.setValue("corner", self.geometry().bottomRight())
        elif self._compact or self.orb.geometry().contains(event.position().toPoint()):
            self.toggle_compact()

    def closeEvent(self, event) -> None:
        """Closing hides the window. Quit is in the tray menu."""
        event.ignore()
        if self.card.id is not None:
            self.session.answer(self.card.id, "no")
        self.hide()
        self.hidden_by_user.emit()

    def paintEvent(self, event) -> None:
        if self._compact:
            return  # only the orb
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        background = QLinearGradient(area.topLeft(), area.bottomLeft())
        background.setColorAt(0, color(DARK, 0.97))
        background.setColorAt(1, color(DARKER, 0.97))
        painter.setBrush(background)
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1))
        painter.drawRoundedRect(area, 20, 20)
