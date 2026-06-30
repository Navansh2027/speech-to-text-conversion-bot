"""
============================================================
  Speech-to-Text Bot  —  Offline & Free
  For: Dell i7-1165G7 / 16 GB RAM / Windows 11 / CPU-only
============================================================

Converts YOUR VOICE into text, fully offline, no API keys, no cost.
Runs as an always-on background script with global hotkeys.

ENGINES (pick with the ENGINE setting below):
  "whisper" -> faster-whisper  : high accuracy + punctuation (RECOMMENDED)
  "vosk"    -> Vosk            : lighter, faster, good for live streaming

HOTKEYS:
  Ctrl+Alt+R  -> Record a phrase, transcribe it, print + save + copy to clipboard
  Ctrl+Alt+L  -> Live streaming transcription (Vosk only); say "stop listening" to end
  Ctrl+Alt+F  -> Transcribe an existing audio file (set AUDIO_FILE below)
  Ctrl+Alt+Q  -> Quit

SETUP (run once in PowerShell):
  pip install vosk sounddevice faster-whisper keyboard pyperclip numpy
  # Vosk model (only if ENGINE="vosk"): download & unzip from
  #   https://alphacephei.com/vosk/models  (e.g. vosk-model-small-en-us-0.15)

RUN (PowerShell AS ADMINISTRATOR — global hotkeys need admin):
  python speech_to_text_bot.py
============================================================
"""

import os
import sys
import json
import queue
import time
import threading
from datetime import datetime
from pathlib import Path

import numpy as np
import sounddevice as sd

# Optional libs — imported lazily / guarded so the script still starts
try:
    import keyboard
except ImportError:
    keyboard = None
try:
    import pyperclip
except ImportError:
    pyperclip = None

# ===================== CONFIG — EDIT THESE =====================
ENGINE = "whisper"          # "whisper" (accurate) or "vosk" (light/live)

# faster-whisper settings
WHISPER_SIZE = "small"      # tiny / base / small / medium  (small = good for your i7)
RECORD_SECONDS = 6          # how long Ctrl+Alt+R records

# Vosk settings (only needed if ENGINE="vosk" or you use live mode)
VOSK_MODEL_PATH = r"C:\vosk\vosk-model-small-en-us-0.15"

# File transcription (Ctrl+Alt+F)
AUDIO_FILE = r"C:\path\to\audio.wav"

# Output
SAMPLE_RATE = 16000
OUT_FILE = Path("transcripts.txt")
COPY_TO_CLIPBOARD = True
# ==============================================================

# Global handles
_whisper_model = None
_vosk_model = None
stop_live = threading.Event()
busy = threading.Lock()   # prevents two recordings overlapping
_last_fire = {}           # debounce: hotkey name -> last trigger time
DEBOUNCE_SECONDS = 2.0    # ignore repeat triggers within this window


def run_in_thread(fn):
    threading.Thread(target=fn, daemon=True).start()


def debounced(name, fn):
    """Run fn only if this hotkey hasn't fired in the last DEBOUNCE_SECONDS.
    Stops held-down keys from triggering many recordings."""
    now = time.time()
    if now - _last_fire.get(name, 0) < DEBOUNCE_SECONDS:
        return
    _last_fire[name] = now
    run_in_thread(fn)


# --------------------- OUTPUT HELPERS ---------------------
def save_transcript(text):
    if not text or not text.strip():
        return
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with OUT_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {text.strip()}\n")
    print(f"   saved -> {OUT_FILE.resolve()}")


def deliver(text):
    """Print, save, and optionally copy a transcript."""
    text = (text or "").strip()
    if not text:
        print("   (nothing recognized)")
        return
    print(f"\n>>> {text}\n")
    save_transcript(text)
    if COPY_TO_CLIPBOARD and pyperclip:
        try:
            pyperclip.copy(text)
            print("   copied to clipboard")
        except Exception:
            pass


# --------------------- WHISPER ENGINE ---------------------
def load_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        print(f"[whisper] loading '{WHISPER_SIZE}' on CPU (first time may download)...")
        _whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
        print("[whisper] ready.")
    return _whisper_model


def whisper_record_and_transcribe(seconds=RECORD_SECONDS):
    model = load_whisper()
    print(f"[whisper] recording {seconds}s — speak now...")
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE,
                   channels=1, dtype='float32')
    sd.wait()
    audio = audio.flatten()
    segments, _ = model.transcribe(audio, language="en", beam_size=1)
    return " ".join(seg.text.strip() for seg in segments).strip()


def whisper_transcribe_file(path):
    model = load_whisper()
    if not os.path.exists(path):
        print(f"[whisper] file not found: {path}")
        return ""
    print(f"[whisper] transcribing file: {path}")
    segments, info = model.transcribe(path, beam_size=1)
    print(f"[whisper] language: {info.language} (p={info.language_probability:.2f})")
    lines = []
    for seg in segments:
        print(f"   [{seg.start:6.1f}s -> {seg.end:6.1f}s] {seg.text.strip()}")
        lines.append(seg.text.strip())
    return " ".join(lines)


