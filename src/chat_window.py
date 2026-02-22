"""
chat_window.py
Tkinter chat window that mediates the conversation between the user
and the Claude AI assistant.

Usage (called from WebScraperGeoTool.pyt execute()):
    window = ChatWindow(ai_client, opening_message)
    window.run()   # blocks until user clicks "Create Feature Class" or closes
    locations = window.extracted_locations   # list[dict] or []
"""

import threading
import tkinter as tk
from tkinter import scrolledtext, messagebox


class ChatWindow:
    """
    Modal Tkinter window for AI-assisted location extraction.

    Attributes
    ----------
    extracted_locations : list[dict]
        Populated when the user clicks "Create Feature Class".
        Empty list if the window was closed without extracting.
    """

    # Colours
    _BG        = "#1e1e2e"
    _PANEL     = "#2a2a3e"
    _USER_BG   = "#3a3a5e"
    _AI_BG     = "#2e3e2e"
    _ACCENT    = "#7c7cff"
    _GREEN     = "#50fa7b"
    _FG        = "#f8f8f2"
    _MUTED     = "#888888"

    def __init__(self, ai_client, opening_message: str):
        self._client  = ai_client
        self._opening = opening_message
        self.extracted_locations: list[dict] = []

        self._root = tk.Tk()
        self._root.title("Web Scraper — AI Chat")
        self._root.geometry("720x600")
        self._root.minsize(600, 480)
        self._root.configure(bg=self._BG)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # --- Title bar ---
        header = tk.Frame(self._root, bg=self._PANEL, pady=8)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="  Web Scraper  ·  AI Geospatial Extraction",
            bg=self._PANEL, fg=self._ACCENT,
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT)

        # --- Chat log ---
        self._log = scrolledtext.ScrolledText(
            self._root,
            state="disabled",
            wrap=tk.WORD,
            bg=self._BG, fg=self._FG,
            font=("Consolas", 10),
            relief=tk.FLAT,
            padx=10, pady=10,
        )
        self._log.pack(fill=tk.BOTH, expand=True, padx=8, pady=(8, 0))
        self._log.tag_configure("user",  background=self._USER_BG, lmargin1=16, lmargin2=16, spacing3=6)
        self._log.tag_configure("ai",    background=self._AI_BG,   lmargin1=16, lmargin2=16, spacing3=6)
        self._log.tag_configure("label_user", foreground=self._ACCENT,  font=("Segoe UI", 9, "bold"))
        self._log.tag_configure("label_ai",   foreground=self._GREEN,   font=("Segoe UI", 9, "bold"))
        self._log.tag_configure("status",     foreground=self._MUTED,   font=("Segoe UI", 9, "italic"))

        # --- Input area ---
        input_frame = tk.Frame(self._root, bg=self._PANEL, pady=8, padx=8)
        input_frame.pack(fill=tk.X)

        self._entry = tk.Text(
            input_frame,
            height=3, width=50,
            bg="#33334a", fg=self._FG,
            insertbackground=self._FG,
            font=("Segoe UI", 10),
            relief=tk.FLAT,
            padx=6, pady=6,
        )
        self._entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._entry.bind("<Return>",       self._on_enter)
        self._entry.bind("<Shift-Return>", lambda e: None)  # allow newline

        btn_frame = tk.Frame(input_frame, bg=self._PANEL)
        btn_frame.pack(side=tk.LEFT, padx=(8, 0))

        self._send_btn = tk.Button(
            btn_frame,
            text="Send",
            command=self._send,
            bg=self._ACCENT, fg="white",
            activebackground="#5555cc",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT, padx=14, pady=6,
            cursor="hand2",
        )
        self._send_btn.pack(fill=tk.X)

        self._create_btn = tk.Button(
            btn_frame,
            text="Create Feature Class",
            command=self._create_feature_class,
            bg=self._GREEN, fg="#1e1e2e",
            activebackground="#30c050",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT, padx=14, pady=6,
            cursor="hand2",
        )
        self._create_btn.pack(fill=tk.X, pady=(6, 0))

        # --- Status bar ---
        self._status_var = tk.StringVar(value="Ready")
        tk.Label(
            self._root,
            textvariable=self._status_var,
            bg=self._BG, fg=self._MUTED,
            font=("Segoe UI", 9),
            anchor="w", padx=10,
        ).pack(fill=tk.X)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _append(self, role: str, text: str):
        """Append a message to the chat log."""
        self._log.configure(state="normal")
        if role == "user":
            self._log.insert(tk.END, "\nYou\n",   "label_user")
            self._log.insert(tk.END, f"{text}\n", "user")
        elif role == "ai":
            self._log.insert(tk.END, "\nAssistant\n", "label_ai")
            self._log.insert(tk.END, f"{text}\n",     "ai")
        else:  # status
            self._log.insert(tk.END, f"\n{text}\n", "status")
        self._log.configure(state="disabled")
        self._log.see(tk.END)

    def _set_status(self, msg: str):
        self._status_var.set(msg)
        self._root.update_idletasks()

    def _set_ui_enabled(self, enabled: bool):
        state = tk.NORMAL if enabled else tk.DISABLED
        self._entry.configure(state=state)
        self._send_btn.configure(state=state)
        self._create_btn.configure(state=state)

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_enter(self, event):
        """Send on Enter (but not Shift+Enter)."""
        self._send()
        return "break"  # prevent default newline insertion

    def _send(self):
        text = self._entry.get("1.0", tk.END).strip()
        if not text:
            return
        self._entry.delete("1.0", tk.END)
        self._append("user", text)
        self._set_ui_enabled(False)
        self._set_status("AI is thinking…")
        threading.Thread(target=self._ai_reply, args=(text,), daemon=True).start()

    def _ai_reply(self, user_message: str):
        try:
            reply = self._client.chat(user_message)
        except Exception as exc:
            reply = f"[Error contacting AI: {exc}]"
        self._root.after(0, self._show_reply, reply)

    def _show_reply(self, reply: str):
        self._append("ai", reply)
        self._set_ui_enabled(True)
        self._set_status("Ready")

    def _create_feature_class(self):
        self._set_ui_enabled(False)
        self._set_status("Extracting structured data from AI…")
        self._append("status", "⏳ Asking AI to finalize extraction — please wait…")
        threading.Thread(target=self._do_extract, daemon=True).start()

    def _do_extract(self):
        try:
            locations = self._client.extract_locations()
            self._root.after(0, self._extraction_done, locations, None)
        except Exception as exc:
            self._root.after(0, self._extraction_done, [], exc)

    def _extraction_done(self, locations: list[dict], error):
        if error:
            messagebox.showerror(
                "Extraction failed",
                f"Could not parse AI response:\n{error}\n\n"
                "Try asking the AI to summarize what to extract and try again.",
            )
            self._set_ui_enabled(True)
            self._set_status("Ready — please retry")
            return

        self.extracted_locations = locations
        count = len(locations)
        self._append(
            "status",
            f"✅ AI returned {count} location(s). Closing chat — geocoding & creating feature class…",
        )
        self._set_status(f"Done — {count} locations extracted")
        self._root.after(500, self._root.destroy)

    def _on_close(self):
        if messagebox.askyesno(
            "Close",
            "Close the chat window?\n\nNo feature class will be created.",
        ):
            self.extracted_locations = []
            self._root.destroy()

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def run(self):
        """Show the window and block until it is closed."""
        self._append("ai", self._opening)
        self._root.mainloop()
