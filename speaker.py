import edge_tts
import asyncio
import pygame
import os
import tempfile

VOICE = "en-GB-RyanNeural"  # Closest to jarvis voice available in edge tts

# Initialise the audio mixer ONCE at import time. The previous implementation
# called pygame.mixer.init() and pygame.mixer.quit() on *every* speak() call,
# which measured ~400ms of pure overhead per spoken response. Doing it a single
# time removes that latency from the greeting and every reply.
if not pygame.mixer.get_init():
    pygame.mixer.init()

async def speak_async(text):
    # Step 1: Generate speech and save to a temp file
    tts = edge_tts.Communicate(text, VOICE)

    # Create a temporary file to store audio
    temp_file = tempfile.mktemp(suffix=".mp3")
    await tts.save(temp_file)

    # Step 2: Play the audio file (mixer is already initialised)
    pygame.mixer.music.load(temp_file)
    pygame.mixer.music.play()

    # Wait until audio finishes playing
    while pygame.mixer.music.get_busy():
        await asyncio.sleep(0.05)

    # Step 3: Cleanup. Unload first so Windows releases the file handle,
    # otherwise os.remove() raises PermissionError on the still-open file.
    pygame.mixer.music.unload()
    os.remove(temp_file)

def speak(text):
    # Run the async function normally
    asyncio.run(speak_async(text))
