"""
============================================================
  Voice Tutor + English Coach  —  Offline & Free
  For: Dell i7-1165G7 / 16 GB RAM / Windows 11 / CPU-only
============================================================

One offline AI voice assistant with two sides:
  - TUTOR: reads and explains text/PDFs, answers voice questions
  - ENGLISH COACH: a spoken practice partner that chats with you and
    gently corrects your English, for beginners

  EARS  : faster-whisper (speech -> text)
  BRAIN : Ollama + llama3.2:3b (thinks, explains, teaches, chats)
  MOUTH : Piper neural voice (natural & offline)
  EYES  : clipboard (you copy text, the bot reads it) + PDF

HOTKEYS:
  Ctrl+Alt+A  -> ASK a question by voice -> answers ALOUD
  Ctrl+Alt+G  -> READ the copied text aloud, word-for-word
  Ctrl+Alt+E  -> EXPLAIN the copied text aloud, like a tutor
  Ctrl+Alt+P  -> read & EXPLAIN a PDF file in chunks
  Ctrl+Alt+R  -> read a PDF file RAW word-for-word (no AI)
  Ctrl+Alt+T  -> START an ENGLISH PRACTICE session (talk & get corrected)
  Ctrl+Alt+S  -> STOP talking / stop reading / end practice session
  Ctrl+Alt+Q  -> quit the whole program

TO READ A WEB PAGE / DOC:
  1. Select the text   2. Press Ctrl+C (copy it)   3. Ctrl+Alt+G or Ctrl+Alt+E

ENGLISH PRACTICE:
  Press Ctrl+Alt+T. The coach greets you and chats. You SPEAK your answers
  (it listens until you stop talking). It gently corrects your English and
  keeps the conversation going. Press Ctrl+Alt+S to end the session.
  While practicing, the other hotkeys are paused.

SETUP:
  pip install faster-whisper piper-tts pymupdf requests pyperclip keyboard sounddevice numpy
  python -m piper.download_voices en_GB-alba-medium --download-dir piper_voices
  ollama pull llama3.2:3b

RUN (PowerShell AS ADMINISTRATOR):
  python voice_tutor.py
============================================================
"""

import os
import sys
import re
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
try:
    import pyperclip
except ImportError:
    pyperclip = None

import fitz
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice

# ===================== CONFIG =====================
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434/api/generate"
WHISPER_SIZE = "small"
ASK_RECORD_SECONDS = 7
PDF_PATH = r"C:\Navansh\yourfile.pdf"
CHUNK_SIZE = 3000
RAW_CHUNK_SIZE = 600

# ---- Piper voice settings ----
PIPER_VOICE = "en_GB-alba-medium"
PIPER_DIR = Path("piper_voices")
LENGTH_SCALE = 1.3                  # tutor speaking speed (higher = slower)
COACH_LENGTH_SCALE = 1.6           # coach speaks a bit slower for beginners

SAMPLE_RATE = 16000

TUTOR_SYSTEM = ("You are a patient, friendly tutor. Explain clearly and simply "
                "in short paragraphs meant to be read aloud. Avoid bullet points, "
                "markdown, and special symbols.")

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
    "who listens.\n\n"
    "RULES:\n"
    "- Use very simple words and short sentences. The student is a beginner.\n"
    "- Keep your whole reply SHORT: 2 to 4 short sentences, because it is read aloud.\n"
    "- Sound natural and warm, not formal. No bullet points, no symbols, no markdown.\n"
    "- Never make the student feel bad. Always make them feel happy to keep talking."
)

COACH_FIRST_MESSAGE = (
    "Hey there! I am so happy to talk with you today. Do not worry about mistakes at all, "
    "just relax and enjoy. So tell me, how are you feeling today?"
)
# =================================================

# ---- shared state ----
stop_flag = threading.Event()          # stops speaking/reading
session_active = threading.Event()     # true while an English practice session runs
busy = threading.Lock()
speech_lock = threading.Lock()
_last_fire = {}
DEBOUNCE_SECONDS = 3.0
_whisper_model = None
_last_busy_msg = [0.0]
conversation = []                      # coach conversation memory


