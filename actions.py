import os
from speaker import speak
import webbrowser
import datetime
import random

responses = [
    "Opening Spotify",
    "Alright, launching Spotify",
    "Got it, opening Spotify",
    "Here you go, Spotify is opening"
]

def execute(action):
    if action == "open_spotify":
        speak(random.choice(responses))
        os.startfile(r"C:\Users\Pawan\AppData\Roaming\Spotify\Spotify.exe")

    elif action == "open_vscode":
        speak("Opening VS Code")
        os.startfile(r"C:\Users\Pawan\AppData\Local\Programs\Microsoft VS Code\Code.exe")

    elif action == "open_youtube":
        speak("Opening YouTube")
        webbrowser.open("https://www.youtube.com")

    elif action == "open_google":
        speak("Opening Google")
        webbrowser.open("https://www.google.com")

    elif action == "tell_time":
        time = datetime.datetime.now().strftime("%H:%M")
        speak(f"The time is {time}")

    elif action == "unknown_command":
        speak("Sorry, I don't know that command")

    elif action is None:
        pass    