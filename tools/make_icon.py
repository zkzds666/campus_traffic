# -*- coding: utf-8 -*-
"""
生成应用图标：把界面里的标识（取景框 + 识别点）导出成多尺寸 .ico 与 png。

用法： python tools/make_icon.py

产物：
    assets/app.ico        多尺寸图标（16/24/32/48/64/128/256），用于窗口与桌面快捷方式
    assets/app_256.png    256 像素预览图
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from app import config
from app.ui import icons

ASSETS = os.path.join(BASE, "assets")
ICO = os.path.join(ASSETS, "app.ico")
PNG = os.path.join(ASSETS, "app_256.png")


def main():
    os.makedirs(ASSETS, exist_ok=True)
    app = QApplication(sys.argv)          # QPixmap 需要 QGuiApplication

    # 用当前强调色生成，浅色主题下的标识（深底白标）
    pm = icons.logo_pixmap(256, config.LIGHT["text"], "#FFFFFF")
    pm.save(PNG, "PNG")
    print("png  ->", PNG)

    from PIL import Image
    img = Image.open(PNG).convert("RGBA")
    img.save(ICO, format="ICO",
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                    (128, 128), (256, 256)])
    print("ico  ->", ICO, "%.1f KB" % (os.path.getsize(ICO) / 1024.0))


if __name__ == "__main__":
    main()
