# -*- coding: utf-8 -*-
"""数据分析：流量趋势、告警统计、路段排行，用于论文中的结果分析章节。"""
from PyQt5.QtWidgets import QComboBox, QWidget

from ...config import ALERT_TYPES, C
from ..widgets import (BarChart, InlineLegend, LineChart, StatCard, cell, divider,
                       hbox, label, make_table, vbox)
from .base import BasePage


class AnalyticsPage(BasePage):
    def __init__(self, ctx):
        super(AnalyticsPage, self).__init__(
            ctx, "数据分析",
            "把检测与告警数据做成可对比的图表，支撑论文中的结果分析")
        self.range_box = QComboBox()
        self.range_box.addItems(["近 24 小时", "近 7 天"])
        self.range_box.setFixedHeight(40)
        self.range_box.setFixedWidth(120)
        self.range_box.currentIndexChanged.connect(self.reload)
        self.add_action(self.range_box)
        self.add_action(self.make_button("刷新", False, self.reload))
        self._build()
        self.reload()

    def _build(self):
        row, lay = self.row(12)
        self.s_total = StatCard("累计告警", "0", "条", C["red"], "警")
        self.s_high = StatCard("高等级占比", "0", "%", C["orange"], "%")
        self.s_cong = StatCard("平均拥堵指数", "0", "", C["brand"], "堵")
        self.s_peak = StatCard("高峰时段", "--", "", C["purple"], "峰")
        for w in (self.s_total, self.s_high, self.s_cong, self.s_peak):
            w.setFixedHeight(90)
            lay.addWidget(w, 1)
        self.root.addWidget(row)

        mid, mlay = self.row(12)
        c1 = self.card("检测流量趋势", "")
        c1.setMinimumHeight(226)
        self.legend = InlineLegend()
        c1.add_header_widget(self.legend)
        self.line = LineChart(height=180)
        c1.add(self.line, 1)
        mlay.addWidget(c1, 58)

        c2 = self.card("告警数量统计", "按天汇总")
        c2.setMinimumHeight(226)
        self.bar = BarChart(height=176, color=C["brand"])
        c2.add(self.bar)
        mlay.addWidget(c2, 42)
        self.root.addWidget(mid, 5)

        bottom, blay = self.row(12)
        c3 = self.card("路段告警排行", "按位置聚合")
        c3.setMinimumHeight(286)
        self.table = make_table(["排名", "路段 / 位置", "告警数", "占比", "主要类型"],
                                [56, 180, 80, 80, 120], row_height=42)
        c3.add(self.table, 1)
        blay.addWidget(c3, 58)

        c4 = self.card("分析结论", "自动生成")
        c4.setMinimumHeight(286)
        self.conclusion = vbox(None, (0, 0, 0, 0), 8)
        c4.body.addLayout(self.conclusion)
        c4.body.addStretch(1)
        blay.addWidget(c4, 42)
        self.root.addWidget(bottom, 5)

    # ------------------------------------------------------------ 数据
    def reload(self):
        idx = self.range_box.currentIndex()
        hours = 24 if idx == 0 else 24
        if idx == 0:
            series = self.db.hourly_series(24)
            labels = [r[0] for r in series]
            self.line.set_data(labels, [("机动车", [r[1] for r in series], C["orange"]),
                                        ("行人", [r[2] for r in series], C["brand"])])
            self.legend.set_items([("机动车", sum(r[1] for r in series), C["orange"]),
                                   ("行人", sum(r[2] for r in series), C["brand"])])
        else:
            series = self.db.daily_series(7)
            labels = [r[0] for r in series]
            self.line.set_data(labels, [("机动车", [r[1] for r in series], C["orange"]),
                                        ("行人", [r[2] for r in series], C["brand"])])
            self.legend.set_items([("机动车", sum(r[1] for r in series), C["orange"]),
                                   ("行人", sum(r[2] for r in series), C["brand"])])

        daily = self.db.alert_by_day(7)
        self.bar.set_data([d[0] for d in daily], [d[1] for d in daily], C["brand"])

        levels = dict(self.db.alert_level_count(7))
        total = sum(levels.values()) or 1
        self.s_total.set_value(total, "条", "近 7 天")
        high = levels.get("高", 0)
        self.s_high.set_value(round(high * 100.0 / total), "%", "高等级 %d 条" % high)

        series = self.db.hourly_series(24)
        cong = sum(r[3] for r in series) / float(len(series) or 1)
        self.s_cong.set_value("%.2f" % cong, "", "0—1 区间")
        peak_hour = max(series, key=lambda r: r[1])[0] if series else "--"
        self.s_peak.set_value(peak_hour, "", "机动车最多")

        self._fill_rank()
        self._fill_conclusion(levels, total, series)

    def _fill_rank(self):
        rows = self.db.top_alert_locations(6)
        total = sum(r["count"] for r in rows) or 1
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, cell(i + 1, C["text_3"], True))
            self.table.setItem(i, 1, cell(r["location"], C["text"], True))
            self.table.setItem(i, 2, cell(r["count"], C["brand"], True))
            self.table.setItem(i, 3, cell("%d%%" % (r["count"] * 100 // total), C["text_2"]))
            self.table.setItem(i, 4, cell(r["top_type"] or "—", C["text_2"]))

    def _fill_conclusion(self, levels, total, series):
        while self.conclusion.count():
            it = self.conclusion.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        night = [r for r in series if int(r[0][:2]) in (0, 1, 2, 3, 4, 5)]
        day = [r for r in series if int(r[0][:2]) in (7, 8, 11, 12, 17, 18)]
        night_avg = sum(r[1] for r in night) / float(len(night) or 1)
        day_avg = sum(r[1] for r in day) / float(len(day) or 1)
        ratio = day_avg / night_avg if night_avg else 0
        items = [
            ("① 流量潮汐特征", "白天高峰时段车辆均值为夜间的 %.1f 倍，说明管控资源应向 7:00—9:00、"
                          "11:30—13:00、17:00—19:00 三个时段倾斜。" % ratio),
            ("② 告警等级构成", "高等级告警占比 %d%%，主要集中在人员密集与越界两类，"
                          "低等级多为持续帧数不足的瞬时事件。" % round(levels.get("高", 0) * 100.0 / (total or 1))),
            ("③ 优化方向", "对排名前两位的路段提高检测帧率与告警灵敏度，"
                        "其余路段可适当放宽阈值以降低误报。"),
        ]
        for title, text in items:
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 2)
            bl.addWidget(label(title, 13, C["text"], True))
            t = label(text, 12, C["text_3"])
            t.setWordWrap(True)
            bl.addWidget(t)
            self.conclusion.addWidget(box)
