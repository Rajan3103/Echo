# Echo Desktop Agent

Controls a Windows laptop through a fixed set of typed tools. It runs directly on Windows and needs no Docker,
Postgres, Redis or ChromaDB.

## Run

```powershell
cd desktop_agent
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python main.py            # text mode, type 'help'
.venv\Scripts\python main.py --dry-run  # shows which tool would run, does nothing
.venv\Scripts\python -m pytest          # Windows calls are mocked
```

`call <tool> <json>` in text mode calls a tool exactly as an AI would, for example `call set_volume {"level": 30}`.

## Adding an app or website

Edit `apps.json`. Each app has friendly names, the process names of its windows, and one launch target:

- `exe`: a program registered with Windows, such as `chrome.exe`, or an absolute path
- `aumid`: the AppID shown by `Get-StartApps` in PowerShell

Store apps shown by `ApplicationFrameHost.exe` also need `store_window_title`. Shells can't be added.

## Safety rules

- No tool starts a shell or a process with arguments. A test fails if `subprocess`, `os.system` or similar appears.
- App names are only looked up in `apps.json`. They are never used as a path or command.
- Typing is blocked in terminals, code editors, File Explorer, the Start menu and the Run dialog, and stops if the
  active window changes.
- Only documents and media inside your personal folders can be opened. Programs, scripts, shortcuts and HTML can't.
- Only `http` and `https` addresses can be opened.
- Sleep and shutdown need confirmation, and are refused if nobody can be asked. Shutdown isn't forced, so apps can
  ask you to save.

## Layout

| File | Purpose |
|---|---|
| `agent/tools.py` | The tools and their argument models |
| `agent/registry.py` | Validates and runs tool calls, exports schemas for an AI |
| `agent/safety.py` | Rules for typing, web addresses and files |
| `agent/apps.py` | Loads the allowlist |
| `agent/windows.py` | Every call into Windows |
| `agent/text_mode.py` | Turns typed commands into tool calls |

To connect an AI, pass `Agent.schemas()` to the model and its tool calls to `Agent.execute(name, arguments)`.
