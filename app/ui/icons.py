# -*- coding: utf-8 -*-
"""
界面图标：全部用 QPainter 现场绘制，不依赖任何图片资源。

统一规格：20×20 逻辑画布，2 倍渲染抗锯齿，1.7px 圆头描边，
颜色由调用方传入（未选中灰、选中近黑），所以深浅主题都不用换图。
"""
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap)

_CACHE = {}


def _pen(color, width=1.7):
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _canvas(size=20):
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2.0, 2.0)
    return pm, p


# ---------------------------------------------------------------- 图标绘制
def _dashboard(p):
    for x, y in ((2, 2), (11, 2), (2, 11), (11, 11)):
        p.drawRoundedRect(QRectF(x, y, 7, 7), 2, 2)


def _monitor(p):
    p.drawRoundedRect(QRectF(2, 4, 16, 12), 2.5, 2.5)
    path = QPainterPath(QPointF(8.5, 7.5))
    path.lineTo(13, 10)
    path.lineTo(8.5, 12.5)
    path.closeSubpath()
    p.drawPath(path)


def _assistant(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(2, 3, 16, 11), 3, 3)
    p.drawPath(path)
    p.drawLine(QPointF(7, 14), QPointF(7, 17.5))
    p.drawLine(QPointF(7, 17.5), QPointF(11, 14))
    for x in (7, 10, 13):
        p.drawPoint(QPointF(x, 8.5))


def _alerts(p):
    path = QPainterPath()
    path.moveTo(4, 14.5)
    path.lineTo(4, 9.5)
    path.cubicTo(4, 5.5, 6.5, 3, 10, 3)
    path.cubicTo(13.5, 3, 16, 5.5, 16, 9.5)
    path.lineTo(16, 14.5)
    path.lineTo(4, 14.5)
    p.drawPath(path)
    p.drawLine(QPointF(2.5, 14.5), QPointF(17.5, 14.5))
    p.drawLine(QPointF(8, 17), QPointF(12, 17))


def _analytics(p):
    p.drawLine(QPointF(3, 17), QPointF(17, 17))
    p.drawLine(QPointF(6, 17), QPointF(6, 10))
    p.drawLine(QPointF(10, 17), QPointF(10, 5))
    p.drawLine(QPointF(14, 17), QPointF(14, 8))


def _model(p):
    top = QPainterPath(QPointF(10, 2.5))
    top.lineTo(17.5, 6.5)
    top.lineTo(10, 10.5)
    top.lineTo(2.5, 6.5)
    top.closeSubpath()
    p.drawPath(top)
    p.drawLine(QPointF(2.5, 10.5), QPointF(10, 14.5))
    p.drawLine(QPointF(10, 14.5), QPointF(17.5, 10.5))
    p.drawLine(QPointF(2.5, 14), QPointF(10, 18))
    p.drawLine(QPointF(10, 18), QPointF(17.5, 14))


def _rules(p):
    for y, kx in ((6, 12.5), (10, 7.5), (14, 14.5)):
        p.drawLine(QPointF(3, y), QPointF(17, y))
        p.setBrush(QColor(p.pen().color()))
        p.drawEllipse(QPointF(kx, y), 2.0, 2.0)
        p.setBrush(Qt.NoBrush)


def _users(p):
    p.drawEllipse(QPointF(10, 7), 3.4, 3.4)
    path = QPainterPath(QPointF(3.5, 17.5))
    path.cubicTo(3.5, 13.2, 6.4, 11.6, 10, 11.6)
    path.cubicTo(13.6, 11.6, 16.5, 13.2, 16.5, 17.5)
    p.drawPath(path)


def _logs(p):
    p.drawRoundedRect(QRectF(3, 2.5, 14, 15), 2, 2)
    for y in (6.5, 10, 13.5):
        p.drawLine(QPointF(6.5, y), QPointF(13.5, y))


def _settings(p):
    p.drawEllipse(QPointF(10, 10), 3.1, 3.1)
    import math
    for i in range(6):
        a = math.radians(i * 60)
        x1, y1 = 10 + 5.2 * math.cos(a), 10 + 5.2 * math.sin(a)
        x2, y2 = 10 + 7.4 * math.cos(a), 10 + 7.4 * math.sin(a)
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


