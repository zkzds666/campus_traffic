# -*- coding: utf-8 -*-
"""
决策层：规则引擎。
输入：一帧的目标检测结果（Detection 列表）
输出：结构化态势（各类计数、区域人数、拥堵指数、事件列表）

规则都是可解释的阈值判断，参数集中在 RuleConfig 里，便于论文中做对比实验：
  R1 区域越界：行人进入机动车道且连续 N 帧 → 越界告警
  R2 人员聚集：斑马线/路口区域内人数超过阈值 → 聚集告警
  R3 道路拥堵：车道内车辆数超阈值且平均位移速度低 → 拥堵告警
  R4 逆行判定：跟踪目标位移方向与车道方向夹角 > 120° → 逆行告警
每条告警带冷却时间，避免同一事件刷屏。
"""
from datetime import datetime

from ..config import ALERT_LEVELS


class RuleConfig(object):
    """规则阈值（对应「规则配置」页面）"""

    def __init__(self, **kw):
        self.ped_boundary_frames = 6      # 越界连续帧数
        self.ped_crowd_threshold = 8      # 聚集人数阈值
        self.congestion_vehicles = 7      # 拥堵车辆数阈值
        self.reverse_angle = 120          # 逆行夹角阈值（度）
        self.cooldown = 20                # 同类告警冷却秒数
        self.congestion_frames = 5        # 拥堵需连续满足的帧数
        self.enable_boundary = True
        self.enable_crowd = True
        self.enable_congestion = True
        self.enable_reverse = True
        for k, v in kw.items():
            setattr(self, k, v)

    def as_dict(self):
        return {"ped_boundary_frames": self.ped_boundary_frames,
                "ped_crowd_threshold": self.ped_crowd_threshold,
                "congestion_vehicles": self.congestion_vehicles,
                "reverse_angle": self.reverse_angle,
                "cooldown": self.cooldown}


# 区域定义、多边形判定都在 app/core/geometry.py：规则、绘制、仿真帧共用同一份几何。
# 旧名字保留为 re-export，老代码的 import 不断。
from .geometry import (CROSS_ZONE, ROAD_ZONE, SceneGeometry, in_poly,  # noqa: F401
                       zone_px)


