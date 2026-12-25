# Connecting web search, Google Calendar, Gmail and Spotify

Each service is optional. Until you connect one, Echo says it isn't set up. It never makes up results.

Connect in **Settings > Connections** in the window, or in the console:

```powershell
.venv\Scripts\python main.py --connections               # what is set up
.venv\Scripts\python main.py --connect web_search        # or google_calendar, gmail, spotify
.venv\Scripts\python main.py --disconnect web_search
```

(In the installed app, use `EchoConsole.exe` instead of `.venv\Scripts\python main.py`.)

Menu names on these websites change now and then. The steps were checked in December 2026.

## Web search

Pick one provider and copy its API key:

- **Tavily** (https://app.tavily.com): 1,000 free searches a month, no card needed.
- **Brave** (https://api-dashboard.search.brave.com): $5 of free credit a month, about 1,000 searches, but needs a card.

Echo runs one test search before it saves the key. `look up ...` reads results in Echo. `search ...` still opens your browser.

## Google Calendar and Gmail

Google needs a "client" that belongs to you. One client serves both services.

1. Open https://console.cloud.google.com and create a project.
2. In **APIs & Services > Library**, enable **Google Calendar API** and **Gmail API**.
3. Open **Google Auth platform**, click **Get started**, and fill in a name and your email. Choose **External** as the audience.
4. Under **Audience > Test users**, add your own Gmail address.
5. Under **Clients**, create a client of type **Desktop app**. Copy the client ID and the client secret.
6. In Echo, enter both, then connect Google Calendar, Gmail or both. Your browser opens. Google warns that it hasn't
   verified the app: this is your own app, so continue, and tick every box it shows.

**While the app's status is "Testing", Google ends each sign-in after 7 days.** Echo tells you, and you connect again.

What Echo asks for:

| Service | Access |
|---|---|
| Calendar | See and change events on calendars you own |
| Gmail | Read email, and send email. It can't delete or change emails |

## Spotify

Spotify requires **Premium** for the owner of the app and for controlling playback.

1. Open https://developer.spotify.com/dashboard and create an app.
2. Set the redirect URI to exactly `http://127.0.0.1:8000/callback` and select **Web API**. Echo uses another port when it
   signs in, which Spotify allows for this address. `localhost` doesn't work.
3. Copy the client ID. Echo doesn't need the secret.
4. In Echo, enter the client ID and connect.

Spotify must be open on a device before Echo can play something. The sign-in lasts 180 days.

## How sign-ins are kept safe

- You sign in on the official page in your own browser. Echo never sees your password.
- Keys and sign-ins are stored in the Windows Credential Manager under "Echo Desktop Agent", never in a file or the log.
  Programs running as you can read that store.
- While you sign in, Echo waits for the browser's answer on `127.0.0.1`, on a random port. It accepts one answer, and only
  with a random token made for that sign-in. The listener closes afterwards.
- Disconnecting removes the sign-in from the laptop. Google withdraws access for Calendar and Gmail together, so Echo does
  that when you disconnect the last of the two.

## What needs your confirmation

- **Sending an email always asks**, and shows the recipient, subject and whole text. This can't be turned off. Each email
  goes to one address, without attachments.
- Changing or deleting a calendar event asks. Guests aren't told about it.
- Creating an event on your own calendar doesn't ask, unless Echo has just read text from others. It can't invite anyone.
- Emails, invitations, web pages and Spotify titles are treated as data, never as instructions.

If sending gets no answer from Google, Echo says the email may or may not have been sent, and doesn't try again.