def run_in_thread(fn):
    threading.Thread(target=fn, daemon=True).start()


def debounced(name, fn):
    now = time.time()
    if now - _last_fire.get(name, 0) < DEBOUNCE_SECONDS:
        return
    _last_fire[name] = now
    run_in_thread(fn)


def busy_message():
    now = time.time()
    if now - _last_busy_msg[0] > 2.0:
        print("[busy] finishing the current task, please wait...")
        _last_busy_msg[0] = now


# ---------------------- MOUTH (Piper) ----------------------
_piper_voice = None
_syn_tutor = SynthesisConfig(length_scale=LENGTH_SCALE)
_syn_coach = SynthesisConfig(length_scale=COACH_LENGTH_SCALE)

def load_piper():
    global _piper_voice
    if _piper_voice is None:
        PIPER_DIR.mkdir(exist_ok=True)
        onnx = PIPER_DIR / f"{PIPER_VOICE}.onnx"
        if not onnx.exists():
            print(f"[piper] downloading voice '{PIPER_VOICE}'...")
            download_voice(PIPER_VOICE, PIPER_DIR)
        print(f"[piper] loading voice '{PIPER_VOICE}'...")
        _piper_voice = PiperVoice.load(str(onnx))
        print("[piper] ready.")
    return _piper_voice

def _speak(text, syn):
    if not text or stop_flag.is_set():
        return
    with speech_lock:
        if stop_flag.is_set():
            return
        try:
            voice = load_piper()
            parts, rate = [], 22050
            for chunk in voice.synthesize(text, syn_config=syn):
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

def speak(text):
    """Tutor voice."""
    _speak(text, _syn_tutor)

def speak_coach(text):
    """Coach voice (a bit slower)."""
    _speak(text, _syn_coach)

def stop_all():
    stop_flag.set()
    try:
        sd.stop()
    except Exception:
        pass
    print("[stopped]")


# ---------------------- BRAIN ----------------------
def think(prompt, system=TUTOR_SYSTEM):
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": OLLAMA_MODEL,
            "system": system,
            "prompt": prompt,
            "stream": False
        }, timeout=180)
        return r.json().get("response", "").strip()
    except Exception as e:
        return f"Brain error: {e}. Is Ollama running?"

def coach_reply(user_text):
    history = ""
    for turn in conversation[-12:]:
        history += f"{turn['role']}: {turn['text']}\n"
    prompt = f"{history}Student: {user_text}\nCoach:"
    return think(prompt, system=COACH_SYSTEM)


# ---------------------- EARS ----------------------
def load_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print(f"[whisper] loading '{WHISPER_SIZE}' on CPU...")
        _whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
        print("[whisper] ready.")
    return _whisper_model

def listen_fixed(seconds=ASK_RECORD_SECONDS):
    """Fixed-length listen (used by Ctrl+Alt+A ask mode)."""
    model = load_whisper()
    speak("Listening. Ask your question.")
    print("\n>>> SPEAK NOW <<<")
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE,
                   channels=1, dtype='float32')
    sd.wait()
    print("[processing...]")
    audio = audio.flatten()
    segments, _ = model.transcribe(audio, language="en", beam_size=1)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    print(f"[you asked] {text}")
    return text

def listen_until_silence():
    """Listen until the person stops speaking (used in English practice)."""
    model = load_whisper()
    time.sleep(0.4)
    print("\n>>> YOUR TURN — speak now <<<")

    silence_threshold = 0.015
    silence_needed = 1.5
    max_seconds = 30
    min_seconds = 0.8

    block = int(SAMPLE_RATE * 0.1)
    recorded = []
    silent_time = 0.0
    spoke_at_all = False
    started = time.time()

    stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype='float32',
                            blocksize=block)
    stream.start()
    try:
        while True:
            if stop_flag.is_set() or not session_active.is_set():
                break
            data, _ = stream.read(block)
            samples = data.flatten()
            recorded.append(samples)
            volume = float(np.sqrt(np.mean(samples ** 2)))
            elapsed = time.time() - started
            if volume > silence_threshold:
                spoke_at_all = True
                silent_time = 0.0
            else:
                if spoke_at_all and elapsed > min_seconds:
                    silent_time += 0.1
            if spoke_at_all and silent_time >= silence_needed:
                break
            if elapsed >= max_seconds:
                break
    finally:
        stream.stop()
        stream.close()

    if not recorded or stop_flag.is_set() or not session_active.is_set():
        return ""
    print("[thinking...]")
    audio = np.concatenate(recorded)
    segments, _ = model.transcribe(audio, language="en", beam_size=1)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    print(f"[you said] {text}")
    return text


