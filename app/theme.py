# -*- coding: utf-8 -*-
"""
全局样式：对齐 DSH（DeepSeek Harness）设计系统，支持浅色 / 暗色两套主题。

令牌来源（dsh 的 design-platform.css）：
  字体栈   -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', ...
  中性色   neutral-bluish 色阶（00 #FFFFFF → 1000 #0F1115）
  品牌色   deepseek-500 #4176E6（浅色）/ deepseek-400 #7AAAFF（暗色）
  圆角     8 / 12 / 16 / 20 / 28
  视觉策略 面板 + 1px 低对比描边，不用重投影；主按钮浅色主题近黑、暗色主题反转为浅色

字号阶梯：页面标题 32 / 卡片标题 16 / 正文 15 / 次要 13 / 说明 12 / 指标 34
"""
import os

from PyQt5.QtGui import QFont, QFontDatabase

from .config import DATA_DIR, C
from . import config as app_config

FONT_STACK = ["Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC"]
FONT_FAMILY = "Segoe UI"

MODE = "light"


def _pick_font():
    try:
        families = set(QFontDatabase().families())
        for name in FONT_STACK:
            if name in families:
                return name
    except Exception:
        pass
    return "Microsoft YaHei"


def _ui_dir():
    folder = os.path.join(DATA_DIR, "ui")
    if not os.path.isdir(folder):
        os.makedirs(folder)
    return folder


