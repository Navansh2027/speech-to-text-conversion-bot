# 🎙️ Voice Tutor — Offline AI Voice Assistant

A fully **offline, free** voice tutor that listens to your questions, thinks with a local AI brain, and answers out loud in a natural voice. It can also read and explain any text on your screen — web pages, documents, PDFs — by speaking it aloud.

No API keys. No subscriptions. No internet required (after one-time setup). Everything runs locally on your laptop.

---

## ✨ What it does

- **Ask by voice** → speak a question, get a spoken answer from a local AI.
- **Read aloud** → copy any text (web page, Word, PDF) and have it read to you.
- **Explain like a tutor** → copy any text and have the AI explain it simply, out loud.
- **Read PDFs** → point it at a PDF and have it read or explain the whole thing in chunks.
- **Natural voice** → uses a neural text-to-speech voice, not a robotic one.
- **Always on** → runs quietly in the background, triggered by global hotkeys.

---

## 🧠 How it works (architecture)

The bot is built from four parts working together:

| Part | Technology | Role |
|------|-----------|------|
| 👂 **Ears** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Converts your speech into text (speech-to-text) |
| 🧠 **Brain** | [Ollama](https://ollama.com) + `llama3.2:3b` | Thinks, explains, and answers (local LLM) |
| 🗣️ **Mouth** | [Piper TTS](https://github.com/OHF-Voice/piper1-gpl) | Converts text into a natural voice (text-to-speech) |
| 👁️ **Eyes** | Clipboard + PyMuPDF | Grabs text you copy, or reads PDF files |

**The full loop:**

```
You speak  →  Whisper (ears)  →  Ollama (brain)  →  Piper (mouth)  →  You hear the answer
You copy text  →  Ollama explains it  →  Piper reads it aloud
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

### 1. Install Python libraries

```powershell
pip install faster-whisper piper-tts pymupdf requests pyperclip keyboard sounddevice numpy
```

### 2. Install Ollama (the AI brain)

1. Download from [ollama.com/download](https://ollama.com/download) and install.
2. Pull the model:

```powershell
ollama pull llama3.2:3b
```

3. Verify it works:

```powershell
ollama run llama3.2:3b "say hello"
```

### 3. Download the Piper voice

```powershell
python -m piper.download_voices en_GB-alba-medium --download-dir piper_voices
```

> `en_GB-alba-medium` is a Scottish female voice. See [Voices](#-changing-the-voice) to use a different one.

---

## ▶️ Running the bot

Open **PowerShell as Administrator** (global hotkeys require admin), then:

```powershell
python voice_tutor.py
```

When you hear **"Voice tutor is ready"**, it's running. Leave it open and use the hotkeys from any app.

---

## ⌨️ Hotkeys

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+A` | **Ask** a question by voice → spoken answer |
| `Ctrl+Alt+G` | **Read** the copied text aloud, word-for-word |
| `Ctrl+Alt+E` | **Explain** the copied text aloud, like a tutor |
| `Ctrl+Alt+P` | Read & **explain a PDF** in chunks |
| `Ctrl+Alt+R` | **Read a PDF** raw, word-for-word (no AI) |
| `Ctrl+Alt+S` | **Stop** talking (instant) |
| `Ctrl+Alt+Q` | **Quit** the program |

### 📄 How to read a web page or document

Because browsers block programs from copying text automatically, **you copy it yourself** — it's reliable and works everywhere:

1. **Select** the text on the page
2. Press **`Ctrl+C`** to copy it
3. Press **`Ctrl+Alt+G`** (read) or **`Ctrl+Alt+E`** (explain)

### 🎤 How to ask a question by voice

1. Press **`Ctrl+Alt+A`**
2. Wait for the spoken **"Listening, ask your question"** and the `>>> SPEAK NOW <<<` prompt
3. Speak clearly (you have 7 seconds)
4. The bot transcribes, thinks, and answers aloud

---

## ⚙️ Configuration

All settings are at the top of `voice_tutor.py`:

```python
OLLAMA_MODEL = "llama3.2:3b"       # the AI brain model
WHISPER_SIZE = "small"             # speech recognition: tiny/base/small/medium
ASK_RECORD_SECONDS = 7             # how long it listens for a voice question
PDF_PATH = r"C:\Navansh\yourfile.pdf"  # PDF used by Ctrl+Alt+P and Ctrl+Alt+R

PIPER_VOICE = "en_GB-alba-medium"  # the voice
LENGTH_SCALE = 1.3                 # speaking speed: higher = slower & clearer
```

### 🐢 Adjusting speed

`LENGTH_SCALE` controls how fast the voice speaks:

- `1.0` = normal
- `1.2` = slightly slower, clearer
- `1.3` = slow and clear (default — good for pronunciation)
- `1.4`–`1.5` = very slow and careful

### 🎵 Changing the voice

Download any Piper voice, then set `PIPER_VOICE` to its name:

```powershell
python -m piper.download_voices en_US-lessac-high --download-dir piper_voices
```

Popular natural voices:

| Voice | Description |
|-------|-------------|
| `en_GB-alba-medium` | Scottish female (current) |
| `en_US-lessac-high` | Clearest American, very natural |
| `en_US-ryan-high` | Warm American male |
| `en_GB-cori-high` | Clear British female |
| `en_US-amy-medium` | American female |

> `high` quality voices sound the most natural but synthesize a little slower on CPU.

---

## 🚀 Auto-start on boot (optional)

To make the tutor launch automatically when you log in, with the admin rights its hotkeys need, use **Windows Task Scheduler**:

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

> Uses `pythonw.exe` so it runs silently with no console window.
> **To stop it:** Task Manager → find `pythonw.exe` → End task.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| **Hotkeys do nothing** | Run PowerShell **as Administrator** |
| **No sound / silent** | Check Windows output device isn't a disconnected Bluetooth headset; check volume |
| **"Brain error"** | Make sure Ollama is running (`ollama list` should work) |
| **Empty voice transcription** | Wait for the "Listening" prompt to finish *before* speaking |
| **"Nothing is copied"** | Press `Ctrl+C` yourself first, then the hotkey |
| **Piper "ModelProto does not have a graph"** | The voice file is corrupt — re-download with `--force-redownload` |
| **First response is slow** | Normal — models load into RAM on first use, then it's fast |

---

## 📁 Project files

```
speech-to-text-conversion-bot/
├── voice_tutor.py          # the main bot
├── speech_to_text_bot.py   # standalone speech-to-text (ears only)
├── piper_voices/           # downloaded voice models
├── transcripts.txt         # saved voice transcripts (from STT bot)
└── README.md               # this file
```

---

## ⚠️ Limitations (honest notes)

- The `llama3.2:3b` brain is a **small model** — great for explaining and summarizing, but not as deep as large cloud models on hard technical topics. For more depth, your machine can run a `7b`/`8b` model (slower but smarter).
- It runs **on CPU**, so there's a short pause before each spoken response while the audio is generated. Normal and tolerable.
- **Whole-book reading** works via chunking but is slow for very large documents.
- Voice recognition works best with a **clear mic in a quiet room**.

---

## 🔒 Privacy

Everything runs **locally on your machine**. Your voice, the text you copy, and the AI's responses never leave your computer. No internet connection is used after the one-time model downloads.

---

## 📜 Credits

Built with these open-source projects:

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — speech recognition
- [Ollama](https://ollama.com) + [Llama 3.2](https://ai.meta.com/llama/) — local language model
- [Piper TTS](https://github.com/OHF-Voice/piper1-gpl) — neural text-to-speech
- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF text extraction

---

*A free, private, offline voice tutor — built piece by piece and debugged into a working whole.*
