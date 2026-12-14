# -*- coding: utf-8 -*-
"""
登录页：极简居中表单（对齐 DSH 的登录弹窗：标题 + 输入 + 按钮，不放说明性文案）。
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget

from ..config import APP_NAME, C, DEMO_ACCOUNTS, VERSION
from . import icons
from .widgets import label, vbox


class LoginWindow(QWidget):
    logged_in = pyqtSignal(dict)

    def __init__(self, state, parent=None):
        super(LoginWindow, self).__init__(parent)
        self.state = state
        self.setWindowTitle("%s %s" % (APP_NAME, VERSION))
        self.setMinimumSize(760, 560)
        self.resize(860, 620)
        self.setObjectName("LoginRoot")
        self.setStyleSheet("#LoginRoot{background:%s;}" % C["bg"])
        self._build()

    # ------------------------------------------------------------ 界面
    def _build(self):
        outer = vbox(self, (40, 40, 40, 40), 0)
        outer.addStretch(1)

        col = QWidget()
        col.setFixedWidth(320)
        lay = vbox(col, (0, 0, 0, 0), 0)

        logo = QLabel()
        logo.setFixedSize(44, 44)
        logo.setPixmap(icons.logo_pixmap(44, C["text"], C["card"]).scaled(
            44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo, 0, Qt.AlignHCenter)
        lay.addSpacing(18)

        name = label("校园交通智能感知与预警系统", 18, C["text"], True)
        name.setAlignment(Qt.AlignCenter)
        lay.addWidget(name)
        lay.addSpacing(30)

        self.user_edit = self._field("账号")
        self.user_edit.setText(DEMO_ACCOUNTS[0][0])
        lay.addWidget(self.user_edit)
        lay.addSpacing(12)

        self.pwd_edit = self._field("密码", password=True)
        self.pwd_edit.setText(DEMO_ACCOUNTS[0][1])
        self.pwd_edit.returnPressed.connect(self._do_login)
        lay.addWidget(self.pwd_edit)

        self.err = label("", 13, C["red"])
        self.err.setAlignment(Qt.AlignCenter)
        self.err.setFixedHeight(26)
        lay.addWidget(self.err)

        self.login_btn = QPushButton("登 录")
        self.login_btn.setFixedHeight(44)
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.setStyleSheet(
            "QPushButton{background:%s; color:%s; border:none; border-radius:12px;"
            " font-size:15px; font-weight:600;}"
            "QPushButton:hover{background:%s;}"
            "QPushButton:pressed{background:%s;}"
            % (C["primary"], C["primary_fg"], C["primary_d"], C["primary_d"]))
        self.login_btn.clicked.connect(self._do_login)
        lay.addWidget(self.login_btn)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        row.addWidget(col)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)

    def _field(self, placeholder, password=False):
        """填充式输入框（无描边，聚焦时描品牌色）"""
        edit = QLineEdit()
        edit.setFixedHeight(46)
        edit.setPlaceholderText(placeholder)
        if password:
            edit.setEchoMode(QLineEdit.Password)
        edit.setStyleSheet(
            "QLineEdit{background:%s; border:1px solid transparent; border-radius:12px;"
            " padding:0 14px; font-size:15px; color:%s;}"
            "QLineEdit:focus{background:%s; border:1px solid %s;}"
            % (C["fill"], C["text"], C["card"], C["brand"]))
        return edit

    # ------------------------------------------------------------ 逻辑
    def _do_login(self):
        username = self.user_edit.text().strip()
        password = self.pwd_edit.text().strip()
        if not username or not password:
            self.err.setText("请输入账号和密码")
            return
        if self.state.login(username, password):
            self.logged_in.emit(self.state.user)
        else:
            self.err.setText("账号或密码错误")
