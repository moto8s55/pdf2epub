"""BlockリストからEPUB3を生成するモジュール"""

import uuid
from pathlib import Path
from ebooklib import epub
from .extractor import Block


STYLE_HORIZONTAL = """\
body {
  font-family: "Hiragino Mincho ProN", "Yu Mincho", Georgia, serif;
  font-size: 1em;
  line-height: 1.8;
  margin: 1em 2em;
  color: #1a1a1a;
}
h1 { font-size: 1.8em; margin: 1.2em 0 0.4em; border-bottom: 1px solid #aaa; }
h2 { font-size: 1.4em; margin: 1em 0 0.3em; }
h3 { font-size: 1.15em; margin: 0.8em 0 0.2em; }
p  { text-indent: 1em; margin: 0.4em 0; }
figure { text-align: center; margin: 1em 0; }
figure img { max-width: 100%; height: auto; }
"""

STYLE_VERTICAL = """\
@charset "UTF-8";

html, body {
  -webkit-writing-mode: vertical-rl;
  -epub-writing-mode: vertical-rl;
  writing-mode: vertical-rl;
}
body {
  font-family: "Hiragino Mincho ProN", "Yu Mincho", serif;
  font-size: 1em;
  line-height: 2.0;
  margin: 1em;
  color: #1a1a1a;
}
h1 {
  font-size: 1.6em;
  margin: 0 1.2em 0 0.4em;
  border-right: 2px solid #aaa;
  padding-right: 0.4em;
}
h2 { font-size: 1.3em; margin: 0 1em 0 0.3em; }
h3 { font-size: 1.1em; margin: 0 0.8em 0 0.2em; }
p  { text-indent: 1em; margin: 0 0.4em; }
.tcy {
  -webkit-text-combine: horizontal;
  -epub-text-combine: horizontal;
  text-combine-upright: all;
}
ruby rt { font-size: 0.5em; }
figure { text-align: center; margin: 0 1em; }
figure img { max-height: 100%; width: auto; }
"""

# 後方互換のためデフォルトをHORIZONTALに
STYLE = STYLE_HORIZONTAL


def build_epub(
    blocks: list[Block],
    title: str,
    author: str,
    output_path: str,
    cover_image: str | None = None,
    vertical: bool = False,
) -> None:
    book = epub.EpubBook()
    book.set_identifier(str(uuid.uuid4()))
    book.set_title(title)
    book.set_language("ja")
    book.add_author(author)

    # 縦書き: ページ進行方向を右→左に設定
    if vertical:
        book.set_direction("rtl")
        book.add_metadata("OPF", "meta", "", {
            "property": "rendition:layout", "content": "reflowable"
        })
        book.add_metadata("OPF", "meta", "", {
            "property": "rendition:spread", "content": "landscape"
        })

    # スタイルシート
    style_content = STYLE_VERTICAL if vertical else STYLE_HORIZONTAL
    css = epub.EpubItem(
        uid="style",
        file_name="style.css",
        media_type="text/css",
        content=style_content.encode(),
    )
    book.add_item(css)

    # カバー画像
    if cover_image and Path(cover_image).exists():
        book.set_cover("cover.jpg", Path(cover_image).read_bytes())

    # ブロックが空の場合はプレースホルダーを追加
    if not blocks:
        from .extractor import Block as B
        blocks = [B(kind="p", text="（テキストコンテンツが検出されませんでした。スキャンPDFの場合はOCRが必要です）")]

    # チャプター分割（h1を区切りとして使用）
    chapters = _split_into_chapters(blocks)
    epub_chapters: list[epub.EpubHtml] = []
    image_items: dict[str, epub.EpubImage] = {}

    for idx, (chap_title, chap_blocks) in enumerate(chapters):
        html_body = _blocks_to_html(chap_blocks, book, image_items, vertical=vertical)
        chap = epub.EpubHtml(
            title=chap_title or f"Chapter {idx + 1}",
            file_name=f"chap_{idx:03d}.xhtml",
            lang="ja",
        )
        # 縦書き時はhtml要素にwriting-modeを直接付与（ビューア互換性向上）
        html_attrs = ' style="writing-mode:vertical-rl;-epub-writing-mode:vertical-rl;"' if vertical else ""
        chap.content = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"{html_attrs}>
