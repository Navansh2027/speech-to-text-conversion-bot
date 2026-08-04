# 🎙️ Voice Tutor + English Coach — Offline AI Voice Assistant

A fully **offline, free** voice assistant with two sides. As a **tutor**, it listens to your questions, thinks with a local AI brain, and answers out loud in a natural voice — and it will read or explain any text you copy, plus whole PDFs, chunk by chunk. As an **English coach**, it becomes a spoken practice partner for beginners: it greets you, listens until you stop talking, gently corrects your grammar, and keeps the conversation going.

No API keys. No subscriptions. No internet required (after one-time setup). Everything runs locally on your laptop, on the CPU.

---

## ✨ What it does

**Tutor mode**

- **Ask by voice** → speak a question for 7 seconds, get a spoken answer from a local AI.
- **Read aloud** → copy any text (web page, Word, PDF) and have it read to you word-for-word.
- **Explain like a tutor** → copy any text and have the AI explain it simply, out loud.
- **Read PDFs** → point it at a PDF and have it either explain it section by section, or read it raw with no AI in the loop.

**English coach mode** (`Ctrl+Alt+T`)

- **A real back-and-forth conversation.** The coach speaks first, then listens. You just talk — it detects when you stop and takes its turn automatically. No button to hold.
- **Gentle grammar correction.** The system prompt asks it to react like a friend first, then correct every mistake warmly, then ask one simple follow-up question.
- **It remembers.** The last 12 turns of the conversation are fed back into every prompt, so it can refer to what you told it earlier.
- **Slower speech for learners.** The coach uses its own Piper speed setting (`COACH_LENGTH_SCALE = 1.6`), slower than the tutor's `1.3`.
- **Tutor hotkeys are suspended** while a session is running, so nothing interrupts your practice.

**Both**

- **Natural voice** → a neural text-to-speech voice, not a robotic one.
- **Always on** → runs quietly in the background, triggered by global hotkeys from any app.

---

## 🧠 Architecture

Four parts working together:

