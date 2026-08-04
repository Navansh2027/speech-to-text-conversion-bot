"""
Threaded TTS test — reproduces exactly how the tutor speaks.
Tells us if pyttsx3 works from a worker thread + queue on your machine.

Run:  python tts_thread_test.py
You should HEAR three spoken lines. Watch the console for which method works.
"""
import time
import threading
import queue as _queue
import pyttsx3

SPEECH_RATE = 175

# ---------- METHOD 1: fresh engine per utterance, in worker thread, with COM ----------
print("METHOD 1: worker thread + fresh engine per utterance + COM init")
q1 = _queue.Queue()
started = threading.Event()

def worker1():
    try:
        import pythoncom
        pythoncom.CoInitialize()
        print("  [m1] COM initialized")
    except Exception as e:
        print(f"  [m1] COM init skipped: {e}")
    started.set()
    while True:
        text = q1.get()
        if text is None:
            break
        try:
            eng = pyttsx3.init()
            eng.setProperty('rate', SPEECH_RATE)
            print(f"  [m1] speaking: {text!r}")
            eng.say(text)
            eng.runAndWait()
            eng.stop()
            print("  [m1] done speaking")
        except Exception as e:
            print(f"  [m1] ERROR: {e}")

t1 = threading.Thread(target=worker1, daemon=True)
t1.start()
started.wait(timeout=10)
q1.put("Method one. If you can hear this, the worker thread approach works.")
time.sleep(6)   # give it time to speak
q1.put(None)
time.sleep(1)

# ---------- METHOD 2: speak directly on main thread (control) ----------
print("\nMETHOD 2: direct on main thread (this is the known-good baseline)")
try:
    eng = pyttsx3.init()
    eng.setProperty('rate', SPEECH_RATE)
    print("  [m2] speaking...")
    eng.say("Method two. This is the direct main thread test.")
    eng.runAndWait()
    print("  [m2] done")
except Exception as e:
    print(f"  [m2] ERROR: {e}")

# ---------- METHOD 3: worker thread but reuse ONE engine (the old broken way) ----------
print("\nMETHOD 3: worker thread + single reused engine (old approach)")
q3 = _queue.Queue()
started3 = threading.Event()

def worker3():
    try:
        import pythoncom
        pythoncom.CoInitialize()
    except Exception:
        pass
    eng = pyttsx3.init()
    eng.setProperty('rate', SPEECH_RATE)
    started3.set()
    while True:
        text = q3.get()
        if text is None:
            break
        try:
            print(f"  [m3] speaking: {text!r}")
            eng.say(text)
            eng.runAndWait()
            print("  [m3] done speaking")
        except Exception as e:
            print(f"  [m3] ERROR: {e}")

t3 = threading.Thread(target=worker3, daemon=True)
t3.start()
started3.wait(timeout=10)
q3.put("Method three. The reused engine test.")
time.sleep(6)
q3.put(None)
time.sleep(1)

print("\nDONE.")
print("Tell me: which method numbers did you HEAR out loud (1, 2, 3)?")
print("And paste the full console output.")