# --------------------- VOSK ENGINE ---------------------
def load_vosk():
    global _vosk_model
    if _vosk_model is None:
        from vosk import Model
        if not os.path.exists(VOSK_MODEL_PATH):
            print(f"[vosk] model not found at {VOSK_MODEL_PATH}")
            print("       download & unzip from https://alphacephei.com/vosk/models")
            return None
        print("[vosk] loading model...")
        _vosk_model = Model(VOSK_MODEL_PATH)
        print("[vosk] ready.")
    return _vosk_model


def vosk_record_and_transcribe(seconds=RECORD_SECONDS):
    from vosk import KaldiRecognizer
    model = load_vosk()
    if model is None:
        return ""
    rec = KaldiRecognizer(model, SAMPLE_RATE)
    q = queue.Queue()

    def cb(indata, frames, t, status):
        q.put(bytes(indata))

    print(f"[vosk] recording {seconds}s — speak now...")
    collected = []
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=8000, dtype='int16',
                           channels=1, callback=cb):
        end = time.time() + seconds
        while time.time() < end:
            data = q.get()
            if rec.AcceptWaveform(data):
                collected.append(json.loads(rec.Result()).get("text", ""))
    collected.append(json.loads(rec.FinalResult()).get("text", ""))
    return " ".join(t for t in collected if t).strip()


def vosk_live(stop_phrase="stop listening"):
    from vosk import KaldiRecognizer
    model = load_vosk()
    if model is None:
        return
    rec = KaldiRecognizer(model, SAMPLE_RATE)
    q = queue.Queue()
    stop_live.clear()

    def cb(indata, frames, t, status):
        q.put(bytes(indata))

    print('[vosk] LIVE — say "stop listening" or press Ctrl+Alt+Q to end.')
    full = []
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=8000, dtype='int16',
                           channels=1, callback=cb):
        while not stop_live.is_set():
            data = q.get()
            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result()).get("text", "")
                if text:
                    print(f"   > {text}")
                    full.append(text)
                    if stop_phrase in text.lower():
                        print("[vosk] stop phrase detected.")
                        break
    deliver(" ".join(full))


# --------------------- ACTIONS (hotkey targets) ---------------------
def action_record():
    if not busy.acquire(blocking=False):
        print("[busy] already recording...")
        return
    try:
        if ENGINE == "whisper":
            text = whisper_record_and_transcribe()
        else:
            text = vosk_record_and_transcribe()
        deliver(text)
    finally:
        busy.release()


def action_live():
    if ENGINE != "vosk":
        print("[info] live streaming uses Vosk. Set ENGINE='vosk' for this mode.")
        return
    if not busy.acquire(blocking=False):
        print("[busy] already running...")
        return
    try:
        vosk_live()
    finally:
        busy.release()


def action_file():
    if not busy.acquire(blocking=False):
        print("[busy] please wait...")
        return
    try:
        if ENGINE == "whisper":
            deliver(whisper_transcribe_file(AUDIO_FILE))
        else:
            print("[info] file transcription works best with ENGINE='whisper'.")
    finally:
        busy.release()


# --------------------- MIC SELF-TEST ---------------------
def mic_check():
    print("\nInput devices:")
    for i, d in enumerate(sd.query_devices()):
        if d['max_input_channels'] > 0:
            print(f"  [{i}] {d['name']}")
    print("\nQuick 2s mic test — speak now...")
    rec = sd.rec(int(2 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='int16')
    sd.wait()
    level = int(np.abs(rec).max())
    verdict = "OK" if level > 500 else "TOO LOW — check mic / Windows permissions"
    print(f"Mic level: {level}  -> {verdict}\n")


# --------------------- MAIN ---------------------
def main():
    print("=" * 56)
    print("  Speech-to-Text Bot  |  engine =", ENGINE)
    print("=" * 56)

    mic_check()

    # Pre-load the chosen engine so first hotkey isn't slow
    if ENGINE == "whisper":
        load_whisper()
    else:
        load_vosk()

    if keyboard is None:
        print("\n[!] 'keyboard' not installed — hotkeys disabled.")
        print("    Install it (pip install keyboard) and run as ADMIN.")
        print("    Falling back to a single recording now:\n")
        action_record()
        return

    print("\nHotkeys:")
    print("  Ctrl+Alt+R  record & transcribe")
    print("  Ctrl+Alt+L  live streaming (Vosk)")
    print("  Ctrl+Alt+F  transcribe audio file")
    print("  Ctrl+Alt+Q  quit")
    print("\nReady. Waiting for hotkeys...\n")

    keyboard.add_hotkey('ctrl+alt+r', lambda: debounced('r', action_record))
    keyboard.add_hotkey('ctrl+alt+l', lambda: debounced('l', action_live))
    keyboard.add_hotkey('ctrl+alt+f', lambda: debounced('f', action_file))
    keyboard.wait('ctrl+alt+q')
    stop_live.set()
    print("\nBye.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(0)
