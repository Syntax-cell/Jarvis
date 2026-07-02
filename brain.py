from groq import Groq
from config import GROQ_API_KEY

client = Groq(api_key=GROQ_API_KEY)

MODEL = "llama-3.3-70b-versatile"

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

history = [
    {"role": "system", "content": SYSTEM_PROMPT}
]


def think(user_input):
    history.append({"role": "user", "content": user_input})

    response = client.chat.completions.create(
        model=MODEL,
        messages=history,
        max_tokens=200,
    )

    reply = response.choices[0].message.content.strip()
    history.append({"role": "assistant", "content": reply})
    return reply
