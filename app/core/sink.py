# -*- coding: utf-8 -*-
"""
事件落库端口：把 FrameResult 里的规则事件写进数据库（告警 + 操作日志）。

入库失败不抛异常，而是收进 result.errors，由调用方决定如何上报——
旧实现用 except Exception: pass 静默吞掉写入失败。
"""


class AlertSink(object):
    """写库实现；测试可换用同接口的替身。"""

    def __init__(self, db):
        self.db = db

    def store(self, result):
        """写入 result.events；成功的事件（带 id）进 result.stored_events，失败信息进 result.errors。"""
        for ev in result.events:
            try:
                aid = self.db.add_alert(
                    ev["type"], ev["level"], ev["location"], ev["obj"],
                    ev["value"], ev["detail"], ts=ev["ts"].strftime("%Y-%m-%d %H:%M:%S"))
                stored = dict(ev, id=aid)
                self.db.add_log("system", "规则引擎", "触发告警", ev["type"])
                result.stored_events.append(stored)
            except Exception as exc:
                result.errors.append("告警入库失败（%s）：%r" % (ev.get("type", "?"), exc))
        return result
