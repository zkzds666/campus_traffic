# -*- coding: utf-8 -*-
"""
检测层：
1) YoloDetector  —— 真实 YOLOv8 推理（需安装 ultralytics + torch）
2) DemoDetector  —— 内置仿真场景，无模型也能跑通「检测 → 规则 → 预警」全链路

两种检测器对上提供完全相同的接口，上层（规则引擎、界面）无需关心当前
跑的是真模型还是仿真数据。这样在没有 GPU、没有权重的情况下，系统依然
可以完整演示，答辩现场也不会因为环境问题打不开。
"""
import math
import os
import random
import time

import numpy as np

try:
    import cv2
except Exception:                                    # pragma: no cover
    cv2 = None

from ..config import CLASS_NAMES

from .geometry import FRAME_W, FRAME_H, SceneGeometry  # noqa: F401 (兼容旧 import)


def bgr(r, g, b):
    """按 RGB 习惯写颜色，内部转换成 OpenCV 的 BGR"""
    return (b, g, r)


class Detection(object):
    """单个检测目标"""
    __slots__ = ("cls", "conf", "x", "y", "w", "h", "tid", "vx", "vy")

    def __init__(self, cls, conf, x, y, w, h, tid=0, vx=0.0, vy=0.0):
        self.cls = cls
        self.conf = float(conf)
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)
        self.tid = tid
        self.vx, self.vy = vx, vy

    @property
    def cx(self):
        return self.x + self.w / 2.0

    @property
    def cy(self):
        return self.y + self.h / 2.0

    @property
    def area(self):
        return self.w * self.h

    def as_dict(self):
        return {"cls": self.cls, "conf": round(self.conf, 3), "tid": self.tid,
                "box": [self.x, self.y, self.w, self.h],
                "center": [round(self.cx, 1), round(self.cy, 1)]}

    def __repr__(self):
        return "<%s %.2f (%d,%d,%d,%d)>" % (self.cls, self.conf,
                                            self.x, self.y, self.w, self.h)


