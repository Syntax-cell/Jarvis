import edge_tts
import asyncio
import pygame
import os
import tempfile

VOICE = "en-GB-RyanNeural"  # Closest to jarvis voice available in edge tts

async def speak_async(text):
    # Step 1: Generate speech and save to a temp file
    tts = edge_tts.Communicate(text, VOICE)
    
    # Create a temporary file to store audio
    temp_file = tempfile.mktemp(suffix=".mp3")
    await tts.save(temp_file)
    
    # Step 2: Play the audio file
    pygame.mixer.init()
    pygame.mixer.music.load(temp_file)
    pygame.mixer.music.play()
    
    # Wait until audio finishes playing
    while pygame.mixer.music.get_busy():
        await asyncio.sleep(0.1)
    
    # Step 3: Cleanup temp file
    pygame.mixer.quit()
    os.remove(temp_file)

def speak(text):
    # Run the async function normally
    asyncio.run(speak_async(text))