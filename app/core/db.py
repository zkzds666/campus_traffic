# -*- coding: utf-8 -*-
"""
数据持久层：SQLite。
表结构：用户 / 告警 / 操作日志 / 逐时统计 / 系统设置。
首次运行自动建表并写入演示数据，保证界面打开就有内容。
"""
import hashlib
import os
import random
import sqlite3
import threading
from datetime import datetime, timedelta

from ..config import (ALERT_LEVELS, ALERT_STATUS, ALERT_TYPES, CLASS_NAMES,
                     DB_PATH, DEMO_ACCOUNTS)
from .settings import DEFAULTS

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL,
    real_name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    status TEXT DEFAULT '启用',
    last_login TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    type TEXT NOT NULL,
    level TEXT NOT NULL,
    location TEXT NOT NULL,
    obj TEXT DEFAULT '',
    value TEXT DEFAULT '',
    detail TEXT DEFAULT '',
    status TEXT DEFAULT '未处理',
    handler TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    user TEXT NOT NULL,
    role TEXT DEFAULT '',
    action TEXT NOT NULL,
    target TEXT DEFAULT '',
    result TEXT DEFAULT '成功'
);
CREATE TABLE IF NOT EXISTS stats_hourly (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,
    hour INTEGER NOT NULL,
    vehicles INTEGER DEFAULT 0,
    pedestrians INTEGER DEFAULT 0,
    congestion REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

LOCATIONS = ["东门主干道", "图书馆路口", "第一食堂门前", "体育馆停车场入口",
             "宿舍区十字路口", "教学楼连廊"]


def _md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database(object):
    def __init__(self, path=DB_PATH):
        self.path = path
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    # ---------------------------------------------------------------- 基础
    def _init(self):
        with self.lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()
        self._seed()
        self._migrate_roles()

    def _q(self, sql, args=()):
        cur = self.conn.execute(sql, args)
        return cur

    def _all(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def _one(self, sql, args=()):
        rows = self._all(sql, args)
        return rows[0] if rows else None

    def _exec(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur.lastrowid

    # ---------------------------------------------------------------- 演示数据
    def _migrate_roles(self):
        """旧版本的三级角色（指导教师/值班操作员）统一收敛为普通用户"""
        with self.lock:
            cur = self.conn.execute(
                "UPDATE users SET role='user' WHERE role NOT IN ('admin','user')")
            changed = cur.rowcount or 0
            self.conn.execute(
                "UPDATE logs SET role='普通用户' WHERE role IN ('指导教师','值班操作员')")
            self.conn.execute(
                "UPDATE logs SET role='管理员' WHERE user='admin' AND role NOT IN ('管理员')")
            self.conn.commit()
        if changed:
            print("[db] 已将 %d 个旧角色账号迁移为普通用户" % changed)

    def _seed(self):
        if self._one("SELECT COUNT(*) AS c FROM users")["c"] == 0:
            for username, pwd, role, name in DEMO_ACCOUNTS:
                self.conn.execute(
                    "INSERT INTO users(username,password,role,real_name,phone,status,last_login)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (username, _md5(pwd), role, name, "1380000%04d" % random.randint(0, 9999),
                     "启用", _now()))
            self.conn.commit()

        if self._one("SELECT COUNT(*) AS c FROM stats_hourly")["c"] == 0:
            rnd = random.Random(20261125)
            today = datetime.now()
            for d in range(14, -1, -1):
                day = (today - timedelta(days=d)).strftime("%Y-%m-%d")
                for h in range(24):
                    peak = 0.0
                    for p, w in ((8, 1.0), (12, 0.85), (18, 1.15), (21, 0.5)):
                        peak += w * pow(2.718, -((h - p) ** 2) / 6.0)
                    base = 6 + 46 * peak + rnd.random() * 6
                    veh = int(base)
                    ped = int(base * (1.6 + rnd.random() * 0.5))
                    cong = round(min(1.0, peak * 0.9 + rnd.random() * 0.12), 3)
                    self.conn.execute(
                        "INSERT INTO stats_hourly(day,hour,vehicles,pedestrians,congestion)"
                        " VALUES(?,?,?,?,?)", (day, h, veh, ped, cong))
            self.conn.commit()

        if self._one("SELECT COUNT(*) AS c FROM alerts")["c"] == 0:
            rnd = random.Random(7)
            details = {
                "区域越界": "检测到{obj}进入禁行区域，持续 {n} 帧，已触发一级提醒。",
                "人员聚集": "区域内行人密度达 {n} 人，超过阈值 15 人，存在拥挤风险。",
                "道路拥堵": "车道车辆数 {n} 辆、平均速度下降，拥堵指数 0.8，建议分流。",
                "逆行告警": "检测到{obj}沿逆向车道行驶，轨迹与车道方向夹角大于 120°。",
            }
            for i in range(72):
                et = rnd.choice(ALERT_TYPES)
                lv = rnd.choices(ALERT_LEVELS, weights=[0.22, 0.44, 0.34])[0]
                obj = rnd.choice(CLASS_NAMES)
                n = rnd.randint(3, 22)
                ts = datetime.now() - timedelta(minutes=rnd.randint(3, 60 * 24 * 7))
                st = rnd.choices(ALERT_STATUS, weights=[0.34, 0.16, 0.5])[0]
                handler = "" if st == "未处理" else rnd.choice(["系统管理员", "值班员"])
                self.conn.execute(
                    "INSERT INTO alerts(ts,type,level,location,obj,value,detail,status,handler)"
                    " VALUES(?,?,?,?,?,?,?,?,?)",
                    (ts.strftime("%Y-%m-%d %H:%M:%S"), et, lv, rnd.choice(LOCATIONS), obj,
                     str(n), details[et].format(obj=obj, n=n), st, handler))
            self.conn.commit()

        if self._one("SELECT COUNT(*) AS c FROM logs")["c"] == 0:
            rnd = random.Random(11)
            acts = [("登录系统", "身份认证"), ("启动实时监控", "视频源: 东门摄像头"),
                    ("导出告警记录", "告警中心"), ("修改规则阈值", "拥堵阈值 12 → 15"),
                    ("处理告警事件", "告警 #%d" % rnd.randint(1, 60)),
                    ("查询检测统计", "数据分析"), ("切换用户", "用户管理")]
            for i in range(46):
                a, t = rnd.choice(acts)
                ts = datetime.now() - timedelta(minutes=rnd.randint(2, 60 * 24 * 5))
                self.conn.execute(
                    "INSERT INTO logs(ts,user,role,action,target,result) VALUES(?,?,?,?,?,?)",
                    (ts.strftime("%Y-%m-%d %H:%M:%S"),
                     rnd.choice(["admin", "user"]),
                     rnd.choice(["管理员", "普通用户"]), a, t,
                     rnd.choices(["成功", "失败"], weights=[0.94, 0.06])[0]))
            self.conn.commit()

        for k, v in DEFAULTS.items():
            if self._one("SELECT value FROM settings WHERE key=?", (k,)) is None:
                self.conn.execute("INSERT INTO settings(key,value) VALUES(?,?)", (k, v))
        self.conn.commit()

    # ---------------------------------------------------------------- 用户
    def verify_user(self, username, password):
        row = self._one("SELECT * FROM users WHERE username=? AND password=?",
                        (username, _md5(password)))
        if row and row["status"] == "启用":
            self._exec("UPDATE users SET last_login=? WHERE id=?", (_now(), row["id"]))
            return row
        return None

    def list_users(self):
        return self._all("SELECT id,username,role,real_name,phone,status,last_login"
                         " FROM users ORDER BY id")

    def add_user(self, username, password, role, real_name, phone=""):
        try:
            return self._exec(
                "INSERT INTO users(username,password,role,real_name,phone,status,last_login)"
                " VALUES(?,?,?,?,?,'启用','')",
                (username, _md5(password), role, real_name, phone))
        except sqlite3.IntegrityError:
            return None

    def set_user_status(self, uid, status):
        self._exec("UPDATE users SET status=? WHERE id=?", (status, uid))

    def delete_user(self, uid):
        self._exec("DELETE FROM users WHERE id=?", (uid,))

    # ---------------------------------------------------------------- 告警
    def add_alert(self, type_, level, location, obj="", value="", detail="", ts=None):
        aid = self._exec(
            "INSERT INTO alerts(ts,type,level,location,obj,value,detail,status,handler)"
            " VALUES(?,?,?,?,?,?,?,'未处理','')",
            (ts or _now(), type_, level, location, obj, str(value), detail))
        return aid

    def list_alerts(self, limit=50, type_=None, level=None, status=None, keyword=None):
        sql = "SELECT * FROM alerts WHERE 1=1"
        args = []
        if type_:
            sql += " AND type=?"
            args.append(type_)
        if level:
            sql += " AND level=?"
            args.append(level)
        if status:
            sql += " AND status=?"
            args.append(status)
        if keyword:
            sql += " AND (location LIKE ? OR detail LIKE ? OR obj LIKE ?)"
            args += ["%%%s%%" % keyword] * 3
        sql += " ORDER BY ts DESC LIMIT ?"
        args.append(limit)
        return self._all(sql, args)

    def recent_alerts(self, n=6):
        return self._all("SELECT * FROM alerts ORDER BY ts DESC LIMIT ?", (n,))

    def update_alert(self, aid, status, handler=""):
        self._exec("UPDATE alerts SET status=?, handler=? WHERE id=?",
                   (status, handler, aid))

    def alert_status_count(self):
        rows = self._all("SELECT status, COUNT(*) AS c FROM alerts GROUP BY status")
        out = dict((r["status"], r["c"]) for r in rows)
        for s in ALERT_STATUS:
            out.setdefault(s, 0)
        return out

    def alert_type_count(self, days=7):
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        rows = self._all("SELECT type, COUNT(*) AS c FROM alerts WHERE ts>=?"
                         " GROUP BY type", (since,))
        return [(r["type"], r["c"]) for r in rows]

    def alert_level_count(self, days=7):
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        rows = self._all("SELECT level, COUNT(*) AS c FROM alerts WHERE ts>=?"
                         " GROUP BY level", (since,))
        d = dict((r["level"], r["c"]) for r in rows)
        return [(lv, d.get(lv, 0)) for lv in ALERT_LEVELS]

    def alert_by_day(self, days=7):
        out = []
        for d in range(days - 1, -1, -1):
            day = (datetime.now() - timedelta(days=d)).strftime("%Y-%m-%d")
            row = self._one("SELECT COUNT(*) AS c FROM alerts WHERE ts LIKE ?", (day + "%",))
            out.append((day[5:], row["c"]))
        return out

    # ---------------------------------------------------------------- 日志
    def add_log(self, user, role, action, target="", result="成功"):
        self._exec("INSERT INTO logs(ts,user,role,action,target,result) VALUES(?,?,?,?,?,?)",
                   (_now(), user, role, action, target, result))

    def list_logs(self, limit=100, keyword=None):
        if keyword:
            return self._all(
                "SELECT * FROM logs WHERE user LIKE ? OR action LIKE ? OR target LIKE ?"
                " ORDER BY ts DESC LIMIT ?",
                tuple(["%%%s%%" % keyword] * 3) + (limit,))
        return self._all("SELECT * FROM logs ORDER BY ts DESC LIMIT ?", (limit,))

    # ---------------------------------------------------------------- 统计
    def hourly_series(self, hours=24):
        """返回最近 hours 小时的 (标签, 车辆, 行人, 拥堵指数) 列表。"""
        now = datetime.now().replace(minute=0, second=0, microsecond=0)
        out = []
        for i in range(hours - 1, -1, -1):
            t = now - timedelta(hours=i)
            row = self._one("SELECT vehicles,pedestrians,congestion FROM stats_hourly"
                            " WHERE day=? AND hour=?", (t.strftime("%Y-%m-%d"), t.hour))
            if row:
                out.append((t.strftime("%H:%M"), row["vehicles"],
                            row["pedestrians"], row["congestion"]))
            else:
                out.append((t.strftime("%H:%M"), 0, 0, 0.0))
        return out

    def daily_series(self, days=7):
        out = []
        for d in range(days - 1, -1, -1):
            day = (datetime.now() - timedelta(days=d)).strftime("%Y-%m-%d")
            row = self._one("SELECT SUM(vehicles) AS v, SUM(pedestrians) AS p,"
                            " AVG(congestion) AS c FROM stats_hourly WHERE day=?", (day,))
            out.append((day[5:], row["v"] or 0, row["p"] or 0, round(row["c"] or 0, 2)))
        return out

    def congestion_series(self, hours=24):
        return [(r[0], round(r[3] * 100)) for r in self.hourly_series(hours)]

    def today_summary(self):
        day = datetime.now().strftime("%Y-%m-%d")
        row = self._one("SELECT SUM(vehicles) AS v, SUM(pedestrians) AS p,"
                        " AVG(congestion) AS c FROM stats_hourly WHERE day=?", (day,))
        st = self.alert_status_count()
        return {
            "vehicles": row["v"] or 0,
            "pedestrians": row["p"] or 0,
            "congestion": round((row["c"] or 0) * 100),
            "pending": st.get("未处理", 0),
            "total_alerts": sum(st.values()),
        }

    def record_hourly(self, day, hour, vehicles, pedestrians, congestion):
        """写入/刷新某个小时的实测态势（同一天同一小时只保留一行）。"""
        with self.lock:
            row = self.conn.execute(
                "SELECT id FROM stats_hourly WHERE day=? AND hour=?",
                (day, hour)).fetchone()
            if row is not None:
                self.conn.execute(
                    "UPDATE stats_hourly SET vehicles=?, pedestrians=?, congestion=? WHERE id=?",
                    (int(vehicles), int(pedestrians), float(congestion), row["id"]))
            else:
                self.conn.execute(
                    "INSERT INTO stats_hourly(day,hour,vehicles,pedestrians,congestion)"
                    " VALUES(?,?,?,?,?)",
                    (day, hour, int(vehicles), int(pedestrians), float(congestion)))
            self.conn.commit()

    def top_alert_locations(self, limit=6):
        """告警地点排行：地点的告警数与主要告警类型（一条 SQL 取完，避免 N+1）。"""
        rows = self._all(
            "SELECT a.location AS location, COUNT(*) AS c,"
            " (SELECT b.type FROM alerts b WHERE b.location = a.location"
            "  GROUP BY b.type ORDER BY COUNT(*) DESC LIMIT 1) AS top_type"
            " FROM alerts a GROUP BY a.location ORDER BY c DESC LIMIT ?", (limit,))
        return [{"location": r["location"], "count": r["c"], "top_type": r["top_type"]}
                for r in rows]

    def rule_threshold_logs(self, limit=4):
        """最近修改过规则阈值的操作日志。"""
        return self._all(
            "SELECT ts,user,action,target FROM logs WHERE action LIKE '%阈值%'"
            " ORDER BY ts DESC LIMIT ?", (limit,))

    # ---------------------------------------------------------------- 设置
    def get(self, key, default=""):
        row = self._one("SELECT value FROM settings WHERE key=?", (key,))
        return row["value"] if row else default

    def set(self, key, value):
        self._exec("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)))

    def close(self):
        self.conn.close()
