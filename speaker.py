import pyttsx3
import time
def speak(text):
    time.sleep(0.5) #Thinking pause
    engine = pyttsx3.init()   # ← move inside function
    engine.say(text)
    engine.runAndWait()