# ------------------------------------------------------------------ 图形资源
def _ensure_check_icon(color="#FFFFFF"):
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap
    name = "check_%s.png" % color.lstrip("#").lower()
    path = os.path.join(_ui_dir(), name)
    if os.path.isfile(path):
        return path.replace("\\", "/")
    pm = QPixmap(18, 18)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidth(2.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawPolyline(QPoint(4, 9), QPoint(8, 13), QPoint(14, 5))
    p.end()
    pm.save(path, "PNG")
    return path.replace("\\", "/")


def _ensure_arrow_icons(color="#81858C"):
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap
    tag = color.lstrip("#").lower()
    up = os.path.join(_ui_dir(), "arrow_up_%s.png" % tag)
    down = os.path.join(_ui_dir(), "arrow_down_%s.png" % tag)
    if not (os.path.isfile(up) and os.path.isfile(down)):
        for path, flip in ((up, False), (down, True)):
            pm = QPixmap(12, 12)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            pen = QPen(QColor(color))
            pen.setWidth(1.8)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            if not flip:
                p.drawPolyline(QPointF(2.5, 8), QPointF(6, 4.5), QPointF(9.5, 8))
            else:
                p.drawPolyline(QPointF(2.5, 4), QPointF(6, 7.5), QPointF(9.5, 4))
            p.end()
            pm.save(path, "PNG")
    return up.replace("\\", "/"), down.replace("\\", "/")


# ------------------------------------------------------------------ 样式表
def build_qss(font, check, arrow_up, arrow_down, icon_color):
    c = dict(C)
    c.update(font=font, font_cjk="Microsoft YaHei", check=check,
             arrow_up=arrow_up, arrow_down=arrow_down)
    return """
* {{ outline: none; }}
QWidget {{
    font-family: "{font}", "{font_cjk}";
    font-size: 15px;
    color: {text};
}}
QMainWindow, #Root {{
    background: {bg};
}}
#Stack {{
    background: {bg};
}}

/* ===================== 侧边栏 ===================== */
#Sidebar {{
    background: {sidebar};
    border: none;
    border-right: 1px solid {line_soft};
}}
#BrandBox {{ background: {sidebar}; border: none; }}
QScrollArea#NavScroll {{ background: transparent; border: none; }}
#NavGroup {{ color: {text_3}; font-size: 12px; font-weight: 600; }}
#SidebarFoot {{
    color: {text_3};
    font-size: 12px;
    border-top: 1px solid {line_soft};
}}

/* ===================== 顶栏 ===================== */
#Header {{ background: transparent; border: none; }}
#PagePath {{ font-size: 13px; color: {text_3}; }}
#HeaderClock {{ font-size: 13px; color: {text_2}; }}
#RoleChip {{
    background: {brand_soft};
    color: {brand};
    border-radius: 12px;
    font-size: 13px;
    font-weight: 600;
    padding: 6px 14px;
}}
#UserName {{ font-size: 14px; font-weight: 600; color: {text}; }}
QPushButton#IconBtn {{
    background: transparent;
    border: none;
    border-radius: 9px;
    padding: 6px;
}}
QPushButton#IconBtn:hover {{ background: {fill}; }}

/* ===================== 面板 / 卡片 ===================== */
QFrame#Card, QFrame#StatCard {{
    background: {card};
    border: 1px solid {line_soft};
    border-radius: 16px;
}}
#CardTitle {{ font-size: 16px; font-weight: 600; color: {text}; }}
#CardHint {{ font-size: 13px; color: {text_3}; }}
#StatLabel {{ font-size: 14px; color: {text_2}; }}
#StatValue {{ font-size: 34px; font-weight: 600; color: {text}; }}
#StatUnit {{ font-size: 14px; color: {text_3}; }}
#PageTitle {{ font-size: 32px; font-weight: 600; color: {text}; }}
#PageDesc {{ font-size: 15px; color: {text_3}; }}
#Muted {{ color: {text_3}; font-size: 13px; }}

/* ===================== 按钮 ===================== */
QPushButton#Primary {{
    background: {primary};
    color: {primary_fg};
    border: none;
    border-radius: 10px;
    padding: 9px 20px;
    font-size: 15px;
    font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {primary_d}; }}
QPushButton#Primary:disabled {{ background: {text_3}; color: {card}; }}

QPushButton#Ghost {{
    background: {card};
    color: {text};
    border: 1px solid {line};
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 15px;
}}
QPushButton#Ghost:hover {{ background: {fill}; }}

QPushButton#Danger {{
    background: {card};
    color: {red};
    border: 1px solid {red};
    border-radius: 10px;
    padding: 9px 16px;
    font-size: 15px;
    font-weight: 600;
}}
QPushButton#Danger:hover {{ background: {fill}; }}

QPushButton#LinkBtn {{
    background: transparent;
    border: none;
    color: {brand};
    font-size: 14px;
    padding: 4px 0;
}}

/* ===================== 输入控件 ===================== */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateTimeEdit {{
    background: {card};
    border: 1px solid {line};
    border-radius: 10px;
    padding: 6px 12px;
    font-size: 15px;
    color: {text};
    min-height: 24px;
    selection-background-color: {brand};
    selection-color: {card};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {brand};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border: 1px solid {text_3};
}}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    border: 1px solid {line_soft};
    background: {card};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: {fill};
    selection-color: {text};
    outline: none;
    font-size: 15px;
}}
QSpinBox, QDoubleSpinBox {{ padding-right: 26px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border; subcontrol-position: top right;
    width: 24px; height: 16px; border: none; background: transparent;
    margin: 5px 4px 0 0;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right;
    width: 24px; height: 16px; border: none; background: transparent;
    margin: 0 4px 5px 0;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({arrow_up}); width: 11px; height: 11px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({arrow_down}); width: 11px; height: 11px;
}}
QCheckBox {{ font-size: 15px; color: {text}; spacing: 8px; }}
QCheckBox::indicator {{
    width: 22px; height: 22px;
    border: 1.5px solid {text_3};
    border-radius: 6px;
    background: {card};
}}
QCheckBox::indicator:checked {{
    background: {primary};
    border: 1.5px solid {primary};
    image: url({check});
}}
QSlider::groove:horizontal {{ height: 4px; background: {fill}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 18px; height: 18px; margin: -7px 0;
    background: {card}; border-radius: 9px; border: 1px solid {line};
}}
QSlider::sub-page:horizontal {{ background: {primary}; border-radius: 2px; }}

/* ===================== 表格 ===================== */
QTableWidget {{
    background: transparent;
    border: none;
    gridline-color: transparent;
    font-size: 14px;
}}
QTableWidget::item {{
    padding: 10px 8px;
    border-bottom: 1px solid {line_soft};
}}
QTableWidget::item:selected {{
    background: {table_sel};
    color: {text};
}}
QHeaderView {{
    background: transparent;
    border: none;
}}
QHeaderView::section {{
    background: transparent;
    color: {text_3};
    border: none;
    border-bottom: 1px solid {line_soft};
    padding: 10px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}
QTableWidget {{ background: transparent; }}
QAbstractScrollArea {{ background: transparent; }}

/* ===================== 滚动条 ===================== */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {text_3}; border-radius: 4px; min-height: 40px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{
    background: {text_3}; border-radius: 4px; min-width: 40px;
}}

/* ===================== 其它 ===================== */
#VideoBox {{ background: {video_bg}; border-radius: 12px; }}
#Divider {{ background: {line_soft}; border: none; }}
#StatusBar {{ background: transparent; color: {text_3}; font-size: 12px; }}
QToolTip {{
    background: {text};
    color: {card};
    border: none;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 13px;
}}
QMessageBox {{ background: {card}; }}
QMessageBox QLabel {{ font-size: 15px; }}
QDialog {{ background: {card}; }}
""".format(**c)


def apply(app, mode=None):
    """把当前（或指定）主题应用到整个应用"""
    global MODE
    if mode:
        MODE = mode
    app_config.set_mode(MODE)
    font = _pick_font()
    app.setFont(QFont(font, 10))
    check = _ensure_check_icon(C["primary_fg"])
    up, down = _ensure_arrow_icons(C["text_3"])
    app.setStyleSheet(build_qss(font, check, up, down, C["text_3"]))


# 兼容旧调用：apply_theme(app) / apply_theme(app, "dark")
apply_theme = apply


def set_mode(mode):
    """切换主题并立即重新应用样式（页面重建由 MainWindow 负责）"""
    global MODE
    MODE = "dark" if str(mode).lower() == "dark" else "light"
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance()
    if app is not None:
        apply(app, MODE)
    return MODE


def is_dark():
    return MODE == "dark"
