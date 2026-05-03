import os

# Directories Jarvis will search for apps
SEARCH_DIRS = [
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    os.path.expanduser("~\\AppData\\Local"),
    os.path.expanduser("~\\AppData\\Roaming"),
]