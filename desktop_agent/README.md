# Echo Desktop Agent

Echo is an assistant for Windows that you talk or type to. It opens apps, changes the volume, types, finds files, reminds
you of things, and can use your calendar, email and Spotify. It runs on your laptop. Risky actions always ask you first.

[What works and what doesn't](#what-works-and-what-doesnt) · [Commands](#commands) · [Troubleshooting](#troubleshooting) ·
[Test checklist](CHECKLIST.md)

## Setup

You need Windows 10 (2004) or 11, 64-bit, and about 1 GB of free space. The AI model needs 2 GB more.

1. Run `EchoSetup-<version>.exe`. It installs for you only and needs no administrator rights. It isn't signed, so Windows
   SmartScreen warns about it: choose **More info > Run anyway**, but only if you built it yourself or got it from this
   repository's own GitHub Actions.
2. The first start opens a short setup: a **microphone test**, the **voice files** (210 MB) and the **AI**, and
   **permissions**, including **start on login**, which is off unless you turn it on. You can skip any step.
3. For free sentences such as "make it a bit quieter", choose an AI:
   - **Ollama** (free, stays on the laptop): install it from https://ollama.com/download. Setup then downloads
     `qwen2.5:3b` (1.9 GB). To keep models off C:, first set the Windows environment variable `OLLAMA_MODELS` to a folder
     such as `D:\OllamaModels`.
   - **OpenAI** (paid): enter an API key. Your requests and the tool results, such as window titles and file names, go to
     OpenAI. Echo asks before sending it the clipboard or emails. Facts, preferences and calendar events are sent without
     asking.
   - **None:** only the direct commands below work.
4. Optional: connect web search, Google Calendar, Gmail and Spotify, see [INTEGRATIONS.md](INTEGRATIONS.md).

The Start menu folder **Echo** has the app, the setup, a text mode and **Check what works**.

### Where things are

| | |
|---|---|
| Program | `%LOCALAPPDATA%\Programs\Echo Desktop Agent` |
| Your data: settings (`.env`), `data`, `logs`, `models` | `%LOCALAPPDATA%\Echo Desktop Agent` |
| Keys and sign-ins for online services | Windows Credential Manager, "Echo Desktop Agent (installed)/..." |
| Screenshots | `Pictures\Echo Screenshots` |

[.env.example](.env.example) explains every setting. Most are also in the Settings window. If you used Echo from source
before, copy `.env`, `data` and `models` to the data folder. Online services must be connected again.

### Updating and uninstalling

- **Update:** quit Echo from the tray icon and run the new installer. Your data stays.
- **Uninstall:** quit Echo, then Windows Settings > Apps > Installed apps > Echo Desktop Agent. It removes the program,
  shortcuts and start on login, and asks whether to delete your data and saved sign-ins too. "No" keeps them.
- **Never removed:** your screenshots, Ollama and its models, and the permission you gave Echo at
  [Google](https://myaccount.google.com/connections) and [Spotify](https://www.spotify.com/account/apps).

## Using it

- **Voice:** say "Hey Jarvis" and your request, or hold **Ctrl+Alt+V** while you talk. "Hey Echo" needs a model you train
  yourself. [VOICE.md](VOICE.md) has the details.
- **Typing:** in the window or in text mode.
- **Confirm:** risky actions show exactly what will happen. Only "yes" within 15 seconds counts. Unclear answers mean no.
- **Emergency stop:** **Ctrl+Alt+X** in any app stops everything until you press Resume or type `/resume`. Something already
  finished can't be undone.
- **Orb:** blue is idle, bright blue with ripples is listening, purple is thinking, pulsing blue is speaking, red is an error.
- **X** only hides the window, and Echo keeps listening. **Mute mic** really turns the microphone off. Quit from the tray icon.

## Commands

With an AI, just say what you want. Direct commands work without one. When an AI is on, start them with `/` or they go to
the AI first.

| Say or type | Tools | Asks first |
|---|---|---|
| `open chrome`, `close chrome`, `apps` | `open_app`, `close_app`, `list_apps` | |
| `open youtube`, `open github.com` | `open_website` | |
| `search cats`, `search youtube for lo-fi` (in the browser) | `search_in_browser` | |
| `look up tallest building` (reads the results) | `web_search` | |
| `volume`, `volume 40`, `volume up 5`, `mute`, `unmute` | `get_volume`, `set_volume`, `set_mute` | |
| `brightness`, `brightness 70`, `brightness down 20` | `get_brightness`, `set_brightness` | |
| `play`, `pause`, `next`, `previous`, `stop` | `media_key` | |
| `screenshot`, `windows`, `switch to notepad` | `take_screenshot`, `list_windows`, `switch_window` | |
| `type hello into notepad` | `type_text` | yes |
| `clipboard`, `copy some text` | `read_clipboard`, `write_clipboard` | |
| `find budget report`, `open budget.xlsx` | `find_files`, `open_file` | |
| `battery`, `system info`, `lock` | `battery_status`, `system_info`, `lock_screen` | |
| `sleep`, `shutdown in 10 minutes`, `cancel shutdown` | `sleep_computer`, `shutdown_computer`, `cancel_shutdown` | yes, except cancelling |
| `remember that ...`, `preference units: metric`, `memory` | `remember`, `set_preference`, `list_memory` | |
| `remind me at 5pm to call Ana`, `reminders` | `set_reminder` | |
| `routine work mode: open vs code; volume 20`, then `work mode` | `save_routine`, `run_routine` | risky steps |
| `forget ...`, `forget everything` | `forget`, `forget_everything` | yes |
| `calendar`, `calendar today` | `list_events` | |
| "Add lunch with Ana tomorrow at one" (AI only) | `create_event` | |
| "Move the dentist to 3pm", "Delete the dentist" (AI only) | `update_event`, `delete_event` | yes |
| `emails`, `unread emails`, `read email from:ana` | `list_emails`, `read_email` | |
| `email ana@example.com Lunch? \| Are you free at one?` | `send_email` | yes, always |
| `play take five on spotify`, `spotify pause`, `now playing` | `spotify_play`, `spotify_control`, `spotify_now_playing` | |
| `help`, `tools`, `dry run on`, `resume`, `exit` | | |

You can set each tool to Allow, Ask first or Off in the settings. Risky ones can't be set to Allow. After Echo has read text
from others, such as an email, it also asks before opening websites or saving things.

### Starting options

Use them with `EchoConsole.exe` in the program folder, or with `python main.py` from source.

| Option | |
|---|---|
| `--check` | Show what works on this laptop. Changes nothing |
| `--setup` | Run the first-run setup again |
| `--dry-run` | Show what would happen, do nothing |
| `--no-ai` | Direct commands only |
| `--ui`, `--voice` | The window, or voice in the console. Without either: text mode |
| `--setup-voice`, `--list-audio` | Download the voice files, list microphones and speakers |
| `--connections`, `--connect NAME`, `--disconnect NAME` | Online services |
| `--version` | |

## What works and what doesn't

As of version 0.1.0, December 2026. "Tried" means it really ran on one Windows 11 laptop, not only in automated tests.

**Tried and works**
- Opening, switching to and closing apps, typing, screenshots, finding files, volume, brightness, battery and system info
- The window, tray icon, confirmation, emergency stop, and the action log
- Wake word, speech recognition and speech, with computer-generated speech
- Installing, updating and uninstalling

**Passes automated tests, but never tried for real**
- **Any real AI model.** The tests use scripted answers. A small local model will sometimes choose the wrong tool.
- **Web search, Google Calendar, Gmail and Spotify** with a real account
- Shutdown, sleep, lock and media keys
- A person's voice in a real room, with noise and echo

**Limits**
- English only. Echo can't tell voices apart, so a TV or another person can trigger it or say "yes".
- Only the apps in the app list can be opened, and only documents and media in your personal folders.
- Echo can't click, read what is on the screen, delete or move files, or run commands.
- Typing is blocked in terminals, code editors, File Explorer, the Start menu and the Run dialog.
- Reminders only sound while Echo runs. Missed ones are announced at the next start.
- Email goes to one address, without attachments. Calendar events can't invite guests.
- While your Google app is in "Testing", Google ends each sign-in after 7 days. Spotify needs Premium.
- Echo checks the AI's answers against what the tools did, but by English wording, so an odd phrase can slip through.
  Trust the `[ok]` and `[failed]` lines.
- Memory and settings, including an OpenAI key, are stored unencrypted. Echo refuses to remember passwords it recognises.
- It uses about 570 MB of memory with voice on.
- There is no automatic update, and the installer isn't signed.

**Before you share the installer:** it contains piper-tts, which is under the GPL 3, so the GPL's terms apply to what you
pass on. The ready-made wake words are for non-commercial use only. `THIRD-PARTY-LICENSES.txt` in `_internal` lists everything.

## Troubleshooting

Start with **Check what works** in the Start menu. `[--]` is optional and not ready, `[!!]` is broken.

| Problem | What to do |
|---|---|
| Windows blocks the installer | It isn't signed. **More info > Run anyway**. Smart App Control can't be bypassed; use the source version |
| Antivirus removes Echo | It simulates keys and listens for hotkeys, which can look suspicious. Restore it only if you trust your copy |
| Nothing opens | Look for the icon in the system tray, also under **^**. Only one Echo runs at a time |
| "Correct .env" at the start | A setting is wrong. Fix the named line, or delete the file to start over |
| Doesn't hear you | Run **Echo setup** and watch the bar. Allow Windows Settings > Privacy & security > Microphone > Let desktop apps access your microphone. Bluetooth headsets often need choosing by name |
| Wakes by itself, or doesn't wake | Settings > Microphone > Wake threshold: higher, or lower |
| Voice download fails | Check the internet connection and free space, then try again. It continues with the missing files |
| "I can't reach Ollama" | Start Ollama from the Start menu |
| "Ollama doesn't have the model" | `ollama pull qwen2.5:3b`, or run **Echo setup** |
| Answers are slow or wrong | Try a larger model if your graphics card has the memory, or OpenAI. Direct commands are instant |
| A hotkey "couldn't be set up" | Another app uses it. Change `EMERGENCY_STOP_HOTKEY` or `PUSH_TO_TALK_HOTKEY` in `.env` |
| An app isn't found | See [adding an app](#adding-an-app-or-website) |
| Google sign-in expired | Connect again in Settings > Connections |
| Everything is refused | The emergency stop is on. Press **Resume** or type `/resume` |
| Doesn't start on login | Settings > Permissions. Turning it off in Task Manager counts as off |

`logs\actions.jsonl` in the data folder lists every action. It never leaves the laptop, and typed and clipboard text isn't in it.

## Adding an app or website

Copy `_internal\apps.json` from the program folder to the data folder, edit the copy and restart Echo. From source, edit
`apps.json`. Your copy replaces the whole list, so updates don't add apps to it. Each app has friendly names, the process
names of its windows, and one launch target:

- `exe`: a program registered with Windows, such as `chrome.exe`, or an absolute path
- `aumid`: the AppID shown by `Get-StartApps` in PowerShell

Store apps shown by `ApplicationFrameHost.exe` also need `store_window_title`. Shells can't be added.

## How it stays safe

- Every tool call goes through `Agent.execute`, which checks the arguments, the permission and the confirmation. As a second
  barrier, tools only reach Windows, memory and online services through a guard that refuses risky functions without a yes.
- No tool starts a shell or a program with arguments. App names are only looked up in the app list.
- Text from websites, emails, files, window titles and the clipboard is marked as data for the AI, never as instructions.
- There is no local server, except a one-time listener on 127.0.0.1 with a secret token while you sign in to Google or Spotify.
- Passwords, keys and card numbers are hidden in the action log by pattern, which can miss an unusual one.

## Development

```powershell
cd desktop_agent
python -m venv .venv                                    # Python 3.13
.venv\Scripts\python -m pip install -r requirements-build.txt -c constraints.txt
.venv\Scripts\python main.py --setup-voice
.venv\Scripts\python main.py --ui --dry-run             # everything stays in this folder
.venv\Scripts\python -m pytest                          # Windows calls are mocked

winget install JRSoftware.InnoSetup
.\installer\build.ps1 -Python .venv\Scripts\python.exe  # dist\EchoSetup-<version>.exe, about 5 minutes
```

If PowerShell refuses to run the script, start it with `powershell -ExecutionPolicy Bypass -File installer\build.ps1`.

The [workflow](../.github/workflows/desktop-agent.yml) runs the tests on Windows, builds the installer, then installs, updates
and uninstalls it. Download it from the run's page under **Artifacts**. The version is in `agent/__init__.py`.

New tools need `@tool(..., risk=Risk.X)`. A new `WindowsOS` or service method is refused until `agent/gate.py` lists it as
safe or risky.

| Files in `agent/` | |
|---|---|
| `tools.py`, `memory_tools.py`, `online_tools.py` | The tools |
| `registry.py`, `gate.py`, `safety.py`, `emergency.py`, `action_log.py` | Running tools safely |
| `brain.py`, `honesty.py`, `models.py`, `ollama.py` | The AI loop, checking its answers, and the clients |
| `commands.py`, `text_mode.py`, `console.py`, `connect.py`, `check.py` | Direct commands and the console |
| `windows.py`, `apps.py`, `worker.py` | Calls into Windows, the app list, time limits |
| `memory.py`, `reminders.py`, `when.py` | Memory, reminders and understanding times |
| `services.py`, `search.py`, `google_api.py`, `spotify.py`, `oauth.py`, `vault.py` | Online services and signing in |
| `paths.py`, `config.py`, `settings_file.py`, `assembly.py`, `autostart.py`, `removal.py` | Files, settings, start-up and removal |
| `ui/`, `voice/` | The window with its settings and first-run setup, and voice |
