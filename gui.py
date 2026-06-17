#!/usr/bin/env python3
"""
pdf2epub GUI — PDF/TXTをEPUBに変換するデスクトップアプリ
ドラッグ&ドロップ（macOS標準のtk DnD）またはボタン操作で変換
"""

import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from src.extractor import extract_pdf, extract_txt
from src.builder import build_epub


BG      = "#1e1e2e"
SURFACE = "#2a2a3e"
ACCENT  = "#7c6af7"
ACCENT2 = "#a78bfa"
TEXT    = "#e2e8f0"
SUBTEXT = "#94a3b8"
SUCCESS = "#4ade80"
ERROR   = "#f87171"
DROP_BG = "#252537"
DROP_BD = "#4a4a6a"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("pdf2epub")
        self.geometry("520x620")
        self.resizable(False, False)
        self.configure(bg=BG)

        self._input_path = ""
        self._cover_path = ""

        self._build_ui()
        self._setup_dnd()

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        pad = {"padx": 24, "pady": 0}

        tk.Frame(self, bg=ACCENT, height=4).pack(fill="x")

        tk.Label(self, text="pdf2epub", font=("Helvetica", 22, "bold"),
                 bg=BG, fg=ACCENT2).pack(pady=(20, 2))
        tk.Label(self, text="PDF・TXTをリフロー型EPUBに変換",
                 font=("Helvetica", 11), bg=BG, fg=SUBTEXT).pack(pady=(0, 16))

        # ドロップゾーン
        self._drop_frame = tk.Frame(
            self, bg=DROP_BG, bd=0,
            highlightbackground=DROP_BD, highlightthickness=2,
        )
        self._drop_frame.pack(fill="x", padx=24, pady=(0, 16))

        self._drop_label = tk.Label(
            self._drop_frame,
            text="📄  ここにPDFまたはTXTをドロップ\n\nまたはクリックしてファイルを選択",
            font=("Helvetica", 13), bg=DROP_BG, fg=SUBTEXT,
            justify="center", pady=36, cursor="hand2",
        )
        self._drop_label.pack(fill="both")
        self._drop_label.bind("<Button-1>", lambda _: self._pick_file())
        self._drop_frame.bind("<Button-1>", lambda _: self._pick_file())

        # フォーム
        form = tk.Frame(self, bg=BG)
        form.pack(fill="x", padx=24, pady=(0, 12))
        self._title_var  = tk.StringVar()
        self._author_var = tk.StringVar(value="Unknown")
        self._make_field(form, "書名", self._title_var,  0)
        self._make_field(form, "著者", self._author_var, 1)

        # カバー画像
        cov = tk.Frame(self, bg=BG)
        cov.pack(fill="x", padx=24, pady=(0, 20))
        tk.Label(cov, text="カバー画像（任意）",
                 font=("Helvetica", 11), bg=BG, fg=SUBTEXT).pack(side="left")
        tk.Button(cov, text="選択", font=("Helvetica", 10),
                  bg=SURFACE, fg=TEXT, relief="flat", bd=0,
                  padx=12, pady=4, cursor="hand2",
                  command=self._pick_cover).pack(side="right")
        self._cover_label = tk.Label(cov, text="未選択",
                                     font=("Helvetica", 10), bg=BG, fg=SUBTEXT)
        self._cover_label.pack(side="right", padx=8)

        # 変換ボタン
        self._convert_btn = tk.Button(
            self, text="変換する",
            font=("Helvetica", 14, "bold"),
            bg=SURFACE, fg=SUBTEXT, relief="flat", bd=0,
            padx=0, pady=14, cursor="hand2",
            command=self._start_convert, state="disabled",
        )
        self._convert_btn.pack(fill="x", padx=24, pady=(0, 14))

        # プログレスバー
        style = ttk.Style()
        style.theme_use("default")
        style.configure("TProgressbar", troughcolor=SURFACE,
                        background=ACCENT, thickness=6)
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=(0, 10))

        # ステータス
        self._status = tk.Label(self, text="ファイルを選択してください",
                                 font=("Helvetica", 11), bg=BG, fg=SUBTEXT)
        self._status.pack(pady=(0, 4))

    def _make_field(self, parent, label, var, row):
        tk.Label(parent, text=label, font=("Helvetica", 11),
                 bg=BG, fg=SUBTEXT, anchor="w", width=6).grid(
            row=row, column=0, sticky="w", pady=6)
        tk.Entry(parent, textvariable=var, font=("Helvetica", 12),
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=0).grid(
            row=row, column=1, sticky="ew", padx=(8, 0), ipady=7)
        parent.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------ DnD

    def _setup_dnd(self):
        """macOS Finder からのドラッグ&ドロップ（AppleEvent経由）"""
        try:
            self.createcommand("::tk::mac::OpenDocument", self._on_open_document)
        except Exception:
            pass

    def _on_open_document(self, *paths):
        """Finderからドロップされたファイルを受け取る"""
        if paths:
            self._set_input(paths[0])

    # ------------------------------------------------------------------ ファイル選択

    def _pick_file(self):
        path = filedialog.askopenfilename(
            title="変換するファイルを選択",
            filetypes=[("PDF / テキスト", "*.pdf *.txt *.md"), ("すべて", "*.*")],
        )
        if path:
            self._set_input(path)

    def _pick_cover(self):
        path = filedialog.askopenfilename(
            title="カバー画像を選択",
            filetypes=[("画像", "*.jpg *.jpeg *.png"), ("すべて", "*.*")],
        )
        if path:
            self._cover_path = path
            self._cover_label.config(text=Path(path).name, fg=TEXT)

    def _set_input(self, path: str):
        p = Path(path)
        if p.suffix.lower() not in (".pdf", ".txt", ".md"):
            self._status.config(
                text="⚠ PDF または TXT/MD ファイルを選択してください", fg=ERROR)
            return
        self._input_path = path
        self._drop_label.config(text=f"✓  {p.name}", fg=SUCCESS)
        self._drop_frame.configure(highlightbackground=ACCENT)
        if not self._title_var.get():
            self._title_var.set(p.stem)
        self._convert_btn.config(state="normal", bg=ACCENT, fg="white")
        self._status.config(text="「変換する」ボタンを押してください", fg=SUBTEXT)

    # ------------------------------------------------------------------ 変換

    def _start_convert(self):
        if not self._input_path:
            return
        self._convert_btn.config(state="disabled", bg=SURFACE, fg=SUBTEXT)
        self._progress.start(12)
        self._status.config(text="変換中…", fg=SUBTEXT)
        threading.Thread(target=self._run_convert, daemon=True).start()

    def _run_convert(self):
        try:
            p   = Path(self._input_path)
            ext = p.suffix.lower()
            blocks = extract_pdf(str(p)) if ext == ".pdf" else extract_txt(str(p))

            out_dir = p.parent / "output"
            out_dir.mkdir(exist_ok=True)
            out_path = str(out_dir / (p.stem + ".epub"))

            build_epub(
                blocks=blocks,
                title=self._title_var.get() or p.stem,
                author=self._author_var.get() or "Unknown",
                output_path=out_path,
                cover_image=self._cover_path or None,
            )
            self.after(0, self._on_success, out_path)
        except Exception as e:
            self.after(0, self._on_error, str(e))

    def _on_success(self, out_path: str):
        self._progress.stop()
        self._status.config(text=f"✓ 完了: {Path(out_path).name}", fg=SUCCESS)
        self._convert_btn.config(state="normal", bg=ACCENT, fg="white")
        if messagebox.askyesno("変換完了",
                               f"EPUBを保存しました。\n{out_path}\n\nフォルダを開きますか？"):
            import subprocess
            subprocess.run(["open", "-R", out_path])

    def _on_error(self, msg: str):
        self._progress.stop()
        self._status.config(text=f"エラー: {msg}", fg=ERROR)
        self._convert_btn.config(state="normal", bg=ACCENT, fg="white")
        messagebox.showerror("変換エラー", msg)


if __name__ == "__main__":
    App().mainloop()
