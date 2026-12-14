# -*- coding: utf-8 -*-
"""操作日志：审计所有关键动作，支持关键词检索与导出。"""
import csv
import os
from datetime import datetime

from PyQt5.QtWidgets import QComboBox, QLineEdit

from ...config import C, EXPORT_DIR
from ..widgets import cell, hbox, label, make_table
from .base import BasePage


class LogsPage(BasePage):
    def __init__(self, ctx):
        super(LogsPage, self).__init__(
            ctx, "操作日志",
            "记录登录、监控、告警处置、阈值修改等关键操作，用于审计与追溯")
        self.add_action(self.make_button("导出日志", False, self.export))
        self.add_action(self.make_button("刷新", True, self.reload))
        self._build()
        self.reload()

    def _build(self):
        bar = self.card("", "", (14, 10, 14, 10))
        row = hbox(None, (0, 0, 0, 0), 10)
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("搜索账号 / 操作 / 对象")
        self.keyword.setFixedHeight(40)
        self.keyword.returnPressed.connect(self.reload)
        self.limit = QComboBox()
        self.limit.addItems(["最近 50 条", "最近 100 条", "最近 200 条"])
        self.limit.setFixedHeight(40)
        self.limit.setFixedWidth(110)
        self.limit.currentIndexChanged.connect(self.reload)
        row.addWidget(label("检索", 13, C["text_2"], True))
        row.addWidget(self.keyword, 1)
        row.addWidget(self.limit)
        row.addWidget(self.make_button("查询", True, self.reload, 72))
        bar.body.addLayout(row)
        self.root.addWidget(bar)

        card = self.card("日志记录", "")
        self.table = make_table(["时间", "账号", "角色", "操作", "对象", "结果"],
                                [130, 90, 100, 120, 200, 70], stretch_col=4)
        card.add(self.table, 1)
        self.count = label("", 12, C["text_3"])
        card.add(self.count)
        self.root.addWidget(card, 1)

    def reload(self):
        limit = int(self.limit.currentText().replace("最近 ", "").replace(" 条", ""))
        rows = self.db.list_logs(limit, self.keyword.text().strip() or None)
        self.rows = rows
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, cell(r["ts"][5:19], C["text_2"]))
            self.table.setItem(i, 1, cell(r["user"], C["text"], True))
            self.table.setItem(i, 2, cell(r["role"], C["text_2"]))
            self.table.setItem(i, 3, cell(r["action"], C["text"]))
            self.table.setItem(i, 4, cell(r["target"] or "—", C["text_3"]))
            ok = r["result"] == "成功"
            self.table.setItem(i, 5, cell(r["result"], C["green"] if ok else C["red"], True))
        self.count.setText("共 %d 条记录　｜　数据表：logs" % len(rows))

    def export(self):
        path = os.path.join(EXPORT_DIR, "logs_%s.csv" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        rows = getattr(self, "rows", [])
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["时间", "账号", "角色", "操作", "对象", "结果"])
            for r in rows:
                w.writerow([r["ts"], r["user"], r["role"], r["action"], r["target"], r["result"]])
        self.state.log("导出操作日志", os.path.basename(path))
        self.win.toast("已导出 %d 条日志" % len(rows))
