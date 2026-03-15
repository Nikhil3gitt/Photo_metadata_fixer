"""Tkinter GUI for Google Photos Metadata Fixer."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from processor import process_folder


class MetadataFixerApp:
    POLL_INTERVAL_MS = 100

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Google Photos Metadata Fixer")
        self.root.geometry("720x560")
        self.root.minsize(600, 480)
        self.root.resizable(True, True)

        self._msg_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._worker_thread: threading.Thread | None = None
        self._cancel_requested = False
        self._total_files = 0

        self._build_ui()
        self._poll_queue()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 5}

        # --- Title ---
        title = ttk.Label(
            self.root,
            text="Google Photos Metadata Fixer",
            font=("Helvetica", 18, "bold"),
        )
        title.pack(pady=(16, 4))

        subtitle = ttk.Label(
            self.root,
            text="Restore timestamps from Google Takeout JSON files",
            font=("Helvetica", 11),
        )
        subtitle.pack(pady=(0, 12))

        # --- Folder selection row ---
        folder_frame = ttk.Frame(self.root)
        folder_frame.pack(fill=tk.X, **pad)

        self._folder_var = tk.StringVar()
        self._folder_entry = ttk.Entry(
            folder_frame, textvariable=self._folder_var, state="readonly"
        )
        self._folder_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self._browse_btn = ttk.Button(
            folder_frame, text="Browse…", command=self._on_browse
        )
        self._browse_btn.pack(side=tk.RIGHT)

        # --- Action buttons ---
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill=tk.X, **pad)

        self._start_btn = ttk.Button(
            btn_frame, text="Start Processing", command=self._on_start
        )
        self._start_btn.pack(side=tk.LEFT, padx=(0, 8))

        self._cancel_btn = ttk.Button(
            btn_frame, text="Cancel", command=self._on_cancel, state=tk.DISABLED
        )
        self._cancel_btn.pack(side=tk.LEFT)

        # --- Progress ---
        progress_frame = ttk.Frame(self.root)
        progress_frame.pack(fill=tk.X, **pad)

        self._progress_var = tk.IntVar(value=0)
        self._progress_bar = ttk.Progressbar(
            progress_frame, variable=self._progress_var, maximum=100
        )
        self._progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self._progress_label = ttk.Label(progress_frame, text="0 / 0")
        self._progress_label.pack(side=tk.RIGHT)

        # --- Log area ---
        log_frame = ttk.LabelFrame(self.root, text="Status Log")
        log_frame.pack(fill=tk.BOTH, expand=True, **pad)

        self._log_text = tk.Text(
            log_frame, wrap=tk.WORD, state=tk.DISABLED, height=14, font=("Courier", 11)
        )
        scrollbar = ttk.Scrollbar(log_frame, command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------ Actions
    def _on_browse(self) -> None:
        path = filedialog.askdirectory(title="Select Google Takeout folder")
        if path:
            self._folder_var.set(path)

    def _on_start(self) -> None:
        folder = self._folder_var.get()
        if not folder or not folder.strip():
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        input_path = Path(folder)
        if not input_path.is_dir():
            messagebox.showerror("Invalid folder", "The selected path is not a valid directory.")
            return

        self._cancel_requested = False
        self._set_running(True)
        self._clear_log()
        self._progress_var.set(0)
        self._progress_label.config(text="0 / 0")

        self._worker_thread = threading.Thread(
            target=self._run_processing, args=(input_path,), daemon=True
        )
        self._worker_thread.start()

    def _on_cancel(self) -> None:
        self._cancel_requested = True
        self._cancel_btn.config(state=tk.DISABLED)

    # ------------------------------------------------------------------ Worker
    def _run_processing(self, input_path: Path) -> None:
        try:
            process_folder(
                input_path,
                log=self._thread_log,
                progress=self._thread_progress,
                cancel_flag=lambda: self._cancel_requested,
            )
        except Exception as exc:
            self._thread_log(f"Fatal error: {exc}")
        finally:
            self._msg_queue.put(("done", None))

    def _thread_log(self, message: str) -> None:
        self._msg_queue.put(("log", message))

    def _thread_progress(self, current: int, total: int) -> None:
        self._msg_queue.put(("progress", (current, total)))

    # ------------------------------------------------------------------ Queue polling
    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self._msg_queue.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "progress":
                    cur, tot = payload
                    pct = int(cur / tot * 100) if tot else 0
                    self._progress_var.set(pct)
                    self._progress_label.config(text=f"{cur} / {tot}")
                elif kind == "done":
                    self._set_running(False)
        except queue.Empty:
            pass
        self.root.after(self.POLL_INTERVAL_MS, self._poll_queue)

    # ------------------------------------------------------------------ Helpers
    def _set_running(self, running: bool) -> None:
        if running:
            self._start_btn.config(state=tk.DISABLED)
            self._browse_btn.config(state=tk.DISABLED)
            self._cancel_btn.config(state=tk.NORMAL)
        else:
            self._start_btn.config(state=tk.NORMAL)
            self._browse_btn.config(state=tk.NORMAL)
            self._cancel_btn.config(state=tk.DISABLED)

    def _append_log(self, message: str) -> None:
        self._log_text.config(state=tk.NORMAL)
        self._log_text.insert(tk.END, message + "\n")
        self._log_text.see(tk.END)
        self._log_text.config(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self._log_text.config(state=tk.NORMAL)
        self._log_text.delete("1.0", tk.END)
        self._log_text.config(state=tk.DISABLED)
