"""
============================================================
  Voice Tutor  —  Offline & Free   (stable speech build)
  For: Dell i7-1165G7 / 16 GB RAM / Windows 11 / CPU-only
============================================================

  EARS  : faster-whisper (speech -> text)
  BRAIN : Ollama + llama3.2:3b (thinks, explains, teaches)
  MOUTH : Piper neural voice (en_GB-alba-medium, natural & offline)
  EYES  : clipboard (you copy text, the bot reads it)

HOTKEYS:
  Ctrl+Alt+A  -> ASK a question by voice -> answers ALOUD
  Ctrl+Alt+G  -> READ the copied text aloud, word-for-word
  Ctrl+Alt+E  -> EXPLAIN the copied text aloud, like a tutor
  Ctrl+Alt+P  -> read & EXPLAIN a PDF file in chunks
  Ctrl+Alt+R  -> read a PDF file RAW word-for-word (no AI)
  Ctrl+Alt+S  -> STOP talking / stop reading
  Ctrl+Alt+Q  -> quit

TO READ A WEB PAGE / DOC:
  1. Select the text   2. Press Ctrl+C (copy it yourself)
  3. Press Ctrl+Alt+G (read) or Ctrl+Alt+E (explain)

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

try:
    import keyboard
except ImportError:
    keyboard = None
try:
    import pyperclip
except ImportError:
    pyperclip = None

import fitz
from pathlib import Path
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
PIPER_VOICE = "en_GB-alba-medium"   # Scottish female
PIPER_DIR = Path("piper_voices")
LENGTH_SCALE = 1.5                  # speaking speed: higher = slower/clearer (1.2-1.4)

SAMPLE_RATE = 16000                 # mic sample rate (for whisper)
TUTOR_SYSTEM = ("You are a patient, friendly tutor. Explain clearly and simply "
                "in short paragraphs meant to be read aloud. Avoid bullet points, "
                "markdown, and special symbols.")
# =================================================

# ---- shared state ----
stop_flag = threading.Event()
busy = threading.Lock()
speech_lock = threading.Lock()   # serialize speech so utterances don't overlap
_last_fire = {}
DEBOUNCE_SECONDS = 3.0
_whisper_model = None
_last_busy_msg = [0.0]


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


# ---------------------- MOUTH (Piper natural voice) ----------------------
# Piper synthesizes audio, then we play it with sounddevice. One utterance at a
# time via speech_lock. Speech runs in the calling action thread.
_piper_voice = None
_piper_syn = SynthesisConfig(length_scale=LENGTH_SCALE)

def load_piper():
    global _piper_voice
    if _piper_voice is None:
        PIPER_DIR.mkdir(exist_ok=True)
        onnx = PIPER_DIR / f"{PIPER_VOICE}.onnx"
        if not onnx.exists():
            print(f"[piper] downloading voice '{PIPER_VOICE}' (first time only)...")
            download_voice(PIPER_VOICE, PIPER_DIR)
        print(f"[piper] loading voice '{PIPER_VOICE}' (speed {LENGTH_SCALE})...")
        _piper_voice = PiperVoice.load(str(onnx))
        print("[piper] ready.")
    return _piper_voice

def speak(text):
    """Synthesize with Piper and play it. Blocks until done.
    Skips if a stop was requested for the current task."""
    if not text or stop_flag.is_set():
        return
    with speech_lock:                 # one utterance at a time
        if stop_flag.is_set():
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
            # wait for playback, but allow stop to cut it off
            while sd.get_stream().active:
                if stop_flag.is_set():
                    sd.stop()
                    break
                time.sleep(0.05)
        except Exception as e:
            print(f"[tts error] {e}")

def stop_all():
    stop_flag.set()
    try:
        sd.stop()                     # cut off any current playback immediately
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


# ---------------------- EARS ----------------------
def load_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print(f"[whisper] loading '{WHISPER_SIZE}' on CPU...")
        _whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
        print("[whisper] ready.")
    return _whisper_model

def listen(seconds=ASK_RECORD_SECONDS):
    model = load_whisper()
    speak("Listening. Ask your question.")
    print("\n>>> SPEAK NOW <<<")
    print(f"[whisper] recording {seconds}s...")
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE,
                   channels=1, dtype='float32')
    sd.wait()
    print("[whisper] processing...")
    audio = audio.flatten()
    segments, _ = model.transcribe(audio, language="en", beam_size=1)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    print(f"[you asked] {text}")
    return text


# ---------------------- EYES ----------------------
def get_clipboard_text():
    """Read whatever the user copied. They press Ctrl+C themselves (reliable),
    then the hotkey. No simulated copy (browsers block those)."""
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


# ---------------------- MODES ----------------------
def mode_ask():
    if not busy.acquire(blocking=False):
        busy_message()
        return
    try:
        stop_flag.clear()
        question = listen()
        if not question.strip():
            speak("I did not catch that. Please try again.")
            return
        answer = think(f"Answer this as a tutor: {question}")
        print(f"[answer] {answer}")
        speak(answer)
    finally:
        busy.release()


def mode_read_selection():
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


# ---------------------- MAIN ----------------------
def main():
    print("=" * 56)
    print("  Voice Tutor  |  brain =", OLLAMA_MODEL)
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
    print("  Ctrl+Alt+A  ask by voice")
    print("  Ctrl+Alt+G  read COPIED text aloud")
    print("  Ctrl+Alt+E  explain COPIED text")
    print("  Ctrl+Alt+P  explain a PDF in chunks")
    print("  Ctrl+Alt+R  read a PDF raw (no AI)")
    print("  Ctrl+Alt+S  stop talking")
    print("  Ctrl+Alt+Q  quit")
    print("\nTO READ A WEB PAGE / DOC:")
    print("  1. Select text   2. Ctrl+C (copy it)   3. Ctrl+Alt+G or Ctrl+Alt+E")
    print("\nReady. Waiting for hotkeys...\n")

    keyboard.add_hotkey('ctrl+alt+a', lambda: debounced('a', mode_ask))
    keyboard.add_hotkey('ctrl+alt+g', lambda: debounced('g', mode_read_selection))
    keyboard.add_hotkey('ctrl+alt+e', lambda: debounced('e', mode_explain_selection))
    keyboard.add_hotkey('ctrl+alt+p', lambda: debounced('p', mode_pdf_explain))
    keyboard.add_hotkey('ctrl+alt+r', lambda: debounced('r', mode_pdf_raw))
    keyboard.add_hotkey('ctrl+alt+s', stop_all)
    keyboard.wait('ctrl+alt+q')
    stop_all()
    print("\nBye.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(0)
