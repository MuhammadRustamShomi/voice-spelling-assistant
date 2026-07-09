# 🎤 Voice Spelling Assistant

A desktop AI assistant built with Python. Press **F8** (or click **Listen**), say a sentence like *"Spell environment"*, and the app transcribes your voice, asks **Google Gemini** for the correct spelling, and displays it letter by letter — with optional voice output.

**Pipeline:** `Microphone → SpeechRecognition → Gemini API → GUI`

> ⚠️ **Ethical use:** This tool only *displays* suggestions on your own screen. It does not type into other applications or automate any game — doing so would violate most games' Terms of Service. Use it as a study aid, accessibility helper, or portfolio project.

## Features

- 🎙️ Push-to-talk voice input (button or global **F8** hotkey)
- 🤖 Google Gemini (`gemini-2.5-flash`) via the free AI Studio tier
- 🖥️ Modern dark-mode GUI with CustomTkinter
- 🔤 Letter-by-letter display (`E · N · V · I · R · O · N · M · E · N · T`)
- 🔊 Optional offline text-to-speech that spells the word aloud
- 📜 Session history panel
- 📋 One-click copy to clipboard
- 🧵 Fully threaded — the UI never freezes while recording or calling the API

## Setup

### 1. Clone and install

```bash
git clone <your-repo-url>
cd voice-spelling-assistant
pip install -r requirements.txt
```

**If PyAudio fails on Windows:**

```bash
pip install pipwin
pipwin install pyaudio
```

On Linux you may need: `sudo apt install portaudio19-dev python3-pyaudio`

### 2. Add your API key

1. Get a free key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Copy the template and paste your key:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

3. Edit `.env`:

```
GEMINI_API_KEY=your_real_key_here
```

### 3. Run

```bash
python app.py
```

Press **Listen** (or **F8**), then say: *"Spell environment"* → the app shows **Environment**.

## How It Works (for students)

| Step | Code | What happens |
|------|------|--------------|
| 1. Record | `sr.Microphone()` + `recognizer.listen()` | Captures ~8s of audio after adjusting for room noise |
| 2. Transcribe | `recognizer.recognize_google(audio)` | Free Google Web Speech API turns audio into text |
| 3. Reason | `ask_gemini(client, heard)` | A strict prompt makes Gemini return *only* the word |
| 4. Display | `self.after(0, ...)` | Result is pushed back to the Tkinter main thread |

Two teaching points worth studying in `app.py`:

1. **Threading** — microphone capture and API calls are slow (1–3 s). They run in a `threading.Thread` so the window stays responsive, and all UI updates go through `self.after(0, fn)` because Tkinter is not thread-safe.
2. **Prompt constraints** — the prompt forbids explanations, punctuation, and markdown, so the response needs zero parsing. Constraining output format is one of the most useful prompt-engineering habits.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `No GEMINI_API_KEY found` | You skipped step 2 — create `.env` from `.env.example` |
| "Couldn't understand that" | Speak closer to the mic; reduce background noise |
| F8 hotkey doesn't work | The `keyboard` library may need admin rights — the Listen button always works |
| PyAudio install error | Use the `pipwin` method above (Windows) |

## Ideas to Extend

- Swap Google Web Speech for **offline Whisper** (`faster-whisper`)
- Add **Urdu support** (`recognize_google(audio, language="ur-PK")`)
- Show a **confidence score** from the recognizer
- Package as a Windows `.exe` with **PyInstaller**: `pyinstaller --onefile --windowed app.py`

## License

MIT — free to use for learning and teaching.
