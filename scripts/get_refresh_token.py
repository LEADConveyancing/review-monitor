"""One-off: obtain an OAuth refresh token for the review monitor.

Usage:
    python scripts/get_refresh_token.py path/to/client_secret.json

Sign in with the Google account that manages the Business Profile listings
(and can edit the target Google Sheet). Copy the printed values into GitHub
secrets / your local .env. Never commit them.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/business.manage",
    "https://www.googleapis.com/auth/spreadsheets",
]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\nGOOGLE_CLIENT_ID=" + creds.client_id)
    print("GOOGLE_CLIENT_SECRET=" + creds.client_secret)
    print("GOOGLE_REFRESH_TOKEN=" + creds.refresh_token)


if __name__ == "__main__":
    main()
