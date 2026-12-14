# -*- coding: utf-8 -*-
"""页面基类：统一页边距、标题区、卡片构建与监测信号连接。"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

from ...config import C
from ..widgets import Card, divider, hbox, label, vbox


class BasePage(QWidget):
    def __init__(self, ctx, title="", desc=""):
        super(BasePage, self).__init__()
        self.win = ctx
        self.state = ctx.state
        self.db = ctx.state.db
        self.title_text = title
        self.desc_text = desc
        self._connected = False

        # 页面内容放进滚动区：内容再高也不会被压扁（和 iOS 设置页一样可滚动）
        outer = vbox(self, (0, 0, 0, 0), 0)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("PageScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "#PageScroll{background:transparent; border:none;}"
            "#PageScroll > QWidget > QWidget{background:transparent;}")
        self.scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setObjectName("PageContent")
        content.setStyleSheet("#PageContent{background:transparent;}")
        self.root = vbox(content, (26, 8, 26, 24), 18)
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll)
        if title:
            self.root.addWidget(self._header(title, desc))

    # ------------------------------------------------------------ 组件
    def _header(self, title, desc):
        row = QWidget()
        lay = hbox(row, (0, 0, 0, 0), 12)
        box = QWidget()
        bl = vbox(box, (0, 0, 0, 0), 4)
        t = label(title, 32, C["text"], True)
        t.setObjectName("PageTitle")
        bl.addWidget(t)
        if desc:
            d = label(desc, 15, C["text_3"])
            d.setObjectName("PageDesc")
            bl.addWidget(d)
        lay.addWidget(box)
        lay.addStretch(1)
        self.header_actions = hbox(None, (0, 0, 0, 0), 8)
        lay.addLayout(self.header_actions)
        return row

    def add_action(self, widget):
        self.header_actions.addWidget(widget)

    def make_button(self, text, primary=True, slot=None, width=None):
        btn = QPushButton(text)
        btn.setObjectName("Primary" if primary else "Ghost")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(40)
        if width:
            btn.setFixedWidth(width)
        if slot:
            btn.clicked.connect(slot)
        return btn

    def card(self, title="", hint="", padding=(16, 14, 16, 14)):
        return Card(title, hint, padding=padding)

    def row(self, spacing=12):
        w = QWidget()
        lay = hbox(w, (0, 0, 0, 0), spacing)
        return w, lay

    # ------------------------------------------------------------ 监测
    @property
    def monitor(self):
        return self.win.monitor if getattr(self.win, "monitor", None) else None

    def connect_monitor(self):
        """子类覆盖：首次显示时连接监测线程信号"""
        pass

    def on_show(self):
        if not self._connected:
            self._connected = True
            if self.monitor is not None:
                self.monitor.state_ready.connect(self.on_state)
                self.monitor.dets_ready.connect(self.on_dets)
                self.monitor.frame_ready.connect(self.on_frame)
                self.monitor.alert_raised.connect(self.on_alert)
            self.connect_monitor()

    # 子类按需覆盖
    def on_state(self, state):
        pass

    def on_dets(self, dets):
        pass

    def on_frame(self, frame):
        pass

    def on_alert(self, ev):
        pass
