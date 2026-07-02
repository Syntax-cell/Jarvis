import shutil
import subprocess
import webbrowser
import datetime
import os
from speaker import speak

# Known websites
WEBSITES = {
    "youtube": "https://www.youtube.com",
    "chatgpt": "https://www.chatgpt.com",
    "google": "https://www.google.com",
    "github": "https://www.github.com",
    "netflix": "https://www.netflix.com",
    "instagram": "https://www.instagram.com",
    "whatsapp": "https://web.whatsapp.com",
    "twitter": "https://www.twitter.com",
    "reddit": "https://www.reddit.com",
}

# Add this mapping for multi-word or alias app names
APP_ALIASES = {
    "chat gpt": "chatgpt",
    "chatgpt": "https://www.chatgpt.com",
    "vs code": "code",
    "vscode": "code",
    "ms edge": "msedge",
    "google chrome": "chrome",
    "brave browser": "brave",
}

# System apps Windows hides
SYSTEM_APPS = {
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "notepad": "notepad.exe",
    "paint": "mspaint.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "msedge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
}

# All locations to scan for .exe files
SEARCH_DIRS = [
    os.environ.get("PROGRAMFILES", "C:\\Program Files"),
    os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)"),
    os.path.expanduser("~\\AppData\\Local"),
    os.path.expanduser("~\\AppData\\Roaming"),
    "C:\\Games",         # common games folder
    "D:\\Games",         # in case games are on D drive
    "D:\\Program Files",
    "D:\\Program Files (x86)",
]

def find_app(app_name):
    # Normalize — remove spaces, check aliases
    app_name = app_name.lower().strip()
    if app_name in APP_ALIASES:
        app_name = APP_ALIASES[app_name]

    # Step 0: Check system apps
    if app_name in SYSTEM_APPS:
        return SYSTEM_APPS[app_name]

    # Step 1: Check PATH
    found = shutil.which(app_name)
    if found:
        return found

    # Step 2: Scan directories — match by exe name OR folder name
    for directory in SEARCH_DIRS:
        if not os.path.exists(directory):
            continue
        for root, dirs, files in os.walk(directory):
            for file in files:
                if not file.endswith(".exe"):
                    continue
                # Match exact exe name OR app name anywhere in exe name
                file_lower = file.lower().replace(".exe", "")
                if file_lower == app_name or app_name in file_lower:
                    return os.path.join(root, file)

    return None

def open_app(app_name):
    app_name_clean = app_name.lower().strip()

    # Normalize aliases first
    if app_name_clean in APP_ALIASES:
        app_name_clean = APP_ALIASES[app_name_clean]

    # Check websites dictionary
    if app_name_clean in WEBSITES:
        speak(f"Opening {app_name}")
        webbrowser.open(WEBSITES[app_name_clean])
        return

    # Try finding the exe
    path = find_app(app_name_clean)
    if path:
        subprocess.Popen([path])
        speak(f"Opening {app_name}")
        return

    # Only open in browser if it sounds like a website
    website_keywords = ["gpt", "ai", "web", "site", "online"]
    if any(word in app_name_clean for word in website_keywords):
        speak(f"Opening {app_name} in browser")
        webbrowser.open(f"https://www.{app_name_clean.replace(' ', '')}.com")
        return

    # Truly not found
    speak(f"Sorry Sir, I couldn't find {app_name} on your system")

def execute(action):
    command, value = action

    if command == "open_app":
        if not value or len(value) < 3:
            speak("Sorry Sir, I didn't catch that.")
            return
        open_app(value)

    elif command == "tell_time":
        time = datetime.datetime.now().strftime("%H:%M")
        speak(f"The time is {time}")

    elif command == "speak":
        # The brain's conversational response — just speak it
        speak(value)