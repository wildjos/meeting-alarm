# Meeting Alarm

Alerts you with a macOS dialog and sound if you haven't joined a Google Meet after it starts.

## How it works

A cron job runs at minutes 2, 17, 32, and 47 every hour. Each run:

1. Queries Google Calendar for events that started ~2 minutes ago
2. Filters to events with Google Meet links where you accepted or marked tentative
3. Checks if Google Chrome has a matching `meet.google.com` tab open
4. If not joined, plays an audible alert and shows a modal macOS dialog

## What gets skipped

- Events you declined or haven't responded to
- Events without a Google Meet link
- All-day events
- Cancelled events
- Events already alerted for (tracked in `alerted.json`, auto-pruned after 24h)

## Setup

### Prerequisites

- macOS
- Python 3
- Google Chrome
- A Google Cloud project with the Calendar API enabled and a Desktop OAuth client ID

### Install

```bash
cd ~/aidan/meeting-alarm
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

### Google Cloud credentials

You need an OAuth client ID from a Google Cloud project. If your organisation restricts GCP access, you can use a personal Google account's project — the client ID is just an app identifier and doesn't restrict which account you authenticate with.

1. Go to [console.cloud.google.com](https://console.cloud.google.com/)
2. Create a new project (or select an existing one)
3. Go to **APIs & Services > Library** and enable the **Google Calendar API**
4. Go to **APIs & Services > OAuth consent screen** > choose **External** > Create
   - Fill in app name, support email, and developer email
   - Skip scopes and test users
   - If using a personal GCP project to access a Workspace account, add your work email as a **test user**
5. Go to **Credentials > Create Credentials > OAuth client ID**
   - Application type: **Desktop app**
   - Download the JSON and save it as `credentials.json` in this directory

### Authenticate

Run the auth flow:

```bash
./venv/bin/python3 setup_auth.py
```

This opens a browser — sign in with the Google account whose calendar you want to monitor. If you see an "app isn't verified" warning, click **Advanced > Go to [app name] (unsafe)** (this is expected for personal OAuth apps). A `token.json` file will be created and auto-refreshes on each run.

### Install cron job

```bash
crontab -e
```

Add:

```
2,17,32,47 * * * * /path/to/meeting-alarm/venv/bin/python3 /path/to/meeting-alarm/checker.py >> /path/to/meeting-alarm/cron.log 2>&1
```

### macOS permissions

The script needs Automation permission to query Chrome tabs. Run the script manually once from Terminal to trigger the permission dialog. If alerts don't appear from cron, add `cron` to **System Settings > Privacy & Security > Automation > Google Chrome**.

## Files

| File | Purpose |
|---|---|
| `checker.py` | Main script (cron entry point) |
| `setup_auth.py` | One-time OAuth consent flow |
| `credentials.json` | OAuth client ID (you provide this) |
| `token.json` | Stored OAuth token (auto-generated) |
| `alerted.json` | Tracks already-alerted meetings (auto-managed) |
| `checker.log` | Script log output |
| `cron.log` | Cron stdout/stderr |

## Test manually

```bash
./venv/bin/python3 checker.py
```

## Snooze

Not yet implemented. To temporarily disable, comment out the cron job:

```bash
crontab -e  # prefix the line with #
```

## Limitations

- Only detects meetings joined via Google Chrome on this Mac
- Joining from mobile or another device will still trigger an alert
- OAuth token may need re-authentication if your org's policy expires it

## Acknowledgements

Built with [Claude Code](https://claude.ai/claude-code)
