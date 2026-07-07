import os
from datetime import datetime
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Google Calendar event colour ID for Graphite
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
                    "credentials.json not found. Download it from Google Cloud Console."
                )

            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json",
                SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open("token.json", "w") as token:
            token.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


def create_shift_event(service, calendar_id, shift, timezone="Europe/London"):
    tz = ZoneInfo(timezone)

    date_value = shift["date"]
    start_time = datetime.strptime(shift["start_time"], "%H:%M").time()
    end_time = datetime.strptime(shift["end_time"], "%H:%M").time()

    start_dt = datetime.combine(date_value, start_time).replace(tzinfo=tz)
    end_dt = datetime.combine(date_value, end_time).replace(tzinfo=tz)

    description = (
        f"Role: {shift['role']}\n"
        f"Day: {shift['day']}\n"
        f"Total working hours: {shift['working_hours']} hours"
    )

    event = {
        "summary": "Shift",
        "description": description,
        "colorId": GRAPHITE_COLOR_ID,
        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": timezone,
        },
        "end": {
            "dateTime": end_dt.isoformat(),
            "timeZone": timezone,
        },
    }

    created_event = service.events().insert(
        calendarId=calendar_id,
        body=event
    ).execute()

    print(f"Created calendar event: {created_event.get('htmlLink')}")