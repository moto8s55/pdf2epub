"""PDF / TXT からテキスト構造を抽出するモジュール"""

import re
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class Block:
    """段落・見出しなどの構造単位"""
    kind: str  # "h1" | "h2" | "h3" | "p" | "image"
    text: str = ""
    image_path: str = ""


def extract_pdf(pdf_path: str) -> list[Block]:
    import fitz  # PyMuPDF

    doc = fitz.open(pdf_path)
    blocks: list[Block] = []
    image_dir = Path(pdf_path).parent / "_images"
    image_dir.mkdir(exist_ok=True)

    for page_num, page in enumerate(doc):
        # テキストブロック抽出（辞書形式）
        page_dict = page.get_text("dict")
        for block in page_dict["blocks"]:
            if block["type"] == 1:  # 画像
                xref = block.get("xref", 0)
                if xref:
                    img_data = doc.extract_image(xref)
                    ext = img_data["ext"]
                    img_path = image_dir / f"img_{page_num}_{xref}.{ext}"
                    img_path.write_bytes(img_data["image"])
                    blocks.append(Block(kind="image", image_path=str(img_path)))
                continue

            for line_group in block.get("lines", []):
                spans = line_group.get("spans", [])
                if not spans:
                    continue
                text = " ".join(s["text"] for s in spans).strip()
                if not text:
                    continue
                # フォントサイズで見出しを推定
                avg_size = sum(s["size"] for s in spans) / len(spans)
                kind = _classify_by_size(avg_size, text)
                blocks.append(Block(kind=kind, text=text))

    doc.close()
    return _merge_paragraphs(blocks)


def extract_txt(txt_path: str) -> list[Block]:
    text = Path(txt_path).read_text(encoding="utf-8", errors="replace")
    blocks: list[Block] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        kind = _classify_text_line(stripped)
        blocks.append(Block(kind=kind, text=stripped))
    return _merge_paragraphs(blocks)


def _classify_by_size(size: float, text: str) -> str:
    if size >= 18:
        return "h1"
    if size >= 14:
        return "h2"
    if size >= 12 and len(text) < 60:
        return "h3"
    return "p"


def _classify_text_line(text: str) -> str:
    """Markdown風記法や行長で見出しを判定"""
    if text.startswith("# "):
        return "h1"
    if text.startswith("## "):
        return "h2"
    if text.startswith("### "):
        return "h3"
    # 短くて句読点がない行は見出し候補
    if len(text) <= 30 and not re.search(r"[。、.,]", text):
        return "h2"
    return "p"


def _merge_paragraphs(blocks: list[Block]) -> list[Block]:
    """連続するpブロックを結合して段落にまとめる"""
    merged: list[Block] = []
    buf: list[str] = []

    def flush():
        if buf:
            merged.append(Block(kind="p", text="".join(buf)))
            buf.clear()

    for b in blocks:
        if b.kind == "p":
            # 日本語は空白なしで結合、英語はスペースで結合
            sep = "" if re.search(r"[^\x00-\x7F]", b.text) else " "
            buf.append((sep if buf else "") + b.text)
        else:
            flush()
            merged.append(b)

    flush()
    return merged
