# -*- coding: utf-8 -*-
"""智能问答：大模型把检测数据讲成人话，并提供处置建议。"""
import time

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QTextEdit, QWidget)

from ...config import C
from ..widgets import Badge, IconBox, divider, hbox, label, vbox
from .base import BasePage

QUICK = ["现在有多少人和车？", "道路拥堵情况怎么样？",
         "有哪些告警需要注意？", "给我一份处置建议", "总结当前整体态势"]


class _AnswerWorker(QThread):
    """后台线程调用大模型，避免网络慢时冻结界面。"""

    answered = pyqtSignal(str)

    def __init__(self, llm, question, state, summary, parent=None):
        super(_AnswerWorker, self).__init__(parent)
        self.llm = llm
        self.question = question
        self.state = state
        self.summary = summary

    def run(self):
        try:
            answer = self.llm.answer(self.question, self.state, self.summary)
            if not answer:
                answer = "（模型没有返回内容，请稍后再试）"
        except Exception as exc:
            answer = "抱歉，回答生成失败（%s）。请稍后再试，或使用快捷提问。" % type(exc).__name__
        self.answered.emit(answer)


class AssistantPage(BasePage):
    def __init__(self, ctx):
        super(AssistantPage, self).__init__(
            ctx, "智能问答",
            "把结构化检测结果交给大模型，用自然语言对话的方式查询与决策")
        self.add_action(self.make_button("清空对话", False, self.clear_chat))
        self._suggest = None
        self._worker = None
        self._build()
        self._welcome()
        self._refresh_panel()

    # ------------------------------------------------------------ 布局
    def _build(self):
        body, lay = self.row(12)

        chat = self.card("", "", (12, 12, 12, 12))
        cl = chat.body

        head = QWidget()
        hl = hbox(head, (4, 0, 4, 0), 10)
        hl.addWidget(IconBox("AI", C["brand"], 34))
        hb = QWidget()
        hbl = vbox(hb, (0, 0, 0, 0), 1)
        self.engine_name = label(self.state.llm.name, 12, C["text"], True)
        self.engine_desc = label(self._engine_desc(), 12, C["text_3"])
        hbl.addWidget(self.engine_name)
        hbl.addWidget(self.engine_desc)
        hl.addWidget(hb)
        hl.addStretch(1)
        hl.addWidget(Badge("上下文：实时检测数据", C["green"]))
        cl.addWidget(head)
        cl.addWidget(divider())

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setObjectName("ChatScroll")
        self.scroll.setStyleSheet("#ChatScroll{background:transparent;}"
                                  "#ChatScroll > QWidget > QWidget{background:transparent;}")
        self.holder = QWidget()
        self.holder.setObjectName("ChatHolder")
        self.holder.setStyleSheet("#ChatHolder{background:transparent;}")
        self.msgs = vbox(self.holder, (4, 10, 4, 10), 10)
        self.msgs.addStretch(1)
        self.scroll.setWidget(self.holder)
        cl.addWidget(self.scroll, 1)

        inp = QWidget()
        il = hbox(inp, (0, 0, 0, 0), 8)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("输入你的问题，例如：现在东门路口拥堵吗？")
        self.edit.setFixedHeight(40)
        self.edit.returnPressed.connect(self.send)
        self.send_btn = QPushButton("发送")
        self.send_btn.setObjectName("Primary")
        self.send_btn.setFixedSize(76, 38)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self.send)
        il.addWidget(self.edit, 1)
        il.addWidget(self.send_btn)
        cl.addWidget(inp)

        lay.addWidget(chat, 68)

        # ---------------- 右侧
        side = QWidget()
        sl = vbox(side, (0, 0, 0, 0), 12)

        live = self.card("实时态势快照", "每秒刷新")
        self.live_text = QTextEdit()
        self.live_text.setReadOnly(True)
        self.live_text.setFixedHeight(112)
        self.live_text.setStyleSheet(
            "QTextEdit{background:%s; border:1px solid %s; border-radius:10px;"
            " font-size:13px; color:%s; padding:10px;}" % (C["fill_2"], C["line_soft"], C["text_2"]))
        live.add(self.live_text)
        sl.addWidget(live)

        quick = self.card("快捷提问", "点击直接发送")
        for q in QUICK:
            btn = QPushButton(q + "    ›")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton{text-align:left; background:%s; border:none;"
                " border-radius:10px; padding:11px 14px; font-size:14px; color:%s;}"
                "QPushButton:hover{background:%s; color:%s;}"
                % (C["fill_2"], C["text"], C["fill"], C["text"]))
            btn.clicked.connect(lambda _=False, t=q: self.send(t))
            quick.add(btn)
        sl.addWidget(quick)

        note = self.card("说明", "")
        t = label("问题会结合当前画面的检测结果回答。未配置扣子 API Key 时，"
                  "系统自动使用本地模板引擎，保证演示不中断。", 12, C["text_3"])
        t.setWordWrap(True)
        note.add(t)
        note.add(divider())
        note.add(label("配置路径：系统设置 → 大模型接口", 12, C["brand"]))
        sl.addWidget(note)
        sl.addStretch(1)
        lay.addWidget(side, 32)
        self.root.addWidget(body, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh_panel)
        self.timer.start(1500)

    def _engine_desc(self):
        if self.state.llm.name == "扣子大模型":
            return "已连接扣子平台，答案由大模型生成"
        return "未配置 API Key，当前为本地模板引擎（可离线运行）"

    # ------------------------------------------------------------ 消息气泡
    def _bubble(self, text, mine=False):
        wrap = QWidget()
        wl = hbox(wrap, (0, 2, 0, 2), 8)
        bubble = QLabel(text)
        bubble.setWordWrap(True)
        est = min(470, max(160, int(len(text) * 13.2) + 34))
        bubble.setMinimumWidth(est)
        bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bubble.setMaximumWidth(520)
        if mine:
            bubble.setStyleSheet(
                "background:%s; color:%s; border-radius:12px;"
                " padding:11px 15px; font-size:15px; line-height:23px;"
                % (C["primary"], C["primary_fg"]))
            wl.addStretch(1)
            wl.addWidget(bubble)
        else:
            bubble.setStyleSheet(
                "background:%s; color:%s; border:1px solid %s;"
                " border-radius:12px; padding:11px 15px; font-size:15px; line-height:23px;"
                % (C["card"], C["text"], C["line"]))
            avatar = IconBox("AI", C["brand"], 26)
            wl.addWidget(avatar, 0, Qt.AlignTop)
            wl.addWidget(bubble)
            wl.addStretch(1)
        self.msgs.insertWidget(self.msgs.count() - 1, wrap)
        QTimer.singleShot(30, self._scroll_bottom)

    def _scroll_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _welcome(self):
        self._bubble("你好，我是校园交通智能感知系统的助手。可以问我当前画面的人数车辆、"
                     "拥堵情况、告警事件，或者让我给出处置建议。")
        self._suggest_block()

    def _suggest_block(self):
        """空状态：居中的推荐问题卡片"""
        block = QWidget()
        bl = vbox(block, (0, 18, 0, 0), 10)
        title = label("试试这些问题", 15, C["text_2"], True)
        title.setAlignment(Qt.AlignCenter)
        bl.addWidget(title)
        wrap = QWidget()
        wl = hbox(wrap, (0, 0, 0, 0), 10)
        wl.addStretch(1)
        for q in ("现在有多少人和车？", "道路拥堵情况怎么样？", "给我一份处置建议"):
            btn = QPushButton(q)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton{background:%s; border:1px solid %s; border-radius:16px;"
                " padding:10px 18px; font-size:14px; color:%s;}"
                "QPushButton:hover{border-color:%s; color:%s;}"
                % (C["card"], C["line"], C["text"], C["brand"], C["brand"]))
            btn.clicked.connect(lambda _=False, t=q: self.send(t))
            wl.addWidget(btn)
        wl.addStretch(1)
        bl.addWidget(wrap)
        bl.addStretch(1)
        self._suggest = block
        self.msgs.insertWidget(self.msgs.count() - 1, block)

    def clear_chat(self):
        while self.msgs.count() > 1:
            it = self.msgs.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._suggest = None
        self._welcome()

    # ------------------------------------------------------------ 逻辑
    def _refresh_panel(self):
        state = self.state.latest_state
        if not state:
            self.live_text.setPlainText("等待检测数据…")
            return
        c = state["counts"]
        self.live_text.setPlainText(
            "时间：%s\n目标：%d 个（机动车 %d / 行人 %d / 电动车 %d）\n"
            "通行：%s，拥堵指数 %.2f\n机动车道行人：%d 人，斑马线：%d 人"
            % (state["ts"], state["total"], c["机动车"], c["行人"], c["电动车"],
               state["congestion_level"], state["congestion"],
               state["road_pedestrians"], state["cross_pedestrians"]))

    def send(self, text=None):
        question = (text if isinstance(text, str) else self.edit.text()).strip()
        if not question or (self._worker is not None and self._worker.isRunning()):
            return
        if not isinstance(text, str):
            self.edit.clear()
        if getattr(self, "_suggest", None) is not None:
            self._suggest.setParent(None)
            self._suggest.deleteLater()
            self._suggest = None
        self._bubble(question, mine=True)

        state = self.state.latest_state or {
            "counts": {"行人": 0, "机动车": 0, "电动车": 0}, "total": 0,
            "congestion": 0, "congestion_level": "畅通", "road_pedestrians": 0,
            "cross_pedestrians": 0, "cross_vehicles": 0, "events": [],
            "ts": time.strftime("%H:%M:%S")}
        summary = self.state.engine.summary_text(state)

        self.send_btn.setEnabled(False)
        self.send_btn.setText("思考中")
        self._worker = _AnswerWorker(self.state.llm, question, state, summary, self)
        self._worker.answered.connect(lambda ans, q=question: self._on_answer(q, ans))
        self._worker.finished.connect(self._on_answer_finished)
        self._worker.start()

    def _on_answer(self, question, answer):
        self._bubble(answer)
        self.state.log("智能问答", question[:24])

    def _on_answer_finished(self):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")

    def on_show(self):
        super(AssistantPage, self).on_show()
        self.engine_name.setText(self.state.llm.name)
        self.engine_desc.setText(self._engine_desc())
        self._refresh_panel()
