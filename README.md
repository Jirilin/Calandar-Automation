# Rota to Google Calendar Automator

A Python automation project that reads a weekly rota image, finds a selected employee's shifts, calculates total working hours, and adds those shifts to Google Calendar.

This project is useful when a manager sends the rota as an image instead of a spreadsheet or calendar invite.

---

## What This Project Does

The program:

1. Reads a rota image.
2. Detects the table grid.
3. Uses OCR to read employee names and shift times.
4. Finds the selected employee using fuzzy matching.
5. Extracts date, day, start time, end time, and role.
6. Calculates total working hours for each shift.
7. Saves the extracted data to `extracted_rota.csv`.
8. Adds the shifts to Google Calendar when `--add-to-calendar` is used.

---

## Example

Command:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Suresh Babu Rajan Jirilin Babu" --year 2026
```

Example output:

```text
Extracted shifts:
employee_name                  date        day  start_time  end_time  role   working_hours
SureshBabu RajanJiri1inBabu    2026-07-10  Fri  09:00      17:00     Front  8.0
SureshBabu RajanJiri1inBabu    2026-07-11  Sat  09:00      17:00     Front  8.0
SureshBabu RajanJiri1inBabu    2026-07-12  Sun  09:00      17:00     Front  8.0
```

---

## Project Structure

```text
rota-calendar-automator/
├── main.py
├── image_rota_reader.py
├── calendar_writer.py
├── requirements.txt
├── credentials.json
├── token.json
├── extracted_rota.csv
├── .gitignore
└── rota_images/
    └── rota_week_1.jpeg
```

---

## Required Software

You need:

- Python 3.8 or newer
- Tesseract OCR
- Google Cloud project
- Google Calendar API enabled
- OAuth Desktop App credentials

---

## Installation

### 1. Clone or create the project folder

```bash
mkdir rota-calendar-automator
cd rota-calendar-automator
```

Or clone from GitHub:

```bash
git clone https://github.com/your-username/rota-calendar-automator.git
cd rota-calendar-automator
```

---

### 2. Create a virtual environment

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

---

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Install Tesseract OCR

macOS:

```bash
brew install tesseract
```

Ubuntu/Linux:

```bash
sudo apt update
sudo apt install tesseract-ocr
```

Windows:

Install Tesseract OCR from its installer and add it to your system PATH.

---

## Google Calendar API Setup

### 1. Create or open a Google Cloud project

Open Google Cloud Console and create a project for this app.

Example project name:

```text
Rota-Calendar-Automator
```

---

### 2. Enable Google Calendar API

Go to:

```text
APIs & Services
→ Library
→ Search "Google Calendar API"
→ Enable
```

This step is required. If it is not enabled, the program may extract shifts correctly but fail when adding events to Google Calendar.

---

### 3. Configure OAuth consent

Go to:

```text
Google Auth Platform
→ Branding / OAuth consent screen
```

Add basic app details:

```text
App name: Rota Calendar Automator
User support email: your Gmail address
Developer contact email: your Gmail address
```

For a personal/student project, you can keep the app in testing mode.

---

### 4. Add test users

Go to:

```text
Google Auth Platform
→ Audience
→ Test users
```

Add the Gmail account that will use the app.

Example:

```text
your-email@gmail.com
```

Only added test users can use the app while it is in testing mode.

---

### 5. Create OAuth Client ID

Go to:

```text
Google Auth Platform
→ Clients
→ Create client
```

Choose:

```text
Application type: Desktop app
```

Download the client file and rename it to:

```text
credentials.json
```

Place it in the project root folder.

---

## Running the Program

### Step 1: Add the rota image

Create a folder:

```bash
mkdir rota_images
```

Put the rota image inside:

```text
rota_images/rota_week_1.jpeg
```

---

### Step 2: Run extraction only

Run this first:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Your Full Name" --year 2026
```

Example:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Suresh Babu Rajan Jirilin Babu" --year 2026
```

This creates:

```text
extracted_rota.csv
```

Open this file and check the extracted shifts before adding them to Calendar.

---

### Step 3: Run with debug if needed

If the program does not find your shifts, run:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Your Full Name" --year 2026 --debug
```

The debug output shows:

- detected table columns
- detected table rows
- OCR-read employee names
- best matched employee name
- extracted shifts

---

### Step 4: Add shifts to Google Calendar

After checking the CSV, run:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Your Full Name" --year 2026 --add-to-calendar
```

Example:

```bash
python main.py --image "rota_images/rota_week_1.jpeg" --name "Suresh Babu Rajan Jirilin Babu" --year 2026 --add-to-calendar
```

The first time, a browser will open and ask you to sign in with Google.

Click:

```text
Continue
```

Then allow Calendar event access.

---

## Expected Google Calendar Event

Each shift is added as:

```text
Title: Shift

Description:
Role: Front
Day: Fri
Total working hours: 8.0 hours
Source: Rota image automator
```

The event time is taken from the rota image.

---

## Common Problems and Fixes

### Problem 1: Google Calendar API disabled

Error:

```text
Google Calendar API has not been used before or it is disabled.
```

Fix:

```text
Google Cloud Console
→ APIs & Services
→ Library
→ Google Calendar API
→ Enable
```

Then wait 2-5 minutes, delete `token.json`, and run again.

```bash
rm token.json
```

---

### Problem 2: Google says app is not verified

This is normal for a personal/student app in testing mode.

Fix:

1. Add your Gmail address as a test user.
2. Click `Continue` on the warning screen.
3. Allow the Calendar permission.

---

### Problem 3: Wrong account logged in

Delete the token and run again:

```bash
rm token.json
```

Then sign in with the correct test-user Gmail account.

---

### Problem 4: OCR reads names incorrectly

Example:

```text
SureshBabu RajanJiri1inBabu
```

instead of:

```text
Suresh Babu Rajan Jirilin Babu
```

This is expected. The program uses fuzzy matching to handle small OCR mistakes.

---

### Problem 5: Saturday appears as Gat

OCR may misread day names. The corrected code fixes day names using column order:

```text
Mon, Tue, Wed, Thu, Fri, Sat, Sun
```

---

## Security

Do not upload these files to GitHub:

```text
credentials.json
token.json
```

Add them to `.gitignore`:

```text
credentials.json
token.json
__pycache__/
venv/
.venv/
extracted_rota.csv
```

If you accidentally share `credentials.json`, create a new OAuth client secret in Google Cloud Console and replace the old file.

---

## Requirements File

`requirements.txt`

```text
opencv-python
pytesseract
pandas
numpy
python-dateutil
google-api-python-client
google-auth-httplib2
google-auth-oauthlib
backports.zoneinfo; python_version < "3.9"
```

---

## Future Improvements

- Support PDF rota files.
- Read rota images from Gmail attachments.
- Add a web interface.
- Add manual correction before uploading to Calendar.
- Support multiple employees.
- Detect breaks and unpaid time.
- Generate weekly working-hour summaries.
- Support different rota layouts.

---

## Short GitHub Description

A Python automation tool that reads rota images, extracts employee shifts using OCR, calculates working hours, and adds them to Google Calendar.

---

## License

This project can be released under the MIT License.
