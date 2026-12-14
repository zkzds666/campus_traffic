# -*- coding: utf-8 -*-
"""应用运行时状态：登录用户、权限，以及共享服务（Settings / RuntimeService）。"""
from .config import APP_NAME, PAGE_ROLES, ROLES, VERSION
from .core.runtime import RuntimeService
from .core.rules import RuleEngine
from .core.settings import Settings


class AppState(object):
    def __init__(self, db):
        self.db = db
        self.settings = Settings(db)
        self.runtime = RuntimeService(db, self.settings)
        self.user = None          # dict(username, role, real_name)
        self.latest_state = {}
        self.latest_dets = []
        self.monitor = None

    # ------------------------------------------------------------ 组件（兼容旧属性名）
    @property
    def detector(self):
        return self.runtime.detector

    @detector.setter
    def detector(self, value):
        self.runtime.detector = value

    @property
    def detector_hint(self):
        return self.runtime.detector_hint

    @detector_hint.setter
    def detector_hint(self, value):
        self.runtime.detector_hint = value

    @property
    def source(self):
        return self.runtime.source

    @source.setter
    def source(self, value):
        self.runtime.source = value

    @property
    def source_hint(self):
        return self.runtime.source_hint

    @source_hint.setter
    def source_hint(self, value):
        self.runtime.source_hint = value

    @property
    def llm(self):
        return self.runtime.llm

    @llm.setter
    def llm(self, value):
        self.runtime.llm = value

    @property
    def engine(self):
        return self.runtime.engine

    @property
    def rule_cfg(self):
        return self.runtime.rule_cfg

    # ------------------------------------------------------------ 身份
    def login(self, username, password):
        row = self.db.verify_user(username, password)
        if row:
            self.user = {"id": row["id"], "username": row["username"],
                         "role": row["role"], "real_name": row["real_name"]}
            self.db.add_log(username, ROLES[row["role"]]["name"], "登录系统", "身份认证")
            return True
        return False

    def logout(self):
        if self.user:
            self.db.add_log(self.user["username"], self.role_name, "退出系统", "")
        self.user = None

    @property
    def role(self):
        return self.user["role"] if self.user else ""

    @property
    def role_name(self):
        return ROLES.get(self.role, {}).get("name", "")

    @property
    def display_name(self):
        return self.user["real_name"] if self.user else ""

    def can(self, page_key):
        return self.role in PAGE_ROLES.get(page_key, [])

    # ------------------------------------------------------------ 工具
    def log(self, action, target=""):
        if self.user:
            self.db.add_log(self.user["username"], self.role_name, action, target)

    def refresh_llm(self):
        return self.runtime.refresh_llm()

    def reload_source(self):
        return self.runtime.reload_source()

    def reload_detector(self):
        return self.runtime.reload_detector()

    def reload_engine(self):
        """按当前 rule_cfg 重建规则引擎，并通知监视线程。"""
        self.runtime.engine = RuleEngine(self.runtime.rule_cfg, locations=["东门主干道"])
        if self.monitor is not None:
            self.monitor.set_engine(self.runtime.engine)

    def summary(self):
        return self.engine.summary_text(self.latest_state or None)

    @property
    def app_title(self):
        return "%s %s" % (APP_NAME, VERSION)
