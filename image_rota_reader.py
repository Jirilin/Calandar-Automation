import cv2
import pytesseract
import pandas as pd
import numpy as np
import re
from datetime import datetime
from difflib import get_close_matches


def clean_ocr_text(text):
    """
    Cleans common OCR mistakes.
    Example:
    O5:OO becomes 05:00
    """
    if text is None:
        return ""

    text = text.strip()
    text = text.replace("O", "0")
    text = text.replace("o", "0")
    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = re.sub(r"\s+", " ", text)

    return text


def detect_role_from_colour(cell_image):
    """
    Detects the job role from the background colour of a cell.

    Based on the rota legend:
    Blue    = Kitchen
    Red     = Hot Chef
    Yellow  = Running Front
    Purple  = Barista
    Green   = Front
    """

    hsv = cv2.cvtColor(cell_image, cv2.COLOR_BGR2HSV)

    # Take average colour from the middle part of the cell
    h, w, _ = hsv.shape
    centre = hsv[h // 4: 3 * h // 4, w // 4: 3 * w // 4]

    avg_hue = np.mean(centre[:, :, 0])
    avg_sat = np.mean(centre[:, :, 1])
    avg_val = np.mean(centre[:, :, 2])

    # Ignore blank/white/grey cells
    if avg_sat < 40 or avg_val > 230:
        return ""

    # OpenCV hue range is 0-179
    if 90 <= avg_hue <= 130:
        return "Kitchen"

    if avg_hue <= 10 or avg_hue >= 170:
        return "Hot Chef"

    if 20 <= avg_hue <= 40:
        return "Running Front"

    if 130 <= avg_hue <= 165:
        return "Barista"

    if 45 <= avg_hue <= 85:
        return "Front"

    return "Unknown"


def ocr_cell(cell_image):
    """
    Reads text from a single table cell using OCR.
    """

    gray = cv2.cvtColor(cell_image, cv2.COLOR_BGR2GRAY)

    # Make image larger for better OCR
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

    # Thresholding improves OCR
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)

    config = "--psm 7"
    text = pytesseract.image_to_string(thresh, config=config)

    return clean_ocr_text(text)


def parse_shift_time(text):
    """
    Extracts start and end time from text like:
    05:00 - 13:00
    """

    pattern = r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})"
    match = re.search(pattern, text)

    if not match:
        return None, None

    return match.group(1), match.group(2)


def calculate_hours(start_time, end_time):
    """
    Calculates working hours.
    Example:
    05:00 to 13:00 = 8 hours
    """

    start = datetime.strptime(start_time, "%H:%M")
    end = datetime.strptime(end_time, "%H:%M")

    if end <= start:
        end = end.replace(day=end.day + 1)

    hours = (end - start).total_seconds() / 3600
    return round(hours, 2)


def crop_table_area(image):
    """
    Crops the rota table area.

    For the sample image, the table is on the left side and the legend is on the right.
    This crop removes the legend area.
    """

    height, width, _ = image.shape

    x1 = int(width * 0.05)
    y1 = int(height * 0.07)
    x2 = int(width * 0.84)
    y2 = int(height * 0.82)

    return image[y1:y2, x1:x2]


def split_table_into_cells(table_image, number_of_employee_rows=22):
    """
    Splits the rota table into cells.

    This version assumes a fixed rota layout:
    - 1 name column
    - 7 day columns
    - 1 header row
    - employee rows below
    """

    height, width, _ = table_image.shape

    total_rows = number_of_employee_rows + 1
    total_cols = 8

    # First column is wider because it contains employee names
    name_col_width = int(width * 0.29)
    remaining_width = width - name_col_width
    day_col_width = remaining_width // 7

    row_height = height // total_rows

    cells = []

    for row in range(total_rows):
        row_cells = []

        for col in range(total_cols):
            if col == 0:
                x1 = 0
                x2 = name_col_width
            else:
                x1 = name_col_width + (col - 1) * day_col_width
                x2 = name_col_width + col * day_col_width

            y1 = row * row_height
            y2 = (row + 1) * row_height

            cell = table_image[y1:y2, x1:x2]
            row_cells.append(cell)

        cells.append(row_cells)

    return cells


def parse_header_date(header_text, year):
    """
    Converts header text such as Mon-06/07 into:
    day = Mon
    date = 2026-07-06
    """

    header_text = clean_ocr_text(header_text)

    match = re.search(r"([A-Za-z]{3})[-\s]*(\d{1,2})/(\d{1,2})", header_text)

    if not match:
        return None, None

    day = match.group(1)
    day_number = int(match.group(2))
    month_number = int(match.group(3))

    date_value = datetime(year, month_number, day_number).date()

    return day, date_value


def extract_rota_from_image(image_path, employee_name, year):
    """
    Main extraction function.

    Returns a DataFrame containing:
    employee_name, date, day, start_time, end_time, role, working_hours
    """

    image = cv2.imread(image_path)

    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    table_image = crop_table_area(image)
    cells = split_table_into_cells(table_image)

    # Read header cells
    headers = []

    for col in range(1, 8):
        header_text = ocr_cell(cells[0][col])
        day, date_value = parse_header_date(header_text, year)

        headers.append({
            "column": col,
            "raw_header": header_text,
            "day": day,
            "date": date_value
        })

    # Read employee names
    employee_rows = []

    for row in range(1, len(cells)):
        name_text = ocr_cell(cells[row][0])

        if name_text:
            employee_rows.append({
                "row": row,
                "name": name_text
            })

    names = [item["name"] for item in employee_rows]

    closest = get_close_matches(employee_name, names, n=1, cutoff=0.5)

    if not closest:
        raise ValueError(f"Could not find employee name: {employee_name}")

    matched_name = closest[0]

    matched_row = None
    for item in employee_rows:
        if item["name"] == matched_name:
            matched_row = item["row"]
            break

    extracted_shifts = []

    for header in headers:
        col = header["column"]
        cell = cells[matched_row][col]

        shift_text = ocr_cell(cell)
        start_time, end_time = parse_shift_time(shift_text)

        if not start_time or not end_time:
            continue

        role = detect_role_from_colour(cell)
        working_hours = calculate_hours(start_time, end_time)

        extracted_shifts.append({
            "employee_name": matched_name,
            "date": header["date"],
            "day": header["day"],
            "start_time": start_time,
            "end_time": end_time,
            "role": role,
            "working_hours": working_hours,
            "raw_cell_text": shift_text
        })

    return pd.DataFrame(extracted_shifts)