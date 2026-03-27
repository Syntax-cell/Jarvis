def process(command):
    if "jarvis" in command:

        if "open" in command and "spotify" in command:
            return "open_spotify"

        elif "open" in command and ("vs code" in command or "code" in command):
            return "open_vscode"
        
        elif "open" in command and "youtube" in command:
            return "open_youtube"

        elif "open" in command and "google" in command:
            return "open_google"

        elif any(word in ["time"] for word in command.split()):
            return "tell_time"

        else:
            return "unknown_command"

    return None