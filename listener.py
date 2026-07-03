import speech_recognition as sr

recognizer = sr.Recognizer()

# --- Recognition tuning: adaptive silence detection ---
# End-of-phrase is decided by how long the trailing silence lasts. A short
# pause_threshold reacts quickly once you actually stop talking, but on its own
# it would clip natural mid-sentence pauses. What makes a short value safe is an
# accurately-tracked energy floor: when the speech/silence boundary is judged
# well, brief pauses still register as (quiet) speech rather than end-of-phrase.
recognizer.pause_threshold = 0.7
# Silence marking the start/end of a phrase. Must stay <= pause_threshold; a hair
# lower so the recognizer commits to "speech ended" only after pause_threshold.
recognizer.non_speaking_duration = 0.3
# Bound the Google network call so a flaky connection can't hang the main loop.
recognizer.operation_timeout = 10


def calibrate():
    # A longer sample gives a more stable ambient-noise floor than the old 2s.
    with sr.Microphone() as source:
        print("Calibrating for ambient noise...")
        recognizer.adjust_for_ambient_noise(source, duration=3)
    # Leave dynamic energy adjustment ON so the speech/silence threshold tracks
    # changing room noise (fans, music, background chatter) instead of being
    # frozen at one calibrated value. Calibrating first gives it a sane starting
    # point; the built-in adjustment then nudges it up and down from there.
    #   damping  -> how fast it reacts (lower = quicker to follow noise changes)
    #   ratio    -> how far above the noise floor counts as speech
    recognizer.dynamic_energy_threshold = True
    recognizer.dynamic_energy_adjustment_damping = 0.15
    recognizer.dynamic_energy_ratio = 1.5
    print(f"Calibrated. Starting energy threshold: {recognizer.energy_threshold:.0f} "
          f"(adaptive)")


def listen():
    try:
        with sr.Microphone() as source:
            print("Listening...")
            # phrase_time_limit is the hard cap on one phrase's length. Kept
            # generous (15s) so a long command isn't truncated mid-word; the
            # short pause_threshold above is what actually ends normal phrases
            # quickly, so this cap almost never bites.
            audio = recognizer.listen(source, phrase_time_limit=15)
    except Exception as e:
        print(f"Microphone error: {e}")
        return ""

    try:
        command = recognizer.recognize_google(audio, language="en-US")
        command = command.lower()
        print("You said:", command)
        return command
    except sr.UnknownValueError:
        print("Could not understand audio")
        return ""
    except sr.RequestError:
        print("API error")
        return ""
