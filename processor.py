from brain import think

def process(command):
    # Send command to Groq brain
    response = think(command)
    print("Brain:", response)

    # Check if the brain returned a system command
    if response.startswith("COMMAND:"):
        parts = response.split(":")
        action = parts[1].strip()
        value = parts[2].strip() if len(parts) > 2 else None
        return [(action, value)]

    # Otherwise it's a conversational response — speak it
    return [("speak", response)]  