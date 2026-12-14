# -*- coding: utf-8 -*-
"""生成文档用截图：浅色主界面 + 暗色界面各一套。"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
from PyQt5.QtWidgets import QApplication
from app import theme
from app.core.db import Database
from app.state import AppState
from app.ui.login import LoginWindow
from app.ui.main_window import MainWindow

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "docs", "screenshots")
DARK_OUT = os.path.join(OUT, "dark")
app = QApplication(sys.argv)

def pump(sec=1.0):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.01)

def shoot(mode):
    theme.apply(app, mode)
    os.makedirs(DARK_OUT if mode == "dark" else OUT, exist_ok=True)
    target = DARK_OUT if mode == "dark" else OUT
    st = AppState(Database())
    login = LoginWindow(st); login.resize(1040, 660); login.show(); pump(0.6)
    login.grab().save(os.path.join(target, "00_login.png"), "PNG")
    login.close()
    st.login("admin", "admin123")
    win = MainWindow(st); win.resize(1440, 900); win.show(); pump(1.4)
    pages = [("01_dashboard", "dashboard"), ("02_monitor", "monitor"),
             ("03_assistant", "assistant"), ("04_alerts", "alerts"),
             ("05_analytics", "analytics"), ("06_model", "model"),
             ("07_rules", "rules"), ("08_users", "users"),
             ("09_logs", "logs"), ("10_settings", "settings")]
    for name, key in pages:
        win.switch_page(key); pump(0.9)
        win.grab().save(os.path.join(target, name + ".png"), "PNG")
    win.shutdown()
    print("captured", mode, "->", target)

shoot("light")
shoot("dark")