# ---------------------- EYES ----------------------
def get_clipboard_text():
    if not pyperclip:
        return ""
    try:
        return pyperclip.paste().strip()
    except Exception:
        return ""

def read_pdf(path):
    doc = fitz.open(path)
    return "".join(page.get_text() for page in doc)

def chunk_text(text, size=CHUNK_SIZE):
    text = re.sub(r'\n{2,}', '\n\n', text.strip())
    paragraphs = text.split('\n\n')
    chunks, current = [], ""
    for p in paragraphs:
        if len(current) + len(p) < size:
            current += p + "\n\n"
        else:
            if current:
                chunks.append(current.strip())
            if len(p) > size:
                sentences = re.split(r'(?<=[.!?])\s+', p)
                buf = ""
                for s in sentences:
                    if len(buf) + len(s) < size:
                        buf += s + " "
                    else:
                        chunks.append(buf.strip())
                        buf = s + " "
                current = buf
            else:
                current = p + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return chunks


# ---------------------- TUTOR MODES ----------------------
def _guard_session():
    """Tutor hotkeys are paused during an English practice session."""
    if session_active.is_set():
        print("[info] English practice is running. Press Ctrl+Alt+S to end it first.")
        return True
    return False

def mode_ask():
    if _guard_session():
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        question = listen_fixed()
        if not question.strip():
            speak("I did not catch that. Please try again.")
            return
        answer = think(f"Answer this as a tutor: {question}")
        print(f"[answer] {answer}")
        speak(answer)
    finally:
        busy.release()

def mode_read_selection():
    if _guard_session():
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        text = get_clipboard_text()
        if not text.strip():
            speak("Nothing is copied. Select text, press Control C, then try again.")
            print("[page] clipboard empty. Copy text first (Ctrl+C).")
            return
        print(f"[page] reading {len(text)} chars.")
        speak("Reading the text.")
        for ch in chunk_text(text, size=RAW_CHUNK_SIZE):
            if stop_flag.is_set():
                break
            speak(ch)
        if not stop_flag.is_set():
            speak("End of text.")
    finally:
        busy.release()

def mode_explain_selection():
    if _guard_session():
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        text = get_clipboard_text()
        if not text.strip():
            speak("Nothing is copied. Select text, press Control C, then try again.")
            print("[page] clipboard empty. Copy text first (Ctrl+C).")
            return
        print(f"[page] explaining {len(text)} chars.")
        speak("Explaining the text.")
        for ch in chunk_text(text):
            if stop_flag.is_set():
                break
            explanation = think(f"Explain this clearly like a tutor:\n\n{ch}")
            if stop_flag.is_set():
                break
            speak(explanation)
        if not stop_flag.is_set():
            speak("That is the end.")
    finally:
        busy.release()

def mode_pdf_explain():
    if _guard_session():
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        if not os.path.exists(PDF_PATH):
            speak("PDF file not found. Set the PDF path in the script.")
            print(f"[error] PDF not found: {PDF_PATH}")
            return
        chunks = chunk_text(read_pdf(PDF_PATH))
        speak(f"This document has {len(chunks)} sections. Press Control Alt S to stop.")
        for i, ch in enumerate(chunks, 1):
            if stop_flag.is_set():
                break
            print(f"[explaining {i}/{len(chunks)}]")
            explanation = think(f"Explain this part to me like a tutor:\n\n{ch}")
            if stop_flag.is_set():
                break
            speak(f"Section {i}. {explanation}")
        if not stop_flag.is_set():
            speak("That is the end of the document.")
    finally:
        busy.release()