| Part | Technology | Role |
|------|-----------|------|
| 👂 **Ears** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`small`, CPU, int8) | Converts your speech into text |
| 🧠 **Brain** | [Ollama](https://ollama.com) + `llama3.2:3b` | Thinks, explains, teaches, chats (local LLM over HTTP) |
| 🗣️ **Mouth** | [Piper TTS](https://github.com/OHF-Voice/piper1-gpl) | Converts text into a natural voice |
| 👁️ **Eyes** | Clipboard (`pyperclip`) + PyMuPDF | Grabs text you copy, or reads PDF files |

Two different system prompts sit on top of the same brain: `TUTOR_SYSTEM` (clear, plain, read-aloud friendly) and `COACH_SYSTEM` (warm beginner-level conversation partner that corrects mistakes).

### Tutor flow — one-shot, fire and forget

```
Ctrl+Alt+A  ── mic, 7 s fixed ──► whisper ──► Ollama (TUTOR_SYSTEM) ──► Piper ──► speakers

Ctrl+C, then
Ctrl+Alt+G  ── clipboard ──► chunk @ 600 chars ─────────────────────► Piper ──► speakers
Ctrl+Alt+E  ── clipboard ──► chunk @ 3000 chars ──► Ollama ─────────► Piper ──► speakers

Ctrl+Alt+P  ── PyMuPDF ──► chunk @ 3000 chars ──► Ollama ───────────► Piper ──► speakers
Ctrl+Alt+R  ── PyMuPDF ──► chunk @ 600 chars ───────────────────────► Piper ──► speakers

Ctrl+Alt+S  ── sets stop_flag, kills playback at the next chunk boundary
```

Each mode holds a `busy` lock for its whole run, so two modes can never overlap. Press a hotkey while one is running and you get `[busy] finishing the current task, please wait...`. Hotkeys are also debounced for 3 seconds so a held key doesn't fire twice.

### Coach flow — turn-taking loop

```
Ctrl+Alt+T
    │
    ▼
COACH_FIRST_MESSAGE ──► Piper @ length_scale 1.6 ──► speakers
    │
    ▼
┌─► listen_until_silence()          mic in 0.1 s blocks, RMS volume per block
│       │                           stops after 1.5 s of silence once you've spoken
│       │                           hard cap at 30 s; first 0.8 s can't trigger a stop
│       ▼
│   faster-whisper ──► your text          (empty? → "Sorry, I did not hear you.")
│       │
│       ▼
│   last 12 turns + your text ──► Ollama (COACH_SYSTEM) ──► reply
│       │
│       ▼
│   Piper @ 1.6 ──► speakers
│       │
└───────┘  repeats until Ctrl+Alt+S
```

Every component runs **locally on the CPU** — nothing is sent to the cloud.

---

## 💻 Requirements

- **OS:** Windows 11 (tested on 25H2)
- **RAM:** 16 GB recommended (8 GB minimum)
- **CPU:** Modern multi-core (tested on Intel i7-1165G7)
- **Disk:** ~5 GB free for models
- **Python:** 3.10 or newer
- **Microphone & speakers/headphones**

> No GPU is required — everything runs on the CPU.

---

## 📦 Installation

### 1. Create and activate a virtual environment

The auto-start scripts below expect `venv\Scripts\pythonw.exe` to exist, so do this even if you normally install globally.

```powershell
cd C:\Navansh\speech-to-text-conversion-bot
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> If PowerShell blocks the activate script, run
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that window first.

### 2. Install Python libraries

```powershell
pip install -r requirements.txt
```

That covers `voice_tutor.py`, `english_coach.py`, `clip_test.py` and `piper_test.py`.

Two extras are **not** in `requirements.txt`:

| Extra | Needed for | Install |
|-------|-----------|---------|
| `pyttsx3` | `tts_test.py`, `tts_thread_test.py` (the old TTS diagnostics) | `pip install pyttsx3` |
| `vosk` | `speech_to_text_bot.py` only when `ENGINE = "vosk"` or you use live mode | `pip install vosk` |

Package names vs. import names, where they differ:

| pip package | `import` |
|-------------|----------|
| `pymupdf` | `fitz` |
| `piper-tts` | `piper` |
| `faster-whisper` | `faster_whisper` |

### 3. Install Ollama (the AI brain)

1. Download from [ollama.com/download](https://ollama.com/download) and install.
2. Pull the model:

```powershell
ollama pull llama3.2:3b
```

3. Verify it works:

```powershell
ollama run llama3.2:3b "say hello"
```

Ollama must be running whenever the tutor runs — the code POSTs to `http://localhost:11434/api/generate`.

### 4. Download the Piper voice

```powershell
python -m piper.download_voices en_GB-alba-medium --download-dir piper_voices
```

> `en_GB-alba-medium` is a Scottish female voice. See [Changing the voice](#-changing-the-voice) to use a different one.
> You can skip this step: `load_piper()` downloads the voice automatically on first run if `piper_voices/<voice>.onnx` is missing.

### A note on unpinned versions

`requirements.txt` pins nothing. That's fine for `numpy` and `requests`, but **`piper-tts` has been changing its API between releases.** This code targets these call signatures:

```python
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice

voice = PiperVoice.load(str(onnx_path))
syn   = SynthesisConfig(length_scale=1.3)
for chunk in voice.synthesize(text, syn_config=syn):
    chunk.audio_int16_array, chunk.sample_rate
```

If a future Piper release renames or reshapes any of those, the tutor will fail at startup with an `ImportError` or a `[tts error]`. If that happens, pin the version that worked for you in `requirements.txt` rather than chasing the new API.

---

## ▶️ Running

Open **PowerShell as Administrator** (global hotkeys require admin), activate the venv, then:

```powershell
python voice_tutor.py
```

Startup does a lot up front: it pings Ollama, loads the Piper voice, loads Whisper, and says **"Voice tutor is ready."** That first load takes a while. Once you hear it, leave the window open and use the hotkeys from any app.

Other entry points:

```powershell
python speech_to_text_bot.py   # dictation only — see below
python english_coach.py        # standalone coach, superseded by voice_tutor.py
```

Don't run `voice_tutor.py` and `speech_to_text_bot.py` at the same time — they both register `Ctrl+Alt+R`.

---

## ⌨️ Hotkeys

`voice_tutor.py`:

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+A` | **Ask** a question by voice (records 7 s) → spoken answer |
| `Ctrl+Alt+G` | **Read** the copied text aloud, word-for-word |
| `Ctrl+Alt+E` | **Explain** the copied text aloud, like a tutor |
| `Ctrl+Alt+P` | Read & **explain a PDF** in sections |
| `Ctrl+Alt+R` | **Read a PDF** raw, word-for-word (no AI) |
| `Ctrl+Alt+T` | **Start an English practice session** (talk & get corrected) |
| `Ctrl+Alt+S` | **Stop** talking / stop reading / **end the practice session** |
| `Ctrl+Alt+Q` | **Quit** the program |

> **While an English practice session is active, every tutor hotkey is suspended.**
> A, G, E, P and R all check `session_active` first and just print
> `[info] English practice is running. Press Ctrl+Alt+S to end it first.`
> Press `Ctrl+Alt+S` to end the session before using them.

`Ctrl+Alt+S` is deliberately the one hotkey that isn't debounced, so it always responds instantly. Everything else ignores repeat presses within 3 seconds.

---

## 📄 Reading a page or PDF

### Web pages, Word, anything on screen

Browsers and most apps ignore a synthetic `Ctrl+C` sent by another program — that was verified with `clip_test.py` during development, which is exactly why the copy step is manual. It's reliable and works everywhere:

1. **Select** the text on the page
2. Press **`Ctrl+C`** yourself
3. Press **`Ctrl+Alt+G`** (read it) or **`Ctrl+Alt+E`** (explain it)

If nothing is on the clipboard the bot says *"Nothing is copied. Select text, press Control C, then try again."*

`Ctrl+Alt+G` splits at 600 characters per chunk (`RAW_CHUNK_SIZE`) and speaks each one. `Ctrl+Alt+E` splits at 3000 characters (`CHUNK_SIZE`) and sends each chunk to the LLM before speaking it.

### PDFs

There is **no file picker.** The PDF is a hard-coded constant:

```python
PDF_PATH = r"C:\Navansh\yourfile.pdf"
```

Edit that line in `voice_tutor.py` to point at your file, restart, then press `Ctrl+Alt+P` (explained section by section — it announces how many sections there are first) or `Ctrl+Alt+R` (raw, word-for-word, no LLM). If the path doesn't exist it says *"PDF file not found. Set the PDF path in the script."*

### Asking a question by voice

1. Press **`Ctrl+Alt+A`**
2. Wait for the spoken **"Listening. Ask your question."** and the `>>> SPEAK NOW <<<` prompt
3. Speak clearly — you have exactly 7 seconds, it does not wait for you to finish
4. It transcribes, thinks, and answers aloud

---

## 🗣️ English practice mode

Press **`Ctrl+Alt+T`**. That's the whole setup.

1. The coach greets you out loud: *"Hey there! I am so happy to talk with you today. Do not worry about mistakes at all, just relax and enjoy. So tell me, how are you feeling today?"*
2. The console prints `>>> YOUR TURN — speak now <<<`.
3. **Just talk.** There's nothing to press. It records in 0.1-second blocks and watches the volume. When you've been quiet for 1.5 seconds, it stops listening on its own.
4. It transcribes what you said, prints `[you said] ...`, and sends it to the LLM along with the last 12 turns of the conversation.
5. The coach reacts, corrects any grammar mistake warmly, and asks one follow-up question — then speaks it, slower than the tutor voice.
6. Straight back to step 2. This repeats until you press **`Ctrl+Alt+S`**.

If it hears nothing at all, it says *"Sorry, I did not hear you. Please say it again."* and listens again rather than ending the session.

### The honest caveat

From `english_coach.py`'s own docstring:

> Whisper sometimes auto-corrects beginner speech, so not every spoken mistake is caught.

This is real and worth understanding. Whisper is a language model as well as an acoustic one — if you say *"I go to market yesterday"*, it may well transcribe *"I went to the market yesterday"*, and the coach will never see the mistake because it only ever sees the transcript. So the correction side is best-effort, not a grammar checker. What it does reliably give you is **speaking practice and conversational confidence**, which for a beginner is most of the value.

Setting `WHISPER_SIZE = "medium"` catches somewhat more of what you actually said, at the cost of noticeably slower transcription on CPU.

---

## ⚙️ Configuration

All of these are constants at the top of `voice_tutor.py` unless noted.

| Setting | Default | What it does / when to change it |
|---------|---------|----------------------------------|
| `OLLAMA_MODEL` | `"llama3.2:3b"` | The local LLM. A `7b`/`8b` model is smarter but noticeably slower on CPU. Whatever you pick must be `ollama pull`ed first. |
| `OLLAMA_URL` | `http://localhost:11434/api/generate` | Change only if Ollama runs on another port or another machine. |
| `WHISPER_SIZE` | `"small"` | `tiny`/`base`/`small`/`medium`. Raise it if transcription keeps mishearing you; lower it if the pause before each answer is too long. |
| `ASK_RECORD_SECONDS` | `7` | Fixed recording length for `Ctrl+Alt+A`. It does **not** stop early when you finish, and it cuts you off at 7 s. Raise it if your questions are long; lower it if you're tired of waiting through silence. |
| `PDF_PATH` | `C:\Navansh\yourfile.pdf` | The one PDF used by `Ctrl+Alt+P` and `Ctrl+Alt+R`. Must be edited by hand — there is no file picker. |
| `CHUNK_SIZE` | `3000` | Characters per chunk sent to the LLM (`Ctrl+Alt+E`, `Ctrl+Alt+P`). Lower it if the model rambles or times out on dense text; raise it for fewer, longer explanations with better context. |
| `RAW_CHUNK_SIZE` | `600` | Characters per chunk for word-for-word reading (`Ctrl+Alt+G`, `Ctrl+Alt+R`). Smaller chunks mean `Ctrl+Alt+S` stops sooner, since stopping only takes effect at a chunk boundary — but also more gaps between chunks. |
| `PIPER_VOICE` | `"en_GB-alba-medium"` | The TTS voice. See [Changing the voice](#-changing-the-voice). |
| `PIPER_DIR` | `Path("piper_voices")` | Where `.onnx` voice files live. Created automatically. |
| `LENGTH_SCALE` | `1.3` | **Tutor** speaking speed. Higher = slower. `1.0` normal, `1.2` slightly slower, `1.3` slow and clear, `1.4`–`1.5` very careful. |
| `COACH_LENGTH_SCALE` | `1.6` | **Coach** speaking speed — deliberately slower than the tutor so a beginner can follow. Lower it toward `1.3` once the learner is comfortable; it's the single biggest lever on how patient the coach feels. |
| `SAMPLE_RATE` | `16000` | Microphone sample rate. Whisper expects 16 kHz — don't change this without a reason. |
| `DEBOUNCE_SECONDS` | `3.0` | How long a hotkey ignores repeat presses. Raise it if a held key double-fires; lower it if you want to re-trigger quickly. `Ctrl+Alt+S` is exempt. |
| `TUTOR_SYSTEM` | *(prompt)* | The tutor's personality. Edit for a different explanation style. |
| `COACH_SYSTEM` | *(prompt)* | The coach's personality, correction style and reply-length rules. This is where you'd make it stricter, gentler, or aimed at a higher level. |
| `COACH_FIRST_MESSAGE` | *(text)* | The exact greeting spoken when a session starts. Not generated — change the text to change the opening. |

### Silence detection (inside `listen_until_silence()`)

These four are **local variables inside the function**, not top-level constants, so you have to scroll to `listen_until_silence()` in `voice_tutor.py` to edit them. They control the entire feel of coach mode.

| Variable | Default | When to change it |
|----------|---------|-------------------|
| `silence_threshold` | `0.015` | Per-block RMS volume below which audio counts as silence. **This is the first thing that breaks in a noisy room** — a fan, traffic, or a hissy mic keeps the level above `0.015` forever, so it never decides you've stopped and just runs to the 30 s cap every turn. Raise it (try `0.02`–`0.04`) until it stops overshooting. If instead it cuts you off mid-sentence during quiet pauses, or your mic is very quiet, lower it (`0.008`–`0.012`). |
| `silence_needed` | `1.5` | Seconds of continuous silence before your turn ends. Raise to `2.0`–`2.5` for a beginner who pauses to think mid-sentence; lower to `1.0` for snappier back-and-forth once you're fluent. |
| `max_seconds` | `30` | Hard cap on one turn, so it can never listen forever. Raise if you want to tell longer stories; note that with a badly tuned `silence_threshold` this becomes the *normal* turn length, not a safety net. |
| `min_seconds` | `0.8` | Silence isn't counted at all during the first 0.8 s, which stops it from ending your turn before you've drawn breath. Raise slightly if it clips you the moment you start. |

The same four values exist in `english_coach.py`'s `listen()`, with the same defaults.

### 🎵 Changing the voice

Download any Piper voice, then set `PIPER_VOICE` to its name:

```powershell
python -m piper.download_voices en_US-lessac-high --download-dir piper_voices
```

| Voice | Description |
|-------|-------------|
| `en_GB-alba-medium` | Scottish female (default) |
| `en_US-lessac-high` | Clearest American, very natural |
| `en_US-ryan-high` | Warm American male |
| `en_GB-cori-high` | Clear British female |
| `en_US-amy-medium` | American female |

> `high` quality voices sound the most natural but synthesize a little slower on CPU.
> Try a voice before committing to it with `python piper_test.py`.

---

## 🎤 Dictation bot (`speech_to_text_bot.py`)

A separate, older script that does one thing: turn your voice into text. It doesn't use Ollama or Piper at all. Run it on its own:

```powershell
python speech_to_text_bot.py
```

On startup it lists your input devices and runs a 2-second mic self-test, reporting `OK` or `TOO LOW — check mic / Windows permissions`. That test alone makes it worth keeping around when the main tutor can't hear you.

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+R` | Record `RECORD_SECONDS` (default 6 s), transcribe, print + save + copy to clipboard |
| `Ctrl+Alt+L` | Live streaming transcription — **Vosk only**; say *"stop listening"* to end |
| `Ctrl+Alt+F` | Transcribe the existing audio file at `AUDIO_FILE` — **Whisper only** |
| `Ctrl+Alt+Q` | Quit |

### The `ENGINE` switch

```python
ENGINE = "whisper"   # or "vosk"
```

| Engine | Strengths | Notes |
|--------|-----------|-------|
| `"whisper"` | High accuracy, real punctuation. Recommended. | Downloads its model automatically on first use. `Ctrl+Alt+L` is unavailable — it prints `[info] live streaming uses Vosk.` |
| `"vosk"` | Lighter, faster, streams live word by word | Requires a manually downloaded model. `Ctrl+Alt+F` prints `[info] file transcription works best with ENGINE='whisper'.` |

For Vosk, `pip install vosk`, then download and unzip a model from **<https://alphacephei.com/vosk/models>** (e.g. `vosk-model-small-en-us-0.15`) and point `VOSK_MODEL_PATH` at the unzipped folder — it defaults to `C:\vosk\vosk-model-small-en-us-0.15`. If the folder isn't there it tells you and does nothing.

Every transcript is appended to **`transcripts.txt`** in the project folder, timestamped:

```
[2026-06-30 08:37:48] Hello, what's up? What's up?
```

It's also copied to the clipboard when `COPY_TO_CLIPBOARD = True` (the default), so you can paste straight into whatever you were writing.

---

## 🚀 Auto-start on boot (optional)

Two routes. Both need the venv to exist at `venv\Scripts\pythonw.exe` — `pythonw.exe` runs Python with **no console window**, so the tutor sits silently in the background.

### Route 1 — `start_voice_tutor.bat` (simpler)

A one-line launcher is already in the repo. Open it and check **the two paths at the top**, which are hard-coded to this machine:

```bat
set PROJECT_DIR=C:\Navansh\speech-to-text-conversion-bot
set VENV_PYTHON=C:\Navansh\speech-to-text-conversion-bot\venv\Scripts\pythonw.exe
```

Edit both to match your folder layout. Then either double-click it, or drop a shortcut to it in your Startup folder — press `Win+R` and enter `shell:startup`, then paste a shortcut there.

> Launching from the Startup folder does **not** give it administrator rights, and global hotkeys need admin. If the hotkeys don't respond, use Route 2 instead.

### Route 2 — Task Scheduler (runs with admin rights)

1. Open **Task Scheduler** → **Create Task...**
2. **General tab:** name it `Voice Tutor`, check **"Run with highest privileges"**
3. **Triggers tab:** New → **"At log on"**
4. **Actions tab:** New → Start a program:
   - **Program:** `C:\Navansh\speech-to-text-conversion-bot\venv\Scripts\pythonw.exe`
   - **Arguments:** `voice_tutor.py`
   - **Start in:** `C:\Navansh\speech-to-text-conversion-bot`
5. **Conditions tab:** uncheck "Start only on AC power"
6. Click **OK**

To test without rebooting: right-click the task → **Run**.

> **To stop it either way:** Task Manager → find `pythonw.exe` → End task.
> With no console window there's no output to read, so debug with a normal
> `python voice_tutor.py` run first and only automate it once it works.

---

## 🧪 Diagnostic scripts

These four are leftovers from building and debugging the bot, not part of it. Nothing imports them. They're kept because each one answers a specific "why isn't this working?" question.

| Script | What it checks | Reach for it when |
|--------|----------------|-------------------|
| `clip_test.py` | Three clipboard tests: can `pyperclip` read the clipboard at all; does a **manual** `Ctrl+C` land; does a **simulated** `Ctrl+C` sent by the script land. | `Ctrl+Alt+G`/`E` keeps saying "Nothing is copied". Test 3 is the one that proved automatic copying can't be relied on, which is why the copy step is manual. |
| `piper_test.py` | Downloads a voice if missing, loads it, synthesizes a sentence and plays it. Has its own `VOICE` and `LENGTH_SCALE` at the top. | You want to audition a voice or find your preferred speaking speed without restarting the whole tutor. Also the fastest way to confirm Piper + audio output work at all. |
| `tts_test.py` | Whether **pyttsx3** (the Windows SAPI engine) makes any sound and which system voices exist. | Historical — the project used pyttsx3 before switching to Piper. **Needs `pip install pyttsx3`, which is not in `requirements.txt`.** |
| `tts_thread_test.py` | Three ways of driving pyttsx3: a worker thread with a fresh engine per utterance, direct on the main thread, and a worker thread reusing one engine. Prints which ones you actually heard. | Historical — this is the script that diagnosed pyttsx3 going silent from a background thread, the failure that led to Piper. **Also needs `pyttsx3`.** |

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| **Hotkeys do nothing** | Run PowerShell **as Administrator**. The `keyboard` library needs it for global hotkeys. |
| **No sound / silent** | Check the Windows output device isn't a disconnected Bluetooth headset; check volume. Confirm with `python piper_test.py`. |
| **"Brain error"** | Ollama isn't running or the model isn't pulled. `ollama list` should work and show `llama3.2:3b`. |
| **Empty voice transcription** | Wait for the spoken "Listening" prompt to *finish* before speaking — `Ctrl+Alt+A`'s 7-second window starts immediately after it. |
| **"Nothing is copied"** | Press `Ctrl+C` yourself first, then the hotkey. Run `clip_test.py` if it still fails. |
| **Piper "ModelProto does not have a graph"** | The `.onnx` voice file is corrupt — re-download with `--force-redownload`. |
| **First response is slow** | Normal — Whisper and Piper load into RAM on first use. |
| **`ImportError` from `piper`** | A newer `piper-tts` changed its API. See [A note on unpinned versions](#a-note-on-unpinned-versions). |
| **A tutor hotkey prints `[info] English practice is running`** | A coach session is active. Press `Ctrl+Alt+S` to end it, then retry. |
| **`[busy] finishing the current task`** | Another mode is still running. Press `Ctrl+Alt+S`, or wait for it to reach the next chunk boundary. |
| 🗣️ **Coach cuts me off mid-sentence** | Raise `silence_needed` to `2.0`–`2.5`, and/or lower `silence_threshold` toward `0.008` if your voice is quiet, in `listen_until_silence()`. |
| 🗣️ **Coach never stops listening** (always runs the full 30 s) | Background noise is holding the volume above `silence_threshold`. Raise it to `0.02`–`0.04`, move somewhere quieter, or use a headset mic. |
| 🗣️ **Coach hears nothing** ("Sorry, I did not hear you" every turn) | Wrong input device, or mic level too low. Run `python speech_to_text_bot.py` — its startup mic test lists your input devices and reports whether the level is usable. Then check Windows Settings → Privacy → Microphone. |
| 🗣️ **Coach doesn't correct my mistakes** | Partly expected — see [The honest caveat](#the-honest-caveat). Try `WHISPER_SIZE = "medium"`. |

---

## ⚠️ Limitations (honest notes)

- **Nothing is streamed.** Before you hear a single word, the LLM has to finish generating its entire reply (`"stream": False`) *and* Piper has to synthesize the whole thing into one audio array. That's the latency you feel on every response — it's not a slow start, it's a hard wait for two full pipeline stages. It's most obvious in coach mode, where it sits between every turn of the conversation.
- The `llama3.2:3b` brain is a **small model** — great for explaining and summarizing, but not as deep as large cloud models on hard technical topics. For more depth, your machine can run a `7b`/`8b` model (slower but smarter).
- It runs **on CPU**, so first-use model loading takes a while and each response has a pause before it.
- **Whole-book reading** works via chunking but is slow for very large documents.
- **Stopping isn't instant mid-chunk.** `Ctrl+Alt+S` cuts audio playback immediately, but a mode in progress only checks the flag between chunks.
- Voice recognition works best with a **clear mic in a quiet room**.
- **The coach can't hear what Whisper fixed.** See [The honest caveat](#the-honest-caveat).
- **The PDF path is hard-coded**, and only one PDF is configured at a time.
- **Windows only, in practice** — the `keyboard` library, admin-elevated hotkeys, `pythonw.exe` and the `.bat` launcher all assume Windows.

---

## 📁 Project files

```
speech-to-text-conversion-bot/
├── voice_tutor.py           # THE main program — tutor + English coach, all hotkeys
├── english_coach.py         # standalone coach; SUPERSEDED by voice_tutor.py (Ctrl+Alt+T)
├── speech_to_text_bot.py    # standalone dictation bot (ears only, no LLM, no TTS)
│
├── clip_test.py             # diagnostic: can we read/write the clipboard, manually and simulated
├── piper_test.py            # diagnostic: audition a Piper voice and a speaking speed
├── tts_test.py              # diagnostic (historical): does pyttsx3 make any sound      [needs pyttsx3]
├── tts_thread_test.py       # diagnostic (historical): pyttsx3 from a worker thread     [needs pyttsx3]
│
├── requirements.txt         # pip dependencies for the main scripts (unpinned)
├── start_voice_tutor.bat    # silent launcher: venv pythonw.exe + voice_tutor.py
├── .gitignore               # ignore rules (venv, __pycache__, piper_voices, transcripts)
├── LICENSE                  # MIT
├── README.md                # this file
│
├── piper_voices/            # downloaded .onnx voice models (ignored — you download these)
├── venv/                    # virtual environment (ignored)
└── transcripts.txt          # timestamped output from speech_to_text_bot.py (ignored)
```

The four `*_test.py` files are **diagnostics from earlier debugging**, not tests in the automated sense — there is no test suite, and nothing imports them. Run them by hand when something specific is broken.

`english_coach.py` is the **standalone first version of coach mode**. Everything it does is now inside `voice_tutor.py` behind `Ctrl+Alt+T`, with two improvements: the tutor's copy speaks a little slower (`1.6` vs `1.4`) and `Ctrl+Alt+S` ends a session without quitting the program, whereas the standalone only exits via `Ctrl+Alt+Q`. It's kept for reference and because it starts faster when the coach is all you want.

---

## 🔒 Privacy

Everything runs **locally on your machine**. Your voice, the text you copy, your PDFs, your practice conversations, and the AI's responses never leave your computer. No API keys exist because no API is called — the only network traffic is `localhost` to Ollama. After the one-time model downloads (Whisper, Piper voice, Ollama model) you can run the whole thing with the network off.

The one thing written to disk is `transcripts.txt`, and only by `speech_to_text_bot.py`. Coach conversations live in memory only and are cleared when a session starts.

---

## 📜 License

This project is released under the **MIT License** — see [LICENSE](LICENSE).

### A note on dependency licenses

The MIT license covers *this* code. Two dependencies are copyleft:

| Dependency | License |
|-----------|---------|
| **PyMuPDF** | AGPL-3.0 (a commercial license is also available from Artifex) |
| **piper1-gpl** (`piper-tts`) | GPLv3 |

For how this project is distributed — **source only, with users installing their own dependencies via `pip`** — this is fine. You're shipping MIT-licensed source that happens to `import` copyleft libraries the user obtains themselves.

It would need real thought before **bundling** — a PyInstaller executable, a Docker image, or anything else that redistributes those libraries alongside this code. In that case the combined work would likely have to be distributed under AGPL/GPL terms, which for the AGPL includes obligations around network-served use. If you plan to package this into a binary or sell it, check the licenses properly first.

---

## 🙏 Credits

Built with these open-source projects:

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — speech recognition
- [Ollama](https://ollama.com) + [Llama 3.2](https://ai.meta.com/llama/) — local language model
- [Piper TTS](https://github.com/OHF-Voice/piper1-gpl) — neural text-to-speech
- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF text extraction
- [Vosk](https://alphacephei.com/vosk/) — optional streaming speech recognition
- [sounddevice](https://python-sounddevice.readthedocs.io/), [keyboard](https://github.com/boppreh/keyboard), [pyperclip](https://github.com/asweigart/pyperclip) — audio, hotkeys, clipboard

---

*A free, private, offline voice tutor and English coach — built piece by piece and debugged into a working whole.*
