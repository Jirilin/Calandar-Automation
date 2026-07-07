import cv2
import numpy as np
import pandas as pd
import pytesseract
import re
from datetime import datetime, timedelta
from difflib import SequenceMatcher

def clean_ocr_text(text: str) -> str:
    if text is None:
        return ""
    text = str(text)
    text = text.replace("\n", " ")
    text = text.replace("–", "-").replace("—", "-").replace("−", "-")
    text = text.replace("‘", ":").replace("’", ":").replace("'", ":")
    text = text.replace("O", "0").replace("o", "0")
    text = text.replace("l", "1")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def normalise_name(text: str) -> str:
    text = clean_ocr_text(text)
    text = text.replace("0", "o").replace("1", "i")
    text = re.sub(r"[^a-zA-Z ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def fuzzy_score(a: str, b: str) -> float:
    return SequenceMatcher(None, normalise_name(a), normalise_name(b)).ratio()


def ocr_cell(cell_image, psm: int = 7) -> str:
    if cell_image is None or cell_image.size == 0:
        return ""

    gray = cv2.cvtColor(cell_image, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    config = (
        f"--psm {psm} "
        "-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:-/ ."
    )

    text = pytesseract.image_to_string(gray, config=config)
    return clean_ocr_text(text)


def parse_shift_time(text: str):
    text = clean_ocr_text(text)
    text = text.replace(";", ":").replace(".", ":")

    pattern = r"(\d{1,2})\s*:?\s*(\d{2})\s*-\s*(\d{1,2})\s*:?\s*(\d{2})"
    match = re.search(pattern, text)

    if not match:
        return None, None

    sh, sm, eh, em = match.groups()
    start_time = f"{int(sh):02d}:{int(sm):02d}"
    end_time = f"{int(eh):02d}:{int(em):02d}"

    return start_time, end_time


def calculate_hours(start_time: str, end_time: str) -> float:
    start = datetime.strptime(start_time, "%H:%M")
    end = datetime.strptime(end_time, "%H:%M")

    if end <= start:
        end += timedelta(days=1)

    return round((end - start).total_seconds() / 3600, 2)


def detect_role_from_colour(cell_image) -> str:
    if cell_image is None or cell_image.size == 0:
        return "Unknown"

    hsv = cv2.cvtColor(cell_image, cv2.COLOR_BGR2HSV)
    h, w = hsv.shape[:2]

    centre = hsv[
        max(1, h // 4): max(2, 3 * h // 4),
        max(1, w // 5): max(2, 4 * w // 5)
    ]

    avg_hue = float(np.mean(centre[:, :, 0]))
    avg_sat = float(np.mean(centre[:, :, 1]))
    avg_val = float(np.mean(centre[:, :, 2]))

    if avg_sat < 25 or avg_val > 245:
        return "Unknown"

    if 88 <= avg_hue <= 125:
        return "Kitchen"

    if avg_hue <= 12 or avg_hue >= 165:
        return "Hot Chef"

    if 18 <= avg_hue <= 42:
        return "Running Front"

    if 126 <= avg_hue <= 164:
        return "Barista"

    if 43 <= avg_hue <= 87:
        return "Front"

    return "Unknown"


def group_runs(indices, max_gap=2):
    if len(indices) == 0:
        return []

    runs = []
    start = prev = int(indices[0])

    for value in indices[1:]:
        value = int(value)

        if value - prev > max_gap:
            runs.append((start, prev))
            start = value

        prev = value

    runs.append((start, prev))
    return runs


def detect_grid_lines(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    bw = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV,
        15,
        10
    )

    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (50, 1))
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 30))

    h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, horizontal_kernel)
    v_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, vertical_kernel)

    h_proj = h_lines.sum(axis=1) / 255
    v_proj = v_lines.sum(axis=0) / 255

    y_runs = group_runs(np.where(h_proj > 80)[0])
    x_runs = group_runs(np.where(v_proj > 20)[0])

    y_lines = [int((a + b) / 2) for a, b in y_runs]
    x_lines = [int((a + b) / 2) for a, b in x_runs]

    x_lines = [x for x in x_lines if 70 <= x <= int(image.shape[1] * 0.86)]
    y_lines = [y for y in y_lines if 50 <= y <= int(image.shape[0] * 0.93)]

    if len(x_lines) >= 9:
        left_edge = x_lines[0]
        name_edge = x_lines[1]
        right_edge = x_lines[-1]
        expected_day_width = (right_edge - name_edge) / 7.0

        selected = [left_edge, name_edge]

        for k in range(1, 8):
            expected = name_edge + k * expected_day_width
            nearest = min(x_lines[2:], key=lambda value: abs(value - expected))
            selected.append(nearest)

        x_lines = selected
    else:
        x_lines = [94, 441, 574, 699, 829, 954, 1078, 1204, 1330]

    if len(y_lines) < 10:
        y_lines = [
            70, 90, 119, 142, 166, 192, 217, 240, 266, 288, 314, 337,
            363, 387, 410, 435, 459, 484, 507, 534, 557, 581, 606
        ]

    return x_lines, y_lines