def mode_pdf_raw():
    if _guard_session():
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        if not os.path.exists(PDF_PATH):
            speak("PDF file not found. Set the PDF path in the script.")
            return
        speak("Reading the document word for word.")
        for ch in chunk_text(read_pdf(PDF_PATH), size=RAW_CHUNK_SIZE):
            if stop_flag.is_set():
                break
            speak(ch)
        if not stop_flag.is_set():
            speak("End of document.")
    finally:
        busy.release()


# ---------------------- ENGLISH COACH MODE ----------------------
def run_english_session():
    if session_active.is_set():
        print("[session already running]")
        return
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        session_active.set()
        stop_flag.clear()
        conversation.clear()

        print("\n=== English practice session started ===")
        print("Speak your answers. Press Ctrl+Alt+S to stop.\n")

        speak_coach(COACH_FIRST_MESSAGE)
        conversation.append({"role": "Coach", "text": COACH_FIRST_MESSAGE})

        while session_active.is_set() and not stop_flag.is_set():
            user_text = listen_until_silence()
            if stop_flag.is_set() or not session_active.is_set():
                break
            if not user_text.strip():
                speak_coach("Sorry, I did not hear you. Please say it again.")
                continue
            conversation.append({"role": "Student", "text": user_text})
            reply = coach_reply(user_text)
            print(f"[coach] {reply}")
            conversation.append({"role": "Coach", "text": reply})
            speak_coach(reply)

        print("\n=== Practice session ended. Good job! ===\n")
    finally:
        session_active.clear()
        busy.release()

def start_english_session():
    # don't debounce this behind the tutor debounce; run directly
    run_in_thread(run_english_session)

def stop_current():
    """Ctrl+Alt+S: stop reading/talking AND end a practice session if running."""
    session_active.clear()
    stop_all()


# ---------------------- MAIN ----------------------
def main():
    print("=" * 56)
    print("  Voice Tutor + English Coach  |  brain =", OLLAMA_MODEL)
    print("=" * 56)

    print("[brain] testing Ollama...")
    test = think("Say the word ready.", system="Reply with one word.")
    print(f"[brain] {test}")

    load_piper()
    load_whisper()
    speak("Voice tutor is ready.")

    if keyboard is None:
        print("\n[!] 'keyboard' not installed — hotkeys disabled. Install it and run as admin.")
        return

    print("\nHotkeys:")
    print("  Ctrl+Alt+A  ask a question by voice")
    print("  Ctrl+Alt+G  read COPIED text aloud")
    print("  Ctrl+Alt+E  explain COPIED text")
    print("  Ctrl+Alt+P  explain a PDF in chunks")
    print("  Ctrl+Alt+R  read a PDF raw (no AI)")
    print("  Ctrl+Alt+T  START English practice (talk & get corrected)")
    print("  Ctrl+Alt+S  stop / end practice session")
    print("  Ctrl+Alt+Q  quit")
    print("\nTO READ A PAGE: select text, Ctrl+C, then Ctrl+Alt+G or Ctrl+Alt+E")
    print("TO PRACTICE ENGLISH: press Ctrl+Alt+T and just talk.")
    print("\nReady. Waiting for hotkeys...\n")

    keyboard.add_hotkey('ctrl+alt+a', lambda: debounced('a', mode_ask))
    keyboard.add_hotkey('ctrl+alt+g', lambda: debounced('g', mode_read_selection))
    keyboard.add_hotkey('ctrl+alt+e', lambda: debounced('e', mode_explain_selection))
    keyboard.add_hotkey('ctrl+alt+p', lambda: debounced('p', mode_pdf_explain))
    keyboard.add_hotkey('ctrl+alt+r', lambda: debounced('r', mode_pdf_raw))
    keyboard.add_hotkey('ctrl+alt+t', lambda: debounced('t', start_english_session))
    keyboard.add_hotkey('ctrl+alt+s', stop_current)
    keyboard.wait('ctrl+alt+q')
    stop_current()
    print("\nBye.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(0)
