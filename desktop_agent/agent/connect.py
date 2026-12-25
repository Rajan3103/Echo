"""Setting up online services from the console."""
import getpass
from typing import Optional

from .errors import AgentError
from .search import PROVIDERS
from .services import APPS, TITLES, Connections


def _known(name: str) -> str:
    if name not in TITLES:
        raise AgentError(f"Choose one of: {', '.join(TITLES)}")
    return name


def run(connections: Connections, connect: Optional[str] = None, disconnect: Optional[str] = None) -> int:
    if disconnect:
        print(connections.disconnect(_known(disconnect)))
    elif connect:
        name = _known(connect)
        if name == "web_search":
            provider = input(f"Provider ({' or '.join(PROVIDERS)}): ").strip().lower()
            connections.search.connect(provider, getpass.getpass("API key (not shown): "))
        else:
            app = APPS[name]
            saved = connections.client_id(app)
            typed = input(f"{app.capitalize()} client ID{f' [{saved}]' if saved else ''}: ").strip()
            if typed or not saved:
                secret = getpass.getpass("Client secret (not shown): ") if app == "google" else ""
                connections.save_app(app, typed, secret)
            print("Finish signing in in your browser. Ctrl+C cancels.")
            connections.connect(name)
        print(f"{TITLES[name]} is connected.")
    else:
        for name, title in TITLES.items():
            print(f"{name:<16} {title}: {'connected' if connections.connected(name) else 'not set up'}")
    return 0
