# -*- coding: utf-8 -*-
"""
校园交通智能感知与预警系统 —— 启动入口

运行方式：
    python run.py

演示账号：
    admin / admin123    管理员（全部功能）
    user  / user123     普通用户（监控、问答、告警、总览）
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from app.config import APP_NAME, VERSION
from app.core.db import Database
from app.state import AppState
from app import theme
from app.ui.login import LoginWindow
from app.ui.main_window import MainWindow


def fit_to_screen(win, max_w=1440, max_h=900):
    """按屏幕可用区域给出合适的窗口尺寸（留出边距，避免超出屏幕）"""
    geo = QApplication.desktop().availableGeometry()
    w = min(max_w, max(1180, geo.width() - 120))
    h = min(max_h, max(760, geo.height() - 80))
    return w, h


class Application(object):
    """负责登录窗口与主窗口之间的切换"""

    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setApplicationName(APP_NAME)
        self.app.setApplicationVersion(VERSION)
        icon_path = os.path.join(BASE, "assets", "app.ico")
        if os.path.isfile(icon_path):
            self.app.setWindowIcon(QIcon(icon_path))

        self.db = Database()
        saved_theme = self.db.get("theme", "light") or "light"
        theme.apply(self.app, saved_theme)
        self.state = AppState(self.db)
        self.login = None
        self.window = None
        self._show_login()

    def _show_login(self):
        self.login = LoginWindow(self.state)
        self.login.logged_in.connect(self._on_login)
        self.login.show()
        self._center(self.login)

    def _on_login(self, user):
        self.login.hide()
        self.window = MainWindow(self.state)
        self.window.logged_out.connect(self._on_logout)
        self.window.resize(*fit_to_screen(self.window))
        self.window.show()
        self._center(self.window)

    def _on_logout(self):
        self.window = None
        self.state.user = None
        self._show_login()

    @staticmethod
    def _center(win):
        geo = win.frameGeometry()
        screen = QApplication.desktop().availableGeometry().center()
        geo.moveCenter(screen)
        win.move(geo.topLeft())

    def run(self):
        return self.app.exec_()


if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    sys.exit(Application().run())
