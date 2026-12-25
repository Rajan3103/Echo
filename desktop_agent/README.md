# Echo Desktop Agent

Echo is an assistant that controls a Windows laptop through a fixed set of typed tools. It runs directly on Windows and needs no Docker,
Postgres, Redis or ChromaDB.

## Run

```powershell
cd desktop_agent
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env                  # then choose the AI, see below
.venv\Scripts\python main.py            # talk to Echo
.venv\Scripts\pythonw main.py --ui      # the window, without a console
.venv\Scripts\python main.py --voice    # hands-free, see VOICE.md for the one-time setup
.venv\Scripts\python main.py --no-ai    # direct commands only, type 'help'
.venv\Scripts\python main.py --dry-run  # shows which tools would run, does nothing
.venv\Scripts\python -m pytest          # Windows calls are mocked
```

With the AI on, start a line with `/` for a direct command, such as `/volume 40`. `/forget` clears the conversation, but not the memory.

`call <tool> <json>` in direct commands calls a tool exactly as an AI would, for example `call set_volume {"level": 30}`.

## Memory, reminders and routines

Say, type or use as direct commands:

| | |
|---|---|
| Facts | "remember that my sister is called Ana" |
| Preferences | "I prefer metric units", or `preference units: metric` |
| Reminders | "remind me at 5pm to call Ana", "... every weekday" (with the AI) |
| Routines | `routine work mode: open vs code; volume 20`, then just "work mode" |
| View | "what do you remember?", `memory`, `reminders`, or **Settings > Memory** |
| Delete | "forget my sister", "forget everything", or **Settings > Memory** |

- Everything is in one SQLite file, `data/echo.db`, on this laptop. It **isn't encrypted**, so Echo refuses passwords, card
  numbers and keys. This check works by pattern and can miss an unusual one.
- The AI gets your preferences and facts with each request. With OpenAI, they are sent there.
- Deleting asks first, shows the exact item, wipes it from the file and also clears the conversation.
- Reminders only sound while Echo is running. Missed ones are announced at the next start.
- A routine is a list of direct commands. Every step goes through the same checks, so risky steps still ask.

## Web search, Google Calendar, Gmail and Spotify

Each is optional and says so when it isn't set up. [INTEGRATIONS.md](INTEGRATIONS.md) explains how to connect them.

## The window

`--ui` shows a small window that stays on top, and an icon in the system tray. It uses voice if that is set up (see
[VOICE.md](VOICE.md)), and typing always works.

- **Orb:** blue is idle, bright blue with ripples is listening, purple is thinking, pulsing blue is speaking, red is an
  error or stopped. Click it to show only the orb, and drag the window anywhere.
- **Confirm / Cancel:** the exact action, for 15 seconds. You can also say or type "yes". Confirm reacts after 0.7 seconds,
  and never to Enter or space, so a stray click or key can't confirm.
- **Mute mic** turns the microphone off, not just ignores it.
- **Stop** ends the current request and speech, and cancels a shutdown Echo planned. Ctrl+Alt+X does the same, but blocks
  everything until you press **Resume**.
- **X** only hides the window, and Echo keeps listening. Quit from the tray menu.
- **Settings** (microphone, voice, AI model, permissions) also show memory and connections. They are saved in `.env`. Each tool can be allowed, asked about first or
  turned off. Risky tools can't be set to "Allow".

The window and the agent are one process, so there is no local server that another program could reach. The only exception is a one-time listener while you sign in to
Google or Spotify. It is on 127.0.0.1 only and requires a token. Tests check this.
Tools can't see or type into Echo's own window.

## Choosing the AI

Set these in `.env`. `.env.example` lists every setting, including the limits.

**Ollama** (`AI_PROVIDER=ollama`, the default) is free and keeps everything on the laptop. Install it from
https://ollama.com/download, then run `ollama pull qwen2.5:3b` (1.9 GB, fits a 4 GB GPU). To keep models off C:, set the
Windows environment variable `OLLAMA_MODELS` to a folder such as `D:\OllamaModels` and restart Ollama first.

**OpenAI** (`AI_PROVIDER=openai` plus `OPENAI_API_KEY`) is paid. Your requests and the tool results, such as window
titles and file names, are sent to OpenAI. Echo asks before sending it the
clipboard or emails. Facts, preferences and calendar events are sent without asking.