<head>
  <meta charset="utf-8"/>
  <title>{chap_title or title}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
{html_body}
</body>
</html>""".encode()
        chap.add_item(css)
        book.add_item(chap)
        epub_chapters.append(chap)

    book.toc = tuple(epub.Link(c.file_name, c.title, c.title) for c in epub_chapters)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav"] + epub_chapters

    epub.write_epub(output_path, book)
    print(f"✓ 保存しました: {output_path}")


def _split_into_chapters(
    blocks: list[Block],
    max_blocks_per_chap: int = 120,
) -> list[tuple[str, list[Block]]]:
    chapters: list[tuple[str, list[Block]]] = []
    current_title = "はじめに"
    current: list[Block] = []

    for b in blocks:
        if b.kind == "h1" and current:
            chapters.append((current_title, current))
            current_title = b.text
            current = []
        else:
            current.append(b)
            # h1がない長いテキストは一定ブロック数で自動分割
            if len(current) >= max_blocks_per_chap and b.kind == "p":
                chapters.append((current_title, current))
                current_title = f"{current_title}（続き）"
                current = []

    if current:
        chapters.append((current_title, current))

    return chapters or [("", blocks)]


def _blocks_to_html(
    blocks: list[Block],
    book: epub.EpubBook,
    image_items: dict[str, epub.EpubImage],
    vertical: bool = False,
) -> str:
    parts: list[str] = []
    for b in blocks:
        if b.kind in ("h1", "h2", "h3"):
            text = _apply_tcy(_esc(b.text)) if vertical else _esc(b.text)
            parts.append(f"<{b.kind}>{text}</{b.kind}>")
        elif b.kind == "p":
            text = _apply_tcy(_esc(b.text)) if vertical else _esc(b.text)
            parts.append(f"<p>{text}</p>")
        elif b.kind == "image" and b.image_path:
            item = _add_image(b.image_path, book, image_items)
            if item:
                parts.append(
                    f'<figure><img src="{item.file_name}" alt=""/></figure>'
                )
    return "\n".join(parts)


def _apply_tcy(text: str) -> str:
    """縦中横: 半角数字2桁・英略語などを横向きに表示"""
    import re
    # 2桁以内の半角数字を縦中横に
    return re.sub(
        r"(\d{1,2})",
        lambda m: f'<span class="tcy">{m.group(1)}</span>',
        text,
    )


def _add_image(
    path: str,
    book: epub.EpubBook,
    cache: dict[str, epub.EpubImage],
) -> epub.EpubImage | None:
    if path in cache:
        return cache[path]
    p = Path(path)
    if not p.exists():
        return None
    ext = p.suffix.lower().lstrip(".")
    media = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif"}.get(ext, "image/jpeg")
    item = epub.EpubImage(
        uid=p.name,
        file_name=f"images/{p.name}",
        media_type=media,
        content=p.read_bytes(),
    )
    book.add_item(item)
    cache[path] = item
    return item


def _esc(text: str) -> str:
    """テキストをHTMLエスケープする。rubyタグは保護する。"""
    import re
    # rubyタグ部分を一時プレースホルダーに退避
    ruby_tags = []
    def save_ruby(m):
        ruby_tags.append(m.group(0))
        return f"\x00RUBY{len(ruby_tags)-1}\x00"
    protected = re.sub(r"<ruby>.*?</ruby>", save_ruby, text, flags=re.DOTALL)
    # 通常のエスケープ
    escaped = protected.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # rubyタグを復元
    for i, tag in enumerate(ruby_tags):
        escaped = escaped.replace(f"\x00RUBY{i}\x00", tag)
    return escaped
