# -*- coding: utf-8 -*-
"""
模型管理：模型信息、性能指标、类别分布与训练记录。
有 models/model_info.json（由 tools/export_weights.py 生成）时展示真实指标，
没有时展示示例值并明确标注，避免答辩时把示例数据当成实验结果。
"""
import os

from PyQt5.QtWidgets import QWidget

from ...config import C
from ...core.detector import load_model_meta
from ..widgets import (BarChart, Legend, StatCard, cell, divider, hbox, label,
                       make_table, vbox)
from .base import BasePage

SAMPLE_TRAIN_LOG = [
    ("第 1 轮", "0.412", "0.238", "0.61", "12.4 min"),
    ("第 10 轮", "0.688", "0.412", "0.79", "11.8 min"),
    ("第 25 轮", "0.792", "0.503", "0.84", "11.6 min"),
    ("第 40 轮", "0.831", "0.548", "0.86", "11.5 min"),
    ("第 50 轮", "0.862", "0.571", "0.88", "11.5 min"),
]

SAMPLE_DIST = [("行人", 2410), ("机动车", 1580), ("电动车", 860)]


class ModelPage(BasePage):
    def __init__(self, ctx):
        super(ModelPage, self).__init__(
            ctx, "模型管理",
            "YOLOv8n 微调结果的指标、类别分布与训练过程记录")
        self.add_action(self.make_button("加载权重", True, self.load_weights))
        self.add_action(self.make_button("打开权重目录", False, self.open_dir))
        self._build()
        self._fill()

    # ------------------------------------------------------------ 布局
    def _build(self):
        row, lay = self.row(12)
        self.s_map = StatCard("mAP@0.5", "—", "", C["brand"], "◈")
        self.s_map95 = StatCard("mAP@0.5:0.95", "—", "", C["purple"], "◇")
        self.s_speed = StatCard("单帧推理", "—", "ms", C["orange"], "⚡")
        self.s_size = StatCard("模型体积", "—", "MB", C["green"], "▣")
        for w in (self.s_map, self.s_map95, self.s_speed, self.s_size):
            w.setFixedHeight(90)
            lay.addWidget(w)
        self.root.addWidget(row)

        mid, mlay = self.row(12)

        info = self.card("模型信息", "来源：models/model_info.json")
        info.setMinimumHeight(226)
        self.info_box = QWidget()
        self.info_lay = vbox(self.info_box, (0, 0, 0, 0), 6)
        info.add(self.info_box)
        info.body.addStretch(1)
        mlay.addWidget(info, 42)

        dist = self.card("数据集与类别分布", "自建校园数据集")
        dist.setMinimumHeight(226)
        chart = QWidget()
        cl = hbox(chart, (0, 0, 0, 0), 10)
        self.bar = BarChart(height=150, color=C["brand"])
        cl.addWidget(self.bar, 62)
        self.legend = Legend()
        cl.addWidget(self.legend, 38)
        dist.add(chart, 1)
        self.dist_note = label("", 12, C["text_3"])
        dist.add(self.dist_note)
        dist.body.addStretch(1)
        mlay.addWidget(dist, 58)
        self.root.addWidget(mid, 5)

        log = self.card("微调训练记录", "")
        log.setMinimumHeight(196)
        self.log_hint = log.hint_label
        self.table = make_table(["训练轮次", "mAP@0.5", "mAP@0.5:0.95", "精确率", "单轮耗时"],
                                [110, 100, 120, 100, 100], row_height=28)
        log.add(self.table)
        log.body.addStretch(1)
        self.root.addWidget(log, 4)

    # ------------------------------------------------------------ 数据
    def _fill(self):
        meta = load_model_meta()
        self.meta = meta
        has_meta = bool(meta and meta.get("map50") is not None)

        # 指标卡
        if has_meta:
            self.s_map.set_value("%.3f" % meta["map50"], "", "验证集")
            self.s_map95.set_value("%.3f" % (meta.get("map50_95") or 0), "", "验证集")
            self.s_size.set_value("%.2f" % (meta.get("size_mb") or 0), "MB",
                                  os.path.basename(meta.get("weights", "")))
        else:
            self.s_map.set_value("—", "", "未接入训练结果")
            self.s_map95.set_value("—", "", "未接入训练结果")
            self.s_size.set_value("—", "MB", "未接入训练结果")
        self.s_speed.set_value("—", "ms",
                               "需加载真实权重后测" if not self.state.detector.is_demo
                               else "当前为仿真模式")

        # 模型信息
        while self.info_lay.count():
            it = self.info_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        det = self.state.detector
        rows = [
            ("当前检测器", det.name),
            ("权重文件", (os.path.basename(det.weights) if getattr(det, "weights", None)
                          else "未加载（仿真）")),
            ("基础权重", meta.get("model", "yolov8n.pt") if has_meta else "yolov8n.pt"),
            ("输入尺寸", "%d × %d" % (meta.get("imgsz", 640), meta.get("imgsz", 640))),
            ("检测类别", " / ".join(meta.get("classes") or ["行人", "机动车", "电动车"])),
            ("训练轮数", str(meta.get("epochs", "—"))),
            ("导出时间", meta.get("exported_at", "—")),
            ("推理后端", "Ultralytics + PyTorch"),
            ("部署形态", "桌面端单机推理（CPU 可用）"),
        ]
        for k, v in rows:
            r = QWidget()
            r.setFixedHeight(30)
            rl = hbox(r, (0, 0, 0, 0), 8)
            rl.addWidget(label(k, 12, C["text_2"]))
            rl.addStretch(1)
            val = label(str(v), 12, C["text"], True)
            rl.addWidget(val)
            self.info_lay.addWidget(r)

        # 类别分布：优先用真实 stats.json 的 per_class
        stats = (meta or {}).get("dataset") or {}
        per_class = stats.get("per_class") or {}
        dist = []
        for name, default in SAMPLE_DIST:
            if per_class.get(name):
                dist.append((name, int(per_class[name])))
            elif not per_class:
                dist.append((name, default))
        if not dist:
            dist = list(SAMPLE_DIST)
        total = sum(v for _n, v in dist) or 1
        colors = [C["brand"], C["cyan"], C["orange"]]
        self.bar.set_data([d[0] for d in dist], [d[1] for d in dist], C["brand"])
        self.legend.set_items([
            (name, "%d 个 · %d%%" % (v, v * 100 // total), colors[i % len(colors)])
            for i, (name, v) in enumerate(dist)])
        images = stats.get("images") or {}
        if images:
            self.dist_note.setText(
                "训练集 %s 张 ｜ 验证集 %s 张 ｜ 测试集 %s 张"
                % (images.get("train", "-"), images.get("val", "-"), images.get("test", "-")))
        else:
            self.dist_note.setText("示例数据：接入真实训练结果后自动替换为数据集统计")

        # 训练记录
        if has_meta:
            self.log_hint.setText("真实训练结果 · model_info.json")
            rows_data = [("共 %s 轮" % meta.get("epochs", "—"),
                          "%.3f" % meta["map50"],
                          "%.3f" % (meta.get("map50_95") or 0),
                          "—",
                          "%.1f 分钟" % ((meta.get("train_seconds") or 0) / 60.0))]
        else:
            self.log_hint.setText("示例数据 · 训练后自动替换")
            rows_data = SAMPLE_TRAIN_LOG
        self.table.setRowCount(len(rows_data))
        for i, r in enumerate(rows_data):
            self.table.setItem(i, 0, cell(r[0], C["text"], True))
            self.table.setItem(i, 1, cell(r[1], C["brand"], True))
            self.table.setItem(i, 2, cell(r[2], C["purple"], True))
            self.table.setItem(i, 3, cell(r[3], C["text_2"]))
            self.table.setItem(i, 4, cell(r[4], C["text_3"]))

    # ------------------------------------------------------------ 操作
    def load_weights(self):
        hint = self.state.reload_detector()
        self.state.log("加载模型权重", hint)
        self.meta = load_model_meta()
        self._fill()
        if self.state.detector.is_demo:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(
                self, "加载权重",
                "未能加载真实权重，已保持仿真模式。\n\n"
                "原因：%s\n\n"
                "接入步骤：\n"
                "1. pip install ultralytics\n"
                "2. 把 best.pt 放进 models/ 目录\n"
                "3. 回到本页点「加载权重」" % hint)
        else:
            self.win.toast("已加载真实权重：%s" % hint)

    def on_show(self):
        super(ModelPage, self).on_show()
        self._fill()

    def open_dir(self):
        from ...config import MODEL_DIR
        try:
            os.startfile(MODEL_DIR)
        except Exception:
            import subprocess
            subprocess.Popen(["explorer", MODEL_DIR])