# =============================================================== 仿真场景
class _Agent(object):
    """仿真场景中的一个运动目标"""

    def __init__(self, kind, x, y, vx, vy, w, h, tid):
        self.kind = kind          # 行人 / 机动车 / 电动车
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = float(vx), float(vy)
        self.w, self.h = w, h
        self.tid = tid
        self.phase = random.random() * math.tau

    def step(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.vx > 0 and self.x > FRAME_W + 140:
            self.x = -140
        elif self.vx < 0 and self.x < -140:
            self.x = FRAME_W + 140
        if self.vy > 0 and self.y > FRAME_H + 60:
            self.y = 130
        elif self.vy < 0 and self.y < 120:
            self.y = FRAME_H + 40


def _make_scene_agents():
    rnd = random.Random(2026)
    agents = []
    tid = 1
    # 近车道：由左向右
    for _ in range(4):
        agents.append(_Agent("机动车", rnd.uniform(-500, 760), 300 + rnd.randint(-4, 4),
                             rnd.uniform(90, 130), 0, 104, 56, tid))
        tid += 1
    # 远车道：由右向左
    for _ in range(3):
        agents.append(_Agent("机动车", rnd.uniform(-300, 900), 412 + rnd.randint(-4, 4),
                             -rnd.uniform(85, 120), 0, 98, 52, tid))
        tid += 1
    # 非机动车道：电动车
    for _ in range(3):
        agents.append(_Agent("电动车", rnd.uniform(-300, 900), 352 + rnd.randint(-3, 3),
                             rnd.choice([-1, 1]) * rnd.uniform(70, 100), 0, 46, 44, tid))
        tid += 1
    # 人行道：横向行走
    for _ in range(4):
        agents.append(_Agent("行人", rnd.uniform(0, FRAME_W), rnd.choice([212, 228, 244]),
                             rnd.choice([-1, 1]) * rnd.uniform(40, 64), 0, 20, 48, tid))
        tid += 1
    # 斑马线：过街行人
    for _ in range(3):
        agents.append(_Agent("行人", rnd.uniform(392, 520), rnd.uniform(250, 300),
                             0, rnd.uniform(26, 44), 20, 48, tid))
        tid += 1
    return agents


def _draw_background():
    """绘制静态背景：天空 / 建筑 / 人行道 / 绿化带 / 车道 / 斑马线"""
    img = np.zeros((FRAME_H, FRAME_W, 3), np.uint8)
    # 天空渐变（由上到下变亮）
    for y in range(0, 152):
        k = y / 152.0
        img[y, :] = bgr(int(150 + 60 * k), int(178 + 48 * k), int(208 + 32 * k))
    # 远景建筑
    rnd = random.Random(5)
    x = -30
    while x < FRAME_W:
        w = rnd.randint(80, 160)
        h = rnd.randint(46, 86)
        top = 152 - h
        tone = rnd.randint(138, 168)
        cv2.rectangle(img, (x, top), (x + w, 152), bgr(tone, tone + 4, tone + 10), -1)
        # 屋顶压线
        cv2.rectangle(img, (x, top), (x + w, top + 4), bgr(tone - 22, tone - 20, tone - 16), -1)
        for wy in range(top + 14, 146, 24):
            for wx in range(x + 12, x + w - 16, 28):
                lit = rnd.random() > 0.35
                cv2.rectangle(img, (wx, wy), (wx + 15, wy + 11),
                              bgr(206, 213, 222) if lit else bgr(120, 128, 138), -1)
        x += w + rnd.randint(10, 30)
    # 远侧人行道（带透视：越远越窄）
    cv2.rectangle(img, (0, 152), (FRAME_W, 178), bgr(176, 179, 184), -1)
    cv2.rectangle(img, (0, 178), (FRAME_W, 206), bgr(190, 193, 197), -1)
    # 绿化带
    cv2.rectangle(img, (0, 206), (FRAME_W, 232), bgr(96, 138, 104), -1)
    for gx in range(0, FRAME_W, 26):
        cv2.circle(img, (gx, 218), 7, bgr(76, 118, 86), -1)
    # 近侧人行道
    cv2.rectangle(img, (0, 232), (FRAME_W, 288), bgr(196, 198, 203), -1)
    for bx in range(-20, FRAME_W, 62):
        cv2.rectangle(img, (bx, 232), (bx + 30, 288), bgr(188, 190, 196), -1)
    # 主干道
    cv2.rectangle(img, (0, 288), (FRAME_W, 470), bgr(74, 76, 80), -1)
    # 沥青颗粒感（稀疏噪点，成本低）
    noise = np.random.randint(-6, 7, (472 - 288, FRAME_W, 1)).astype(np.int16)
    road = img[288:472].astype(np.int16)
    img[288:472] = np.clip(road + noise, 0, 255).astype(np.uint8)
    # 路面边线
    cv2.line(img, (0, 290), (FRAME_W, 290), bgr(224, 226, 230), 2)
    cv2.line(img, (0, 468), (FRAME_W, 468), bgr(224, 226, 230), 2)
    # 车道虚线（两条）
    for lx in range(0, FRAME_W, 96):
        cv2.rectangle(img, (lx, 374), (lx + 48, 379), bgr(230, 232, 234), -1)
    # 斑马线
    for i in range(8):
        x0 = 384 + i * 20
        cv2.rectangle(img, (x0, 296), (x0 + 11, 462), bgr(236, 238, 241), -1)
    # 停车线
    cv2.rectangle(img, (300, 296), (308, 462), bgr(232, 234, 238), -1)
    # 路缘石（近侧）
    cv2.rectangle(img, (0, 470), (FRAME_W, 486), bgr(158, 161, 166), -1)
    cv2.rectangle(img, (0, 486), (FRAME_W, FRAME_H), bgr(146, 149, 154), -1)
    for sy in (502, 520):
        cv2.line(img, (0, sy), (FRAME_W, sy), bgr(136, 139, 144), 1)
    return img


class DemoDetector(object):
    """仿真检测器：生成校园路口画面，并输出与真模型同结构的目标列表。"""
    weights = None
    name = "仿真演示模式"
    is_demo = True
    model_desc = "内置场景引擎（未加载 YOLOv8 权重）"
    classes = CLASS_NAMES

    def __init__(self, conf=0.45, iou=0.45):
        self.conf = conf
        self.iou = iou
        self.background = _draw_background() if cv2 is not None else None
        self.agents = _make_scene_agents()
        self.last = time.time()
        self.frame_index = 0

    def detect(self, frame):
        """对外部真实画面不做识别（仿真器只认自己生成的场景）"""
        return []

    def infer(self, frame=None):
        now = time.time()
        dt = min(0.12, max(0.0, now - self.last))
        self.last = now
        self.frame_index += 1
        for a in self.agents:
            a.step(dt)
        img = self.background.copy() if self.background is not None else \
            np.zeros((FRAME_H, FRAME_W, 3), np.uint8)
        dets = []
        # 由远及近绘制，避免近处目标被遮挡
        for a in sorted(self.agents, key=lambda o: o.y):
            x, y = int(a.x), int(a.y)
            if -a.w - 30 < x < FRAME_W + 30:
                self._draw_agent(img, a, x, y)
                conf = 0.63 + 0.29 * (0.5 + 0.5 * math.sin(a.phase + self.frame_index * 0.05))
                dets.append(Detection(a.kind, min(0.97, max(self.conf, conf)),
                                      x, y, a.w, a.h, a.tid, a.vx, a.vy))
        return img, dets

    # ------------------------------------------------------------ 画目标
    def _draw_agent(self, img, a, x, y):
        if cv2 is None:
            return
        cx = x + a.w // 2
        # 地面阴影
        cv2.ellipse(img, (cx, y + a.h - 2), (a.w // 2, 5), 0, 0, 360, bgr(52, 54, 58), -1)
        if a.kind == "机动车":
            body = bgr(198, 96, 62) if a.vx > 0 else bgr(58, 96, 156)
            dark = tuple(int(c * 0.72) for c in body)
            # 车身
            cv2.rectangle(img, (x, y + 16), (x + a.w, y + a.h - 6), body, -1)
            # 车顶
            cv2.rectangle(img, (x + 20, y + 2), (x + a.w - 24, y + 18), body, -1)
            cv2.rectangle(img, (x + 26, y + 6), (x + a.w - 30, y + 16), bgr(188, 208, 226), -1)
            # 车窗分界线
            cv2.rectangle(img, (x + 24, y + 2), (x + a.w - 28, y + 18), dark, 1)
            # 车灯
            cv2.rectangle(img, (x + 4, y + 26), (x + 16, y + 32), bgr(248, 236, 190), -1)
            cv2.rectangle(img, (x + a.w - 16, y + 26), (x + a.w - 4, y + 32),
                          bgr(224, 92, 76), -1)
            # 轮胎
            cv2.rectangle(img, (x + 8, y + a.h - 10), (x + 30, y + a.h), bgr(38, 40, 44), -1)
            cv2.rectangle(img, (x + a.w - 30, y + a.h - 10), (x + a.w - 8, y + a.h),
                          bgr(38, 40, 44), -1)
        elif a.kind == "电动车":
            cv2.circle(img, (x + 7, y + a.h - 6), 7, bgr(34, 36, 40), -1)
            cv2.circle(img, (x + a.w - 7, y + a.h - 6), 7, bgr(34, 36, 40), -1)
            cv2.rectangle(img, (x + 8, y + 18), (x + a.w - 8, y + a.h - 12), bgr(60, 74, 96), -1)
            # 骑行者
            cv2.circle(img, (cx, y + 8), 8, bgr(212, 190, 166), -1)
            cv2.rectangle(img, (cx - 7, y + 15), (cx + 7, y + 30), bgr(88, 104, 156), -1)
            cv2.line(img, (cx - 6, y + 30), (cx - 8, y + 40), bgr(56, 62, 74), 4)
            cv2.line(img, (cx + 6, y + 30), (cx + 8, y + 40), bgr(56, 62, 74), 4)
        else:
            # 身体
            cv2.rectangle(img, (cx - 7, y + 15), (cx + 7, y + 32), bgr(86, 104, 154), -1)
            # 头
            cv2.circle(img, (cx, y + 8), 8, bgr(208, 186, 162), -1)
            # 腿
            cv2.line(img, (cx - 4, y + 32), (cx - 6, y + a.h), bgr(58, 64, 78), 5)
            cv2.line(img, (cx + 4, y + 32), (cx + 6, y + a.h), bgr(58, 64, 78), 5)
            # 手臂
            cv2.line(img, (cx - 7, y + 18), (cx - 12, y + 28), bgr(86, 104, 154), 4)
            cv2.line(img, (cx + 7, y + 18), (cx + 12, y + 28), bgr(86, 104, 154), 4)


# =============================================================== 真实模型
class YoloDetector(object):
    """YOLOv8 真实推理。仅在安装 ultralytics 后可用。"""
    name = "YOLOv8 检测"
    is_demo = False
    classes = CLASS_NAMES

    MAP = {"person": "行人", "bicycle": "电动车", "motorcycle": "电动车",
           "car": "机动车", "bus": "机动车", "truck": "机动车"}

    def __init__(self, weights="yolov8n.pt", conf=0.45, iou=0.45):
        from ultralytics import YOLO
        self.model = YOLO(weights)
        self.conf, self.iou = conf, iou
        self.weights = weights
        self.model_desc = "YOLOv8n（%s）" % weights
        self._tid = 0

    def detect(self, frame):
        """对一帧真实画面做检测，返回 Detection 列表"""
        if frame is None:
            return []
        return self.infer(frame)[1]

    def infer(self, frame=None):
        if frame is None:
            return None, []
        res = self.model.predict(frame, conf=self.conf, iou=self.iou, verbose=False)[0]
        dets = []
        for box in res.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cls = self.MAP.get(res.names[int(box.cls[0])])
            if not cls:
                continue
            self._tid += 1
            dets.append(Detection(cls, float(box.conf[0]), x1, y1, x2 - x1, y2 - y1,
                                  self._tid % 999))
        return frame, dets


WEIGHT_CANDIDATES = ("best.pt", "yolov8n.pt", "last.pt")


def find_weights(model_dir=None, extra=None):
    """在 models/ 目录里按优先级查找权重文件，返回绝对路径或 None"""
    from ..config import MODEL_DIR
    folder = model_dir or MODEL_DIR
    if extra and os.path.isfile(extra):
        return extra
    if os.path.isdir(folder):
        for name in WEIGHT_CANDIDATES:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return path
        for f in sorted(os.listdir(folder)):
            if f.endswith(".pt"):
                return os.path.join(folder, f)
    return None


def load_model_meta():
    """读取 models/model_info.json（由 tools/export_weights.py 生成），用于界面展示"""
    import json
    from ..config import MODEL_DIR
    path = os.path.join(MODEL_DIR, "model_info.json")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def create_detector(conf=0.45, iou=0.45, prefer_real=True, weights=None):
    """优先真实模型，失败则回退仿真检测器。返回 (detector, 提示信息)"""
    if prefer_real:
        target = weights or find_weights()
        if target:
            try:
                det = YoloDetector(target, conf, iou)
                return det, "已加载权重 %s" % os.path.basename(target)
            except Exception as exc:
                return DemoDetector(conf, iou), \
                    "权重已找到但加载失败（%s: %s），已切换仿真模式" % (
                        type(exc).__name__, str(exc)[:60])
        return DemoDetector(conf, iou), \
            "models/ 下没有 .pt 权重，或未安装 ultralytics，已切换仿真模式"
    return DemoDetector(conf, iou), "仿真演示模式"


# =============================================================== 绘制标注
COLORS = {"行人": bgr(58, 196, 118), "机动车": bgr(242, 146, 38),
          "电动车": bgr(46, 186, 226)}
ALERT_COLOR = bgr(236, 62, 62)
SHORT = {"行人": "PED", "机动车": "CAR", "电动车": "EBIKE"}

_FONT_CACHE = {}
_FONT_PATHS = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
               r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\Deng.ttf"]


def _font(size=13):
    key = size
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    font = None
    try:
        from PIL import ImageFont
        for path in _FONT_PATHS:
            try:
                font = ImageFont.truetype(path, size)
                break
            except Exception:
                continue
    except Exception:
        font = None
    _FONT_CACHE[key] = font
    return font


def _text_size(draw, text, font):
    """兼容不同 Pillow 版本：10 以后 textsize 被移除，改用 textbbox"""
    try:
        return draw.textbbox((0, 0), text, font=font)[2:4]
    except Exception:
        pass
    try:
        return draw.textsize(text, font=font)
    except Exception:
        pass
    try:
        return font.getsize(text)
    except Exception:
        pass
    return (len(text) * 8, 14)


def _pil_draw(frame_bgr, dets, hud_lines, show_conf):
    """用 Pillow 在帧上绘制中文标签与 HUD（OpenCV 不支持中文字形）"""
    from PIL import Image, ImageDraw
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(rgb)
    draw = ImageDraw.Draw(img)
    font = _font(14)
    hud_font = _font(12)
    if font is None:
        return None
    for d in dets:
        color = COLORS.get(d.cls, bgr(200, 200, 200))
        rgb_color = (color[2], color[1], color[0])
        label = "%s %.2f" % (d.cls, d.conf) if show_conf else d.cls
        x1, y1 = d.x, d.y
        tw, th = _text_size(draw, label, font)
        bx1, by1 = x1, max(0, y1 - th - 8)
        bx2, by2 = x1 + tw + 10, y1 - 1
        draw.rectangle([bx1, by1, bx2, by2], fill=rgb_color)
        draw.text((bx1 + 5, by1 + 2), label, font=font, fill=(255, 255, 255))
    # 左上角 HUD（时间 + 通道）
    pad = 8
    line_h = 16
    box_h = pad * 2 + line_h * len(hud_lines)
    draw.rectangle([10, 10, 210, 10 + box_h], fill=(12, 22, 34))
    for i, line in enumerate(hud_lines):
        draw.text((10 + pad, 10 + pad + i * line_h), line, font=hud_font,
                  fill=(200, 220, 240))
    out = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    return out


def draw_overlay(img, dets, zones=None, flashing=False, show_conf=True, hud=None,
                 geometry=None):
    """在画面上绘制检测框、区域与信息条（BGR）"""
    if cv2 is None or img is None:
        return img
    out = img.copy()
    geo = geometry or SceneGeometry(FRAME_W, FRAME_H)
    if zones:
        for name, pts, color in zones:
            poly = np.array([[int(px), int(py)] for px, py in pts], np.int32)
            ov = out.copy()
            cv2.fillPoly(ov, [poly], color)
            cv2.addWeighted(ov, 0.10, out, 0.90, 0, out)
            cv2.polylines(out, [poly], True, color, 1)
    for d in dets:
        color = COLORS.get(d.cls, (200, 200, 200))
        if flashing and d.cls == "行人" and geo.in_road(d.cx, d.cy):
            color = ALERT_COLOR
        x1, y1, x2, y2 = d.x, d.y, d.x + d.w, d.y + d.h
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        L = max(9, int(min(d.w, d.h) * 0.24))
        for cx, cy, dx, dy in ((x1, y1, 1, 1), (x2, y1, -1, 1),
                               (x1, y2, 1, -1), (x2, y2, -1, -1)):
            cv2.line(out, (cx, cy), (cx + dx * L, cy), color, 3)
            cv2.line(out, (cx, cy), (cx, cy + dy * L), color, 3)
    # 中文标签与 HUD 交给 Pillow；失败则退回英文短标签
    if hud is not None or dets:
        try:
            res = _pil_draw(out, dets, hud or [], show_conf)
            if res is not None:
                return res
        except Exception:
            pass
    for d in dets:
        color = COLORS.get(d.cls, (200, 200, 200))
        label = SHORT.get(d.cls, d.cls)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        cv2.rectangle(out, (d.x, d.y - th - 8), (d.x + tw + 8, d.y), color, -1)
        cv2.putText(out, label, (d.x + 4, d.y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (255, 255, 255), 1, cv2.LINE_AA)
    return out
