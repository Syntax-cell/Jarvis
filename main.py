from listener import listen
from processor import process
from actions import execute
from speaker import speak

speak("Jarvis is online")  # startup confirmation

while True:
    command = listen()

    if not command:
        continue

    if "jarvis" in command:
        actions = process(command)  # only processes if "jarvis" is heard

        for action in actions:
            print("Action:", action)
            execute(action)  