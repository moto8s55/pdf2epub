# pdf2epub

PDFやテキストファイルをリフロー型EPUB3に変換するPythonツールです。

## セットアップ

```bash
pip install -r requirements.txt
```

## 使い方

```bash
# PDFを変換
python convert.py input.pdf --title "書名" --author "著者名"

# テキストファイルを変換
python convert.py input.txt --title "書名" --author "著者名"

# 出力先を指定
python convert.py input.pdf --output output/mybook.epub

# カバー画像を指定
python convert.py input.pdf --cover cover.jpg
```

## テキストファイルの見出し記法

```
# 章タイトル（h1 / チャプター区切り）
## 節タイトル（h2）
### 小節タイトル（h3）
```

## GitHub Actions による自動変換

`input/` フォルダにPDF/TXTをpushすると自動でEPUBに変換され、
GitHub Releasesにアップロードされます。

## ファイル構成

```
pdf2epub/
├── convert.py          # CLIエントリーポイント
├── src/
│   ├── extractor.py    # テキスト抽出・構造解析
│   └── builder.py      # EPUB3生成
├── .github/workflows/
│   └── convert.yml     # GitHub Actions
├── input/              # 変換対象ファイルを置くフォルダ
└── output/             # 生成されたEPUBの出力先
```

## 注意

- スキャンPDF（画像のみ）はOCRが別途必要です
- 日本語フォントはEPUBビューアー側のものを使用します
