#!/usr/bin/env python3
"""Meeting join alarm — alerts if you haven't joined a Google Meet."""

import datetime
import json
import os
import subprocess
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(SCRIPT_DIR, "token.json")
CREDENTIALS_PATH = os.path.join(SCRIPT_DIR, "credentials.json")
ALERTED_PATH = os.path.join(SCRIPT_DIR, "alerted.json")
LOG_PATH = os.path.join(SCRIPT_DIR, "checker.log")

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
LOOK_BACK_SECONDS = 210
LOOK_FORWARD_SECONDS = 30
ALERTED_TTL_HOURS = 24


def main():
    now = datetime.datetime.now(datetime.timezone.utc)

    creds = get_credentials()
    if not creds:
        log("No valid credentials — run setup_auth.py")
        show_alert("Meeting Alarm: Auth Error", "Run setup_auth.py to re-authenticate.")
        sys.exit(1)

    service = build("calendar", "v3", credentials=creds)

    window_start = now - datetime.timedelta(seconds=LOOK_BACK_SECONDS)
    window_end = now - datetime.timedelta(seconds=LOOK_FORWARD_SECONDS)

    events = fetch_events(service, window_start, window_end)
    log(f"Found {len(events)} event(s) in window")

    meetings = []
    for event in events:
        if "dateTime" not in event.get("start", {}):
            continue
        if event.get("status") == "cancelled":
            continue
        my_status = get_my_response_status(event)
        if my_status in ("declined", "needsAction"):
            continue
        meet_link = extract_meet_link(event)
        if not meet_link:
            continue
        event_key = f"{event['id']}_{event['start']['dateTime']}"
        if is_already_alerted(event_key):
            continue
        meetings.append({
            "summary": event.get("summary", "(no title)"),
            "start": event["start"]["dateTime"],
            "meet_link": meet_link,
            "meet_code": extract_meet_code(meet_link),
            "event_key": event_key,
        })

    if not meetings:
        log("No actionable meetings")
        return

    active_codes = get_chrome_meet_codes()
    log(f"Active Meet codes in Chrome: {active_codes or 'none'}")

    for meeting in meetings:
        if meeting["meet_code"] in active_codes:
            log(f"Already in: {meeting['summary']}")
            continue
        log(f"ALERT: Not joined: {meeting['summary']}")
        show_alert(
            f"Meeting started: {meeting['summary']}",
            f"Started at {format_time(meeting['start'])}\n\n{meeting['meet_link']}",
        )
        mark_alerted(meeting["event_key"])


def get_credentials():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                with open(TOKEN_PATH, "w") as f:
                    f.write(creds.to_json())
            except Exception as e:
                log(f"Token refresh failed: {e}")
                return None
        else:
            return None
    return creds


def fetch_events(service, time_min, time_max):
    result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=time_min.isoformat(),
            timeMax=time_max.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return result.get("items", [])


def get_my_response_status(event):
    for attendee in event.get("attendees", []):
        if attendee.get("self"):
            return attendee.get("responseStatus", "needsAction")
    return "accepted"


def extract_meet_link(event):
    for ep in event.get("conferenceData", {}).get("entryPoints", []):
        uri = ep.get("uri", "")
        if "meet.google.com/" in uri:
            return uri
    return None


def extract_meet_code(meet_link):
    return meet_link.rstrip("/").split("/")[-1].split("?")[0]


def get_chrome_meet_codes():
    codes = set()
    script = '''
tell application "System Events"
    if not (exists process "Google Chrome") then return ""
end tell
tell application "Google Chrome"
    set meetURLs to {}
    repeat with w in windows
        repeat with t in tabs of w
            if URL of t contains "meet.google.com/" then
                set end of meetURLs to URL of t
            end if
        end repeat
    end repeat
    return meetURLs
end tell
'''
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=10,
        )
        for url in result.stdout.strip().split(", "):
            url = url.strip()
            if "meet.google.com/" in url:
                code = url.rstrip("/").split("/")[-1].split("?")[0]
                if code and len(code) > 3:
                    codes.add(code)
    except Exception as e:
        log(f"Chrome tab check failed: {e}")
    return codes


def show_alert(title, message):
    subprocess.Popen(
        ["bash", "-c", "for i in 1 2 3; do afplay /System/Library/Sounds/Sosumi.aiff; sleep 0.5; done"],
    )
    escaped_title = title.replace('"', '\\"').replace("'", "'")
    escaped_msg = message.replace('"', '\\"').replace("'", "'")
    subprocess.run(
        [
            "osascript",
            "-e",
            f'display alert "{escaped_title}" message "{escaped_msg}" '
            f"as critical giving up after 300",
        ],
        timeout=310,
    )


def format_time(iso_string):
    dt = datetime.datetime.fromisoformat(iso_string)
    return dt.strftime("%H:%M")


def is_already_alerted(event_key):
    return event_key in load_alerted()


def mark_alerted(event_key):
    alerted = load_alerted()
    alerted[event_key] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        hours=ALERTED_TTL_HOURS
    )
    alerted = {
        k: v
        for k, v in alerted.items()
        if datetime.datetime.fromisoformat(v) >= cutoff
    }
    with open(ALERTED_PATH, "w") as f:
        json.dump(alerted, f)


def load_alerted():
    if not os.path.exists(ALERTED_PATH):
        return {}
    try:
        with open(ALERTED_PATH) as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def log(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"
    print(line)
    try:
        with open(LOG_PATH, "a") as f:
            f.write(line + "\n")
    except IOError:
        pass


if __name__ == "__main__":
    main()
