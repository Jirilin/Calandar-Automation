import argparse
import pandas as pd

from image_rota_reader import extract_rota_from_image
from calendar_writer import get_calendar_service, create_shift_event


def main():
    parser = argparse.ArgumentParser(
        description="Read rota image and add shifts to Google Calendar"
    )

    parser.add_argument(
        "--image",
        required=True,
        help="Path to rota image"
    )

    parser.add_argument(
        "--name",
        required=True,
        help="Employee name to search in the rota"
    )

    parser.add_argument(
        "--year",
        required=True,
        type=int,
        help="Year of the rota dates"
    )

    parser.add_argument(
        "--calendar",
        default="primary",
        help="Google Calendar ID"
    )

    parser.add_argument(
        "--timezone",
        default="Europe/London",
        help="Timezone for shift events"
    )

    parser.add_argument(
        "--add-to-calendar",
        action="store_true",
        help="Actually add the shifts to Google Calendar"
    )

    args = parser.parse_args()

    shifts_df = extract_rota_from_image(
        image_path=args.image,
        employee_name=args.name,
        year=args.year
    )

    if shifts_df.empty:
        print("No shifts found.")
        return

    print("\nExtracted shifts:")
    print(shifts_df)

    shifts_df.to_csv("extracted_rota.csv", index=False)
    print("\nSaved extracted shifts to extracted_rota.csv")

    if not args.add_to_calendar:
        print("\nCalendar was not updated.")
        print("Check extracted_rota.csv first.")
        print("Then run again using --add-to-calendar")
        return

    service = get_calendar_service()

    for _, shift in shifts_df.iterrows():
        create_shift_event(
            service=service,
            calendar_id=args.calendar,
            shift=shift,
            timezone=args.timezone
        )


if __name__ == "__main__":
    main()