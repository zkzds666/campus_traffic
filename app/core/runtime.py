# -*- coding: utf-8 -*-
"""运行时服务：持有检测器 / 帧源 / 规则引擎 / 大模型与唯一的监视线程。

设置页与模型页只调用这里的动词（apply_settings / reload_detector / ...），
不再自己重建组件、反查线程、或者直接改对象字段。
"""
import json

from .detector import DemoDetector, create_detector
from .llm import create_llm
from .rules import RuleConfig, RuleEngine
from .settings import Settings
from .source import create_source

RULE_SETTING_KEY = "rule_config"
RULE_FIELDS = ("ped_boundary_frames", "ped_crowd_threshold", "congestion_vehicles",
               "reverse_angle", "cooldown", "congestion_frames",
               "enable_boundary", "enable_crowd", "enable_congestion", "enable_reverse")


class RuntimeService(object):
    def __init__(self, db, settings=None):
        self.db = db
        self.settings = settings or Settings(db)
        self.worker = None
        self.rule_cfg = RuleConfig(**self._read_rule_config())
        self.engine = RuleEngine(self.rule_cfg, locations=["东门主干道"])
        self.detector, self.detector_hint = self._build_detector()
        self.source, self.source_hint = self._build_source()
        self._pair_detector_source()
        self.llm = create_llm(db)

    # ------------------------------------------------------------ 构建
    def _build_detector(self):
        s = self.settings
        return create_detector(conf=s.detect_conf, iou=s.detect_iou,
                               prefer_real=(s.detector_mode != "demo"),
                               weights=s.weights_path or None)

    def _build_source(self):
        s = self.settings
        return create_source(s.source_type, s.source_arg)

    def _pair_detector_source(self):
        """仿真画面只能由仿真检测器生成；真实模型必须有真实帧源才有意义。"""
        if self.source is None and not self.detector.is_demo:
            self.detector = DemoDetector(self.detector.conf, self.detector.iou)
            self.detector_hint = ("发现真实权重，但视频源是「仿真场景」——仿真画面只有仿真检测器"
                                  "认得，请到系统设置里选择视频文件 / 摄像头 / 图片文件夹")
        elif self.source is not None and self.detector.is_demo:
            self.detector_hint = ("当前是仿真检测器，不会识别外部画面；"
                                  "请到系统设置加载 YOLOv8 权重")

    def _push_to_worker(self):
        if self.worker is not None:
            self.worker.set_source(self.source)
            self.worker.set_detector(self.detector)

    # ------------------------------------------------------------ 动词
    def apply_settings(self):
        """设置页保存后调用：按最新设置重建组件并推给监视线程。返回 (det_hint, src_hint)。"""
        self.detector, self.detector_hint = self._build_detector()
        self.source, self.source_hint = self._build_source()
        self._pair_detector_source()
        self.llm = create_llm(self.db)
        self._push_to_worker()
        return self.detector_hint, self.source_hint

    def reload_detector(self):
        """模型页加载权重后调用：只重建检测器并推给线程。"""
        self.detector, self.detector_hint = self._build_detector()
        self._pair_detector_source()
        self._push_to_worker()
        return self.detector_hint

    def reload_source(self):
        self.source, self.source_hint = self._build_source()
        self._pair_detector_source()
        self._push_to_worker()
        return self.source_hint

    def refresh_llm(self):
        self.llm = create_llm(self.db)
        return self.llm

    # ------------------------------------------------------------ 规则配置
    def _read_rule_config(self):
        raw = self.db.get(RULE_SETTING_KEY, "")
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except ValueError:
            return {}
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if k in RULE_FIELDS}

    def save_rule_config(self):
        """把当前规则阈值落库（重启后还在）。"""
        data = {k: getattr(self.rule_cfg, k) for k in RULE_FIELDS}
        self.db.set(RULE_SETTING_KEY, json.dumps(data, ensure_ascii=False))

    # ------------------------------------------------------------ 监视线程
    def attach_worker(self, worker):
        self.worker = worker
        self._push_to_worker()

    def detach_worker(self):
        self.worker = None
