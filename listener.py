import speech_recognition as sr

recognizer = sr.Recognizer()

def calibrate():
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=2)

def listen():
    try:
        with sr.Microphone() as source:
            print("Listening...")
            audio = recognizer.listen(source, phrase_time_limit=4)
    except Exception as e:
        print(f"Microphone error: {e}")
        return ""
    
    try:
        command = recognizer.recognize_google(audio)
        command = command.lower()
        print("You said:", command)
        return command
    except sr.UnknownValueError:
        print("Could not understand audio")
        return ""
    except sr.RequestError:
        print("API error")
        return ""