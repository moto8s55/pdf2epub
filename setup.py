"""
py2app build script
使い方:
  python setup.py py2app
"""
from setuptools import setup

APP = ["gui.py"]
DATA_FILES = []
OPTIONS = {
    "argv_emulation": False,
    "iconfile": "assets/icon.icns",   # アイコンがあれば使用
    "plist": {
        "CFBundleName": "pdf2epub",
        "CFBundleDisplayName": "pdf2epub",
        "CFBundleIdentifier": "com.moto8s55.pdf2epub",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "NSHumanReadableCopyright": "© 2026 moto8s55",
        "NSHighResolutionCapable": True,
        # Finderからのファイルドロップを受け付ける
        "CFBundleDocumentTypes": [
            {
                "CFBundleTypeName": "PDF Document",
                "CFBundleTypeExtensions": ["pdf"],
                "CFBundleTypeRole": "Viewer",
            },
            {
                "CFBundleTypeName": "Text Document",
                "CFBundleTypeExtensions": ["txt", "md"],
                "CFBundleTypeRole": "Viewer",
            },
        ],
        "QT_QPA_PLATFORM_PLUGIN_PATH": "@executable_path/../Resources/lib/python3.12/PyQt6/Qt6/plugins/platforms",
    },
    "packages": ["PyQt6", "fitz", "ebooklib", "bs4", "lxml", "src"],
    "excludes": ["tkinter", "matplotlib", "numpy", "scipy"],
    "qt_plugins": ["platforms/libqcocoa.dylib"],
}

setup(
    app=APP,
    name="pdf2epub",
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
