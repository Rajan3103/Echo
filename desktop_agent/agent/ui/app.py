"""Starts the window, the tray icon and Echo. Everything runs in one process, so there is no local server."""
import ctypes
import signal
import sys
import time

import win32api
import win32event
import winerror
from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from ..action_log import DEFAULT_PATH as LOG_PATH
from ..assembly import create_agent
from ..config import Settings
from ..emergency import start_hotkey
from ..errors import AgentError
from ..paths import ENV, FROZEN
from ..services import create_services
from .orb import tray_icon
from .session import Event, Session
from .settings import SettingsDialog
from .theme import STYLE
from .welcome import SetupWizard
from .window import EchoWindow


class Bridge(QObject):
    """Moves events from Echo's thread to the window's."""
    event = Signal(object)


class Tray(QSystemTrayIcon):
    def __init__(self, session: Session, window: EchoWindow, open_settings, quit_app):
        super().__init__(tray_icon("idle"))
        self._session, self._window, self._state = session, window, "idle"
        self._told = False
        self._menu = QMenu()
        self._menu.setStyleSheet(STYLE)
        self._show = self._add("Hide", self.toggle_window)
        self._mute = self._add("Mute microphone", lambda: session.set_muted(not session.muted))
        self._stop = self._add("Stop", session.stop)
        self._resume = self._add("Resume", session.resume)
        self._menu.addSeparator()
        self._add("Settings...", open_settings)
        self._add("Quit Echo", quit_app)
        self._menu.aboutToShow.connect(self.refresh)
        self.setContextMenu(self._menu)
        self.setToolTip("Echo")
        self.activated.connect(lambda reason: reason == self.ActivationReason.Trigger and self.toggle_window())
        window.hidden_by_user.connect(self._explain)

    def _add(self, text: str, clicked) -> QAction:
        action = self._menu.addAction(text)
        action.triggered.connect(lambda _checked=False: clicked())
        return action

    def handle(self, event: Event) -> None:
        if event.kind == "state":
            self._state = event.text
            self.setToolTip(f"Echo: {event.data}"[:120])
        if event.kind in ("state", "status"):
            self.setIcon(tray_icon(self._state, self._session.muted))

        if event.kind == "reminder":
            self.showMessage("Echo", event.text, self.MessageIcon.NoIcon, 15_000)

    def refresh(self) -> None:
        status = self._session.status()
        self._show.setText("Hide" if self._window.isVisible() else "Show")
        self._mute.setText("Unmute microphone" if status["muted"] else "Mute microphone")
        self._mute.setEnabled(status["voice"] or status["muted"])
        self._stop.setVisible(not status["stopped"])
        self._resume.setVisible(status["stopped"])

    def toggle_window(self) -> None:
        if self._window.isVisible():
            self._window.close()
        else:
            self._window.show()
            self._window.raise_()

    def _explain(self) -> None:
        if not self._told:
            self._told = True
            muted = "" if self._session.muted or not self._session.status()["voice"] else " and still listening"
            self.showMessage("Echo", f"Echo is still running{muted}. Click this icon to bring it back.",
                             self.MessageIcon.NoIcon, 4000)


def _already_running() -> bool:
    global _mutex  # kept until the process ends
    _mutex = win32event.CreateMutex(None, False, "Local\\EchoDesktopAgentWindow")
    return win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS


def _wait_for_tray() -> None:
    """Right after signing in, the taskbar may not be there yet."""
    for _ in range(60):
        if QSystemTrayIcon.isSystemTrayAvailable():
            return
        time.sleep(0.5)


def run(*, dry_run: bool = False, use_ai: bool = True, setup: bool = False, hidden: bool = False) -> int:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Echo.DesktopAgent")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Echo")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(tray_icon("idle"))
    if _already_running():
        QMessageBox.information(None, "Echo", "Echo is already running. Look for its icon in the system tray.")
        return 1
    try:
        settings = Settings.load()
        if setup or (FROZEN and not ENV.exists()):
            wizard = SetupWizard(settings)
            wizard.exec()  # closing it is fine: Echo starts, and offers it again the next time
            settings = wizard.settings
        services, connections = create_services()
        agent = create_agent(settings, None, services, use_ai=use_ai, dry_run=dry_run)
    except AgentError as e:
        QMessageBox.critical(None, "Echo", f"{e}\n\nCorrect {ENV} and start Echo again.")
        return 1

    bridge = Bridge()
    session = Session(agent, settings, bridge.event.emit, use_ai=use_ai, dry_run=dry_run)
    window = EchoWindow(session, QSettings(str(LOG_PATH.with_name("window.ini")), QSettings.Format.IniFormat))
    dialogs: list[SettingsDialog] = []

    def open_settings() -> None:
        if not dialogs:
            dialog = SettingsDialog(session.settings, session.apply, memory=services.memory, connections=connections,
                                    on_deleted=session.forget_conversation)
            dialog.finished.connect(lambda _result: (dialogs.clear(), dialog.deleteLater()))
            dialogs.append(dialog)
        dialogs[0].show()
        dialogs[0].raise_()
        dialogs[0].activateWindow()

    if hidden:
        _wait_for_tray()
    tray = Tray(session, window, open_settings, app.quit)
    window.settings_wanted.connect(open_settings)
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()
    else:
        hidden = False
        window.hidden_by_user.connect(app.quit)  # or there would be no way back

    def on_event(event: Event) -> None:
        window.handle(event)
        tray.handle(event)
        if event.kind == "quit":
            app.quit()
    bridge.event.connect(on_event)
    try:
        start_hotkey(settings.emergency_stop_hotkey, session.emergency_stop)
    except AgentError as e:
        window.handle(Event("notice", f"{e} Set EMERGENCY_STOP_HOTKEY in .env to another one."))
    signal.signal(signal.SIGINT, lambda *_: app.quit())  # Ctrl+C in the console
    app.aboutToQuit.connect(session.close)
    if hidden:
        tray.showMessage("Echo", "Echo has started and may be listening. Click this icon to open it.",
                         tray.MessageIcon.NoIcon, 4000)
    else:
        window.show()
    session.start()
    return app.exec()