class RuleEngine(object):
    def __init__(self, cfg=None, locations=None):
        self.cfg = cfg or RuleConfig()
        self.locations = locations or ["东门主干道"]
        self.tracks = {}            # tid -> {"x": , "y": , "n": }
        self.violation_frames = {}  # tid -> 连续在机动车道的帧数
        self.last_alert = {}        # type -> ts
        self._cong_frames = 0
        self.state = self._empty_state()

    # ---------------------------------------------------------------- 状态
    def _empty_state(self):
        return {
            "counts": {"行人": 0, "机动车": 0, "电动车": 0},
            "total": 0,
            "road_pedestrians": 0,
            "cross_pedestrians": 0,
            "cross_vehicles": 0,
            "congestion": 0.0,
            "congestion_level": "畅通",
            "avg_speed": 0.0,
            "fps": 0.0,
            "ts": datetime.now().strftime("%H:%M:%S"),
            "events": [],
        }

    # ---------------------------------------------------------------- 主流程
    def update(self, dets, geometry, ts=None):
        cfg = self.cfg
        counts = {"行人": 0, "机动车": 0, "电动车": 0}
        road_peds = 0
        cross_peds = 0
        cross_veh = 0
        speeds = []
        events = []

        seen = set()
        for d in dets:
            counts[d.cls] = counts.get(d.cls, 0) + 1
            seen.add(d.tid)
            cx, cy = d.cx, d.cy

            # --- 跟踪与速度（用于逆行、拥堵判定）
            tr = self.tracks.get(d.tid)
            if tr is None:
                self.tracks[d.tid] = {"x": cx, "y": cy, "n": 1, "vx": 0.0}
            else:
                vx = cx - tr["x"]
                tr["vx"] = 0.7 * tr["vx"] + 0.3 * vx
                tr["x"], tr["y"], tr["n"] = cx, cy, tr["n"] + 1
            vx_now = self.tracks[d.tid]["vx"]
            speeds.append(abs(vx_now))
            self.tracks[d.tid] = dict(self.tracks[d.tid], seen=True)

            # --- R1 区域越界（行人进入机动车道）
            if d.cls == "行人" and geometry.in_road(cx, cy):
                road_peds += 1
                self.violation_frames[d.tid] = self.violation_frames.get(d.tid, 0) + 1
                if (cfg.enable_boundary and
                        self.violation_frames[d.tid] >= cfg.ped_boundary_frames):
                    ev = self._make_event(
                        "区域越界", "高", "行人进入机动车道",
                        "行人 #%d 已在机动车道停留 %d 帧（阈值 %d），存在碰撞风险"
                        % (d.tid, self.violation_frames[d.tid], cfg.ped_boundary_frames),
                        obj="行人", value=self.violation_frames[d.tid], key="boundary")
                    if ev:
                        events.append(ev)
                    self.violation_frames[d.tid] = 0
            else:
                self.violation_frames.pop(d.tid, None)

            # --- R2 人员聚集（斑马线区域）
            if d.cls == "行人" and geometry.in_cross(cx, cy):
                cross_peds += 1

            # --- R3 拥堵（车道内车辆）
            if d.cls in ("机动车", "电动车") and geometry.in_road(cx, cy):
                cross_veh += 1

            # --- R4 逆行（车道方向：上半幅向左→右，下半幅右→左）
            if d.cls in ("机动车", "电动车") and tr is not None and tr["n"] > 8:
                expect = geometry.lane_direction(cy)
                if cfg.enable_reverse and abs(vx_now) > 1.2 and vx_now * expect < 0:
                    ev = self._make_event(
                        "逆行告警", "中", "车辆逆行驶入对向车道",
                        "%s #%d 的位移方向与车道方向相反，夹角超过 %d°"
                        % (d.cls, d.tid, cfg.reverse_angle),
                        obj=d.cls, value=round(abs(vx_now), 1), key="reverse")
                    if ev:
                        events.append(ev)

        # 清理消失目标
        for tid in list(self.tracks.keys()):
            if tid not in seen:
                self.tracks.pop(tid, None)
                self.violation_frames.pop(tid, None)

        # --- R2 触发
        if cfg.enable_crowd and cross_peds >= cfg.ped_crowd_threshold:
            ev = self._make_event(
                "人员聚集", "中" if cross_peds < cfg.ped_crowd_threshold * 1.5 else "高",
                "斑马线区域人员密集",
                "斑马线区域内行人 %d 人，超过阈值 %d 人，建议引导分流"
                % (cross_peds, cfg.ped_crowd_threshold),
                obj="行人", value=cross_peds, key="crowd")
            if ev:
                events.append(ev)

        # --- R3 触发
        congestion = min(1.0, cross_veh / float(max(1, cfg.congestion_vehicles * 1.6)))
        if congestion < 0.35:
            level = "畅通"
        elif congestion < 0.6:
            level = "缓行"
        elif congestion < 0.8:
            level = "拥堵"
        else:
            level = "严重拥堵"
        if cross_veh >= cfg.congestion_vehicles:
            self._cong_frames += 1
        else:
            self._cong_frames = 0
        if (cfg.enable_congestion and cross_veh >= cfg.congestion_vehicles
                and self._cong_frames == cfg.congestion_frames):
            ev = self._make_event(
                "道路拥堵", "高" if congestion >= 0.8 else "中",
                "主干道车辆通行缓慢",
                "车道内车辆 %d 辆（阈值 %d），拥堵指数 %.2f，建议分流"
                % (cross_veh, cfg.congestion_vehicles, congestion),
                obj="机动车", value=cross_veh, key="congestion")
            if ev:
                events.append(ev)

        avg_speed = round(sum(speeds) / len(speeds), 1) if speeds else 0.0
        self.state = {
            "counts": counts,
            "total": sum(counts.values()),
            "road_pedestrians": road_peds,
            "cross_pedestrians": cross_peds,
            "cross_vehicles": cross_veh,
            "congestion": round(congestion, 3),
            "congestion_level": level,
            "avg_speed": avg_speed,
            "fps": self.state.get("fps", 0.0),
            "ts": (ts or datetime.now()).strftime("%H:%M:%S"),
            "events": events,
        }
        return self.state

    # ---------------------------------------------------------------- 事件
    def _make_event(self, type_, level, location, detail, obj="", value=0, key=""):
        now = datetime.now()
        last = self.last_alert.get(key or type_)
        if last and (now - last).total_seconds() < self.cfg.cooldown:
            return None
        self.last_alert[key or type_] = now
        return {
            "ts": now,
            "type": type_,
            "level": level,
            "location": self.locations[0],
            "obj": obj,
            "value": value,
            "detail": detail,
        }

    # ---------------------------------------------------------------- 摘要
    def summary_text(self, state=None):
        """把结构化态势转成一句中文描述，供大模型或本地模板使用。"""
        s = state or self.state
        c = s["counts"]
        parts = ["当前画面共检测到 %d 个目标" % s["total"]]
        parts.append("其中机动车 %d 辆、行人 %d 人、电动车 %d 辆"
                     % (c["机动车"], c["行人"], c["电动车"]))
        if s["road_pedestrians"]:
            parts.append("有 %d 名行人进入机动车道" % s["road_pedestrians"])
        if s["cross_pedestrians"] >= self.cfg.ped_crowd_threshold:
            parts.append("斑马线区域行人聚集达 %d 人" % s["cross_pedestrians"])
        parts.append("当前道路通行状态为「%s」，拥堵指数 %.2f"
                     % (s["congestion_level"], s["congestion"]))
        if s["events"]:
            parts.append("本时段新触发 %d 条告警：%s"
                         % (len(s["events"]), "、".join(e["type"] for e in s["events"])))
        return "；".join(parts) + "。"
