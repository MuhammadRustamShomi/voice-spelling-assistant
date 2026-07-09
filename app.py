"""
Voice Spelling Assistant
========================
A desktop AI assistant that listens to a spoken sentence like
"Spell environment", asks Google Gemini for the correct spelling,
and displays it on screen (letter by letter, with optional voice).

Pipeline:  Microphone -> SpeechRecognition -> Gemini API -> GUI display

NOTE FOR STUDENTS:
This tool only *displays* the suggestion. It never types into other
apps or automates gameplay — automating a game would violate most
games' Terms of Service. Use it as a study/accessibility aid.

Author: Muhammad Rustam (AIBYTEC) — teaching demo project
"""

from __future__ import annotations

import os
import threading

import customtkinter as ctk
import speech_recognition as sr
from dotenv import load_dotenv
from google import genai

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

load_dotenv()  # reads .env from the project folder

GEMINI_MODEL = "gemini-2.5-flash"  # fast + free tier friendly
HOTKEY = "F8"                      # push-to-talk key (optional feature)

# The prompt is intentionally strict: we want ONE word back, nothing else.
# Teaching point: constraining the output format makes parsing trivial.
SPELLING_PROMPT = """You are a spelling assistant.

The user heard a sentence from a spelling practice game and repeated it.
Identify the word they were asked to spell and return it correctly spelled.

Rules:
- Return ONLY the word itself.
- No explanation, no punctuation, no markdown, no quotes.

Sentence heard: "{sentence}"
"""


# ---------------------------------------------------------------------------
# AI layer — one small function so it is easy to test / swap models
# ---------------------------------------------------------------------------

def ask_gemini(client: genai.Client, heard_text: str) -> str:
    """Send the recognized sentence to Gemini and return the spelled word."""
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=SPELLING_PROMPT.format(sentence=heard_text),
    )
    # .strip() protects us if the model adds stray whitespace/newlines
    return (response.text or "").strip()


# ---------------------------------------------------------------------------
# Main application window
# ---------------------------------------------------------------------------