## How Echo stays honest

- `[ok]`, `[failed]`, `[unknown]` and `[dry run]` lines come from the tools, never from the AI.
- An AI answer that claims something the tools didn't report is rejected. If the second try is no better, Echo gives a
  factual answer built from the tool results. This check looks for English wording and can miss an unusual phrase, so
  trust the bracketed lines if the two ever differ.
- `[no action was taken]` appears when you asked for something and no tool ran.
- A tool that times out is reported as unknown, because it may still have worked.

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
- Shutdown isn't forced, so apps can ask you to save.

## Confirmation

Every tool has a risk level, and every call goes through `Agent.execute`:

- **Low risk** runs immediately.
- **Everything else** (sleep, shutdown, typing, sending email, changing or deleting events, forgetting) shows the exact action and waits for `yes` or `y` plus Enter. After 15
  seconds, or with any other answer, it isn't run. One yes covers one action. Set `SPEAK_CONFIRMATIONS=true` to hear
  it as well.
- Deleting files and terminal commands have risk levels too, but no tool does these today.
- Only the confirmation prompt counts, by keyboard or, in voice mode, by voice. A "yes" in the conversation, from the AI,
  from a pipe or typed ahead doesn't.
- As a second barrier, tools reach Windows, the memory and online services through a guard that refuses risky functions without a confirmation, even if
  a tool is labelled wrongly.

Text from the clipboard, file names, window titles, websites, emails and the calendar is passed to the AI marked as
untrusted data. While the AI remembers such text, opening a website, searching in the
browser, or saving to memory or the calendar needs confirmation too, because it could carry that text away or plant
something false. Looking something up doesn't: that only reaches your search provider.

**Emergency stop:** Ctrl+Alt+X works in any app. It stops typing and the AI, cancels a shutdown Echo started, and refuses
everything until you type `/resume`. Something already finished can't be undone.

**Dry run:** start with `--dry-run`, set `DRY_RUN=true`, or type `/dry run on`.

**Action log:** `logs/actions.jsonl` records every tool call on this laptop only (4 files of 1 MB at most). Typed and
clipboard text is never written. Passwords, keys, card numbers and web address parameters are hidden by pattern, which
can miss an unusual one.

## Adding a tool

`@tool(..., risk=Risk.X)` requires a risk level. A new `WindowsOS` method is refused until it is listed in `agent/gate.py`
as safe or risky.

## Layout

| File | Purpose |
|---|---|
| `agent/tools.py` | The tools and their argument models |
| `agent/registry.py` | Validates and runs tool calls, exports schemas for an AI |
| `agent/gate.py` | Risk levels, confirmation rules and the guard around Windows |
| `agent/console.py` | The confirmation prompt and speech |
| `agent/emergency.py` | The emergency-stop hotkey |
| `agent/action_log.py` | The action log and hiding secrets |
| `agent/safety.py` | Rules for typing, web addresses and files |
| `agent/apps.py` | Loads the allowlist |
| `agent/windows.py` | Every call into Windows |
| `agent/text_mode.py` | The prompt, and direct commands |
| `agent/brain.py` | Echo: personality, tool-calling loop, limits and conversation memory |
| `agent/honesty.py` | Checks the AI's answer against the tool results |
| `agent/models.py` | Ollama and OpenAI clients |
| `agent/config.py` | Reads `.env` |
| `agent/voice/` | Microphone, wake word, transcription, speech and the voice conversation |
| `agent/assembly.py` | Builds the agent from the settings, including permissions |
| `agent/settings_file.py` | Changes `.env` safely |
| `agent/ui/` | The window: `session.py` runs Echo, `orb.py`, `window.py`, `settings.py` and `app.py` (tray) show it |
| `agent/memory.py`, `memory_tools.py` | The SQLite memory and its tools |
| `agent/reminders.py`, `when.py` | Announces reminders, and understands times |
| `agent/commands.py`, `connect.py` | Direct commands, and connecting services in the console |
| `agent/search.py`, `google_api.py`, `spotify.py` | The online services, with `online_tools.py` for their tools |
| `agent/oauth.py`, `vault.py` | Signing in, and the Windows Credential Manager |
| `agent/services.py` | Puts memory and services together |
| `agent/worker.py` | Time limits for tools and models |

