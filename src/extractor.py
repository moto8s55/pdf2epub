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
    raw = Path(txt_path).read_bytes()
    encoding = _detect_encoding(raw)
    text = raw.decode(encoding, errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    blocks: list[Block] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            # 空行は段落区切りとしてフラッシュ用マーカー
            blocks.append(Block(kind="__break__"))
            continue
        # 青空文庫の制御注記 ［＃…］ を除去
        stripped = re.sub(r"［＃[^］]*］", "", stripped).strip()
        if not stripped:
            continue
        # ルビ記法をHTMLに変換
        stripped = _convert_ruby(stripped)
        kind = _classify_text_line(stripped)
        blocks.append(Block(kind=kind, text=stripped))

    return _merge_paragraphs(blocks)


def _detect_encoding(raw: bytes) -> str:
    """バイト列からエンコーディングを自動検出"""
    # BOMチェック
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith(b"\xff\xfe"):
        return "utf-16-le"
    if raw.startswith(b"\xfe\xff"):
        return "utf-16-be"
    # chardetで検出
    try:
        import chardet
        result = chardet.detect(raw[:8192])
        enc = result.get("encoding") or "utf-8"
        # Shift-JIS系の統一
        if enc.lower() in ("shift_jis", "shift-jis", "sjis", "shift_jis_2004"):
            return "cp932"
        return enc
    except ImportError:
        pass
    # フォールバック: UTF-8 → CP932の順で試す
    for enc in ("utf-8", "cp932", "euc-jp", "iso-2022-jp"):
        try:
            raw.decode(enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue
    return "utf-8"


def _convert_ruby(text: str) -> str:
    """青空文庫ルビ記法をHTMLのrubyタグに変換

    対応形式:
      漢字《かんじ》         → <ruby>漢字<rt>かんじ</rt></ruby>
      ｜熟語《じゅくご》     → <ruby>熟語<rt>じゅくご</rt></ruby>
    """
    import re as _re
    # ｜base《ruby》 形式
    text = _re.sub(
        r"｜([^《]+)《([^》]+)》",
        lambda m: f"<ruby>{m.group(1)}<rt>{m.group(2)}</rt></ruby>",
        text,
    )
    # base《ruby》 形式（｜なし・漢字直前）
    text = _re.sub(
        r"([一-鿿㐀-䶿々〆〇ヶ]+)《([^》]+)》",
        lambda m: f"<ruby>{m.group(1)}<rt>{m.group(2)}</rt></ruby>",
        text,
    )
    return text


def _classify_by_size(size: float, text: str) -> str:
    if size >= 18:
        return "h1"
    if size >= 14:
        return "h2"
    if size >= 12 and len(text) < 60:
        return "h3"
    return "p"


def _classify_text_line(text: str) -> str:
    """Markdown風記法・青空文庫記法・行長で見出しを判定"""
    # Markdown記法
    if text.startswith("# "):
        return "h1"
    if text.startswith("## "):
        return "h2"
    if text.startswith("### "):
        return "h3"

    # 青空文庫の章見出しパターン → h1（チャプター分割の区切り）
    if re.search(
        r"^(第[一二三四五六七八九十百千\d]+[章編部篇節幕回巻]"
        r"|第[一二三四五六七八九十百千\d]+回"
        r"|[一二三四五六七八九十]+[、．\s]"
        r"|Chapter\s*\d+|CHAPTER\s*\d+)",
        text,
    ):
        return "h1"

    # 青空文庫の注釈・制御行は段落として扱う（見出しにしない）
    if text.startswith("［＃") or text.startswith("《") or text.startswith("｜"):
        return "p"

    # 短くて句読点がない行は小見出し候補（ただし記号のみの行は除外）
    if (len(text) <= 30
            and not re.search(r"[。、.,：…]", text)
            and re.search(r"[^\x00-\x7F]", text)   # 日本語を含む
            and not re.match(r"^[＊※◆◇■□▲△●○\-─━=]+$", text)):  # 区切り線除外
        return "h2"

    return "p"


def _merge_paragraphs(blocks: list[Block]) -> list[Block]:
    """空行で区切られた段落単位にまとめる"""
    merged: list[Block] = []
    buf: list[str] = []

    def flush():
        if buf:
            merged.append(Block(kind="p", text="".join(buf)))
            buf.clear()

    for b in blocks:
        if b.kind == "__break__":
            flush()
        elif b.kind == "p":
            # 同じ段落内の行を結合（日本語は空白なし）
            sep = "" if re.search(r"[^\x00-\x7F]", b.text) else " "
            buf.append((sep if buf else "") + b.text)
        else:
            flush()
            merged.append(b)

    flush()
    # __break__ ブロックを除去
    return [b for b in merged if b.kind != "__break__"]