class VoiceSpellingApp(ctk.CTk):
    """CustomTkinter window that wires together mic, AI, and display."""

    def __init__(self) -> None:
        super().__init__()

        self.title("🎤 Voice Spelling Assistant")
        self.geometry("560x600")
        ctk.set_appearance_mode("dark")

        # --- state -------------------------------------------------------
        self.recognizer = sr.Recognizer()
        self.client: genai.Client | None = None
        self.busy = False              # prevents overlapping recordings
        self.tts_enabled = ctk.BooleanVar(value=False)

        # --- build the UI --------------------------------------------------
        self._build_ui()

        # --- connect to Gemini (fail gracefully, don't crash the window) --
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            self._set_status(
                "⚠️  No GEMINI_API_KEY found. Copy .env.example to .env "
                "and add your key.", "orange"
            )
        else:
            try:
                self.client = genai.Client(api_key=api_key)
                self._set_status("Ready. Press Listen or F8 and say: "
                                 "\"Spell environment\"", "gray70")
            except Exception as exc:  # bad key, network down, etc.
                self._set_status(f"⚠️  Could not connect to Gemini: {exc}",
                                 "orange")

        # --- optional global hotkey ----------------------------------------
        # The `keyboard` library needs admin rights on some systems,
        # so we treat it as a nice-to-have and never crash without it.
        try:
            import keyboard  # imported here so the app runs even if missing
            keyboard.add_hotkey(HOTKEY.lower(), self.start_listening)
        except Exception:
            pass  # button still works — hotkey is just a convenience

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Create all widgets. Kept in one method for easy reading."""

        # Status line (top)
        self.status_label = ctk.CTkLabel(
            self, text="Starting…", text_color="gray70", wraplength=520
        )
        self.status_label.pack(pady=(16, 4))

        # Big word display (the answer)
        self.word_label = ctk.CTkLabel(
            self, text="—", font=ctk.CTkFont(size=44, weight="bold")
        )
        self.word_label.pack(pady=(8, 0))

        # Letter-by-letter view, e.g. E · N · V · I · R · O · N …
        self.letters_label = ctk.CTkLabel(
            self, text="", font=ctk.CTkFont(size=20),
            text_color="#4da6ff", wraplength=520
        )
        self.letters_label.pack(pady=(2, 10))

        # What the microphone actually heard (great for debugging demos)
        self.heard_label = ctk.CTkLabel(
            self, text="", text_color="gray50", wraplength=520
        )
        self.heard_label.pack(pady=(0, 10))

        # Buttons row
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=6)

        self.listen_btn = ctk.CTkButton(
            row, text=f"🎤 Listen ({HOTKEY})", width=170, height=40,
            command=self.start_listening
        )
        self.listen_btn.grid(row=0, column=0, padx=6)

        self.copy_btn = ctk.CTkButton(
            row, text="📋 Copy", width=110, height=40,
            fg_color="gray30", command=self.copy_word
        )
        self.copy_btn.grid(row=0, column=1, padx=6)

        self.tts_switch = ctk.CTkSwitch(
            row, text="🔊 Speak letters", variable=self.tts_enabled
        )
        self.tts_switch.grid(row=0, column=2, padx=10)

        # History panel
        ctk.CTkLabel(self, text="History", anchor="w").pack(
            fill="x", padx=20, pady=(14, 0)
        )
        self.history_box = ctk.CTkTextbox(self, height=220)
        self.history_box.pack(fill="both", expand=True, padx=20, pady=(4, 16))
        self.history_box.configure(state="disabled")

    # ------------------------------------------------------------------
    # Listening flow (runs in a background thread so the UI stays alive)
    # ------------------------------------------------------------------

    def start_listening(self) -> None:
        """Kick off one listen→recognize→AI cycle in a worker thread."""
        if self.busy:
            return  # ignore extra clicks / hotkey presses while working
        if self.client is None:
            self._set_status("⚠️  Gemini is not configured — check your .env",
                             "orange")
            return

        self.busy = True
        self.listen_btn.configure(state="disabled")
        self._set_status("🎙️  Listening… speak now", "#4da6ff")

        # Teaching point: never do slow work (mic, network) on the UI
        # thread — Tkinter would freeze. daemon=True lets the app exit
        # cleanly even if a thread is mid-request.
        threading.Thread(target=self._listen_worker, daemon=True).start()

    def _listen_worker(self) -> None:
        """Background thread: record audio, transcribe, ask Gemini."""
        try:
            # 1) Record from the default microphone
            with sr.Microphone() as source:
                # Adapt to room noise for a moment before recording
                self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = self.recognizer.listen(
                    source, timeout=6, phrase_time_limit=8
                )

            # 2) Speech -> text (Google Web Speech, free, needs internet)
            self._ui(lambda: self._set_status("🧠 Transcribing…", "#4da6ff"))
            heard = self.recognizer.recognize_google(audio)

            # 3) Text -> correct spelling via Gemini
            self._ui(lambda: self._set_status("✨ Asking Gemini…", "#4da6ff"))
            word = ask_gemini(self.client, heard)

            if not word:
                raise ValueError("Gemini returned an empty answer")

            # 4) Show the result (must happen on the UI thread)
            self._ui(lambda: self._show_result(heard, word))

        # --- friendly error messages for a classroom/demo audience -------
        except sr.WaitTimeoutError:
            self._ui(lambda: self._set_status(
                "⏱️  Didn't hear anything — try again.", "orange"))
        except sr.UnknownValueError:
            self._ui(lambda: self._set_status(
                "🤔 Couldn't understand that — speak a bit clearer.",
                "orange"))
        except sr.RequestError as exc:
            self._ui(lambda e=exc: self._set_status(
                f"🌐 Speech service error (internet?): {e}", "orange"))
        except OSError:
            self._ui(lambda: self._set_status(
                "🎤 No microphone found — check your input device.",
                "orange"))
        except Exception as exc:  # catch-all so the app never crashes
            self._ui(lambda e=exc: self._set_status(f"⚠️  Error: {e}",
                                                    "orange"))
        finally:
            self._ui(self._reset_button)

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------

    def _ui(self, fn) -> None:
        """Schedule `fn` on the Tkinter main thread (thread-safe UI update)."""
        self.after(0, fn)

    def _reset_button(self) -> None:
        self.busy = False
        self.listen_btn.configure(state="normal")

    def _set_status(self, text: str, color: str = "gray70") -> None:
        self.status_label.configure(text=text, text_color=color)

    def _show_result(self, heard: str, word: str) -> None:
        """Render the answer, log it to history, optionally speak it."""
        self.word_label.configure(text=word)
        self.letters_label.configure(text="  ·  ".join(word.upper()))
        self.heard_label.configure(text=f'Heard: "{heard}"')
        self._set_status("✅ Done — press Listen for the next word.",
                         "#3ddc84")

        # Append to history (textbox must be enabled to insert)
        self.history_box.configure(state="normal")
        self.history_box.insert("end", f"{word}   ←  \"{heard}\"\n")
        self.history_box.see("end")
        self.history_box.configure(state="disabled")

        if self.tts_enabled.get():
            threading.Thread(
                target=self._speak_letters, args=(word,), daemon=True
            ).start()

    def copy_word(self) -> None:
        """Copy the current word to the clipboard using built-in Tk."""
        word = self.word_label.cget("text")
        if word and word != "—":
            self.clipboard_clear()
            self.clipboard_append(word)
            self._set_status(f'📋 Copied "{word}" to clipboard.', "#3ddc84")

    # ------------------------------------------------------------------
    # Optional text-to-speech (offline via pyttsx3)
    # ------------------------------------------------------------------

    @staticmethod
    def _speak_letters(word: str) -> None:
        """Speak the word, then each letter — like a spelling bee judge."""
        try:
            import pyttsx3  # optional dependency; skip silently if absent
            engine = pyttsx3.init()
            engine.setProperty("rate", 150)
            engine.say(word)
            for letter in word:
                engine.say(letter)
            engine.runAndWait()
        except Exception:
            pass  # TTS is a bonus feature — never let it break the app


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = VoiceSpellingApp()
    app.mainloop()
