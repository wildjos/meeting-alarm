#!/usr/bin/env python3
"""One-time OAuth setup for the meeting alarm."""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_PATH = os.path.join(SCRIPT_DIR, "credentials.json")
TOKEN_PATH = os.path.join(SCRIPT_DIR, "token.json")
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def main():
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"ERROR: {CREDENTIALS_PATH} not found.\n")
        print("To get this file:")
        print("  1. Go to https://console.cloud.google.com/")
        print("  2. Create a project (or select existing)")
        print("  3. Enable the Google Calendar API")
        print("  4. Go to Credentials > Create Credentials > OAuth client ID")
        print("  5. Application type: Desktop app")
        print("  6. Download the JSON and save it as:")
        print(f"     {CREDENTIALS_PATH}")
        sys.exit(1)

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
    creds = flow.run_local_server(port=0)

    with open(TOKEN_PATH, "w") as f:
        f.write(creds.to_json())
    os.chmod(TOKEN_PATH, 0o600)

    print(f"Authenticated successfully. Token saved to {TOKEN_PATH}")


if __name__ == "__main__":
    main()
