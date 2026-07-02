import datetime
import random
from listener import calibrate, listen
from processor import process
from actions import execute
from speaker import speak 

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

while True:
    command = listen()

    if not command:
        continue

    if "jarvis" in command:
        actions = process(command)  # only processes if "jarvis" is heard

        for action in actions:
            print("Action:", action)
            execute(action)  