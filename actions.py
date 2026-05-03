import shutil
import subprocess
import webbrowser
import datetime
import os
from speaker import speak
from config import SEARCH_DIRS  # ← fix: was missing, caused crash

SYSTEM_APPS = {
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "notepad": "notepad.exe",
    "paint": "mspaint.exe",
    "taskmgr": "taskmgr.exe",
    "task manager": "taskmgr.exe",
}

def find_app(app_name):
    if app_name.lower() in SYSTEM_APPS:
        return SYSTEM_APPS[app_name.lower()]

    found = shutil.which(app_name)
    if found:
        return found

    for directory in SEARCH_DIRS:
        for root, dirs, files in os.walk(directory):
            for file in files:
                if file.lower() == f"{app_name.lower()}.exe":
                    return os.path.join(root, file)
    return None

def open_app(app_name):
    path = find_app(app_name)
    if path:
        subprocess.Popen([path])
        speak(f"Opening {app_name}")
    else:
        speak(f"Sorry, I couldn't find {app_name}")

def search_web(query):                          # ← new
    url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
    webbrowser.open(url)
    speak(f"Searching for {query}")

def execute(action):
    command, value = action

    if command == "open_app":
        open_app(value)

    elif command == "tell_time":
        time = datetime.datetime.now().strftime("%I:%M %p")
        speak(f"The time is {time}")

    elif command == "tell_date":                # ← new
        date = datetime.datetime.now().strftime("%A, %B %d %Y")
        speak(f"Today is {date}")

    elif command == "search_web":               # ← new
        search_web(value)