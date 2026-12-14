# -*- coding: utf-8 -*-
"""实时监控：视频画面 + 检测叠加 + 实时统计 + 事件流 + 目标明细。"""
import os
import time
from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
                             QSlider, QWidget)

from ...config import C, EXPORT_DIR
from ..widgets import (Badge, Card, VideoView, cell, divider, hbox, label,
                       make_table, vbox)
from .base import BasePage


class MiniStat(QFrame):
    """左侧统计条里的小指标块"""

    def __init__(self, name, color, unit="", parent=None):
        super(MiniStat, self).__init__(parent)
        self.setObjectName("MiniStat")
        from PyQt5.QtGui import QColor as _QColor
        c = _QColor(color)
        self.setStyleSheet(
            "#MiniStat{background:rgba(%d,%d,%d,0.10); border:none; border-radius:14px;}"
            % (c.red(), c.green(), c.blue()))
        lay = vbox(self, (12, 8, 12, 8), 2)
        top = hbox(None, (0, 0, 0, 0), 6)
        dot = QLabel()
        dot.setFixedSize(6, 6)
        dot.setStyleSheet("background:%s; border-radius:3px;" % color)
        top.addWidget(dot)
        top.addWidget(label(name, 12, C["text_2"]))
        top.addStretch(1)
        lay.addLayout(top)
        row = hbox(None, (0, 0, 0, 0), 3)
        self.value = label("0", 19, color, True)
        row.addWidget(self.value)
        row.addWidget(label(unit, 11, C["text_3"]), 0, Qt.AlignBottom)
        row.addStretch(1)
        lay.addLayout(row)

    def set_value(self, v):
        self.value.setText(str(v))


