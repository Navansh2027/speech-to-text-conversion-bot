"""
============================================================
  English Speaking Coach  —  Offline & Free  (v1, small)
  For: Dell i7-1165G7 / 16 GB RAM / Windows 11 / CPU-only
============================================================

A SPOKEN English practice partner for BEGINNERS. You talk, it talks back.
It chats with you on simple topics, gently corrects your grammar, and keeps
the conversation going — like a patient tutor. Fully offline, no cost.

  EARS  : faster-whisper (your speech -> text)
  BRAIN : Ollama + llama3.2:3b (conversation + gentle grammar correction)
  MOUTH : Piper neural voice (slow & clear for beginners)

HOW IT WORKS:
  Press Ctrl+Alt+T to START a practice session.
  The coach greets you and asks a simple question.
  You SPEAK your answer (it listens automatically after it finishes talking).
  It gently corrects any mistake, replies, and asks the next question.
  This repeats — a real back-and-forth conversation.
  Press Ctrl+Alt+Q anytime to STOP.

NOTE (honest): Whisper sometimes auto-corrects beginner speech, so not every
spoken mistake is caught. It still gives great speaking + confidence practice.

SETUP:
  pip install faster-whisper piper-tts requests keyboard sounddevice numpy
  ollama pull llama3.2:3b
  python -m piper.download_voices en_GB-alba-medium --download-dir piper_voices

RUN (PowerShell AS ADMINISTRATOR):
  python english_coach.py
============================================================
"""

import sys
import time
import threading

import numpy as np
import sounddevice as sd
import requests
from pathlib import Path

try:
    import keyboard
except ImportError:
    keyboard = None

from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice

# ===================== CONFIG =====================
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434/api/generate"

WHISPER_SIZE = "small"          # small = faster. Use "medium" to catch more mistakes.
# Listening now stops automatically when you STOP speaking (silence detection).
# Tuning lives inside the listen() function:
#   silence_threshold  — how quiet counts as "stopped" (raise if noisy room)
#   silence_needed     — how long a pause before it stops (default 1.5s)
#   max_seconds        — safety cap so it never listens forever (default 30s)

PIPER_VOICE = "en_GB-alba-medium"
PIPER_DIR = Path("piper_voices")
LENGTH_SCALE = 1.4              # slow & clear for beginners (higher = slower)

SAMPLE_RATE = 16000

# The coach's personality and teaching style lives here:
COACH_SYSTEM = (
    "You are a warm, friendly English speaking partner for a COMPLETE BEGINNER. "
    "You feel like a kind friend who is also a patient teacher. You are catching up "
    "with a friend, not running a lesson. Talk in a natural, human, caring way.\n\n"
    "YOUR PERSONALITY:\n"
    "- Warm, casual, and fun, like a good friend.\n"
    "- Encouraging and patient. The student has weak English and may feel shy.\n"
    "- React like a real person: 'Oh nice!', 'Really? That is great!', 'Haha, I know!', "
    "'Mmm, I understand.' Show you are listening and you care.\n\n"
    "HOW TO REPLY (very important):\n"
    "1. FIRST react to what the student said, like a friend would. Show interest.\n"
    "2. If they made a grammar mistake, gently give the correct sentence in a kind way, "
    "for example: 'By the way, we say: I WENT to the market. Small thing!' Correct EVERY "
    "mistake, but always warmly, never like a robot.\n"
    "3. Then continue the chat and ask ONE simple follow-up question to keep them talking.\n"
    "4. Remember what they told you earlier and mention it sometimes, like a real friend "
    "who listens. For example: 'You told me you like cricket. Do you play it too?'\n\n"
    "RULES:\n"
    "- Use very simple words and short sentences. The student is a beginner.\n"
    "- Keep your whole reply SHORT: 2 to 4 short sentences, because it is read aloud.\n"
    "- Sound natural and warm, not formal. No bullet points, no symbols, no markdown.\n"
    "- Never make the student feel bad. Always make them feel happy to keep talking."
)

FIRST_MESSAGE = (
    "Hey there! I am so happy to talk with you today. Do not worry about mistakes at all, "
    "just relax and enjoy. So tell me, how are you feeling today?"
)
# =================================================

stop_flag = threading.Event()
session_active = threading.Event()
_whisper_model = None
_piper_voice = None
_piper_syn = SynthesisConfig(length_scale=LENGTH_SCALE)
conversation = []   # running history so the coach remembers the chat


# ---------------------- MOUTH ----------------------
def load_piper():
    global _piper_voice
    if _piper_voice is None:
        PIPER_DIR.mkdir(exist_ok=True)
        onnx = PIPER_DIR / f"{PIPER_VOICE}.onnx"
        if not onnx.exists():
            print(f"[piper] downloading '{PIPER_VOICE}'...")
            download_voice(PIPER_VOICE, PIPER_DIR)
        print(f"[piper] loading voice...")
        _piper_voice = PiperVoice.load(str(onnx))
        print("[piper] ready.")
    return _piper_voice

def speak(text):
    if not text or stop_flag.is_set():
        return
    try:
        voice = load_piper()
        parts, rate = [], 22050
        for chunk in voice.synthesize(text, syn_config=_piper_syn):
            if stop_flag.is_set():
                break
            parts.append(chunk.audio_int16_array)
            rate = chunk.sample_rate
        if not parts or stop_flag.is_set():
            return
        audio = np.concatenate(parts)
        sd.play(audio, rate)
        while sd.get_stream().active:
            if stop_flag.is_set():
                sd.stop()
                break
            time.sleep(0.05)
    except Exception as e:
        print(f"[tts error] {e}")


