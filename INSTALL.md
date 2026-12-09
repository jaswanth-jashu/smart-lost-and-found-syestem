# Installation Guide

How to install and run the Smart Lost and Found System on your own computer.

## 1. Requirements

- Python 3.10 or newer: https://www.python.org/downloads/
  (Windows: tick **Add python.exe to PATH** in the installer.)
- Git (optional, only to download the project): https://git-scm.com/downloads

## 2. Get the project

```
git clone https://github.com/jaswanth-jashu/smart-lost-and-found-syestem.git
cd smart-lost-and-found-syestem
```

Or click **Code > Download ZIP** on GitHub, unzip it and open the folder.

## 3. Install

**Windows:** double-click `install.bat`
(or in a terminal: `install.bat`).

**macOS / Linux:**
```
chmod +x install.sh start_web.sh start_desktop.sh
./install.sh
```

This creates a private `.venv` folder and installs Flask, CustomTkinter and Pillow.

<details><summary>Manual install instead</summary>

```
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
python -m pip install -r requirements.txt
```
</details>

## 4. Run

### Website (recommended; works in any browser)

- Windows: double-click `start_web.bat`
- macOS / Linux: `./start_web.sh`

Open **http://127.0.0.1:5000** if the browser does not open by itself.
Stop the server with `Ctrl+C`.

### Desktop app

- Windows: double-click `start_desktop.bat`
- macOS / Linux: `./start_desktop.sh`

(Linux may need Tk: `sudo apt install python3-tk`.)

## 5. First use (follows the project report)

1. On the first start you are asked to **create the administrator account**
   (any name, email, password of at least 8 characters). There is no default login.
2. Other people choose **Register** on the login page.
3. From the dashboard choose **Report Lost Item** or **Report Found Item**.
4. Enter item, category, description, location, date and an optional photo, then submit.
5. Use **Search** to filter by keyword, category, location or date.
6. Open **Matches** to review suggested lost/found pairs. A match is a suggestion,
   not proof of ownership.
7. Use **Contact the reporter** and verify ownership before returning an item.
8. After the item is returned, set the report status to **Resolved** or **Closed**.

## 6. Where data is stored

In the `data/` folder next to the project (database, photos, secret key).
To start fresh, stop the app and delete `data/`. Back it up to keep your records.

## 7. Run the tests

```
python -m unittest -v
```
(with the virtual environment activated)

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python and tick *Add to PATH*, or use `py` instead of `python` on Windows. |
| Port 5000 already in use | Close the other program, or change `port=5000` in `run_web.py`. |
| `No module named ...` | Run `install.bat` / `install.sh` again. |
| Desktop app: `No module named tkinter` | Linux: `sudo apt install python3-tk`. |
| Others on my network cannot open the site | By design it listens on this computer only. Change `host` in `run_web.py` to `0.0.0.0` only on a trusted network. |
