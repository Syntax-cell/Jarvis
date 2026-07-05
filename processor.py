from brain import think

def process(command):
    # Send command to Groq brain
    response = think(command)
    print("Brain:", response)

    # ============================================
    # BUG FIXED: robust COMMAND: parsing (tolerate leading chatter, keep full value)
    # ============================================
    # Check if the brain returned a system command. It's told to reply with ONLY
    # the COMMAND: line, but it sometimes prepends chatter
    # ("Catching up on messages, COMMAND:open_app:whatsapp"), so search for the
    # marker anywhere rather than only at the start.
    marker = "COMMAND:"
    idx = response.find(marker)
    if idx != -1:
        # Take everything after the marker, up to the end of that line (drops any
        # trailing chatter on following lines).
        rest = response[idx + len(marker):].splitlines()[0].strip()
        # Split once: action first, value is the remainder (app names never
        # contain a colon, but this is safe even if one slips in).
        action, _, value = rest.partition(":")
        action = action.strip()
        value = value.strip() or None
        return [(action, value)]
    # ============================================
    # END: robust COMMAND: parsing
    # ============================================

    # Otherwise it's a conversational response — speak it
    return [("speak", response)]