class MonitorPage(BasePage):
    def __init__(self, ctx):
        super(MonitorPage, self).__init__(
            ctx, "实时监控",
            "YOLOv8 推理画面：检测框、禁行区域与关注区域实时叠加显示")
        self.started_at = time.time()
        self.paused = False
        self._recent_loaded = False
        self._build()

    # ------------------------------------------------------------ 布局
    def _build(self):
        body, lay = self.row(12)

        # ---------------- 左列
        left = QWidget()
        ll = vbox(left, (0, 0, 0, 0), 12)

        vcard = self.card("", "", (12, 12, 12, 12))
        self.video = VideoView(min_height=300, placeholder="正在接入视频源…")
        vcard.add(self.video, 1)

        bar = QWidget()
        bl = hbox(bar, (2, 10, 2, 0), 10)
        bl.addWidget(label("视频源", 13, C["text_2"]))
        self.source_label = label(self._source_text(), 13, C["text"], True)
        bl.addWidget(self.source_label)
        bl.addWidget(self.make_button("切换", False,
                                      lambda: self.win.switch_page("settings"), 62))

        self.pause_btn = self.make_button("暂停检测", False, self.toggle_pause, 92)
        self.shot_btn = self.make_button("抓拍存档", False, self.snapshot, 92)
        bl.addWidget(self.pause_btn)
        bl.addWidget(self.shot_btn)
        bl.addStretch(1)

        self.cb_box = QCheckBox("检测框")
        self.cb_box.setChecked(True)
        self.cb_box.stateChanged.connect(self._sync_options)
        self.cb_zone = QCheckBox("区域")
        self.cb_zone.setChecked(True)
        self.cb_zone.stateChanged.connect(self._sync_options)
        bl.addWidget(self.cb_box)
        bl.addWidget(self.cb_zone)
        vcard.add(bar)

        info = QWidget()
        il = hbox(info, (2, 6, 2, 0), 14)
        self.live_dot = Badge("● 推理中", C["green"])
        self.time_label = label("--:--:--", 12, C["text_3"])
        self.fps_label = label("0.0 FPS", 12, C["text_3"])
        il.addWidget(self.live_dot)
        il.addWidget(self.time_label)
        il.addWidget(self.fps_label)
        il.addStretch(1)
        self.model_label = label(self.state.detector.model_desc, 12, C["text_3"])
        il.addWidget(self.model_label)
        vcard.add(info)
        ll.addWidget(vcard)

        stats = QWidget()
        sl = hbox(stats, (0, 0, 0, 0), 10)
        self.mini = {
            "机动车": MiniStat("机动车", C["orange"], "辆"),
            "行人": MiniStat("行人", C["green"], "人"),
            "电动车": MiniStat("电动车", C["cyan"], "辆"),
            "车道": MiniStat("车道车辆", C["brand"], "辆"),
        }
        for w in self.mini.values():
            w.setFixedHeight(76)
            sl.addWidget(w)
        ll.addWidget(stats)

        status = QWidget()
        stl = hbox(status, (2, 0, 2, 0), 10)
        self.cong_label = label("通行状态：畅通", 13, C["text"], True)
        self.zone_label = label("", 12, C["text_3"])
        stl.addWidget(self.cong_label)
        stl.addWidget(divider(height=12))
        stl.addWidget(self.zone_label)
        stl.addStretch(1)
        ll.addWidget(status)
        ll.addStretch(1)
        lay.addWidget(left, 60)

        # ---------------- 右列
        right = QWidget()
        rl = vbox(right, (0, 0, 0, 0), 12)

        ev = self.card("实时事件", "规则引擎输出")
        self._events = []
        self.ev_layout = vbox(None, (0, 0, 0, 0), 10)
        ev.body.addLayout(self.ev_layout)
        ev.body.addStretch(1)
        link = self.make_button("查看全部告警  ›", False,
                               lambda: self.win.switch_page("alerts"))
        link.setObjectName("LinkBtn")
        link.setStyleSheet(
            "QPushButton{background:transparent; border:none; text-align:left;"
            " color:%s; font-size:13px; padding:0;}" % C["brand"])
        ev.add(link)
        self._rebuild_events()
        rl.addWidget(ev, 1)

        det = self.card("检测目标明细", "最近一帧 · Top 9")
        self.table = make_table(["类别", "置信度", "坐标"], [80, 70, 140], row_height=38)
        det.add(self.table, 1)
        rl.addWidget(det, 1)
        lay.addWidget(right, 40)

        self.root.addWidget(body, 1)

    # ------------------------------------------------------------ 交互
    def _source_text(self):
        st = self.state
        src = getattr(st, "source", None)
        if src is None:
            return "仿真场景（内置生成）"
        name = getattr(src, "name", "视频源")
        if getattr(src, "available", True):
            return name
        return name + "（未就绪）"

    def toggle_pause(self):
        self.paused = not self.paused
        if self.monitor:
            self.monitor.set_paused(self.paused)
        self.pause_btn.setText("继续检测" if self.paused else "暂停检测")
        self.live_dot.setText("● 已暂停" if self.paused else "● 推理中")
        self.live_dot.apply(C["orange"] if self.paused else C["green"])

    def snapshot(self):
        pix = self.video.pixmap()
        if not pix or pix.isNull():
            self.win.toast("当前没有画面可抓拍")
            return
        path = os.path.join(EXPORT_DIR, "snapshot_%s.png"
                            % datetime.now().strftime("%Y%m%d_%H%M%S"))
        pix.save(path, "PNG")
        self.state.log("抓拍存档", os.path.basename(path))
        self.win.toast("已保存抓拍：%s" % os.path.basename(path))

    def _sync_options(self):
        if self.monitor:
            self.monitor.set_options(self.cb_box.isChecked(), self.cb_zone.isChecked())

    # ------------------------------------------------------------ 数据
    def on_frame(self, frame):
        self.video.set_frame(frame)
        self.time_label.setText(time.strftime("%Y-%m-%d %H:%M:%S"))

    def on_dets(self, dets):
        rows = sorted(dets, key=lambda d: -d.area)[:9]
        self.table.setRowCount(len(rows))
        for i, d in enumerate(rows):
            self.table.setItem(i, 0, cell(d.cls))
            conf_color = C["green"] if d.conf >= 0.8 else C["orange"] if d.conf >= 0.6 else C["red"]
            self.table.setItem(i, 1, cell("%.2f" % d.conf, conf_color, True))
            self.table.setItem(i, 2, cell("%d,%d,%d,%d" % (d.x, d.y, d.w, d.h), C["text_3"]))

    def on_state(self, state):
        c = state["counts"]
        for k in ("机动车", "行人", "电动车"):
            self.mini[k].set_value(c.get(k, 0))
        self.mini["车道"].set_value(state["cross_vehicles"])
        self.zone_label.setText("机动车道行人 %d 人 ｜ 斑马线 %d 人 ｜ 拥堵指数 %.2f"
                                % (state["road_pedestrians"], state["cross_pedestrians"],
                                   state["congestion"]))
        self.cong_label.setText("通行状态：%s" % state["congestion_level"])
        self.fps_label.setText("%.1f FPS" % state.get("fps", 0))

    def on_show(self):
        super(MonitorPage, self).on_show()
        st = self.state
        self.source_label.setText(self._source_text())
        if getattr(st, "source", None) is not None and st.detector.is_demo:
            self.model_label.setText("仿真检测器不识别外部画面，请加载 YOLOv8 权重")
            self.model_label.setStyleSheet(
                "font-size:10px; color:%s; background:transparent;" % C["red"])
        else:
            self.model_label.setText(st.detector.model_desc)
            self.model_label.setStyleSheet(
                "font-size:10px; color:%s; background:transparent;" % C["text_3"])
        if not self._recent_loaded:
            self._recent_loaded = True
            recents = []
            for a in self.db.recent_alerts(4):
                recents.append({"type": a["type"], "level": a["level"],
                                "detail": a["detail"],
                                "ts": datetime.strptime(a["ts"], "%Y-%m-%d %H:%M:%S")})
            self._events = recents
            self._rebuild_events()

    def on_alert(self, ev):
        self._events.insert(0, ev)
        self._events = self._events[:4]
        self._rebuild_events()

    def _rebuild_events(self):
        while self.ev_layout.count():
            it = self.ev_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        if not self._events:
            self.ev_layout.addWidget(label("暂未触发告警，通行状态良好", 12, C["text_3"]))
            return
        for ev in self._events:
            self.ev_layout.addWidget(self._event_row(ev))

    def _event_row(self, ev):
        row = QWidget()
        row.setFixedHeight(42)
        rl = hbox(row, (0, 0, 0, 0), 8)
        color = C["red"] if ev["level"] == "高" else C["orange"]
        dot = QFrame()
        dot.setFixedSize(6, 6)
        dot.setStyleSheet("background:%s; border-radius:3px;" % color)
        rl.addWidget(dot, 0, Qt.AlignTop)
        box = QWidget()
        bl = vbox(box, (0, 0, 0, 0), 3)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        top.addWidget(label(ev["type"], 13, C["text"], True))
        top.addStretch(1)
        top.addWidget(label(ev["ts"].strftime("%H:%M:%S"), 11, C["text_3"]))
        bl.addLayout(top)
        text = ev["detail"] or ""
        if len(text) > 30:
            text = text[:30] + "…"
        detail = label(text, 11, C["text_3"])
        bl.addWidget(detail)
        bl.addStretch(1)
        rl.addWidget(box, 1)
        return row
