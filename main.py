import argparse
import os
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
os.environ["PYTHONWARNINGS"] = "ignore"

from image_rota_reader import extract_rota_from_image


def main():
    parser = argparse.ArgumentParser(description="Read rota image and add shifts to Google Calendar")
    parser.add_argument("--image", required=True, help="Path to rota image")
    parser.add_argument("--name", required=True, help="Employee name to search in the rota")
    parser.add_argument("--year", required=True, type=int, help="Year of the rota dates")
    parser.add_argument("--calendar", default="primary", help="Google Calendar ID. Default: primary")
    parser.add_argument("--timezone", default="Europe/London", help="Timezone. Default: Europe/London")
    parser.add_argument("--add-to-calendar", action="store_true", help="Create Google Calendar events")
    parser.add_argument("--debug", action="store_true", help="Print OCR/grid debugging information")
    args = parser.parse_args()

    try:
        shifts_df = extract_rota_from_image(
            image_path=args.image,
            employee_name=args.name,
            year=args.year,
            debug=args.debug,
        )
    except Exception as error:
        print(f"Extraction failed: {error}")
        return

    if shifts_df.empty:
        print(f"Employee found, but no shift times were found for: {args.name}")
        print("Try running with --debug to check OCR name matching and grid detection.")
        return

    print("\nExtracted shifts:")
    print(shifts_df.to_string(index=False))

    output_file = "extracted_rota.csv"
    shifts_df.to_csv(output_file, index=False)
    print(f"\nSaved extracted shifts to {output_file}")

    if not args.add_to_calendar:
        print("\nCalendar was not updated.")
        print("Check extracted_rota.csv first. If correct, run again with --add-to-calendar.")
        return

    from calendar_writer import get_calendar_service, create_shift_event

    service = get_calendar_service()
    for _, shift in shifts_df.iterrows():
        create_shift_event(
            service=service,
            calendar_id=args.calendar,
            shift=shift,
            timezone=args.timezone,
        )


if __name__ == "__main__":
    main()

#