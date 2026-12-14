# -*- coding: utf-8 -*-
"""系统设置：声明式 schema（键、默认值、类型、格式化）位于 Database 之上。

所有设置项只在 DEFAULTS / Settings 里定义；页面、运行时服务、LLM 都通过
Settings 的属性读写，不再各自 db.get("...") 拼字符串键和默认值。
"""

DEFAULTS = {
    "coze_api_key": "",
    "coze_bot_id": "",
    "detect_conf": "0.45",
    "detect_iou": "0.45",
    "source": "Campus-Cam-01（东门）",
    "data_keep_days": "30",
    "source_type": "demo",
    "source_arg": "",
    "detector_mode": "auto",
    "weights_path": "",
    "theme": "light",
}


class Settings(object):
    """对 settings 表的类型化访问；写入即落库。"""

    SOURCE_TYPES = ("demo", "camera", "file", "images")
    DETECTOR_MODES = ("auto", "demo")

    def __init__(self, db):
        self.db = db

    # ------------------------------------------------------------ 原始读写
    def get(self, key, default=None):
        if default is None:
            default = DEFAULTS.get(key, "")
        return self.db.get(key, default)

    def set(self, key, value):
        self.db.set(key, "" if value is None else value)

    # ------------------------------------------------------------ 类型化属性
    @property
    def source_type(self):
        v = self.get("source_type")
        return v if v in self.SOURCE_TYPES else "demo"

    @property
    def source_arg(self):
        return self.get("source_arg")

    @property
    def source_label(self):
        return self.get("source", DEFAULTS["source"])

    @property
    def detector_mode(self):
        v = self.get("detector_mode")
        return v if v in self.DETECTOR_MODES else "auto"

    @property
    def weights_path(self):
        return self.get("weights_path")

    @property
    def detect_conf(self):
        return self._bounded_float("detect_conf", 0.45)

    @property
    def detect_iou(self):
        return self._bounded_float("detect_iou", 0.45)

    @property
    def data_keep_days(self):
        try:
            return max(1, int(self.get("data_keep_days")))
        except (TypeError, ValueError):
            return 30

    @property
    def coze_api_key(self):
        return (self.get("coze_api_key") or "").strip()

    @property
    def coze_bot_id(self):
        return (self.get("coze_bot_id") or "").strip()

    @property
    def theme(self):
        return "dark" if self.get("theme") == "dark" else "light"

    def _bounded_float(self, key, default):
        try:
            v = float(self.get(key))
        except (TypeError, ValueError):
            v = default
        return max(0.05, min(0.95, v))

    # ------------------------------------------------------------ 写入
    def save_form(self, source_type, source_arg, detector_mode, weights_path,
                  detect_conf, detect_iou, data_keep_days, coze_api_key, coze_bot_id):
        """设置页保存：一次性写入所有字段，类型转换与格式化只在这里做。"""
        self.set("source_type", source_type)
        self.set("source_arg", (source_arg or "").strip())
        self.set("detector_mode", detector_mode)
        self.set("weights_path", (weights_path or "").strip())
        self.set("detect_conf", "%.2f" % float(detect_conf))
        self.set("detect_iou", "%.2f" % float(detect_iou))
        self.set("data_keep_days", str(int(data_keep_days)))
        self.set("coze_api_key", (coze_api_key or "").strip())
        self.set("coze_bot_id", (coze_bot_id or "").strip())

    def as_dict(self):
        return {k: self.get(k) for k in DEFAULTS}
