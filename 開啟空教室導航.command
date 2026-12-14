#!/bin/zsh
# 在 Finder 雙擊就能開程式。環境放在桌面外面（桌面裡的 .venv 會被 macOS 標成隱藏，Qt 就打不開）
cd "$(dirname "$0")" && ~/.local/share/classroom-nav-venv/bin/python main.py
