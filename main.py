from listener import listen
from processor import process
from actions import execute
from speaker import speak

while True:
    command = listen()
    if "jarvis" in command:
        speak ("Yes?")

        command = listen ()
        
        if not command:
            continue
        
        action = process("jarvis" + command)
        
        print("Action:", action)
        execute(action)

    