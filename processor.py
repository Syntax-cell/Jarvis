def process(command):
    command = command.replace("jarvis", "").strip()
    parts = command.split("and")
    actions = []

    for part in parts:
        cleaned = part.strip()

        if "open" in cleaned:
            app_name = cleaned.replace("open", "").strip()
            actions.append(("open_app", app_name))

        elif "time" in cleaned:
            actions.append(("tell_time", None))

        elif "date" in cleaned or "day" in cleaned:   # ← new
            actions.append(("tell_date", None))

        elif "search" in cleaned or "google" in cleaned:  # ← new
            query = cleaned.replace("search", "").replace("google", "").strip()
            actions.append(("search_web", query))

    return actions