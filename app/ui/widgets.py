# -*- coding: utf-8 -*-
"""通用界面组件：卡片、指标卡、折线/柱状/环形图、视频控件、表格等。"""
import math

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import (QBrush, QColor, QFont, QImage, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPixmap)
from PyQt5.QtWidgets import (QAbstractItemView, QButtonGroup, QFrame, QHBoxLayout,
                             QHeaderView, QLabel, QPushButton, QSizePolicy,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..config import C
from ..theme import FONT_FAMILY

try:
    import cv2
except Exception:                                          # pragma: no cover
    cv2 = None


def vbox(widget, m=(0, 0, 0, 0), spacing=0):
    lay = QVBoxLayout(widget)
    lay.setContentsMargins(*m)
    lay.setSpacing(spacing)
    return lay


def hbox(widget, m=(0, 0, 0, 0), spacing=0):
    lay = QHBoxLayout(widget)
    lay.setContentsMargins(*m)
    lay.setSpacing(spacing)
    return lay


def add_shadow(widget, blur=28, alpha=16, dy=5):
    """iOS 风格柔和投影：卡片靠阴影浮起，不画描边"""
    from PyQt5.QtWidgets import QGraphicsDropShadowEffect
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setColor(QColor(0, 0, 0, alpha))
    eff.setOffset(0, dy)
    widget.setGraphicsEffect(eff)
    return widget


def label(text, size=15, color=None, bold=False, parent=None):
    lb = QLabel(text, parent)
    lb.setStyleSheet("font-size:%dpx; font-weight:%s; color:%s; background:transparent;"
                     % (size, "bold" if bold else "normal", color or C["text"]))
    return lb


def restyle(widget, size, color, bold=False):
    """主题切换后重新给写死颜色的 QLabel 上色"""
    if widget is None:
        return
    widget.setStyleSheet(
        "font-size:%dpx; font-weight:%s; color:%s; background:transparent;"
        % (size, "bold" if bold else "normal", color))


def divider(parent=None, color=None, height=1):
    ln = QFrame(parent)
    ln.setObjectName("Divider")
    ln.setFixedHeight(height)
    ln.setStyleSheet("background:%s; border:none;" % (color or C["line"]))
    return ln


# =============================================================== 卡片
class Card(QFrame):
    def __init__(self, title="", hint="", parent=None, padding=(20, 18, 20, 18)):
        super(Card, self).__init__(parent)
        self.setObjectName("Card")
        lay = vbox(self, padding, 12)
        self.header = QHBoxLayout()
        self.header.setContentsMargins(0, 0, 0, 0)
        self.header.setSpacing(8)
        self.title_label = label(title, 16, C["text"], True)
        self.hint_label = label(hint, 13, C["text_3"])
        self.header.addWidget(self.title_label)
        self.header.addWidget(self.hint_label)
        self.header.addStretch(1)
        if title:
            lay.addLayout(self.header)
        self.body = vbox(None, spacing=8)
        lay.addLayout(self.body, 1)

    def add_header_widget(self, w):
        self.header.addWidget(w)

    def add(self, w, stretch=0):
        self.body.addWidget(w, stretch)


# =============================================================== 指标卡
class StatCard(QFrame):
    """指标卡：左侧色块图标 + 大号数字，iOS 风格"""

    def __init__(self, title, value="0", unit="", accent=None, icon="", delta="", parent=None):
        super(StatCard, self).__init__(parent)
        self.setObjectName("StatCard")
        self.accent = accent or C["brand"]
        lay = hbox(self, (20, 18, 20, 18), 14)

        box = QLabel(icon or "•")
        box.setFixedSize(44, 44)
        box.setAlignment(Qt.AlignCenter)
        c = QColor(self.accent)
        box.setStyleSheet(
            "background: rgba(%d,%d,%d,0.10); color:%s; border-radius:12px;"
            " font-size:18px; font-weight:600;"
            % (c.red(), c.green(), c.blue(), self.accent))
        lay.addWidget(box, 0, Qt.AlignTop)

        col = QWidget()
        cl = vbox(col, (0, 0, 0, 0), 2)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.title_label = label(title, 14, C["text_2"])
        self.delta_label = label(delta, 13, C["text_3"])
        row.addWidget(self.title_label)
        row.addStretch(1)
        row.addWidget(self.delta_label)
        cl.addLayout(row)

        vrow = QHBoxLayout()
        vrow.setContentsMargins(0, 0, 0, 0)
        vrow.setSpacing(5)
        self.value_label = label(value, 34, C["text"], True)
        self.unit_label = label(unit, 14, C["text_3"])
        vrow.addWidget(self.value_label)
        vrow.addWidget(self.unit_label, 0, Qt.AlignBottom)
        vrow.addStretch(1)
        cl.addLayout(vrow)
        cl.addStretch(1)
        lay.addWidget(col, 1)

    def set_value(self, value, unit=None, delta=None):
        self.value_label.setText(str(value))
        if unit is not None:
            self.unit_label.setText(unit)
        if delta is not None:
            self.delta_label.setText(delta)


def _nice_max(value):
    """把最大值向上取到 1/2/2.5/5 × 10^n，坐标刻度更好读"""
    if value <= 0:
        return 1.0
    import math as _m
    exp = _m.floor(_m.log10(value))
    base = 10 ** exp
    for mult in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        cand = base * mult
        if cand >= value * 1.02:
            return float(cand)
    return float(base * 10)


# =============================================================== 折线图
class LineChart(QWidget):
    def __init__(self, parent=None, height=150, smooth=True, show_area=True):
        super(LineChart, self).__init__(parent)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.labels = []
        self.series = []          # [(name, values, color)]
        self.smooth = smooth
        self.show_area = show_area
        self.pad_l, self.pad_r, self.pad_t, self.pad_b = 44, 12, 18, 28

    def set_data(self, labels, series):
        self.labels = list(labels)
        self.series = [(n, list(v), c) for n, v, c in series]
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("transparent"))
        if not self.series or not self.labels:
            return
        plot = QRectF(self.pad_l, self.pad_t, w - self.pad_l - self.pad_r,
                      h - self.pad_t - self.pad_b)
        vmax = _nice_max(max([max(v) for _, v, _ in self.series if v] + [1]))
        steps = 4
        # 网格
        p.setPen(QPen(QColor(C["grid"]), 1))
        for i in range(steps + 1):
            y = plot.top() + plot.height() * i / steps
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        # 轴标签
        p.setFont(QFont(FONT_FAMILY, 9))
        p.setPen(QColor(C["text_3"]))
        for i in range(steps + 1):
            y = plot.top() + plot.height() * i / steps
            val = vmax * (1 - i / float(steps))
            p.drawText(QRectF(0, y - 9, self.pad_l - 10, 18),
                       Qt.AlignRight | Qt.AlignVCenter, "%d" % round(val))
        n = len(self.labels)
        step = max(1, int(math.ceil(n / 8.0)))
        for i in range(0, n, step):
            x = plot.left() + plot.width() * (i / float(max(1, n - 1)))
            p.drawText(QRectF(x - 26, plot.bottom() + 6, 52, 18),
                       Qt.AlignCenter, self.labels[i])

        for name, vals, color in self.series:
            if not vals:
                continue
            pts = []
            for i, v in enumerate(vals):
                x = plot.left() + plot.width() * (i / float(max(1, len(vals) - 1)))
                y = plot.bottom() - plot.height() * (v / vmax)
                pts.append(QPointF(x, y))
            path = QPainterPath(pts[0])
            if self.smooth and len(pts) > 2:
                for i in range(1, len(pts)):
                    prev, cur = pts[i - 1], pts[i]
                    mx = (prev.x() + cur.x()) / 2.0
                    path.cubicTo(QPointF(mx, prev.y()), QPointF(mx, cur.y()), cur)
            else:
                for pt in pts[1:]:
                    path.lineTo(pt)
            fill = self.show_area and len(self.series) == 1
            if fill:
                area = QPainterPath(path)
                area.lineTo(pts[-1].x(), plot.bottom())
                area.lineTo(pts[0].x(), plot.bottom())
                area.closeSubpath()
                grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
                c = QColor(color)
                c.setAlpha(52)
                grad.setColorAt(0.0, c)
                c2 = QColor(color)
                c2.setAlpha(0)
                grad.setColorAt(1.0, c2)
                p.fillPath(area, QBrush(grad))
            p.setBrush(Qt.NoBrush)          # 关键：清掉上一次画点留下的画刷
            p.setPen(QPen(QColor(color), 2.6, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
            p.setBrush(QColor(color))
            p.setPen(QPen(QColor("#FFFFFF"), 1.5))
            for pt in pts[::max(1, len(pts) // 12)]:
                p.drawEllipse(pt, 3.0, 3.0)


# =============================================================== 柱状图
class BarChart(QWidget):
    def __init__(self, parent=None, height=150, color=None, horizontal=False):
        super(BarChart, self).__init__(parent)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.labels, self.values = [], []
        self.color = color or C["primary"]
        self.horizontal = horizontal
        self.pad_l, self.pad_r, self.pad_t, self.pad_b = 44, 14, 20, 28

    def set_data(self, labels, values, color=None):
        self.labels, self.values = list(labels), list(values)
        if color:
            self.color = color
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if not self.values:
            return
        plot = QRectF(self.pad_l, self.pad_t, w - self.pad_l - self.pad_r,
                      h - self.pad_t - self.pad_b)
        vmax = _nice_max(max(self.values + [1]))
        p.setFont(QFont(FONT_FAMILY, 9))
        p.setPen(QPen(QColor(C["grid"]), 1))
        for i in range(5):
            y = plot.top() + plot.height() * i / 4.0
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        p.setPen(QColor(C["text_3"]))
        for i in range(5):
            y = plot.top() + plot.height() * i / 4.0
            p.drawText(QRectF(0, y - 9, self.pad_l - 10, 18), Qt.AlignRight | Qt.AlignVCenter,
                       "%d" % round(vmax * (1 - i / 4.0)))
        n = len(self.values)
        slot = plot.width() / float(n)
        bw = min(30, slot * 0.5)
        for i, v in enumerate(self.values):
            bh = plot.height() * (v / vmax)
            x = plot.left() + slot * i + (slot - bw) / 2.0
            y = plot.bottom() - bh
            grad = QLinearGradient(0, y, 0, plot.bottom())
            grad.setColorAt(0, QColor(self.color))
            c2 = QColor(self.color)
            c2.setAlpha(120)
            grad.setColorAt(1, c2)
            p.setBrush(QBrush(grad))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(x, y, bw, max(2, bh)), 4, 4)
            p.setPen(QColor(C["text_2"]))
            p.drawText(QRectF(x - 16, y - 20, bw + 32, 18), Qt.AlignCenter, str(v))
            p.setPen(QColor(C["text_3"]))
            p.drawText(QRectF(plot.left() + slot * i, plot.bottom() + 6, slot, 18),
                       Qt.AlignCenter, self.labels[i])


# =============================================================== 环形图
class DonutChart(QWidget):
    def __init__(self, parent=None, height=160, thickness=18):
        super(DonutChart, self).__init__(parent)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.segments = []        # [(label, value, color)]
        self.center_top = ""
        self.center_sub = ""
        self.thickness = thickness

    def set_data(self, segments, center_top="", center_sub=""):
        self.segments = [(l, float(v), c) for l, v, c in segments]
        self.center_top, self.center_sub = center_top, center_sub
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        side = min(w, h) - 8
        if side <= 10:
            return
        rect = QRectF((w - side) / 2.0, (h - side) / 2.0, side, side)
        total = sum(v for _, v, _ in self.segments) or 1.0
        start = 90 * 16
        for _, v, color in self.segments:
            span = -int(360 * 16 * (v / total))
            p.setPen(QPen(QColor(color), self.thickness, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(rect.adjusted(self.thickness / 2, self.thickness / 2,
                                    -self.thickness / 2, -self.thickness / 2), start, span)
            start += span
        p.setPen(QColor(C["text"]))
        p.setFont(QFont(FONT_FAMILY, 20, QFont.Bold))
        p.drawText(rect.adjusted(0, -10, 0, -10), Qt.AlignCenter, self.center_top)
        p.setFont(QFont(FONT_FAMILY, 10))
        p.setPen(QColor(C["text_3"]))
        p.drawText(rect.adjusted(0, 20, 0, 20), Qt.AlignCenter, self.center_sub)


class Legend(QWidget):
    """图例：色点 + 名称 + 数值"""

    def __init__(self, parent=None):
        super(Legend, self).__init__(parent)
        self.items = []
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(10)

    def set_items(self, items):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.items = items
        for name, value, color in items:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(9)
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet("background:%s; border-radius:5px;" % color)
            rl.addWidget(dot)
            rl.addWidget(label(name, 14, C["text_2"]))
            rl.addStretch(1)
            rl.addWidget(label(str(value), 14, C["text"], True))
            self.lay.addWidget(row)


class InlineLegend(QWidget):
    """横向图例：放在卡片标题行右侧，省一行高度"""

    def __init__(self, parent=None):
        super(InlineLegend, self).__init__(parent)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)

    def set_items(self, items, with_value=True):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for name, value, color in items:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(7)
            dot = QLabel()
            dot.setFixedSize(9, 9)
            dot.setStyleSheet("background:%s; border-radius:5px;" % color)
            rl.addWidget(dot)
            rl.addWidget(label(name, 13, C["text_2"]))
            if with_value:
                rl.addWidget(label(str(value), 13, C["text"], True))
            self.lay.addWidget(row)


class SegmentedControl(QWidget):
    """分段控件：多选一（用于外观 / 视图切换）"""

    changed = pyqtSignal(str)

    def __init__(self, options, parent=None):
        super(SegmentedControl, self).__init__(parent)
        self.setFixedHeight(40)
        self.setStyleSheet("background:%s; border:1px solid %s; border-radius:10px;"
                           % (C["fill"], C["line_soft"]))
        lay = hbox(self, (4, 4, 4, 4), 4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for i, (key, text) in enumerate(options):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._pick(k))
            self.group.addButton(btn, i)
            lay.addWidget(btn, 1)
            self.buttons.append((key, btn))
        self._current = options[0][0]
        self.set_current(self._current)

    def _style(self, btn, active):
        if active:
            btn.setStyleSheet(
                "QPushButton{background:%s; border:1px solid %s; border-radius:8px;"
                " font-size:14px; font-weight:600; color:%s;}"
                % (C["card"], C["line_soft"], C["text"]))
        else:
            btn.setStyleSheet(
                "QPushButton{background:transparent; border:1px solid transparent;"
                " border-radius:8px; font-size:14px; color:%s;}" % C["text_2"])

    def set_current(self, key, emit=False):
        for k, btn in self.buttons:
            self._style(btn, k == key)
            btn.setChecked(k == key)
        self._current = key
        if emit:
            self.changed.emit(key)

    def _pick(self, key):
        self.set_current(key)
        self.changed.emit(key)

    def current_key(self):
        return self._current


# =============================================================== 视频控件
class VideoView(QLabel):
    """显示 BGR 帧的控件：等比缩放 + 深色底 + 左上角状态条"""

    clicked = pyqtSignal()

    def __init__(self, parent=None, min_height=300, placeholder="等待视频源接入…"):
        super(VideoView, self).__init__(parent)
        self.setObjectName("VideoBox")
        self.setMinimumHeight(min_height)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet("background:%s; border-radius:12px;" % C["video_bg"])
        self.placeholder = placeholder
        self.hint = label(placeholder, 13, C["text_3"])
        self.hint.setAlignment(Qt.AlignCenter)
        self._pix = None
        self._overlay_text = ""
        self._badge_text = ""

    def set_badge(self, text):
        self._badge_text = text
        self.update()

    def set_frame(self, bgr):
        if bgr is None or cv2 is None:
            return
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        img = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
        self._pix = QPixmap.fromImage(img)
        self._render_pix()

    def resizeEvent(self, ev):
        super(VideoView, self).resizeEvent(ev)
        w = self.width()
        if w > 40 and self.height() > 40:
            target = min(int(w * 9 / 16.0), 400)
            if abs(self.height() - target) > 3:
                self.setFixedHeight(target)
        self._render_pix()

    def _render_pix(self):
        if self._pix is None:
            self.setText(self.placeholder)
            return
        scaled = self._pix.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(scaled)


# =============================================================== 小元素
class Badge(QLabel):
    def __init__(self, text="", color=None, bg=None, size=12, parent=None):
        super(Badge, self).__init__(text, parent)
        self.apply(color, bg, size)

    def apply(self, color=None, bg=None, size=12):
        color = color or C["primary"]
        self.setStyleSheet(
            "background:%s; color:%s; border-radius:9px; padding:4px 12px;"
            " font-size:%dpx; font-weight:600;" % (bg or self._tint(color), color, size))
        self.setAlignment(Qt.AlignCenter)

    @staticmethod
    def _tint(color):
        c = QColor(color)
        return "rgba(%d,%d,%d,0.12)" % (c.red(), c.green(), c.blue())


class IconBox(QLabel):
    """方形图标块（用文字/符号代替图标，避免额外资源）"""

    def __init__(self, text, color=None, size=40, bg=None, parent=None):
        super(IconBox, self).__init__(text, parent)
        color = color or C["primary"]
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:%s; color:%s; border-radius:12px;"
                           " font-size:%dpx; font-weight:600;"
                           % (bg or Badge._tint(color), color, int(size * 0.42)))


def make_table(headers, widths=None, row_height=44, stretch_last=True, stretch_col=None):
    from PyQt5.QtGui import QPalette
    tb = QTableWidget(0, len(headers))
    tb.setHorizontalHeaderLabels(headers)
    tb.verticalHeader().setVisible(False)
    tb.setShowGrid(False)
    tb.viewport().setAutoFillBackground(False)
    tb.horizontalHeader().setStyleSheet("background: transparent;")
    tb.setAlternatingRowColors(False)
    tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tb.setSelectionBehavior(QAbstractItemView.SelectRows)
    tb.setSelectionMode(QAbstractItemView.SingleSelection)
    tb.setFocusPolicy(Qt.NoFocus)
    tb.horizontalHeader().setHighlightSections(False)
    pal = tb.palette()
    pal.setColor(QPalette.Highlight, QColor(C["table_sel"]))
    pal.setColor(QPalette.HighlightedText, QColor(C["text"]))
    tb.setPalette(pal)
    tb.verticalHeader().setDefaultSectionSize(row_height)
    hh = tb.horizontalHeader()
    hh.setSectionResizeMode(QHeaderView.Fixed)
    if widths:
        for i, wd in enumerate(widths):
            tb.setColumnWidth(i, wd)
    if stretch_col is not None:
        hh.setStretchLastSection(False)
        hh.setSectionResizeMode(stretch_col, QHeaderView.Stretch)
    elif stretch_last:
        hh.setStretchLastSection(True)
    return tb


def cell(text, color=None, bold=False, align=Qt.AlignLeft, size=None):
    item = QTableWidgetItem(str(text))
    item.setForeground(QBrush(QColor(color or C["text"])))
    f = QFont(item.font())
    if size:
        f.setPointSize(size)
    f.setBold(bold)
    item.setFont(f)
    item.setTextAlignment(int(align | Qt.AlignVCenter))
    return item


def badge_item(text, color):
    """表格里的状态徽标单元格"""
    lb = Badge(text, color)
    lb.setStyleSheet(lb.styleSheet() + "margin-left:4px;")
    return lb
