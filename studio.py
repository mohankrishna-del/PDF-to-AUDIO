import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import traceback

# Optional dependency imports
try:
    import fitz  # PyMuPDF
    _HAS_FITZ = True
except Exception:
    fitz = None
    _HAS_FITZ = False

try:
    import pyttsx3
    _HAS_PYTTSX3 = True
except Exception:
    pyttsx3 = None
    _HAS_PYTTSX3 = False


class PDFtoAudiobookApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF to Audiobook Converter")
        self.root.geometry("640x280")
        self.root.resizable(False, False)

        # Professional color palette - clean & modern
        self.colors = {
            "background": "#121212",
            "foreground": "#E0E0E0",
            "primary": "#2979FF",
            "secondary": "#FF6F00",
            "button_bg": "#1565C0",
            "button_active": "#003c8f",
            "scale_trough": "#424242",
            "scale_bg": "#1F1F1F",
            "status_success": "#4CAF50",
            "status_error": "#E53935",
        }

        # Initialize TTS engine only if available
        if _HAS_PYTTSX3:
            try:
                self.engine = pyttsx3.init()
                self.voices = self.engine.getProperty('voices')
                if self.voices:
                    self.engine.setProperty('voice', self.voices[0].id)
                self.engine.setProperty('rate', 150)
                self.engine.setProperty('volume', 1.0)
            except Exception:
                self.engine = None
        else:
            self.engine = None

        self.text = ""
        self.stopped = threading.Event()

        self._build_ui()

        # Notify and disable relevant controls when dependencies are missing
        if not _HAS_FITZ:
            messagebox.showwarning("Missing dependency",
                                   "PyMuPDF (fitz) is not installed. PDF features will be disabled.\nInstall with:\n\npip install PyMuPDF")
            try:
                self.browse_btn.config(state=tk.DISABLED)
            except Exception:
                pass
        if not _HAS_PYTTSX3 or self.engine is None:
            messagebox.showwarning("Missing dependency",
                                   "pyttsx3 is not available. Audio features will be disabled.\nInstall with:\n\npip install pyttsx3")
            try:
                self.play_btn.config(state=tk.DISABLED)
                self.save_btn.config(state=tk.DISABLED)
                self.stop_btn.config(state=tk.DISABLED)
            except Exception:
                pass

    def _build_ui(self):
        self.root.configure(bg=self.colors["background"])

        frame = tk.Frame(self.root, bg=self.colors["background"], padx=15, pady=15)
        frame.pack(fill="both", expand=True)

        # File label & browse
        self.file_label = tk.Label(frame, text="No PDF loaded", anchor="w",
                                   fg=self.colors["foreground"], bg=self.colors["background"],
                                   font=("Segoe UI", 11))
        self.file_label.grid(row=0, column=0, columnspan=3, sticky="we", pady=(0,12))

        self.browse_btn = tk.Button(frame, text="Browse PDF", command=self.browse_pdf,
                                    fg="white", bg=self.colors["primary"], activebackground=self.colors["button_active"],
                                    font=("Segoe UI Semibold", 11), relief="flat", padx=10, pady=6)
        self.browse_btn.grid(row=0, column=3, sticky="we", padx=(8,0))

        # Volume Control
        tk.Label(frame, text="Volume", fg=self.colors["foreground"], bg=self.colors["background"],
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="e", pady=(10,0))
        self.volume_var = tk.DoubleVar(value=1.0)
        volume_scale = tk.Scale(frame, variable=self.volume_var, from_=0.0, to=1.0, resolution=0.05,
                                orient=tk.HORIZONTAL, length=150,
                                bg=self.colors["background"], fg=self.colors["foreground"],
                                troughcolor=self.colors["scale_trough"], highlightthickness=0,
                                bd=0)
        volume_scale.grid(row=1, column=1, sticky="w", pady=(10,0))

        # Speed Control
        tk.Label(frame, text="Speed (WPM)", fg=self.colors["foreground"], bg=self.colors["background"],
                 font=("Segoe UI", 10)).grid(row=1, column=2, sticky="e", pady=(10,0))
        self.speed_var = tk.IntVar(value=150)
        speed_scale = tk.Scale(frame, variable=self.speed_var, from_=80, to=300, orient=tk.HORIZONTAL,
                               length=150,
                               bg=self.colors["background"], fg=self.colors["foreground"],
                               troughcolor=self.colors["scale_trough"], highlightthickness=0,
                               bd=0)
        speed_scale.grid(row=1, column=3, sticky="w", pady=(10,0))

        # Play, Stop & Save Buttons
        self.play_btn = tk.Button(frame, text="▶ Play Audio", state=tk.DISABLED, command=self.play_audio,
                                  fg="white", bg=self.colors["primary"], activebackground=self.colors["button_active"],
                                  font=("Segoe UI Semibold", 12), relief="flat", padx=12, pady=8)
        self.play_btn.grid(row=2, column=0, columnspan=2, pady=20, sticky="we", padx=(0,8))

        self.stop_btn = tk.Button(frame, text="■ Stop", state=tk.DISABLED, command=self.stop_audio,
                                  fg="white", bg=self.colors["secondary"], activebackground="#c87000",
                                  font=("Segoe UI Semibold", 12), relief="flat", padx=12, pady=8)
        self.stop_btn.grid(row=2, column=2, pady=20, sticky="we", padx=(8,8))

        self.save_btn = tk.Button(frame, text="💾 Save to MP3", state=tk.DISABLED, command=self.save_audio,
                                  fg="white", bg=self.colors["primary"], activebackground=self.colors["button_active"],
                                  font=("Segoe UI Semibold", 12), relief="flat", padx=12, pady=8)
        self.save_btn.grid(row=2, column=3, pady=20, sticky="we", padx=(8,0))

        # Status Label
        self.status_label = tk.Label(frame, text="", fg=self.colors["status_success"],
                                     bg=self.colors["background"], font=("Segoe UI Italic", 10))
        self.status_label.grid(row=3, column=0, columnspan=4, sticky="we")

        # Grid config for resizing equal columns
        for i in range(4):
            frame.grid_columnconfigure(i, weight=1)

    def browse_pdf(self):
        self.clear_status()
        if not _HAS_FITZ:
            messagebox.showerror("Missing dependency", "PyMuPDF (fitz) is not installed. Install with:\n\npip install PyMuPDF")
            return
        filepath = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if not filepath:
            return

        self.file_label.config(text=filepath)
        self.disable_controls()
        self.status_update("Extracting text from PDF...")
        threading.Thread(target=self.extract_text, args=(filepath,), daemon=True).start()

    def extract_text(self, filepath):
        try:
            doc = fitz.open(filepath)
            texts = []
            for page_number, page in enumerate(doc):
                text = page.get_text().strip()
                if text:
                    texts.append(text)
            self.text = "\n\n".join(texts)
            if not self.text.strip():
                raise ValueError("No readable text found in PDF.")
        except Exception as e:
            self.status_update(f"Error processing PDF: {e}", error=True)
            self.text = ""
            self.file_label.config(text="No PDF loaded")
            self.disable_controls()
            return
        self.status_update("Text extraction successful.", error=False)
        self.enable_controls()

    def play_audio(self):
        if not self.text.strip():
            self.status_update("No text to synthesize.", error=True)
            return
        if not _HAS_PYTTSX3 or self.engine is None:
            messagebox.showerror("Unavailable", "Text-to-speech engine is not available. Install pyttsx3 to enable audio.")
            return
        self.status_update("Playing audio...")
        self.disable_controls(audio_playing=True)
        self.stopped.clear()
        threading.Thread(target=self._play_audio, daemon=True).start()

    def _play_audio(self):
        try:
            self.engine.stop()
            self.engine.setProperty('volume', self.volume_var.get())
            self.engine.setProperty('rate', self.speed_var.get())
            # Chunk text to avoid buffer issues & allow stop
            chunk_size = 5000
            for start in range(0, len(self.text), chunk_size):
                if self.stopped.is_set():
                    break
                chunk = self.text[start:start+chunk_size]
                self.engine.say(chunk)
                self.engine.runAndWait()
            if not self.stopped.is_set():
                self.status_update("Finished playing.", error=False)
        except Exception:
            self.status_update("An error occurred during playback.", error=True)
            traceback.print_exc()
        finally:
            self.enable_controls()

    def stop_audio(self):
        self.stopped.set()
        if self.engine:
            try:
                self.engine.stop()
            except Exception:
                pass
        self.status_update("Playback stopped by user.", error=False)
        self.enable_controls()

    def save_audio(self):
        if not self.text.strip():
            self.status_update("No text to save.", error=True)
            return
        if not _HAS_PYTTSX3 or self.engine is None:
            messagebox.showerror("Unavailable", "Text-to-speech engine is not available. Install pyttsx3 to enable saving audio.")
            return
        filepath = filedialog.asksaveasfilename(defaultextension=".mp3",
                                                filetypes=[("MP3 files", "*.mp3")])
        if not filepath:
            return
        self.status_update("Saving audio to file...")
        self.disable_controls()
        threading.Thread(target=self._save_audio, args=(filepath,), daemon=True).start()

    def _save_audio(self, filepath):
        try:
            self.engine.stop()
            self.engine.setProperty('volume', self.volume_var.get())
            self.engine.setProperty('rate', self.speed_var.get())
            self.engine.save_to_file(self.text, filepath)
            self.engine.runAndWait()
            self.status_update(f"Saved audio to: {filepath}", error=False)
        except Exception as e:
            self.status_update(f"Error saving file: {e}", error=True)
            traceback.print_exc()
        finally:
            self.enable_controls()

    def status_update(self, message, error=False):
        self.status_label.config(text=message,
                                 fg=self.colors["status_error"] if error else self.colors["status_success"])

    def clear_status(self):
        self.status_label.config(text="")

    def disable_controls(self, audio_playing=False):
        self.play_btn.config(state=tk.DISABLED)
        self.save_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL if audio_playing else tk.DISABLED)
        # Disable sliders during audio playback or text loading
        state = tk.DISABLED if audio_playing else tk.NORMAL
        for widget in self.root.winfo_children():
            for child in widget.winfo_children():
                if isinstance(child, tk.Scale):
                    child.config(state=state)

    def enable_controls(self):
        if self.text.strip():
            self.play_btn.config(state=tk.NORMAL)
            self.save_btn.config(state=tk.NORMAL)
        else:
            self.play_btn.config(state=tk.DISABLED)
            self.save_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
        # Enable sliders
        for widget in self.root.winfo_children():
            for child in widget.winfo_children():
                if isinstance(child, tk.Scale):
                    child.config(state=tk.NORMAL)


def main():
    root = tk.Tk()
    app = PDFtoAudiobookApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()