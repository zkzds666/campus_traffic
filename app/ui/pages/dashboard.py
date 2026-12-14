# -*- coding: utf-8 -*-
"""总览看板：关键指标 + 流量趋势 + 告警分布 + 最新告警 + 运行状态。"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QFrame, QHBoxLayout, QProgressBar, QWidget)

from ...config import C
from ..widgets import (DonutChart, InlineLegend, Legend, LineChart, StatCard,
                       cell, divider, hbox, label, make_table, vbox)
from .base import BasePage


class DashboardPage(BasePage):
    def __init__(self, ctx):
        super(DashboardPage, self).__init__(
            ctx, "总览看板",
            "校园交通整体态势：实时目标、通行状态与告警处置一览")
        self.add_action(self.make_button("刷新数据", False, self.refresh))
        self.add_action(self.make_button("查看全部告警", True,
                                         lambda: self.win.switch_page("alerts")))
        self._build()
        self.refresh()

    # ------------------------------------------------------------ 布局
    def _build(self):
        # 指标行
        row, lay = self.row(16)
        self.card_total = StatCard("画面目标总数", "0", "个", C["brand"], "全")
        self.card_vehicle = StatCard("机动车", "0", "辆", C["orange"], "车")
        self.card_person = StatCard("行人", "0", "人", C["green"], "人")
        self.card_alert = StatCard("待处理告警", "0", "条", C["red"], "警")
        for w in (self.card_total, self.card_vehicle, self.card_person, self.card_alert):
            w.setFixedHeight(104)
            lay.addWidget(w, 1)
        self.root.addWidget(row)

        # 中部：趋势 + 分布
        mid, mlay = self.row(16)

        trend = self.card("24 小时流量趋势", "")
        trend.setMinimumHeight(232)
        self.trend_legend = InlineLegend()
        trend.add_header_widget(self.trend_legend)
        self.line = LineChart(height=176)
        trend.add(self.line, 1)
        mlay.addWidget(trend, 62)

        dist = self.card("告警类型分布", "近 7 天")
        dist.setMinimumHeight(232)
        body = QWidget()
        bl = hbox(body, (0, 0, 0, 0), 12)
        self.donut = DonutChart(height=170)
        bl.addWidget(self.donut, 56)
        self.dist_legend = Legend()
        bl.addWidget(self.dist_legend, 44)
        dist.add(body, 1)
        mlay.addWidget(dist, 38)
        self.root.addWidget(mid, 5)

        # 底部：最新告警 + 运行状态
        bottom, blay = self.row(16)

        alerts = self.card("最新告警", "实时事件推送")
        alerts.setMinimumHeight(296)
        self.table = make_table(["时间", "类型", "等级", "位置", "状态"],
                                [86, 108, 64, 150, 74], row_height=42)
        alerts.add(self.table, 1)
        blay.addWidget(alerts, 63)

        status = self.card("系统运行状态", "")
        status.setMinimumHeight(296)
        self.status_rows = {}
        for key, name in (("detector", "检测模型"), ("rule", "规则引擎"),
                          ("source", "视频源"), ("db", "数据库"),
                          ("fps", "推理帧率"), ("uptime", "运行时长")):
            r = QWidget()
            rl = hbox(r, (0, 0, 0, 0), 10)
            rl.addWidget(label(name, 13, C["text_2"]))
            rl.addStretch(1)
            v = label("-", 13, C["text"], True)
            self.status_rows[key] = v
            rl.addWidget(v)
            status.add(r)
        status.body.addWidget(divider())
        status.add(label("道路拥堵指数", 13, C["text_2"]))
        self.cong_bar = QProgressBar()
        self.cong_bar.setRange(0, 100)
        self.cong_bar.setValue(28)
        self.cong_bar.setTextVisible(False)
        self.cong_bar.setFixedHeight(6)
        self.cong_bar.setStyleSheet(
            "QProgressBar{background:%s;border:none;border-radius:3px;}"
            "QProgressBar::chunk{background:%s;border-radius:3px;}"
            % (C["fill"], C["green"]))
        status.add(self.cong_bar)
        self.cong_label = label("畅通", 12, C["text_3"])
        status.add(self.cong_label)
        blay.addWidget(status, 37)
        self.root.addWidget(bottom, 5)

        import time as _t
        self._t0 = _t.time()

    # ------------------------------------------------------------ 数据
    def refresh(self):
        db = self.db
        series = db.hourly_series(24)
        labels = [r[0] for r in series]
        vehicles = [r[1] for r in series]
        pedestrians = [r[2] for r in series]
        self.line.set_data(labels, [("机动车", vehicles, C["orange"]),
                                    ("行人", pedestrians, C["brand"])])
        self.trend_legend.set_items([("机动车", sum(vehicles), C["orange"]),
                                     ("行人", sum(pedestrians), C["brand"])])

        types = db.alert_type_count(7)
        colors = [C["red"], C["orange"], C["brand"], C["purple"]]
        segs = [(t, c, colors[i % len(colors)]) for i, (t, c) in enumerate(types)]
        total = sum(c for _, c in types) or 1
        self.donut.set_data(segs, str(total), "近 7 天告警")
        self.dist_legend.set_items(
            [(t, "%d 条 · %d%%" % (c, c * 100 // total), colors[i % len(colors)])
             for i, (t, c) in enumerate(types)])

        summary = db.today_summary()
        self.card_alert.set_value(summary["pending"], "条",
                                  "累计 %d 条" % summary["total_alerts"])
        self.card_vehicle.set_value(summary["vehicles"], "辆")
        self.card_person.set_value(summary["pedestrians"], "人")

        status = self.win.state
        self.status_rows["detector"].setText(status.detector.model_desc.split("（")[0])
        self.status_rows["rule"].setText("%d 条规则 · 拥堵阈值 %d 辆"
                                         % (4, status.rule_cfg.congestion_vehicles))
        self.status_rows["source"].setText(status.settings.source_label)
        self.status_rows["db"].setText("SQLite · 正常")
        self._fill_alerts()

    def _fill_alerts(self):
        rows = self.db.recent_alerts(4)
        self.table.setRowCount(len(rows))
        for i, a in enumerate(rows):
            self.table.setItem(i, 0, cell(a["ts"][11:16], C["text_2"]))
            self.table.setItem(i, 1, cell(a["type"], C["text"], True))
            lv_color = (C["red"] if a["level"] == "高" else
                        C["orange"] if a["level"] == "中" else C["teal"])
            self.table.setItem(i, 2, cell(a["level"], lv_color, True))
            self.table.setItem(i, 3, cell(a["location"], C["text_2"]))
            self.table.setItem(i, 4, cell(a["status"],
                                          C["red"] if a["status"] == "未处理" else C["text_3"]))

    # ------------------------------------------------------------ 实时
    def on_state(self, state):
        c = state["counts"]
        self.card_total.set_value(state["total"], "个",
                                  "%.0f FPS" % state.get("fps", 0))
        self.card_vehicle.set_value(c["机动车"], "辆")
        self.card_person.set_value(c["行人"], "人")
        cong = int(state["congestion"] * 100)
        self.cong_bar.setValue(cong)
        color = C["green"] if cong < 40 else C["orange"] if cong < 70 else C["red"]
        self.cong_bar.setStyleSheet(
            "QProgressBar{background:%s;border:none;border-radius:3px;}"
            "QProgressBar::chunk{background:%s;border-radius:3px;}"
            % (C["fill"], color))
        self.cong_label.setText("%s ｜ 拥堵指数 %d ｜ 车道车辆 %d 辆"
                                % (state["congestion_level"], cong, state["cross_vehicles"]))
        self.status_rows["fps"].setText("%.1f FPS" % state.get("fps", 0))
        import time as _t
        up = int(_t.time() - getattr(self, "_t0", _t.time()))
        self.status_rows["uptime"].setText("%d 分 %02d 秒" % (up // 60, up % 60))

    def on_alert(self, ev):
        self.card_alert.set_value(int(self.card_alert.value_label.text() or 0) + 1, "条")
        self._fill_alerts()

    def on_show(self):
        super(DashboardPage, self).on_show()
        self.refresh()
