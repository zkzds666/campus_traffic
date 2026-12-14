# -*- coding: utf-8 -*-
"""
界面预览工具（开发用）：离屏渲染所有页面并保存 PNG，便于检查排版。

用法： python tools/preview.py
输出： tools/shots/*.png
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\\Windows\\Fonts")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from PyQt5.QtWidgets import QApplication

from app.core.db import Database
from app.state import AppState
from app.theme import apply_theme
from app import theme
from app.ui.login import LoginWindow
from app.ui.main_window import MainWindow

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
if not os.path.isdir(OUT):
    os.makedirs(OUT)


def pump(app, seconds=1.2):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def main():
    mode = "light"
    for i, a in enumerate(sys.argv[1:]):
        if a == "--mode" and i + 2 <= len(sys.argv[1:]):
            mode = sys.argv[i + 2]
    app = QApplication(sys.argv)
    theme.apply(app, mode)
    db = Database()
    state = AppState(db)

    login = LoginWindow(state)
    login.resize(1040, 660)
    login.show()
    pump(app, 0.6)
    login.grab().save(os.path.join(OUT, "00_login_%s.png" % mode), "PNG")
    print("shot login")

    state.login("admin", "admin123")
    win = MainWindow(state)
    win.resize(1440, 900)
    win.show()
    pump(app, 2.0)

    keys = ["dashboard", "monitor", "assistant", "alerts", "analytics",
            "model", "rules", "users", "logs", "settings"]
    for i, key in enumerate(keys, start=1):
        win.switch_page(key)
        pump(app, 1.4)
        name = "%02d_%s_%s.png" % (i, mode, key)
        win.grab().save(os.path.join(OUT, name), "PNG")
        print("shot", name)

    win.shutdown()
    print("done ->", OUT)


if __name__ == "__main__":
    main()
