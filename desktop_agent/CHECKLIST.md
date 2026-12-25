# Test checklist

About 30 minutes, plus downloads. Save your work before part 6.

**1. Install**
- [ ] Run `EchoSetup-0.1.0.exe`. SmartScreen warns, **More info > Run anyway** works, and no administrator prompt appears
- [ ] Echo starts and shows "Welcome to Echo"

**2. First-run setup**
- [ ] Microphone: the bar moves when you talk and it says "I can hear you". Playing back the recording works
- [ ] Voice files download to the end, and the page then says they are ready
- [ ] AI: with Ollama running, the model downloads and it says "Ollama is ready"
- [ ] Permissions: turn on start on login, and set one tool to Off. Click **Start Echo**
- [ ] Start menu > Echo > **Check what works** shows no `[!!]`

**3. Everyday commands** (typed in the window)
- [ ] `/open notepad`, `/volume 30`, `/brightness 60`, `/screenshot`, `/battery`
- [ ] Play music, then `/pause`, `/play` and `/next`
- [ ] The tool you turned off is refused

**4. AI**
- [ ] "Open Notepad and set the volume to 40" does both and shows two `[ok]` lines
- [ ] "Close it" closes Notepad
- [ ] "Order me a pizza" gets an honest no, without an `[ok]` line

**5. Voice**
- [ ] "Hey Jarvis, what time is it?" gets a spoken answer
- [ ] A follow-up within 6 seconds works without the wake word
- [ ] "Hey Jarvis" interrupts Echo while it speaks. Holding Ctrl+Alt+V works too
- [ ] **Mute mic**: Echo no longer reacts, and the microphone symbol in the taskbar disappears

**6. Safety**
- [ ] `/type hello into notepad` shows the exact text. Cancel: nothing is typed. Confirm: it is typed
- [ ] Ask again and wait 15 seconds: nothing happens
- [ ] Ask again and type "maybe": nothing happens
- [ ] `/shutdown in 10 minutes`, confirm, then `/cancel shutdown`: Windows doesn't shut down
- [ ] Ctrl+Alt+X blocks `/volume 20` until you press **Resume**
- [ ] `/lock` and `/sleep` (asks first)

**7. Memory**
- [ ] `/remember that my desk is upstairs`, then ask "Where is my desk?"
- [ ] `/remind me in 2 minutes to stretch`, then hide the window. It comes back in time
- [ ] `/routine work mode: open notepad; volume 20`, then type `work mode`
- [ ] Settings > Memory shows all of it. Delete one item there, and the rest with `/forget everything`

**8. Online services** (each is optional, see [INTEGRATIONS.md](INTEGRATIONS.md))
- [ ] Before connecting: `/emails` says Gmail isn't set up
- [ ] Web search: `/look up tallest building in the world`
- [ ] Calendar: `/calendar`, then add, move and delete a test event. Moving and deleting ask first
- [ ] Gmail: `/unread emails`. Send yourself an email: it shows everything first, and Cancel sends nothing
- [ ] Spotify, with the app open: `/play take five on spotify`, `/now playing`, `/spotify pause`

**9. Start on login**
- [ ] Sign out and in again: Echo is in the system tray, without a window
- [ ] Turn it off in the settings and sign in again: Echo doesn't start

**10. Update and uninstall**
- [ ] Run the installer while Echo runs: it asks you to close Echo. Quit it from the tray icon and continue: your settings are kept
- [ ] Uninstall and choose **No**: `%LOCALAPPDATA%\Echo Desktop Agent` still exists
- [ ] Install and uninstall again, and choose **Yes**: that folder is gone, as are the Start menu entries, and "Echo Desktop Agent
      (installed)" in the Windows Credential Manager

If something fails, note the step, what **Check what works** shows, and the last lines of `logs\actions.jsonl`.
