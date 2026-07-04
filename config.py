import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Optional. When set, "play X on YouTube" uses the YouTube Data API v3 for
# search; when absent, it falls back to scraping the results page (no key
# needed). Either path ends at the same watch URL.
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
