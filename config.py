import os
from dotenv import load_dotenv

load_dotenv()

# Directories Jarvis will search for apps
SEARCH_DIRS = [
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    os.path.expanduser("~\\AppData\\Local"),
    os.path.expanduser("~\\AppData\\Roaming"),
]

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
