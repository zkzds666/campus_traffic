# -*- coding: utf-8 -*-
"""
画面几何：把「一帧里哪块是机动车道、哪块是斑马线、车道往哪个方向」收成一个值对象。

区域用归一化多边形定义（0~1），按真实帧尺寸缩放。规则判定、叠加绘制、仿真场景、
无信号占位帧都从同一个 SceneGeometry 取几何事实，不再各自硬编码 960×540 / 380 / 288。
"""
FRAME_W, FRAME_H = 960, 540

# 归一化区域：机动车道 + 斑马线关注区（对应校园路口机位）
ROAD_ZONE = [(0.0, 0.5407), (1.0, 0.5407), (1.0, 0.8593), (0.0, 0.8593)]
CROSS_ZONE = [(0.394, 0.5296), (0.556, 0.5296), (0.556, 0.8667), (0.394, 0.8667)]

# 车道方向分界：机动车道中线（原 960×540 机位上的 380px，即 380/540）
LANE_SPLIT = 380.0 / 540.0


def zone_px(zone, width, height):
    """给定分辨率，把归一化多边形转成像素坐标。"""
    return [(x * width, y * height) for x, y in zone]


def in_poly(px, py, poly):
    """射线法判断点是否在多边形内。"""
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


class SceneGeometry(object):
    """一帧画面的几何事实；按宽高构造，像素坐标随之缩放。"""

    __slots__ = ("width", "height", "road_px", "cross_px", "lane_split_px", "_road_zone")

    def __init__(self, width=FRAME_W, height=FRAME_H):
        width, height = int(width), int(height)
        if width <= 0 or height <= 0:
            raise ValueError("frame size must be positive: %r x %r" % (width, height))
        self.width = width
        self.height = height
        self.road_px = zone_px(ROAD_ZONE, width, height)
        self.cross_px = zone_px(CROSS_ZONE, width, height)
        self.lane_split_px = LANE_SPLIT * height
        self._road_zone = tuple(self.road_px)

    @classmethod
    def from_frame(cls, frame):
        """由 BGR 帧（或任何有 shape 的数组）构造。"""
        h, w = frame.shape[:2]
        return cls(w, h)

    def in_road(self, x, y):
        return in_poly(x, y, self.road_px)

    def in_cross(self, x, y):
        return in_poly(x, y, self.cross_px)

    def lane_direction(self, y):
        """该纵坐标处车道的行驶方向：上半幅 +1（左→右），下半幅 -1（右→左）。"""
        return 1 if y < self.lane_split_px else -1

    def zones(self, road_color=(66, 66, 210), cross_color=(200, 150, 40)):
        """供 draw_overlay 使用的区域列表：(名称, 像素多边形, 颜色)。"""
        return [("禁行区", self.road_px, road_color),
                ("关注区", self.cross_px, cross_color)]

    def __repr__(self):
        return "SceneGeometry(%dx%d)" % (self.width, self.height)
