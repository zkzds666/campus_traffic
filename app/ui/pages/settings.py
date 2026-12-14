# -*- coding: utf-8 -*-
"""系统设置：视频源、检测参数、大模型接口与关于信息。"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QLineEdit,
                             QPushButton, QSpinBox, QWidget)

from ...config import APP_NAME, C, MODEL_DIR, VERSION
from ..widgets import Badge, divider, hbox, label, vbox
from .base import BasePage

SOURCE_TYPES = [("demo", "仿真场景（内置生成，无需素材）"),
                ("camera", "本机摄像头 / RTSP 视频流"),
                ("file", "视频文件（mp4 / avi / mov）"),
                ("images", "图片文件夹（离线逐张演示）")]


class SettingsPage(BasePage):
    def __init__(self, ctx):
        super(SettingsPage, self).__init__(
            ctx, "系统设置",
            "视频源、检测参数与大模型接口的集中配置，保存后立即生效")
        self.add_action(self.make_button("保存设置", True, self.save))
        self._build()
        self.load()

    # ------------------------------------------------------------ 布局
    def _build(self):
        body, lay = self.row(12)

        # ---------------- 左列：视频源 + 检测参数
        left = QWidget()
        ll = vbox(left, (0, 0, 0, 0), 12)

        src = self.card("视频源", "决定画面从哪里来")
        self.source_type = QComboBox()
        for key, text in SOURCE_TYPES:
            self.source_type.addItem(text, key)
        self.source_type.setFixedHeight(40)

        self.source_arg = QLineEdit()
        self.source_arg.setPlaceholderText("摄像头编号填 0；视频文件或文件夹填完整路径")
        self.source_arg.setFixedHeight(40)
        brow = hbox(None, (0, 0, 0, 0), 6)
        brow.addWidget(self.source_arg, 1)
        bfile = QPushButton("选文件")
        bfile.setObjectName("Ghost")
        bfile.setFixedHeight(40)
        bfile.setCursor(Qt.PointingHandCursor)
        bfile.clicked.connect(lambda: self._browse(False))
        bdir = QPushButton("选目录")
        bdir.setObjectName("Ghost")
        bdir.setFixedHeight(40)
        bdir.setCursor(Qt.PointingHandCursor)
        bdir.clicked.connect(lambda: self._browse(True))
        brow.addWidget(bfile)
        brow.addWidget(bdir)
        arg_wrap = QWidget()
        arg_wrap.setLayout(brow)

        for name, w, tip in (("视频源类型", self.source_type, "答辩现场没有摄像头时用「仿真场景」最稳"),
                             ("源参数", None, "演示模式可忽略；换真实素材时填写编号或路径")):
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 4)
            bl.addWidget(label(name, 13, C["text"], True))
            bl.addWidget(w if w is not None else arg_wrap)
            bl.addWidget(label(tip, 12, C["text_3"]))
            bl.addStretch(1)
            src.add(box)
        src.body.addWidget(divider())

        detect_row = QWidget()
        dl = vbox(detect_row, (0, 0, 0, 0), 4)
        dl.addWidget(label("检测器模式", 13, C["text"], True))
        self.detector_mode = QComboBox()
        self.detector_mode.addItem("自动：有权重就用 YOLOv8，否则仿真", "auto")
        self.detector_mode.addItem("强制仿真：答辩演示最稳", "demo")
        self.detector_mode.setFixedHeight(40)
        dl.addWidget(self.detector_mode)
        dl.addWidget(label("自动模式会在 models/ 目录里按 best.pt → yolov8n.pt 查找权重",
                           10, C["text_3"]))
        src.add(detect_row)

        wrow = QWidget()
        wl = vbox(wrow, (0, 0, 0, 0), 4)
        wl.addWidget(label("权重文件", 13, C["text"], True))
        self.weights_edit = QLineEdit()
        self.weights_edit.setPlaceholderText("留空则自动查找 models/best.pt")
        self.weights_edit.setFixedHeight(40)
        wh = hbox(None, (0, 0, 0, 0), 6)
        wh.addWidget(self.weights_edit, 1)
        wb = QPushButton("选择")
        wb.setObjectName("Ghost")
        wb.setFixedHeight(40)
        wb.setCursor(Qt.PointingHandCursor)
        wb.clicked.connect(self._pick_weights)
        wh.addWidget(wb)
        weights_wrap = QWidget()
        weights_wrap.setLayout(wh)
        wl.addWidget(weights_wrap)
        src.add(wrow)
        src.body.addStretch(1)
        ll.addWidget(src)

        det = self.card("检测参数", "影响推理速度与召回率")
        self.conf = QDoubleSpinBox()
        self.conf.setRange(0.10, 0.95)
        self.conf.setSingleStep(0.05)
        self.conf.setDecimals(2)
        self.conf.setFixedHeight(40)
        self.iou = QDoubleSpinBox()
        self.iou.setRange(0.10, 0.95)
        self.iou.setSingleStep(0.05)
        self.iou.setDecimals(2)
        self.iou.setFixedHeight(40)
        self.keep = QSpinBox()
        self.keep.setRange(7, 365)
        self.keep.setSuffix(" 天")
        self.keep.setFixedHeight(40)
        for name, w, tip in (("置信度阈值", self.conf, "低于该值的目标不参与统计"),
                             ("NMS IoU 阈值", self.iou, "重叠框抑制强度"),
                             ("告警数据保留", self.keep, "超期数据可在清理时删除")):
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 4)
            bl.addWidget(label(name, 13, C["text"], True))
            bl.addWidget(w)
            bl.addWidget(label(tip, 12, C["text_3"]))
            det.add(box)
        det.body.addStretch(1)
        ll.addWidget(det)
        lay.addWidget(left, 50)

        # ---------------- 右列：大模型 + 目录 + 提示
        right = QWidget()
        rl = vbox(right, (0, 0, 0, 0), 12)

        look = self.card("外观", "标题栏右上角的图标也能切换")
        from ..widgets import SegmentedControl
        from ... import theme as _theme
        self.theme_seg = SegmentedControl([("light", "浅色"), ("dark", "暗色")])
        self.theme_seg.setFixedWidth(280)
        self.theme_seg.set_current("dark" if _theme.is_dark() else "light")
        self.theme_seg.changed.connect(self._switch_theme)
        look.add(self.theme_seg)
        look.add(label("浅色适合白天与投影，暗色适合夜间接管值班屏幕", 13, C["text_3"]))
        look.body.addStretch(1)
        rl.addWidget(look)

        llm = self.card("大模型接口（扣子平台）", "不填也能用，自动走本地模板")
        self.key = QLineEdit()
        self.key.setPlaceholderText("Coze API Key，形如 pat_xxx")
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setFixedHeight(40)
        self.bot = QLineEdit()
        self.bot.setPlaceholderText("Bot ID")
        self.bot.setFixedHeight(40)
        for name, w, tip in (("API Key", self.key, "在扣子平台「发布 → API」中获取"),
                             ("Bot ID", self.bot, "对应已发布的智能体编号")):
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 4)
            bl.addWidget(label(name, 13, C["text"], True))
            bl.addWidget(w)
            bl.addWidget(label(tip, 12, C["text_3"]))
            llm.add(box)
        llm.body.addWidget(divider())
        state_row = QWidget()
        sl = hbox(state_row, (0, 0, 0, 0), 8)
        self.status_badge = Badge("本地模板引擎", C["orange"])
        sl.addWidget(label("当前引擎", 13, C["text_2"]))
        sl.addWidget(self.status_badge)
        sl.addStretch(1)
        sl.addWidget(self.make_button("测试连接", False, self.test_conn, 90))
        llm.add(state_row)
        llm.body.addStretch(1)
        rl.addWidget(llm)

        about = self.card("运行状态", "当前装配")
        self.runtime_rows = {}
        for k, name in (("detector", "检测器"), ("source", "视频源"),
                        ("weights", "权重文件"), ("db", "数据库")):
            r = QWidget()
            rr = hbox(r, (0, 0, 0, 0), 8)
            rr.addWidget(label(name, 13, C["text_2"]))
            rr.addStretch(1)
            v = label("-", 13, C["text"], True)
            self.runtime_rows[k] = v
            rr.addWidget(v)
            about.add(r)
        about.body.addWidget(divider())
        for k, v in (("数据文件", "data/campus.db"), ("导出目录", "exports/"),
                     ("模型目录", "models/"), ("标注数据", "dataset/")):
            r = QWidget()
            rr = hbox(r, (0, 0, 0, 0), 8)
            rr.addWidget(label(k, 13, C["text_2"]))
            rr.addStretch(1)
            rr.addWidget(label(v, 12, C["brand"]))
            about.add(r)
        about.body.addStretch(1)
        rl.addWidget(about)

        tips = self.card("使用提示", "")
        t = label("1. 答辩演示建议保持「仿真场景 + 强制仿真」，不受网络、显卡、素材影响；\n"
                  "2. 想跑真实模型：装 ultralytics，把 best.pt 放进 models/，"
                  "视频源改成「视频文件」或「摄像头」，模式选「自动」；\n"
                  "3. 阈值改动在「规则配置」页，「告警中心」可导出 CSV 做论文图表。",
                  10, C["text_3"])
        t.setWordWrap(True)
        tips.add(t)
        tips.body.addStretch(1)
        rl.addWidget(tips)
        rl.addStretch(1)
        lay.addWidget(right, 50)
        self.root.addWidget(body, 1)

    # ------------------------------------------------------------ 交互
    def _browse(self, is_dir):
        start = self.source_arg.text().strip() or os.path.expanduser("~")
        if is_dir:
            path = QFileDialog.getExistingDirectory(self, "选择图片文件夹", start)
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "选择视频文件", start,
                "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)")
        if path:
            self.source_arg.setText(path)

    def _pick_weights(self):
        start = self.weights_edit.text().strip() or MODEL_DIR
        path, _ = QFileDialog.getOpenFileName(self, "选择权重文件", start,
                                              "PyTorch 权重 (*.pt);;所有文件 (*.*)")
        if path:
            self.weights_edit.setText(path)

    def _switch_theme(self, mode):
        self.win.set_theme(mode)
        self.state.log("切换界面主题", "暗色" if mode == "dark" else "浅色")

    # ------------------------------------------------------------ 数据
    def load(self):
        s = self.state.settings
        idx = self.source_type.findData(s.source_type)
        self.source_type.setCurrentIndex(max(0, idx))
        self.source_arg.setText(s.source_arg)
        idx = self.detector_mode.findData(s.detector_mode)
        self.detector_mode.setCurrentIndex(max(0, idx))
        self.weights_edit.setText(s.weights_path)
        self.conf.setValue(s.detect_conf)
        self.iou.setValue(s.detect_iou)
        self.keep.setValue(s.data_keep_days)
        self.key.setText(s.coze_api_key)
        self.bot.setText(s.coze_bot_id)
        self._refresh_badge()
        self._refresh_runtime()

    def _refresh_badge(self):
        if self.state.llm.name == "扣子大模型":
            self.status_badge.setText("扣子大模型")
            self.status_badge.apply(C["green"])
        else:
            self.status_badge.setText("本地模板引擎")
            self.status_badge.apply(C["orange"])

    def _refresh_runtime(self):
        st = self.state
        self.runtime_rows["detector"].setText(st.detector.name)
        self.runtime_rows["source"].setText(
            getattr(st.source, "name", None) or "仿真场景（内置生成）")
        self.runtime_rows["weights"].setText(
            os.path.basename(st.detector.weights) if getattr(st.detector, "weights", None)
            else "—（仿真模式）")
        self.runtime_rows["db"].setText("SQLite · 正常")

    def save(self):
        self.state.settings.save_form(
            self.source_type.currentData(), self.source_arg.text(),
            self.detector_mode.currentData(), self.weights_edit.text(),
            self.conf.value(), self.iou.value(), self.keep.value(),
            self.key.text(), self.bot.text())

        hint_det, hint_src = self.state.runtime.apply_settings()
        self._refresh_badge()
        self._refresh_runtime()

        self.state.log("修改系统设置", "%s ｜ %s"
                       % (self.source_type.currentText(), hint_det[:24]))
        self.win.toast("设置已保存：%s；%s" % (hint_src, hint_det))

    def test_conn(self):
        key = self.key.text().strip()
        bot = self.bot.text().strip()
        if not key or not bot:
            self.win.toast("请先填写 API Key 与 Bot ID")
            return
        from ...core.llm import CozeLLM
        llm = CozeLLM(key, bot, timeout=6)
        try:
            out = llm._chat("你好，请回复“连接成功”")
            self.win.toast("连接成功：%s" % (out[:24] if out else "接口已响应"))
        except Exception as exc:
            self.win.toast("连接失败：%s（离线演示不受影响）" % type(exc).__name__)
