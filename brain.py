from google import genai
from google.genai import types
from config import GEMINI_API_KEY

client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_PROMPT = """
You are Jarvis, a personal AI assistant.
You are helpful, witty, and slightly formal like the real Jarvis from Iron Man.
Keep responses short — you are a voice assistant, not a chatbot.
Never use bullet points or markdown — natural sentences only.
If asked to open an app or do a system task, reply with just: COMMAND:<action>:<value>
Examples:
- Open Spotify → COMMAND:open_app:spotify
- What time is it → COMMAND:tell_time:none
- How are you → reply naturally
"""

history = []
 
def think(user_input):
    history.append(
        types.Content(role="user", parts=[types.Part(text=user_input)])
    )

    response = client.models.generate_content(
       model="gemini-2.0-flash-lite",
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=200,
        )
    )

    reply = response.text.strip()
    history.append(
        types.Content(role="model", parts=[types.Part(text=reply)])
    )
    return reply