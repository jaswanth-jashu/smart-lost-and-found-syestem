# Smart Lost and Found System

A Python application (website and desktop app) for reporting, searching and matching
lost and found items.

## Installation (step by step)

### Step 1 - Install the tools

| Tool | Needed for | Download |
|---|---|---|
| Python 3.10 or newer | running the project | https://www.python.org/downloads/ |
| Git | cloning the project | https://git-scm.com/downloads |

On Windows, tick **Add python.exe to PATH** in the Python installer.
Check both are installed:

```
python --version
git --version
```

### Step 2 - Clone the repository

Open a terminal (Command Prompt, PowerShell or Terminal) in the folder where you want
the project, then run:

```
git clone https://github.com/jaswanth-jashu/smart-lost-and-found-syestem.git
cd smart-lost-and-found-syestem
```

No Git? On the GitHub page click **Code > Download ZIP**, unzip it, and open the folder.

### Step 3 - Install the dependencies

**Option A - one click**

- Windows: double-click `install.bat`
- macOS / Linux: `chmod +x *.sh` then `./install.sh`

**Option B - manual (any system)**

```
python -m venv .venv
```

Activate it:

- Windows (Command Prompt): `.venv\Scripts\activate`
- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- macOS / Linux: `source .venv/bin/activate`

Then install:

```
python -m pip install -r requirements.txt
```

This installs Flask (website), CustomTkinter (desktop app) and Pillow (photos).

### Step 4 - Run the project

**Website** (works in any browser, also on phones)

- Windows: double-click `start_web.bat`
- macOS / Linux: `./start_web.sh`
- Manual (with the virtual environment active): `python run_web.py`

Open http://127.0.0.1:5000 in your browser. Stop the server with `Ctrl+C`.

**Desktop app**

- Windows: double-click `start_desktop.bat`
- macOS / Linux: `./start_desktop.sh`
- Manual: `python main.py`

(Linux needs Tk for the desktop app: `sudo apt install python3-tk`.)

### Step 5 - First use

1. The first start asks you to **create the administrator account**. There is no default
   login: choose any name, email and a password of at least 8 characters.
2. Other users click **Register** on the login screen.
3. Report a lost or found item, search, review matches, contact the reporter, and mark
   the report Resolved when the item is returned.

More detail and troubleshooting: [INSTALL.md](INSTALL.md).

## Test

```
python -m unittest -v
```

## Features

| Module | What it does |
|---|---|
| Registration and login | Accounts with salted, hashed passwords |
| Report lost / found item | Name, category, description, location, date, optional photo |
| Search and filter | Keyword, type, category, status, location, date range |
| Smart matching | Scores lost and found reports and lists possible matches |
| Admin dashboard | View all reports, hide or restore entries, change status |
| Status and contact | Open / Resolved / Closed, and logged contact requests |

## Project structure

```
main.py               Starts the application
lostfound/
    config.py         Settings: categories, limits, match weights
    database.py       SQLite tables and queries
    auth.py           Registration and login
    items.py          Reports, search, status, contact
    matching.py       Match scoring
    photos.py         Photo checks and storage
    errors.py         Error messages shown to users
    ui/               Screens and windows (CustomTkinter)
tests/                Automated tests
data/                 Created on first run: database and photos
```

## Database tables

| Table | Columns |
|---|---|
| `users` | id, name, email, password_hash, salt, is_admin, created_at |
| `items` | id, user_id, kind, name, category, description, location, event_date, photo, status, is_hidden, created_at |
| `matches` | lost_id, found_id, score |
| `contact_requests` | item_id, requester_id, created_at |

## Matching rule

| Detail | Maximum points |
|---|---|
| Item name | 40 |
| Category | 30 |
| Location | 20 |
| Description | 10 |

A pair is listed when it scores 50 or more. A pair is never listed if the item was
found before it was lost, or if neither the names nor the descriptions are alike.
A match is a suggestion, not proof of ownership.

## Limitations

- Runs on one computer. Users share data only when they use the same installation.
- Desktop only. The screens are not designed for phones.
- No password reset, and email addresses are not verified.
- Matching compares words. It does not compare photographs or understand synonyms
  (for example "mobile" and "phone").

To start again with an empty system, close the application and delete the `data` folder.
