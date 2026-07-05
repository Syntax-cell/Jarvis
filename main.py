import datetime
import random
import time
from listener import calibrate, listen
from processor import process
from actions import execute
from speaker import speak

# ============================================
# FEATURE ADDED: conversation mode + inactivity timeout (timeout constant)
# ============================================
# After a wake-word command, Jarvis stays "awake" and accepts follow-up commands
# without needing "jarvis" again. This many seconds without a *recognised*
# command ends that window and the wake word is required once more.
CONVERSATION_TIMEOUT = 18
# ============================================
# END: conversation mode + inactivity timeout (timeout constant)
# ============================================

def greet():
    hour = datetime.datetime.now().hour

    if hour < 12:
        time_of_day = "Good morning"
    elif hour < 17:
        time_of_day = "Good afternoon"
    else:
        time_of_day = "Good evening"

    greetings = [
        f"{time_of_day} Sir, how are you?",
        f"{time_of_day} Sir, how can I assist you today?",
        f"{time_of_day} Sir, I'm online and ready.",
        f"{time_of_day} Sir, what can I do for you?",
    ]
    speak(random.choice(greetings))
greet()

calibrate()  # calibrate mic for ambient noise before starting main loop

# ============================================
# FEATURE ADDED: conversation mode + inactivity timeout (state + main loop)
# ============================================
conversation_mode = False  # True == awake, follow-ups don't need the wake word
last_command_at = 0.0      # monotonic time of the last recognised command


def end_conversation():
    global conversation_mode
    print("Conversation mode ended — say 'jarvis' to wake me.")
    speak("Standing by, Sir.")
    conversation_mode = False


while True:
    # In conversation mode we cap the wait so a silent stretch ends the window;
    # otherwise we block until the wake word is spoken.
    command = listen(timeout=CONVERSATION_TIMEOUT if conversation_mode else None)

    # No usable command this round — either real silence (None) or noise the
    # recogniser couldn't parse (""). This is where conversation mode times out.
    if not command:
        if conversation_mode:
            # Exit on a real silence timeout, OR once the inactivity window has
            # elapsed since the last recognised command. The wall-clock check is
            # essential: ambient noise makes listen() return "" instead of None,
            # which on its own would keep the window open forever.
            silent = command is None
            expired = (time.monotonic() - last_command_at) >= CONVERSATION_TIMEOUT
            if silent or expired:
                end_conversation()
        continue

    # A usable command was recognised. Act on it if we're already awake, or if
    # the wake word was spoken.
    if not conversation_mode and "jarvis" not in command:
        continue

    actions = process(command)
    for action in actions:
        print("Action:", action)
        execute(action)

    # A recognised command (re)opens the follow-up window and resets the timer.
    if not conversation_mode:
        conversation_mode = True
        print("Conversation mode ON — follow-up commands don't need 'jarvis'.")
    last_command_at = time.monotonic()
# ============================================
# END: conversation mode + inactivity timeout (state + main loop)
# ============================================