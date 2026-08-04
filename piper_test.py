"""
Piper TTS test — natural voice with SLOW, CLEAR pronunciation control.

SETUP (run once):
  pip install piper-tts sounddevice numpy
  python -m piper.download_voices en_US-lessac-high --download-dir piper_voices

Then run:  python piper_test.py

SPEED CONTROL (the important part):
  LENGTH_SCALE below controls speaking speed.
    1.0 = normal
    1.2 = a bit slower, clearer       <- good for learning pronunciation
    1.4 = noticeably slow and careful
    1.5+ = very slow
  Raise it if you want slower; lower it if too slow.

VOICES for clear pronunciation (download, then set VOICE):
  en_US-lessac-high   (clearest American - recommended)
  en_US-ryan-high     (warm American male)
  en_GB-cori-high     (clear British female)
"""
from pathlib import Path
import numpy as np
import sounddevice as sd
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice

VOICE = "en_GB-alba-medium"   # change to try others
LENGTH_SCALE = 1.5            # <- SLOWER = higher. 1.2-1.4 is the sweet spot.

VOICE_DIR = Path("piper_voices")
VOICE_DIR.mkdir(exist_ok=True)
onnx = VOICE_DIR / f"{VOICE}.onnx"

if not onnx.exists():
    print(f"Downloading voice '{VOICE}' (first time only)...")
    download_voice(VOICE, VOICE_DIR)

print(f"Loading '{VOICE}' at speed length_scale={LENGTH_SCALE}...")
voice = PiperVoice.load(str(onnx))

syn = SynthesisConfig(length_scale=LENGTH_SCALE)

text = ("Hello. This is a slower, clearer voice. "
        "Notice how each word is pronounced carefully, "
        "so you can follow the pronunciation easily.")

print("Synthesizing and playing — listen now...")
parts, rate = [], 22050
for chunk in voice.synthesize(text, syn_config=syn):
    parts.append(chunk.audio_int16_array)
    rate = chunk.sample_rate

audio = np.concatenate(parts)
sd.play(audio, rate)
sd.wait()
print("Done. Too fast or too slow? Change LENGTH_SCALE at the top and re-run.")