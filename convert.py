#!/usr/bin/env python3
"""
pdf2epub — PDFやテキストをリフロー型EPUBに変換するCLIツール

使い方:
  python convert.py input.pdf --title "書名" --author "著者名"
  python convert.py input.txt --title "書名"
  python convert.py input.pdf --output my_book.epub
"""

import argparse
import sys
from pathlib import Path
from src.extractor import extract_pdf, extract_txt
from src.builder import build_epub


def main():
    parser = argparse.ArgumentParser(description="PDF/TXTをEPUBに変換します")
    parser.add_argument("input", help="入力ファイル (.pdf または .txt)")
    parser.add_argument("--title", default="", help="書名（省略時はファイル名）")
    parser.add_argument("--author", default="Unknown", help="著者名")
    parser.add_argument("--output", default="", help="出力EPUBパス（省略時は自動命名）")
    parser.add_argument("--cover", default="", help="カバー画像パス（省略可）")
    parser.add_argument("--vertical", action="store_true", help="縦書きEPUBとして出力")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"エラー: ファイルが見つかりません: {input_path}", file=sys.stderr)
        sys.exit(1)

    title = args.title or input_path.stem
    output_path = args.output or str(input_path.with_suffix(".epub"))

    print(f"変換中: {input_path} → {output_path}")
    print(f"  タイトル: {title} / 著者: {args.author}")

    ext = input_path.suffix.lower()
    if ext == ".pdf":
        blocks = extract_pdf(str(input_path))
    elif ext in (".txt", ".md"):
        blocks = extract_txt(str(input_path))
    else:
        print(f"エラー: 未対応の形式です: {ext}", file=sys.stderr)
        sys.exit(1)

    print(f"  抽出ブロック数: {len(blocks)}")
    print(f"  書字方向: {'縦書き' if args.vertical else '横書き'}")
    build_epub(
        blocks=blocks,
        title=title,
        author=args.author,
        output_path=output_path,
        cover_image=args.cover or None,
        vertical=args.vertical,
    )


if __name__ == "__main__":
    main()
