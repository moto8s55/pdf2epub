#!/usr/bin/env python3
"""
pdf2epub GUI — PyQt6版
PDF/TXTをウィンドウに直接ドラッグ&ドロップしてEPUBに変換
"""

import sys
import os
import threading
from pathlib import Path

# .appバンドル内でのQt platformプラグインパスを自動設定
def _setup_qt_plugin_path():
    exe = Path(sys.executable)
    # PyInstallerバンドルの場合
    if getattr(sys, "frozen", False):
        bundle = Path(sys.executable).parent.parent / "Resources"
        plugin_path = bundle / "PyQt6" / "Qt6" / "plugins" / "platforms"
        if plugin_path.exists():
            os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugin_path)

_setup_qt_plugin_path()

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPalette, QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog,
    QProgressBar, QMessageBox, QFrame,
)

from src.extractor import extract_pdf, extract_txt
from src.builder import build_epub

# カラー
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


class ConvertWorker(QThread):
    finished = pyqtSignal(str)
    error    = pyqtSignal(str)

    def __init__(self, input_path, title, author, cover_path, vertical=False):
        super().__init__()
        self.input_path = input_path
        self.title      = title
        self.author     = author
        self.cover_path = cover_path
        self.vertical   = vertical

    def run(self):
        try:
            p   = Path(self.input_path)
            ext = p.suffix.lower()
            blocks = extract_pdf(str(p)) if ext == ".pdf" else extract_txt(str(p))

            out_dir = p.parent / "output"
            out_dir.mkdir(exist_ok=True)
            suffix = "_縦書き" if self.vertical else ""
            out_path = str(out_dir / (p.stem + suffix + ".epub"))

            build_epub(
                blocks=blocks,
                title=self.title or p.stem,
                author=self.author or "Unknown",
                output_path=out_path,
                cover_image=self.cover_path or None,
                vertical=self.vertical,
            )
            self.finished.emit(out_path)
        except Exception as e:
            self.error.emit(str(e))


