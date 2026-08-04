"""Minimal TTS test — does pyttsx3 make sound on this machine?"""
import pyttsx3

print("Initializing TTS...")
engine = pyttsx3.init()

# Show available voices
voices = engine.getProperty('voices')
print(f"Found {len(voices)} voice(s):")
for i, v in enumerate(voices):
    print(f"  [{i}] {v.name}")

engine.setProperty('rate', 175)
print("\nSpeaking now — you should HEAR this...")
engine.say("Hello. If you can hear this, text to speech is working correctly.")
engine.runAndWait()
print("Done. Did you hear it?")
