# -*- coding: utf-8 -*-
"""规则配置：四条预警规则的开关与阈值，保存后立即作用于规则引擎。"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QCheckBox, QDoubleSpinBox, QSpinBox, QWidget)

from ...config import C
from ..widgets import Badge, cell, divider, hbox, label, make_table, vbox
from .base import BasePage

RULES_DESC = [
    ("R1 区域越界", "高",
     "行人进入机动车道且连续帧数达到阈值时触发，用于发现横穿马路、违规行走。"),
    ("R2 人员聚集", "中",
     "斑马线 / 路口关注区域内行人数量超过阈值时触发，用于发现拥挤踩踏风险。"),
    ("R3 道路拥堵", "中",
     "车道内车辆数超过阈值且平均位移速度下降时触发，用于发现通行瓶颈。"),
    ("R4 逆行告警", "低",
     "跟踪目标位移方向与车道方向夹角超过阈值时触发，用于发现逆行、掉头。"),
]


class RulesPage(BasePage):
    def __init__(self, ctx):
        super(RulesPage, self).__init__(
            ctx, "规则配置",
            "四条规则的开关与阈值都可以调整，保存后立即生效，便于做对比实验")
        self.add_action(self.make_button("恢复默认", False, self.restore))
        self.add_action(self.make_button("保存并应用", True, self.save))
        self._build()
        self.load()

    # ------------------------------------------------------------ 布局
    def _build(self):
        body, lay = self.row(12)

        form = self.card("阈值参数", "影响告警灵敏度")
        form.setMinimumWidth(420)

        self.switches = {}
        self.spins = {}
        specs = [
            ("R1 区域越界", "boundary", "连续帧数", "ped_boundary_frames", 1, 60, 1),
            ("R2 人员聚集", "crowd", "聚集人数", "ped_crowd_threshold", 1, 50, 1),
            ("R3 道路拥堵", "congestion", "车辆数", "congestion_vehicles", 1, 40, 1),
            ("R4 逆行告警", "reverse", "夹角角度", "reverse_angle", 30, 180, 5),
        ]
        for title, key, unit, attr, lo, hi, step in specs:
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 4)
            top = hbox(None, (0, 0, 0, 0), 8)
            cb = QCheckBox(title)
            cb.setStyleSheet("font-size:12px; color:%s; font-weight:bold;" % C["text"])
            self.switches[key] = cb
            top.addWidget(cb)
            top.addStretch(1)
            bl.addLayout(top)

            row = hbox(None, (0, 0, 0, 0), 8)
            row.addWidget(label(unit, 13, C["text_2"]))
            sp = QSpinBox()
            sp.setRange(lo, hi)
            sp.setSingleStep(step)
            sp.setFixedHeight(40)
            sp.setFixedWidth(96)
            self.spins[attr] = sp
            row.addWidget(sp)
            row.addStretch(1)
            bl.addLayout(row)
            bl.addStretch(1)
            form.add(box)
            form.body.addWidget(divider())

        cool = QWidget()
        cl = hbox(cool, (0, 0, 0, 0), 8)
        cl.addWidget(label("同类告警冷却时间", 13, C["text_2"]))
        cl.addStretch(1)
        self.cool = QSpinBox()
        self.cool.setRange(3, 120)
        self.cool.setSuffix(" 秒")
        self.cool.setFixedHeight(40)
        self.cool.setFixedWidth(96)
        cl.addWidget(self.cool)
        form.add(cool)

        hint = label("提示：阈值越小越灵敏，误报也越多；建议结合「数据分析」页的"
                     "告警构成做折中。", 12, C["text_3"])
        hint.setWordWrap(True)
        form.add(hint)
        lay.addWidget(form, 42)

        right = QWidget()
        rl = vbox(right, (0, 0, 0, 0), 12)

        desc = self.card("规则说明", "可解释的阈值判断")
        for title, level, text in RULES_DESC:
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 3)
            top = hbox(None, (0, 0, 0, 0), 8)
            top.addWidget(label(title, 12, C["text"], True))
            color = C["red"] if level == "高" else C["orange"] if level == "中" else C["cyan"]
            top.addWidget(Badge("默认等级 " + level, color))
            top.addStretch(1)
            bl.addLayout(top)
            t = label(text, 12, C["text_3"])
            t.setWordWrap(True)
            bl.addWidget(t)
            desc.add(box)
        desc.body.addStretch(1)
        rl.addWidget(desc)

        cur = self.card("当前生效参数", "保存后刷新")
        self.cur_label = label("", 13, C["text_2"])
        self.cur_label.setWordWrap(True)
        cur.add(self.cur_label)
        cur.body.addStretch(1)
        rl.addWidget(cur)

        history = self.card("阈值调整记录", "最近 4 次修改")
        self.hist_table = make_table(["时间", "操作人", "调整内容"],
                                     [130, 110, 0], row_height=40, stretch_col=2)
        history.add(self.hist_table)
        rl.addWidget(history)
        rl.addStretch(1)
        lay.addWidget(right, 58)
        self.root.addWidget(body, 1)

    # ------------------------------------------------------------ 数据
    def load(self):
        cfg = self.state.rule_cfg
        self.switches["boundary"].setChecked(cfg.enable_boundary)
        self.switches["crowd"].setChecked(cfg.enable_crowd)
        self.switches["congestion"].setChecked(cfg.enable_congestion)
        self.switches["reverse"].setChecked(cfg.enable_reverse)
        self.spins["ped_boundary_frames"].setValue(cfg.ped_boundary_frames)
        self.spins["ped_crowd_threshold"].setValue(cfg.ped_crowd_threshold)
        self.spins["congestion_vehicles"].setValue(cfg.congestion_vehicles)
        self.spins["reverse_angle"].setValue(cfg.reverse_angle)
        self.cool.setValue(cfg.cooldown)
        self._show_current()
        self._load_history()

    def _show_current(self):
        cfg = self.state.rule_cfg
        self.cur_label.setText(
            "边界连续帧：%d 帧　｜　聚集阈值：%d 人\n"
            "拥堵车辆阈值：%d 辆　｜　逆行夹角：%d°\n"
            "告警冷却：%d 秒\n"
            "生效规则：%s"
            % (cfg.ped_boundary_frames, cfg.ped_crowd_threshold, cfg.congestion_vehicles,
               cfg.reverse_angle, cfg.cooldown,
               "、".join([n for n, k in (("越界", "boundary"), ("聚集", "crowd"),
                                         ("拥堵", "congestion"), ("逆行", "reverse"))
                          if self.switches[k].isChecked()]) or "无"))

    def _load_history(self):
        rows = self.db.rule_threshold_logs(4)
        self.hist_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.hist_table.setItem(i, 0, cell(r["ts"][5:16], C["text_2"]))
            self.hist_table.setItem(i, 1, cell(r["user"], C["text"]))
            self.hist_table.setItem(i, 2, cell(r["target"] or r["action"], C["text_3"]))
        if not rows:
            self.hist_table.setRowCount(1)
            self.hist_table.setItem(0, 0, cell("暂无记录", C["text_3"]))

    def save(self):
        cfg = self.state.rule_cfg
        cfg.ped_boundary_frames = self.spins["ped_boundary_frames"].value()
        cfg.ped_crowd_threshold = self.spins["ped_crowd_threshold"].value()
        cfg.congestion_vehicles = self.spins["congestion_vehicles"].value()
        cfg.reverse_angle = self.spins["reverse_angle"].value()
        cfg.cooldown = self.cool.value()
        cfg.enable_boundary = self.switches["boundary"].isChecked()
        cfg.enable_crowd = self.switches["crowd"].isChecked()
        cfg.enable_congestion = self.switches["congestion"].isChecked()
        cfg.enable_reverse = self.switches["reverse"].isChecked()
        self.state.runtime.save_rule_config()
        self.state.log("修改规则阈值",
                       "拥堵 %d 辆 / 聚集 %d 人 / 冷却 %d 秒"
                       % (cfg.congestion_vehicles, cfg.ped_crowd_threshold, cfg.cooldown))
        self._show_current()
        self._load_history()
        self.win.toast("规则参数已保存并立即生效")

    def restore(self):
        self.state.rule_cfg.__init__()
        self.state.runtime.save_rule_config()
        self.state.reload_engine()
        self.load()
        self.win.toast("已恢复默认阈值")
