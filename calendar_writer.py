import os
import warnings
warnings.filterwarnings("ignore")

from datetime import datetime, timedelta

import pandas as pd
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo


SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
GRAPHITE_COLOR_ID = "8"


def get_calendar_service():
    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("credentials.json"):
                raise FileNotFoundError(
                    "credentials.json is missing. Download it from Google Cloud Console "
                    "and place it in the project root folder."
                )

            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json",
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        with open("token.json", "w", encoding="utf-8") as token_file:
            token_file.write(creds.to_json())

    return build("calendar", "v3", credentials=creds, static_discovery=False)


def build_shift_datetimes(shift: pd.Series, timezone: str):
    tz = ZoneInfo(timezone)

    date_value = datetime.strptime(str(shift["date"]), "%Y-%m-%d").date()
    start_time = datetime.strptime(str(shift["start_time"]), "%H:%M").time()
    end_time = datetime.strptime(str(shift["end_time"]), "%H:%M").time()

    start_dt = datetime.combine(date_value, start_time).replace(tzinfo=tz)
    end_dt = datetime.combine(date_value, end_time).replace(tzinfo=tz)

    if end_dt <= start_dt:
        end_dt += timedelta(days=1)

    return start_dt, end_dt


def event_already_exists(service, calendar_id: str, start_dt: datetime, end_dt: datetime) -> bool:
    result = service.events().list(
        calendarId=calendar_id,
        timeMin=start_dt.isoformat(),
        timeMax=end_dt.isoformat(),
        singleEvents=True,
        q="Shift",
    ).execute()

    for event in result.get("items", []):
        if event.get("summary") == "Shift":
            event_start = event.get("start", {}).get("dateTime", "")

            if event_start[:16] == start_dt.isoformat()[:16]:
                return True

    return False


def create_shift_event(
    service,
    calendar_id: str,
    shift: pd.Series,
    timezone: str = "Europe/London"
):
    start_dt, end_dt = build_shift_datetimes(shift, timezone)

    if event_already_exists(service, calendar_id, start_dt, end_dt):
        print(f"Skipped duplicate: {shift['date']} {shift['start_time']}-{shift['end_time']}")
        return None

    description = (
        f"Role: {shift.get('role', 'Unknown')}\n"
        f"Day: {shift.get('day', '')}\n"
        f"Total working hours: {shift.get('working_hours', '')} hours\n"
        f"Source: Rota image automator"
    )

    event_body = {
        "summary": "Shift",
        "description": description,
        "colorId": GRAPHITE_COLOR_ID,
        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": timezone
        },
        "end": {
            "dateTime": end_dt.isoformat(),
            "timeZone": timezone
        },
        "reminders": {
            "useDefault": False,
            "overrides": [
                {
                    "method": "popup",
                    "minutes": 60
                }
            ],
        },
    }

    event = service.events().insert(
        calendarId=calendar_id,
        body=event_body
    ).execute()

    print(f"Created calendar event: {event.get('htmlLink')}")
    return event