class DropZone(QLabel):
    file_dropped = pyqtSignal(str)

    VALID_EXT = {".pdf", ".txt", ".md"}

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setText("📄  ここにPDFまたはTXTをドロップ\n\nまたはクリックしてファイルを選択")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(140)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._set_default_style()

    def _set_default_style(self):
        self.setStyleSheet(f"""
            QLabel {{
                background: {DROP_BG};
                color: {SUBTEXT};
                border: 2px dashed {DROP_BD};
                border-radius: 10px;
                font-size: 14px;
                padding: 20px;
            }}
        """)

    def _set_hover_style(self):
        self.setStyleSheet(f"""
            QLabel {{
                background: {SURFACE};
                color: {ACCENT2};
                border: 2px dashed {ACCENT};
                border-radius: 10px;
                font-size: 14px;
                padding: 20px;
            }}
        """)

    def set_accepted(self, filename: str):
        self.setText(f"✓  {filename}")
        self.setStyleSheet(f"""
            QLabel {{
                background: {DROP_BG};
                color: {SUCCESS};
                border: 2px solid {ACCENT};
                border-radius: 10px;
                font-size: 14px;
                padding: 20px;
            }}
        """)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            path = event.mimeData().urls()[0].toLocalFile()
            if Path(path).suffix.lower() in self.VALID_EXT:
                event.acceptProposedAction()
                self._set_hover_style()
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._set_default_style()

    def dropEvent(self, event: QDropEvent):
        self._set_default_style()
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).suffix.lower() in self.VALID_EXT:
                self.file_dropped.emit(path)

    def mousePressEvent(self, event):
        path, _ = QFileDialog.getOpenFileName(
            self, "ファイルを選択",
            str(Path.home()),
            "PDF / テキスト (*.pdf *.txt *.md);;すべてのファイル (*.*)",
        )
        if path:
            self.file_dropped.emit(path)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("pdf2epub")
        self.setFixedSize(500, 660)
        self._input_path = ""
        self._cover_path = ""
        self._worker = None
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"QWidget {{ background: {BG}; color: {TEXT}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # アクセントバー
        bar = QFrame()
        bar.setFixedHeight(4)
        bar.setStyleSheet(f"background: {ACCENT};")
        root.addWidget(bar)

        inner = QVBoxLayout()
        inner.setContentsMargins(24, 20, 24, 20)
        inner.setSpacing(12)
        root.addLayout(inner)

        # タイトル
        title = QLabel("pdf2epub")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"color: {ACCENT2}; font-size: 24px; font-weight: bold;")
        inner.addWidget(title)

        sub = QLabel("PDF・TXTをリフロー型EPUBに変換")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"color: {SUBTEXT}; font-size: 12px;")
        inner.addWidget(sub)

        inner.addSpacing(8)

        # ドロップゾーン
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._on_file_selected)
        inner.addWidget(self.drop_zone)

        inner.addSpacing(4)

        # 書名
        self.title_edit = self._make_field(inner, "書名")

        # 著者
        self.author_edit = self._make_field(inner, "著者", "Unknown")

        # カバー画像
        cov_row = QHBoxLayout()
        cov_label = QLabel("カバー画像（任意）")
        cov_label.setStyleSheet(f"color: {SUBTEXT}; font-size: 12px;")
        cov_row.addWidget(cov_label)
        cov_row.addStretch()
        self.cover_name_label = QLabel("未選択")
        self.cover_name_label.setStyleSheet(f"color: {SUBTEXT}; font-size: 11px;")
        cov_row.addWidget(self.cover_name_label)
        cov_btn = QPushButton("選択")
        cov_btn.setFixedWidth(60)
        cov_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cov_btn.setStyleSheet(f"""
            QPushButton {{
                background: {SURFACE}; color: {TEXT};
                border: none; border-radius: 5px; padding: 5px;
            }}
            QPushButton:hover {{ background: {ACCENT}; }}
        """)
        cov_btn.clicked.connect(self._pick_cover)
        cov_row.addWidget(cov_btn)
        inner.addLayout(cov_row)

        # 縦書きオプション（変換ボタンの直上）
        from PyQt6.QtWidgets import QCheckBox
        self.vertical_chk = QCheckBox("  縦書きで出力する（日本語小説向け）")
        self.vertical_chk.setStyleSheet(f"""
            QCheckBox {{
                color: {TEXT}; font-size: 13px;
                padding: 6px 0;
            }}
            QCheckBox::indicator {{
                width: 20px; height: 20px;
                border: 2px solid {ACCENT}; border-radius: 4px;
                background: {SURFACE};
            }}
            QCheckBox::indicator:checked {{
                background: {ACCENT}; border-color: {ACCENT};
                image: url(none);
            }}
        """)
        inner.addWidget(self.vertical_chk)

        # 変換ボタン
        self.convert_btn = QPushButton("変換する")
        self.convert_btn.setEnabled(False)
        self.convert_btn.setFixedHeight(50)
        self.convert_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._set_btn_style(enabled=False)
        self.convert_btn.clicked.connect(self._start_convert)
        inner.addWidget(self.convert_btn)

        # プログレスバー
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(6)
        self.progress.setVisible(False)
        self.progress.setStyleSheet(f"""
            QProgressBar {{ background: {SURFACE}; border: none; border-radius: 3px; }}
            QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
        """)
        inner.addWidget(self.progress)

        # ステータス
        self.status_label = QLabel("ファイルを選択してください")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet(f"color: {SUBTEXT}; font-size: 12px;")
        inner.addWidget(self.status_label)

        inner.addStretch()

    def _make_field(self, layout, label_text, default=""):
        row = QHBoxLayout()
        lbl = QLabel(label_text)
        lbl.setFixedWidth(40)
        lbl.setStyleSheet(f"color: {SUBTEXT}; font-size: 12px;")
        row.addWidget(lbl)
        edit = QLineEdit(default)
        edit.setStyleSheet(f"""
            QLineEdit {{
                background: {SURFACE}; color: {TEXT};
                border: none; border-radius: 6px;
                padding: 8px 10px; font-size: 13px;
            }}
            QLineEdit:focus {{ border: 1px solid {ACCENT}; }}
        """)
        row.addWidget(edit)
        layout.addLayout(row)
        return edit

    def _set_btn_style(self, enabled: bool):
        if enabled:
            self.convert_btn.setStyleSheet(f"""
                QPushButton {{
                    background: {ACCENT}; color: white;
                    border: none; border-radius: 8px;
                    font-size: 15px; font-weight: bold;
                }}
                QPushButton:hover {{ background: {ACCENT2}; }}
            """)
        else:
            self.convert_btn.setStyleSheet(f"""
                QPushButton {{
                    background: {SURFACE}; color: {SUBTEXT};
                    border: none; border-radius: 8px;
                    font-size: 15px; font-weight: bold;
                }}
            """)

    def _on_file_selected(self, path: str):
        self._input_path = path
        p = Path(path)
        self.drop_zone.set_accepted(p.name)
        if not self.title_edit.text():
            self.title_edit.setText(p.stem)
        self.convert_btn.setEnabled(True)
        self._set_btn_style(enabled=True)
        self.status_label.setText("「変換する」ボタンを押してください")
        self.status_label.setStyleSheet(f"color: {SUBTEXT}; font-size: 12px;")

    def _pick_cover(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "カバー画像を選択", str(Path.home()),
            "画像 (*.jpg *.jpeg *.png);;すべてのファイル (*.*)",
        )
        if path:
            self._cover_path = path
            self.cover_name_label.setText(Path(path).name)
            self.cover_name_label.setStyleSheet(f"color: {TEXT}; font-size: 11px;")

    def _start_convert(self):
        if not self._input_path:
            return
        self.convert_btn.setEnabled(False)
        self._set_btn_style(enabled=False)
        self.progress.setVisible(True)
        self.status_label.setText("変換中…")

        self._worker = ConvertWorker(
            self._input_path,
            self.title_edit.text(),
            self.author_edit.text(),
            self._cover_path,
            vertical=self.vertical_chk.isChecked(),
        )
        self._worker.finished.connect(self._on_success)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_success(self, out_path: str):
        self.progress.setVisible(False)
        self.status_label.setText(f"✓ 完了: {Path(out_path).name}")
        self.status_label.setStyleSheet(f"color: {SUCCESS}; font-size: 12px;")
        self.convert_btn.setEnabled(True)
        self._set_btn_style(enabled=True)

        reply = QMessageBox.question(
            self, "変換完了",
            f"EPUBを保存しました。\n{out_path}\n\nフォルダを開きますか？",
        )
        if reply == QMessageBox.StandardButton.Yes:
            import subprocess
            subprocess.run(["open", "-R", out_path])

    def _on_error(self, msg: str):
        self.progress.setVisible(False)
        self.status_label.setText(f"エラー: {msg}")
        self.status_label.setStyleSheet(f"color: {ERROR}; font-size: 12px;")
        self.convert_btn.setEnabled(True)
        self._set_btn_style(enabled=True)
        QMessageBox.critical(self, "変換エラー", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
