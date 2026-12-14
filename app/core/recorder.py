# -*- coding: utf-8 -*-
"""实测数据落库：把监控线程产出的态势按小时写入 stats_hourly。

种子数据只在首次启动写入；运行期间由 TrafficRecorder 持续刷新当前小时的
车辆 / 行人 / 拥堵指数，仪表盘与数据分析的图表才会随监控变化。
"""
import time
from datetime import datetime


class TrafficRecorder(object):
    """把 state_ready 的态势累计、按固定间隔合并写入数据库。"""

    def __init__(self, db, flush_seconds=5.0):
        self.db = db
        self.flush_seconds = float(flush_seconds)
        self._day = None
        self._hour = None
        self._vehicles = 0
        self._pedestrians = 0
        self._congestion = 0.0
        self._samples = 0
        self._last = 0.0

    def observe(self, state):
        """接收一帧态势（可在任意线程调用；db 自带锁）。"""
        if not state:
            return
        now = datetime.now()
        day, hour = now.strftime("%Y-%m-%d"), now.hour
        if self._day is not None and (day, hour) != (self._day, self._hour):
            self.flush()
        self._day, self._hour = day, hour
        counts = state.get("counts", {})
        self._vehicles += int(counts.get("机动车", 0)) + int(counts.get("电动车", 0))
        self._pedestrians += int(counts.get("行人", 0))
        self._congestion += float(state.get("congestion", 0.0))
        self._samples += 1
        if time.time() - self._last >= self.flush_seconds:
            self.flush()

    def flush(self):
        """把累计值取平均写入当前小时；无样本时什么也不做。"""
        if not self._samples or self._day is None:
            return
        n = self._samples
        try:
            self.db.record_hourly(
                self._day, self._hour,
                int(round(self._vehicles / float(n))),
                int(round(self._pedestrians / float(n))),
                round(self._congestion / float(n), 3))
        finally:
            self._vehicles = self._pedestrians = 0
            self._congestion = 0.0
            self._samples = 0
            self._last = time.time()
