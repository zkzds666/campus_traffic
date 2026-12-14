# -*- coding: utf-8 -*-
"""用户管理：三级角色的账号维护与权限矩阵（仅管理员可见）。"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QDialog, QGridLayout, QLineEdit,
                             QMessageBox, QPushButton, QWidget)

from ...config import C, PAGE_ROLES, ROLES
from ..widgets import Badge, cell, divider, hbox, label, make_table, vbox
from .base import BasePage


class AddUserDialog(QDialog):
    def __init__(self, parent=None):
        super(AddUserDialog, self).__init__(parent)
        self.setWindowTitle("新增用户")
        self.setFixedSize(380, 320)
        self.setObjectName("AddUserDialog")
        self.setStyleSheet("#AddUserDialog{background:%s;}" % C["card"])
        lay = vbox(self, (24, 22, 24, 18), 10)
        lay.addWidget(label("新增用户", 15, C["text"], True))
        lay.addWidget(divider())

        self.edits = {}
        for key, name, ph in (("username", "账号", "登录账号，如 zhangsan"),
                              ("real_name", "姓名", "真实姓名"),
                              ("phone", "手机号", "选填"),
                              ("password", "初始密码", "登录密码")):
            lay.addWidget(label(name, 13, C["text_2"]))
            e = QLineEdit()
            e.setPlaceholderText(ph)
            e.setFixedHeight(40)
            self.edits[key] = e
            lay.addWidget(e)

        lay.addWidget(label("角色", 13, C["text_2"]))
        self.role = QComboBox()
        self.role.setFixedHeight(40)
        for key in ("user", "admin"):
            self.role.addItem(ROLES[key]["name"], key)
        lay.addWidget(self.role)
        lay.addStretch(1)

        row = hbox(None, (0, 0, 0, 0), 8)
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setFixedHeight(40)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("确认新增")
        ok.setObjectName("Primary")
        ok.setFixedHeight(40)
        ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

    def _accept(self):
        if not self.edits["username"].text().strip() or not self.edits["password"].text().strip():
            QMessageBox.warning(self, "提示", "账号与初始密码不能为空")
            return
        self.accept()

    def values(self):
        return {
            "username": self.edits["username"].text().strip(),
            "real_name": self.edits["real_name"].text().strip() or "未命名",
            "phone": self.edits["phone"].text().strip(),
            "password": self.edits["password"].text().strip(),
            "role": self.role.currentData(),
        }


class UsersPage(BasePage):
    def __init__(self, ctx):
        super(UsersPage, self).__init__(
            ctx, "用户管理",
            "账号维护：管理员拥有全部权限，普通用户只做监控与告警处置")
        self.add_action(self.make_button("新增用户", True, self.add_user))
        self.add_action(self.make_button("启用 / 停用", False, self.toggle))
        del_btn = self.make_button("删除", False, self.remove)
        del_btn.setObjectName("Danger")
        del_btn.setStyleSheet("")
        self.add_action(del_btn)
        self._build()
        self.reload()

    def _build(self):
        body, lay = self.row(12)

        left = self.card("账号列表", "")
        self.table = make_table(["ID", "账号", "姓名", "角色", "手机号", "状态", "最近登录"],
                                [46, 96, 104, 104, 124, 66, 0], stretch_last=False,
                                stretch_col=6)
        left.add(self.table)
        left.body.addWidget(divider())
        self.summary_row = hbox(None, (0, 0, 0, 0), 22)
        left.body.addLayout(self.summary_row)
        self.hint = label("", 13, C["text_3"])
        left.add(self.hint)
        left.body.addStretch(1)
        lay.addWidget(left, 66)

        right = self.card("角色权限矩阵", "按页面维度控制")
        right.setMinimumWidth(320)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        heads = ["功能页面", "管理员", "普通用户"]
        for i, h in enumerate(heads):
            lb = label(h, 12, C["text_2"], True)
            lb.setAlignment(Qt.AlignCenter if i else Qt.AlignLeft)
            grid.addWidget(lb, 0, i)

        names = {"dashboard": "总览看板", "monitor": "实时监控", "assistant": "智能问答",
                 "alerts": "告警中心", "analytics": "数据分析", "model": "模型管理",
                 "rules": "规则配置", "users": "用户管理", "logs": "操作日志",
                 "settings": "系统设置"}
        for r, (key, name) in enumerate(names.items(), start=1):
            grid.addWidget(label(name, 12, C["text"]), r, 0)
            for ci, role in enumerate(("admin", "user"), start=1):
                ok = role in PAGE_ROLES.get(key, [])
                dot = label("●" if ok else "○", 11,
                            C["green"] if ok else "#D6DEE9", True)
                dot.setAlignment(Qt.AlignCenter)
                grid.addWidget(dot, r, ci)
        right.body.addLayout(grid)
        right.body.addWidget(divider())

        for key in ("admin", "user"):
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 2)
            top = hbox(None, (0, 0, 0, 0), 6)
            top.addWidget(Badge(ROLES[key]["name"], ROLES[key]["color"]))
            top.addStretch(1)
            bl.addLayout(top)
            t = label(ROLES[key]["desc"], 12, C["text_3"])
            t.setWordWrap(True)
            bl.addWidget(t)
            right.add(box)
        right.body.addStretch(1)
        lay.addWidget(right, 34)
        self.root.addWidget(body, 1)

    # ------------------------------------------------------------ 数据
    def reload(self):
        rows = self.db.list_users()
        self.rows = rows
        self.table.setRowCount(len(rows))
        for i, u in enumerate(rows):
            meta = ROLES.get(u["role"], {})
            self.table.setItem(i, 0, cell(u["id"], C["text_3"]))
            self.table.setItem(i, 1, cell(u["username"], C["text"], True))
            self.table.setItem(i, 2, cell(u["real_name"], C["text_2"]))
            self.table.setItem(i, 3, cell(meta.get("name", u["role"]), meta.get("color", C["text"])))
            self.table.setItem(i, 4, cell(u["phone"] or "—", C["text_3"]))
            self.table.setItem(i, 5, cell(u["status"], C["green"] if u["status"] == "启用" else C["red"]))
            self.table.setItem(i, 6, cell((u["last_login"] or "—")[5:16], C["text_3"]))
        self.hint.setText("共 %d 个账号　｜　当前登录：%s（%s）"
                          % (len(rows), self.state.display_name, self.state.role_name))
        while self.summary_row.count():
            it = self.summary_row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        enabled = len([u for u in rows if u["status"] == "启用"])
        by_role = {}
        for u in rows:
            by_role[u["role"]] = by_role.get(u["role"], 0) + 1
        for name, val, color in (("账号总数", len(rows), C["text"]),
                                 ("启用", enabled, C["green"]),
                                 ("停用", len(rows) - enabled, C["red"]),
                                 ("管理员", by_role.get("admin", 0), ROLES["admin"]["color"]),
                                 ("普通用户", by_role.get("user", 0), ROLES["user"]["color"])):
            box = QWidget()
            bl = vbox(box, (0, 0, 0, 0), 1)
            bl.addWidget(label(name, 12, C["text_3"]))
            bl.addWidget(label(str(val), 15, color, True))
            self.summary_row.addWidget(box)
        self.summary_row.addStretch(1)
        if rows:
            self.table.selectRow(0)

    def _selected(self):
        idx = self.table.currentRow()
        if idx < 0 or idx >= len(self.rows):
            self.win.toast("请先选择一个账号")
            return None
        return self.rows[idx]

    def add_user(self):
        dlg = AddUserDialog(self)
        if dlg.exec_() == QDialog.Accepted:
            v = dlg.values()
            uid = self.db.add_user(v["username"], v["password"], v["role"],
                                   v["real_name"], v["phone"])
            if uid is None:
                QMessageBox.warning(self, "提示", "账号已存在，请更换账号名")
                return
            self.state.log("新增用户", v["username"])
            self.reload()
            self.win.toast("已新增用户 %s" % v["username"])

    def toggle(self):
        u = self._selected()
        if not u:
            return
        if u["id"] == self.state.user["id"]:
            QMessageBox.warning(self, "提示", "不能停用当前登录账号")
            return
        new = "停用" if u["status"] == "启用" else "启用"
        self.db.set_user_status(u["id"], new)
        self.state.log("修改用户状态", "%s → %s" % (u["username"], new))
        self.reload()
        self.win.toast("账号 %s 已%s" % (u["username"], new))

    def remove(self):
        u = self._selected()
        if not u:
            return
        if u["id"] == self.state.user["id"]:
            QMessageBox.warning(self, "提示", "不能删除当前登录账号")
            return
        if QMessageBox.question(self, "确认删除", "确定删除账号 %s 吗？" % u["username"],
                                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.db.delete_user(u["id"])
            self.state.log("删除用户", u["username"])
            self.reload()
            self.win.toast("已删除账号 %s" % u["username"])