_DRAW = {
    "dashboard": _dashboard,
    "monitor": _monitor,
    "assistant": _assistant,
    "alerts": _alerts,
    "analytics": _analytics,
    "model": _model,
    "rules": _rules,
    "users": _users,
    "logs": _logs,
    "settings": _settings,
}


def pixmap(name, color="#61666B", size=20):
    """按名字取图标（带缓存）"""
    key = (name, color, size)
    if key in _CACHE:
        return _CACHE[key]
    fn = _DRAW.get(name)
    if fn is None:
        pm = QPixmap(size * 2, size * 2)
        pm.fill(Qt.transparent)
        _CACHE[key] = pm
        return pm
    pm, p = _canvas(size)
    p.setPen(_pen(color))
    p.setBrush(Qt.NoBrush)
    fn(p)
    p.end()
    _CACHE[key] = pm
    return pm


def icon(name, color="#61666B", size=20):
    return QIcon(pixmap(name, color, size))


def chevron_pixmap(left=True, color="#61666B", size=16):
    """折叠按钮用的箭头"""
    key = ("chev", left, color, size)
    if key in _CACHE:
        return _CACHE[key]
    pm, p = _canvas(size)
    p.setPen(_pen(color, 1.6))
    if left:
        p.drawPolyline(QPointF(size * 0.62, size * 0.2), QPointF(size * 0.34, size * 0.5),
                       QPointF(size * 0.62, size * 0.8))
    else:
        p.drawPolyline(QPointF(size * 0.38, size * 0.2), QPointF(size * 0.66, size * 0.5),
                       QPointF(size * 0.38, size * 0.8))
    p.end()
    _CACHE[key] = pm
    return pm


def theme_pixmap(dark=True, color="#61666B", size=18):
    """dark=True 画月亮（表示可切到暗色），否则画太阳"""
    key = ("theme", dark, color, size)
    if key in _CACHE:
        return _CACHE[key]
    pm, p = _canvas(size)
    p.setPen(_pen(color, 1.6))
    if dark:
        # 月亮：大圆挖掉偏移圆
        from PyQt5.QtGui import QPainterPath
        outer = QPainterPath()
        outer.addEllipse(QRectF(size * 0.18, size * 0.14, size * 0.66, size * 0.66))
        cut = QPainterPath()
        cut.addEllipse(QRectF(size * 0.38, size * 0.22, size * 0.62, size * 0.62))
        p.drawPath(outer.subtracted(cut))
    else:
        import math
        p.drawEllipse(QPointF(size / 2.0, size / 2.0), size * 0.19, size * 0.19)
        for i in range(8):
            a = math.radians(i * 45)
            r1, r2 = size * 0.30, size * 0.42
            p.drawLine(QPointF(size / 2 + r1 * math.cos(a), size / 2 + r1 * math.sin(a)),
                       QPointF(size / 2 + r2 * math.cos(a), size / 2 + r2 * math.sin(a)))
    p.end()
    _CACHE[key] = pm
    return pm


def logo_pixmap(size=34, bg="#0F1115", fg="#FFFFFF"):
    """应用标识：圆角块 + 检测取景框（四角括号 + 中心点），呼应目标检测"""
    key = ("__logo__", size, bg, fg)
    if key in _CACHE:
        return _CACHE[key]
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2.0, 2.0)
    w = h = size

    p.setPen(Qt.NoPen)
    p.setBrush(QColor(bg))
    p.drawRoundedRect(QRectF(0, 0, w, h), w * 0.30, w * 0.30)

    pen = QPen(QColor(fg))
    pen.setWidthF(max(1.3, w * 0.052))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    # 四个取景角
    m = w * 0.28          # 角点距边缘
    L = w * 0.15          # 角臂长度
    for cx, cy, sx, sy in ((m, m, 1, 1), (w - m, m, -1, 1),
                           (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
        p.drawLine(QPointF(cx, cy), QPointF(cx + sx * L, cy))
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy + sy * L))

    # 中心识别点
    p.setBrush(QColor(fg))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(w / 2.0, h / 2.0), w * 0.062, w * 0.062)
    p.end()
    _CACHE[key] = pm
    return pm
