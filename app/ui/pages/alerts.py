# -*- coding: utf-8 -*-
"""告警中心：多条件筛选 + 事件列表 + 详情与处置。"""
import csv
import os
from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLineEdit, QTextEdit,
                             QVBoxLayout, QWidget)

from ...config import (ALERT_LEVELS, ALERT_STATUS, ALERT_TYPES, C, EXPORT_DIR,
                       status_color)
from ..widgets import (Badge, cell, divider, hbox, label, make_table, vbox)
from .base import BasePage


class AlertsPage(BasePage):
    def __init__(self, ctx):
        super(AlertsPage, self).__init__(
            ctx, "告警中心",
            "规则引擎产生的全部事件，可按类型、等级与状态筛选并处置")
        self.add_action(self.make_button("导出 CSV", False, self.export))
        self.add_action(self.make_button("刷新", True, self.reload))
        self.current = None
        self._build()
        self.reload()

    # ------------------------------------------------------------ 布局
    def _build(self):
        # 筛选条
        bar = QFrame()
        bar.setObjectName("Card")
        bl = hbox(bar, (14, 10, 14, 10), 10)

        self.f_type = QComboBox()
        self.f_type.addItem("全部类型")
        for t in ALERT_TYPES:
            self.f_type.addItem(t)
        self.f_level = QComboBox()
        self.f_level.addItem("全部等级")
        for lv in ALERT_LEVELS:
            self.f_level.addItem(lv)
        self.f_status = QComboBox()
        self.f_status.addItem("全部状态")
        for st in ALERT_STATUS:
            self.f_status.addItem(st)
        for w in (self.f_type, self.f_level, self.f_status):
            w.setFixedHeight(40)
            w.setFixedWidth(136)
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("搜索位置 / 详情关键词")
        self.keyword.setFixedHeight(40)
        self.keyword.returnPressed.connect(self.reload)

        bl.addWidget(self.f_type)
        bl.addWidget(self.f_level)
        bl.addWidget(self.f_status)
        bl.addWidget(self.keyword, 1)
        bl.addWidget(self.make_button("查询", True, self.reload, 84))
        bl.addWidget(self.make_button("重置", False, self.reset, 84))
        self.root.addWidget(bar)

        # 主体
        body, lay = self.row(12)

        left = self.card("告警列表", "")
        self.table = make_table(["ID", "时间", "类型", "等级", "位置", "状态", "处理人"],
                                [52, 130, 90, 56, 130, 70, 90])
        self.table.itemSelectionChanged.connect(self._on_select)
        left.add(self.table, 1)
        self.count_label = label("", 12, C["text_3"])
        left.add(self.count_label)
        lay.addWidget(left, 72)

        # 详情
        detail = self.card("事件详情", "选中一条告警查看")
        detail.setMinimumWidth(320)
        self.d_type = label("—", 16, C["text"], True)
        self.d_meta = label("", 12, C["text_3"])
        self.d_body = QTextEdit()
        self.d_body.setReadOnly(True)
        self.d_body.setStyleSheet(
            "QTextEdit{background:%s; border:none; border-radius:12px;"
            " font-size:14px; color:%s; padding:12px;}" % (C["fill_2"], C["text"]))
        self.d_body.document().setDocumentMargin(4)
        self.d_body.setPlainText("在左侧列表中选择一条告警，这里会显示完整事件信息。")

        detail.add(self.d_type)
        detail.add(self.d_meta)
        detail.add(self.d_body, 1)

        act = QWidget()
        al = hbox(act, (0, 0, 0, 0), 8)
        self.btn_handle = self.make_button("标记为处理中", False, lambda: self.handle("处理中"))
        self.btn_done = self.make_button("标记为已处理", True, lambda: self.handle("已处理"))
        al.addWidget(self.btn_handle)
        al.addWidget(self.btn_done)
        al.addStretch(1)
        detail.add(act)
        lay.addWidget(detail, 28)
        self.root.addWidget(body, 1)

    # ------------------------------------------------------------ 数据
    def reset(self):
        self.f_type.setCurrentIndex(0)
        self.f_level.setCurrentIndex(0)
        self.f_status.setCurrentIndex(0)
        self.keyword.clear()
        self.reload()

    def reload(self):
        rows = self.db.list_alerts(
            limit=200,
            type_=self.f_type.currentText() if self.f_type.currentIndex() > 0 else None,
            level=self.f_level.currentText() if self.f_level.currentIndex() > 0 else None,
            status=self.f_status.currentText() if self.f_status.currentIndex() > 0 else None,
            keyword=self.keyword.text().strip() or None)
        self.rows = rows
        self.table.setRowCount(len(rows))
        for i, a in enumerate(rows):
            self.table.setItem(i, 0, cell(a["id"], C["text_3"]))
            self.table.setItem(i, 1, cell(a["ts"][5:16], C["text_2"]))
            self.table.setItem(i, 2, cell(a["type"], C["text"], True))
            level_color = C["red"] if a["level"] == "高" else C["orange"] if a["level"] == "中" else C["cyan"]
            self.table.setItem(i, 3, cell(a["level"], level_color, True))
            self.table.setItem(i, 4, cell(a["location"], C["text_2"]))
            self.table.setItem(i, 5, cell(a["status"], status_color(a["status"])))
            self.table.setItem(i, 6, cell(a["handler"] or "—", C["text_3"]))

        st = self.db.alert_status_count()
        self.count_label.setText("共 %d 条 ｜ 未处理 %d ｜ 处理中 %d ｜ 已处理 %d"
                                 % (len(rows), st.get("未处理", 0), st.get("处理中", 0),
                                    st.get("已处理", 0)))
        if rows:
            self.table.selectRow(0)

    def _on_select(self):
        idx = self.table.currentRow()
        if idx < 0 or idx >= len(getattr(self, "rows", [])):
            return
        a = self.rows[idx]
        self.current = a
        self.d_type.setText(a["type"])
        self.d_meta.setText("%s\n%s · 等级 %s · %s"
                            % (a["ts"], a["location"], a["level"], a["status"]))
        self.d_meta.setWordWrap(True)
        text = ("事件编号：%d\n事件类型：%s\n发生时间：%s\n发生位置：%s\n"
                "识别对象：%s\n触发数值：%s\n告警等级：%s\n当前状态：%s\n"
                "处理人员：%s\n\n事件描述：\n%s"
                % (a["id"], a["type"], a["ts"], a["location"], a["obj"] or "—",
                   a["value"] or "—", a["level"], a["status"], a["handler"] or "—",
                   a["detail"] or "—"))
        self.d_body.setPlainText(text)

    def handle(self, status):
        if not self.current:
            self.win.toast("请先选择一条告警")
            return
        self.db.update_alert(self.current["id"], status, self.state.display_name)
        self.state.log("处理告警事件", "告警 #%d → %s" % (self.current["id"], status))
        self.win.toast("告警 #%d 已标记为%s" % (self.current["id"], status))
        self.reload()

    def export(self):
        path = os.path.join(EXPORT_DIR, "alerts_%s.csv" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        rows = getattr(self, "rows", [])
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["编号", "时间", "类型", "等级", "位置", "对象", "数值", "状态", "处理人", "详情"])
            for a in rows:
                writer.writerow([a["id"], a["ts"], a["type"], a["level"], a["location"],
                                 a["obj"], a["value"], a["status"], a["handler"], a["detail"]])
        self.state.log("导出告警记录", os.path.basename(path))
        self.win.toast("已导出 %d 条告警到 exports 目录" % len(rows))

    # ------------------------------------------------------------ 实时
    def on_alert(self, ev):
        if self.isVisible():
            self.reload()