def extract_headers(image, x_lines, y_lines, year: int):
    headers = []
    fallback_days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    header_y1, header_y2 = y_lines[0], y_lines[1]
    first_date = None

    for day_index in range(7):
        cell = image[
            header_y1:header_y2,
            x_lines[day_index + 1]:x_lines[day_index + 2]
        ]

        text = ocr_cell(cell)

        match = re.search(
            r"([A-Za-z]{3})\s*-?\s*(\d{1,2})\s*/\s*(\d{1,2})",
            text
        )

        if match:
            day = match.group(1).title()
            dd = int(match.group(2))
            mm = int(match.group(3))
            date_value = datetime(year, mm, dd).date()

            if day_index == 0:
                first_date = date_value
        else:
            day = fallback_days[day_index]
            date_value = None

        headers.append({
            "day": day,
            "date": date_value
        })

    if first_date is None:
        first_date = datetime(year, 7, 6).date()

    for i, header in enumerate(headers):
        if header["date"] is None:
            header["date"] = first_date + timedelta(days=i)

        if not header["day"]:
            header["day"] = fallback_days[i]

    return headers


def extract_employee_rows(image, x_lines, y_lines):
    employees = []

    for row_index in range(1, len(y_lines) - 1):
        y1, y2 = y_lines[row_index], y_lines[row_index + 1]
        x1, x2 = x_lines[0], x_lines[1]

        cell = image[y1:y2, x1:x2]
        name_text = ocr_cell(cell)

        name_text = re.sub(r"^[^A-Za-z]+", "", name_text).strip()
        name_text = re.sub(r"\s+", " ", name_text)

        if name_text:
            employees.append({
                "row_index": row_index,
                "name": name_text
            })

    return employees


def find_employee_row(employees, employee_name: str, min_score: float = 0.55):
    if not employees:
        return None, None, 0

    scored = [
        (fuzzy_score(employee_name, item["name"]), item)
        for item in employees
    ]

    scored.sort(reverse=True, key=lambda x: x[0])
    best_score, best_item = scored[0]

    if best_score < min_score:
        return None, best_item["name"], best_score

    return best_item["row_index"], best_item["name"], best_score


def extract_rota_from_image(
    image_path: str,
    employee_name: str,
    year: int,
    debug: bool = False
) -> pd.DataFrame:
    image = cv2.imread(image_path)

    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    x_lines, y_lines = detect_grid_lines(image)
    headers = extract_headers(image, x_lines, y_lines, year)
    employees = extract_employee_rows(image, x_lines, y_lines)

    row_index, matched_name, score = find_employee_row(employees, employee_name)

    if debug:
        print("Detected x grid lines:", x_lines)
        print("Detected y grid lines:", y_lines)
        print("Detected employees:")

        for item in employees:
            print(f"  row {item['row_index']}: {item['name']}")

        print(f"Requested employee: {employee_name}")
        print(f"Best match: {matched_name} | score={score:.2f}")

    if row_index is None:
        raise ValueError(
            f"Could not confidently find employee '{employee_name}'. "
            f"Closest OCR match was '{matched_name}' with score {score:.2f}. "
            "Run again with --debug to inspect detected names."
        )

    shifts = []
    y1, y2 = y_lines[row_index], y_lines[row_index + 1]

    for day_index, header in enumerate(headers):
        x1, x2 = x_lines[day_index + 1], x_lines[day_index + 2]
        cell = image[y1:y2, x1:x2]

        raw_text = ocr_cell(cell)
        start_time, end_time = parse_shift_time(raw_text)

        if not start_time or not end_time:
            continue

        role = detect_role_from_colour(cell)
        working_hours = calculate_hours(start_time, end_time)

        shifts.append({
            "employee_name": matched_name,
            "date": header["date"].isoformat(),
            "day": header["day"],
            "start_time": start_time,
            "end_time": end_time,
            "role": role,
            "working_hours": working_hours,
            "raw_cell_text": raw_text,
        })

    return pd.DataFrame(shifts)