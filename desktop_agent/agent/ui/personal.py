"""The Memory and Connections tabs of the settings."""
import threading
from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .. import paths
from ..errors import AgentError
from ..memory import Memory
from ..search import PROVIDERS
from ..services import APPS, TITLES, Connections


def _hint(text: str) -> QLabel:
    return QLabel(text, objectName="hint", wordWrap=True)


def _button(text: str, clicked: Callable[[], None]) -> QPushButton:
    button = QPushButton(text)
    button.setAutoDefault(False)
    button.clicked.connect(lambda _checked=False: clicked())
    return button


class MemoryTab(QWidget):
    def __init__(self, memory: Memory, on_deleted: Callable[[], None]):
        super().__init__()
        self._memory, self._on_deleted = memory, on_deleted
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(_hint(f"Everything Echo remembers. It is stored unencrypted on this laptop, in {paths.DATA}. "
                               "With OpenAI, facts and preferences are sent along with your requests."))
        self.list = QListWidget(selectionMode=QAbstractItemView.SelectionMode.ExtendedSelection, wordWrap=True)
        self.list.setAccessibleName("Remembered things")
        layout.addWidget(self.list, 1)
        self.message = _hint("")
        layout.addWidget(self.message)
        row = QHBoxLayout()
        self.delete = _button("Delete selected", self.delete_selected)
        self.delete_all = _button("Delete everything", self.delete_everything)
        row.addWidget(self.delete)
        row.addWidget(self.delete_all)
        layout.addLayout(row)
        self.list.itemSelectionChanged.connect(self._update_buttons)

    def showEvent(self, event) -> None:
        self.reload()

    def _update_buttons(self) -> None:
        self.delete.setEnabled(bool(self.list.selectedItems()))
        self.delete_all.setEnabled(self.list.count() > 0)

    def reload(self) -> None:
        self.list.clear()
        try:
            for item in self._memory.items():
                row = QListWidgetItem(f"{item.kind.capitalize()}: {item.text}")
                row.setData(Qt.ItemDataRole.UserRole, item)
                self.list.addItem(row)
            self.message.setText("" if self.list.count() else "Nothing yet. Say, for example, 'remember that my desk is upstairs'.")
        except AgentError as e:
            self.message.setText(str(e))
        self._update_buttons()

    def delete_selected(self) -> None:
        self._delete(lambda: [self._memory.delete(row.data(Qt.ItemDataRole.UserRole)) for row in self.list.selectedItems()])

    def delete_everything(self) -> None:
        if QMessageBox.question(self, "Echo", "Delete all preferences, facts, reminders and routines? This can't be undone."
                                ) == QMessageBox.StandardButton.Yes:
            self._delete(self._memory.clear)

    def _delete(self, action: Callable[[], object]) -> None:
        try:
            action()
            self._on_deleted()
            self.reload()
        except AgentError as e:
            self.message.setText(str(e))


class ConnectionsTab(QWidget):
    """Connecting works at once, without Save. Keys and sign-ins go to the Windows Credential Manager."""
    _finished = Signal(str, str)  # connection, problem

    def __init__(self, connections: Connections):
        super().__init__()
        self._connections = connections
        self._cancel: Optional[threading.Event] = None
        self.status: dict[str, QLabel] = {}
        self.buttons: dict[str, QPushButton] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(_hint("INTEGRATIONS.md explains where to get the keys and client IDs. They are stored in the Windows "
                               "Credential Manager, not in a file."))
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.provider = QComboBox()
        for name, title in PROVIDERS.items():
            self.provider.addItem(title, name)
        self.search_key = self._secret("API key")
        self.google_id = self._text(connections.client_id("google"), "….apps.googleusercontent.com")
        self.google_secret = self._secret("Client secret")
        self.spotify_id = self._text(connections.client_id("spotify"), "Client ID")
        form.addRow("Search with", self.provider)
        form.addRow("Search key", self.search_key)
        form.addRow("Google client ID", self.google_id)
        form.addRow("Google client secret", self.google_secret)
        form.addRow("Spotify client ID", self.spotify_id)
        layout.addLayout(form)
        grid = QGridLayout()
        for row, (name, title) in enumerate(TITLES.items()):
            self.status[name] = QLabel()
            self.buttons[name] = _button("", lambda name=name: self._clicked(name))
            grid.addWidget(QLabel(title), row, 0)
            grid.addWidget(self.status[name], row, 1)
            grid.addWidget(self.buttons[name], row, 2)
        layout.addLayout(grid)
        self.message = _hint("")
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        layout.addStretch()
        self._finished.connect(self._done)
        self.refresh()

    @staticmethod
    def _text(value: str, placeholder: str) -> QLineEdit:
        return QLineEdit(value, placeholderText=placeholder)

    @staticmethod
    def _secret(placeholder: str) -> QLineEdit:
        return QLineEdit(echoMode=QLineEdit.EchoMode.Password, placeholderText=placeholder)

    def refresh(self) -> None:
        for name in TITLES:
            try:
                connected = self._connections.connected(name)
            except AgentError as e:
                connected = False
                self.message.setText(str(e))
            self.status[name].setText("Connected" if connected else "Not set up")
            self.buttons[name].setText("Disconnect" if connected else "Connect")
            self.buttons[name].setEnabled(self._cancel is None)

    def _clicked(self, name: str) -> None:
        try:
            if self._connections.connected(name):
                self.message.setText(f"{TITLES[name]}: {self._connections.disconnect(name)}")
                self.refresh()
                return
            if name != "web_search":
                if APPS[name] == "google":
                    self._connections.save_app("google", self.google_id.text(), self.google_secret.text())
                else:
                    self._connections.save_app("spotify", self.spotify_id.text())
        except AgentError as e:
            self.message.setText(str(e))
            return
        self._cancel = cancel = threading.Event()
        provider, key = self.provider.currentData(), self.search_key.text()
        self.message.setText("Trying the key..." if name == "web_search" else "Finish signing in in your browser...")
        self.refresh()

        def work():
            problem = ""
            try:
                if name == "web_search":
                    self._connections.search.connect(provider, key)
                else:
                    self._connections.connect(name, cancel)
            except Exception as e:
                problem = str(e) if isinstance(e, AgentError) else f"{type(e).__name__}: {e}"
            try:
                self._finished.emit(name, problem)
            except RuntimeError:
                pass  # the dialog was closed
        threading.Thread(target=work, name="connect", daemon=True).start()

    def _done(self, name: str, problem: str) -> None:
        self._cancel = None
        self.message.setText(problem or f"{TITLES[name]} is connected.")
        if not problem:
            self.search_key.clear()
            self.google_secret.clear()
        self.refresh()

    def cancel(self) -> None:
        """Closing the settings ends a sign-in that is still waiting."""
        if self._cancel:
            self._cancel.set()
