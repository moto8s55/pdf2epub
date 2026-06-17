#!/bin/bash
export QT_QPA_PLATFORM_PLUGIN_PATH=/Users/moto8/anaconda3/lib/python3.12/site-packages/PyQt6/Qt6/plugins/platforms
cd "$(dirname "$0")"
python gui.py
