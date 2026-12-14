# -*- coding: utf-8 -*-
"""
全局配置：路径、角色权限、导航结构、配色（浅色 / 暗色两套）。

主题机制：
    C 是一个可变的调色板对象，始终代表「当前主题」的颜色。
    切换主题时只替换 C 的内容（theme.set_mode），所有 C["x"] 取值随即可用，
    不需要各页面各自维护颜色。

    两套主题的 key 完全一致，令牌来源见 app/theme.py 顶部注释。
"""
import os

APP_NAME = "校园交通智能感知与预警系统"
APP_SHORT = "CampusTraffic"
VERSION = "v1.0.0"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
EXPORT_DIR = os.path.join(BASE_DIR, "exports")
DB_PATH = os.path.join(DATA_DIR, "campus.db")
MODEL_DIR = os.path.join(BASE_DIR, "models")

for d in (DATA_DIR, EXPORT_DIR, MODEL_DIR):
    if not os.path.isdir(d):
        os.makedirs(d)

# ------------------------- 角色 -------------------------
ROLES = {
    "admin": {
        "name": "管理员",
        "desc": "全部功能：监控、告警、分析、模型、规则与用户管理",
        "color": "#4176E6",
    },
    "user": {
        "name": "普通用户",
        "desc": "查看实时监控、智能问答、告警处置与总览",
        "color": "#61666B",
    },
}

# 页面 key -> 允许访问的角色
PAGE_ROLES = {
    "dashboard": ["admin", "user"],
    "monitor":   ["admin", "user"],
    "assistant": ["admin", "user"],
    "alerts":    ["admin", "user"],
    "analytics": ["admin"],
    "model":     ["admin"],
    "rules":     ["admin"],
    "users":     ["admin"],
    "logs":      ["admin"],
    "settings":  ["admin"],
}

# ------------------------- 导航（两级） -------------------------
NAV_GROUPS = [
    ("监控中心", [
        ("dashboard", "总览看板", "全局态势"),
        ("monitor", "实时监控", "视频检测"),
        ("assistant", "智能问答", "大模型交互"),
    ]),
    ("安全事件", [
        ("alerts", "告警中心", "事件处置"),
        ("analytics", "数据分析", "趋势统计"),
    ]),
    ("模型与规则", [
        ("model", "模型管理", "YOLOv8"),
        ("rules", "规则配置", "阈值策略"),
    ]),
    ("系统管理", [
        ("users", "用户管理", "账号与角色"),
        ("logs", "操作日志", "审计追踪"),
        ("settings", "系统设置", "参数与接口"),
    ]),
]

# ------------------------- 业务常量 -------------------------
ALERT_TYPES = ["区域越界", "人员聚集", "道路拥堵", "逆行告警"]
ALERT_LEVELS = ["高", "中", "低"]
ALERT_STATUS = ["未处理", "处理中", "已处理"]

CLASS_NAMES = ["行人", "机动车", "电动车"]

DEMO_ACCOUNTS = [
    ("admin", "admin123", "admin", "系统管理员"),
    ("user", "user123", "user", "值班员"),
]

# ---------------------------------------------------------------------------
# 主题调色板（令牌取自 DSH design-platform：neutral-bluish 色阶 + deepseek 蓝）
# ---------------------------------------------------------------------------
LIGHT = {
    "mode": "light",
    "primary":    "#0F1115",              # 主按钮底色（近黑）
    "primary_d":  "#2C2C2E",
    "primary_fg": "#FFFFFF",              # 主按钮文字
    "brand":      "#4176E6",              # 唯一强调色
    "brand_soft": "#EDF3FE",
    "bg":         "#F9FAFB",              # 页面底色
    "card":       "#FFFFFF",
    "sidebar":    "#FFFFFF",
    "sidebar_2":  "#F5F7FA",
    "line":       "rgba(0,0,0,0.10)",
    "line_soft":  "rgba(0,0,0,0.05)",
    "text":       "#0F1115",
    "text_2":     "#61666B",
    "text_3":     "#81858C",
    "fill":       "#F1F3F5",
    "fill_2":     "#F5F7FA",
    "grid":       "rgba(0,0,0,0.05)",
    "table_sel":  "#EDF3FE",
    "hover":      "#F7F8FA",
    "video_bg":   "#0F1115",
    "green":      "#22C55E",
    "orange":     "#F59E0B",
    "red":        "#EF4444",
    "purple":     "#7C3AED",
    "cyan":       "#0891B2",
    "yellow":     "#F7AD31",
    "pink":       "#EC4899",
    "teal":       "#14B8A6",
}

DARK = {
    "mode": "dark",
    "primary":    "#F9FAFB",              # 暗色下主按钮反转为浅色块
    "primary_d":  "#E1E5EE",
    "primary_fg": "#0F1115",
    "brand":      "#7AAAFF",              # deepseek-400，暗底上更亮
    "brand_soft": "rgba(122,170,255,0.16)",
    "bg":         "#111113",              # 页面底色
    "card":       "#1B1B1C",              # neutral-bluish-900
    "sidebar":    "#151517",              # neutral-bluish-950
    "sidebar_2":  "#232324",
    "line":       "rgba(255,255,255,0.12)",
    "line_soft":  "rgba(255,255,255,0.07)",
    "text":       "#F2F3F5",
    "text_2":     "#ADB2B8",
    "text_3":     "#81858C",
    "fill":       "#232324",
    "fill_2":     "#1F1F21",
    "grid":       "rgba(255,255,255,0.07)",
    "table_sel":  "rgba(122,170,255,0.16)",
    "hover":      "#232324",
    "video_bg":   "#000000",
    "green":      "#4ED17E",
    "orange":     "#F7AD31",
    "red":        "#F25A5A",
    "purple":     "#A78BFA",
    "cyan":       "#22D3EE",
    "yellow":     "#F7AD31",
    "pink":       "#F472B6",
    "teal":       "#2DD4BF",
}

PALETTES = {"light": LIGHT, "dark": DARK}


class _Palette(dict):
    """可变调色板：切换主题时原地替换内容，所有 C["x"] 立即生效"""

    def __init__(self, mode="light"):
        super(_Palette, self).__init__(PALETTES[mode])
        self.mode = mode

    def apply(self, mode):
        if mode not in PALETTES:
            mode = "light"
        self.clear()
        self.update(PALETTES[mode])
        self.mode = mode
        return self


C = _Palette("light")


def set_mode(mode):
    """切换调色板（不负责刷新界面，界面刷新见 app.theme.set_mode）"""
    return C.apply(mode)


# 语义映射做成函数，避免导入时把颜色固化
def level_color(level):
    return {"高": C["red"], "中": C["orange"], "低": C["cyan"]}.get(level, C["text_2"])


def status_color(status):
    return {"未处理": C["red"], "处理中": C["orange"],
            "已处理": C["green"]}.get(status, C["text"])
