# -*- coding: utf-8 -*-
"""
帧处理管线（纯 Python，不依赖 Qt / 数据库）：
一帧进来 → 规则引擎研判（区域按真实帧尺寸）→ 叠加绘制 → 一份 FrameResult。

这里只做一帧内的确定性工作：不读库、不发信号、不 sleep、不持有线程。
Qt 线程、帧源、检测器在 app/core/monitor.py；事件落库在 app/core/sink.py。
"""
from datetime import datetime

from .detector import draw_overlay
from .geometry import SceneGeometry


class FrameResult(object):
    """一帧的全部产出。events 来自规则引擎；stored_events 是已入库（带 id）的事件。"""

    __slots__ = ("overlay", "state", "dets", "events", "stored_events", "errors")

    def __init__(self, overlay, state, dets):
        self.overlay = overlay
        self.state = state
        self.dets = dets
        self.events = list(state.get("events") or [])
        self.stored_events = []
        self.errors = []


class Pipeline(object):
    """确定性的帧处理：态势计算 + 叠加绘制。"""

    def __init__(self, engine, location="东门主干道", channel="CAM-01",
                 show_boxes=True, show_zones=True):
        self.engine = engine
        self.location = location
        self.channel = channel
        self.show_boxes = show_boxes
        self.show_zones = show_zones

    def tick(self, frame, dets, detector_name="", fps=0.0, ts=None):
        """处理一帧并返回 FrameResult。不写库、不发信号、不等待。"""
        geometry = SceneGeometry.from_frame(frame)
        now = ts or datetime.now()
        state = self.engine.update(dets, geometry, ts=now)
        state["fps"] = float(fps or 0.0)
        zones = geometry.zones() if self.show_zones else None
        hud = ["%s · %s" % (self.location, self.channel),
               now.strftime("%Y-%m-%d %H:%M:%S"),
               "%s  |  %.0f FPS" % (detector_name, state["fps"])]
        overlay = draw_overlay(frame, dets if self.show_boxes else [], zones=zones,
                               flashing=bool(state.get("road_pedestrians")), hud=hud,
                               geometry=geometry)
        return FrameResult(overlay, state, dets)