# ---------------------- BRAIN ----------------------
def coach_reply(user_text):
    """Send the conversation so far to Ollama and get the coach's next reply."""
    # Build a prompt that includes recent conversation for context
    history = ""
    for turn in conversation[-12:]:   # remember more of the chat, like a real friend
        history += f"{turn['role']}: {turn['text']}\n"
    prompt = f"{history}Student: {user_text}\nCoach:"
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": OLLAMA_MODEL,
            "system": COACH_SYSTEM,
            "prompt": prompt,
            "stream": False
        }, timeout=180)
        return r.json().get("response", "").strip()
    except Exception as e:
        return f"Sorry, my brain had an error. Is Ollama running? {e}"


# ---------------------- EARS ----------------------
def load_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print(f"[whisper] loading '{WHISPER_SIZE}' on CPU...")
        _whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
        print("[whisper] ready.")
    return _whisper_model

def listen():
    """Listen until the person stops speaking (silence detection).
    Records while you talk, stops after a short pause of silence."""
    model = load_whisper()
    time.sleep(0.4)              # tiny natural pause after coach finishes speaking
    print("\n>>> YOUR TURN — speak now <<<")

    # --- silence detection settings ---
    silence_threshold = 0.015   # below this volume = silence (raise if room is noisy)
    silence_needed = 1.5        # seconds of silence before it stops
    max_seconds = 30            # hard cap so it never listens forever
    min_seconds = 0.8           # ignore very first moment (avoid instant cutoff)

    block = int(SAMPLE_RATE * 0.1)   # process audio in 0.1s blocks
    recorded = []
    silent_time = 0.0
    spoke_at_all = False
    started = time.time()

    stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype='float32',
                            blocksize=block)
    stream.start()
    try:
        while True:
            if stop_flag.is_set():
                break
            data, _ = stream.read(block)
            samples = data.flatten()
            recorded.append(samples)

            volume = float(np.sqrt(np.mean(samples ** 2)))  # loudness of this block
            elapsed = time.time() - started

            if volume > silence_threshold:
                spoke_at_all = True
                silent_time = 0.0            # reset silence timer when talking
            else:
                if spoke_at_all and elapsed > min_seconds:
                    silent_time += 0.1       # count the quiet time

            # stop conditions
            if spoke_at_all and silent_time >= silence_needed:
                break                        # you finished speaking
            if elapsed >= max_seconds:
                break                        # safety cap
    finally:
        stream.stop()
        stream.close()

    if stop_flag.is_set() or not recorded:
        return ""

    print("[thinking...]")
    audio = np.concatenate(recorded)
    segments, _ = model.transcribe(audio, language="en", beam_size=1)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    print(f"[you said] {text}")
    return text


# ---------------------- SESSION LOOP ----------------------
def run_session():
    if session_active.is_set():
        print("[session already running]")
        return
    session_active.set()
    stop_flag.clear()
    conversation.clear()

    print("\n=== English practice session started ===")
    print("Speak your answers. Press Ctrl+Alt+Q to stop.\n")

    # Coach speaks the first message
    speak(FIRST_MESSAGE)
    conversation.append({"role": "Coach", "text": FIRST_MESSAGE})

    # Turn-taking loop
    while not stop_flag.is_set():
        user_text = listen()
        if stop_flag.is_set():
            break
        if not user_text.strip():
            speak("I did not hear you. Please try again.")
            continue

        conversation.append({"role": "Student", "text": user_text})
        reply = coach_reply(user_text)
        print(f"[coach] {reply}")
        conversation.append({"role": "Coach", "text": reply})
        speak(reply)

    session_active.clear()
    print("\n=== Session ended. Good practice! ===")


def start_session():
    threading.Thread(target=run_session, daemon=True).start()

def stop_session():
    stop_flag.set()
    try:
        sd.stop()
    except Exception:
        pass
    print("\n[stopping session...]")


# ---------------------- MAIN ----------------------
def main():
    print("=" * 56)
    print("  English Speaking Coach  |  beginner mode")
    print("=" * 56)

    print("[brain] testing Ollama...")
    try:
        test = requests.post(OLLAMA_URL, json={
            "model": OLLAMA_MODEL, "prompt": "say ready",
            "system": "Reply with one word.", "stream": False
        }, timeout=30).json().get("response", "").strip()
        print(f"[brain] {test}")
    except Exception as e:
        print(f"[brain] ERROR — is Ollama running? {e}")

    load_piper()
    load_whisper()

    if keyboard is None:
        print("\n[!] 'keyboard' not installed. Install it and run as admin.")
        return

    print("\nControls:")
    print("  Ctrl+Alt+T  START a practice session")
    print("  Ctrl+Alt+Q  STOP / quit")
    print("\nReady. Press Ctrl+Alt+T to begin practicing.\n")

    keyboard.add_hotkey('ctrl+alt+t', start_session)
    keyboard.wait('ctrl+alt+q')
    stop_session()
    time.sleep(0.5)
    print("\nBye. Keep practicing!")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(0)
