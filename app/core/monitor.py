# -*- coding: utf-8 -*-
"""
采集与推理线程（薄适配器）：
取帧 / 调检测器 → 交给 Pipeline.tick 做确定性的规则研判与叠加绘制 →
通过 AlertSink 把事件写库 → 发出 Qt 信号。

界面只负责显示，避免推理卡顿导致窗口假死。
"""
import sys
import threading
import time
from datetime import datetime

from PyQt5.QtCore import QThread, pyqtSignal

from .pipeline import Pipeline
from .sink import AlertSink


class MonitorWorker(QThread):
    frame_ready = pyqtSignal(object)     # 已绘制的 BGR 帧
    state_ready = pyqtSignal(dict)       # 结构化态势
    dets_ready = pyqtSignal(object)      # 检测目标列表
    alert_raised = pyqtSignal(dict)      # 新告警（已入库，带 id）
    fps_changed = pyqtSignal(float)
    worker_error = pyqtSignal(str)       # 管线/入库错误（同一消息只报一次）

    def __init__(self, detector, engine, db, location="东门主干道", target_fps=18,
                 channel="CAM-01", source=None, parent=None):
        super(MonitorWorker, self).__init__(parent)
        self.detector = detector
        self.engine = engine
        self.source = source
        self.db = db
        self.location = location
        self.channel = channel
        self.target_fps = target_fps
        self.running = True
        self.paused = False
        self.pipeline = Pipeline(engine, location=location, channel=channel)
        self.sink = AlertSink(db)
        self._lock = threading.Lock()
        self._fps = 0.0
        self._reported_errors = set()

    # ------------------------------------------------------------ 控制
    def stop(self):
        self.running = False

    def set_paused(self, flag):
        self.paused = bool(flag)

    def set_source(self, source):
        """运行时切换视频源（设置页保存后调用）"""
        with self._lock:
            old = self.source
            self.source = source
        if old is not None and old is not source:
            try:
                old.release()
            except Exception:
                pass

    def set_detector(self, detector):
        """运行时切换检测器（加载新权重后调用）"""
        with self._lock:
            self.detector = detector

    def set_engine(self, engine):
        """运行时替换规则引擎（规则配置恢复默认后调用）。"""
        with self._lock:
            self.engine = engine
            self.pipeline.engine = engine

    def set_options(self, boxes=None, zones=None):
        if boxes is not None:
            self.pipeline.show_boxes = boxes
        if zones is not None:
            self.pipeline.show_zones = zones

    def _report(self, msg):
        """同一错误只上报一次，避免每帧刷屏。"""
        if msg in self._reported_errors:
            return
        if len(self._reported_errors) >= 50:
            self._reported_errors.clear()
        self._reported_errors.add(msg)
        self.worker_error.emit(msg)
        if sys.stderr is not None:
            try:
                sys.stderr.write("[MonitorWorker] %s\n" % msg)
            except Exception:
                pass

    # ------------------------------------------------------------ 主循环
    def run(self):
        last = time.time()
        frames = 0
        while self.running:
            t0 = time.time()
            if self.paused:
                self.msleep(80)
                continue
            with self._lock:
                source, detector = self.source, self.detector
            if source is not None:
                frame = source.read()
                if frame is None:
                    self.msleep(120)
                    continue
                dets = detector.detect(frame)
            else:
                frame, dets = detector.infer()

            # 帧率统计（每 0.5 秒更新一次）；fps 由适配器计时后显式传给管线
            frames += 1
            fps = self._fps
            if t0 - last >= 0.5:
                fps = frames / max(0.001, (t0 - last))
                self._fps = fps
                frames = 0
                last = t0
                self.fps_changed.emit(fps)

            result = self.pipeline.tick(frame, dets, detector_name=detector.name,
                                        fps=fps, ts=datetime.now())
            self.sink.store(result)
            for msg in result.errors:
                self._report(msg)

            self.frame_ready.emit(result.overlay)
            self.state_ready.emit(result.state)
            self.dets_ready.emit(result.dets)
            for ev in result.stored_events:
                self.alert_raised.emit(ev)

            cost = time.time() - t0
            wait = max(0.0, 1.0 / self.target_fps - cost)
            self.msleep(int(wait * 1000))

        if self.source is not None:
            try:
                self.source.release()
            except Exception:
                pass
