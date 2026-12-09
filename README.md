# Smart Lost and Found System

A Python desktop application for reporting, searching and matching lost and found items.

## Requirements

- Windows with Python 3.10 or newer
- CustomTkinter and Pillow (listed in `requirements.txt`)

## Install and run

See [INSTALL.md](INSTALL.md) for the full step-by-step guide (one-click `install.bat` / `install.sh`).

## Run (quick)

```
python -m pip install -r requirements.txt
python main.py
```

The first time, the application asks you to create the administrator account.
Other users then create accounts from the login screen.

## Run as a website

```
python -m pip install -r requirements.txt
python run_web.py
```

Open http://127.0.0.1:5000 . The first visit asks you to create the administrator
account. The website works on phones and uses the same database and rules as the
desktop app (`data/` folder).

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
