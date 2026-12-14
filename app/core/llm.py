# -*- coding: utf-8 -*-
"""
交互层：把结构化检测数据转成自然语言。

两种实现，自动降级：
  1) CozeLLM   —— 扣子平台大模型（需在「系统设置」里填 API Key / Bot ID）
  2) TemplateLLM —— 本地模板引擎，无网络也能给出合理回答，保证演示不中断
"""
import json
import re

from ..config import ALERT_TYPES


class TemplateLLM(object):
    """离线模板引擎：基于规则的问答，作为大模型的兜底方案"""
    name = "本地模板引擎"

    def narrate(self, state, summary):
        return "【实时播报 %s】%s" % (state.get("ts", ""), summary)

    def answer(self, question, state, summary):
        q = question or ""
        c = state.get("counts", {})
        cands = []

        if re.search(r"(人数|行人|几个人|多少人)", q):
            cands.append("当前画面行人 %d 人，其中机动车道内 %d 人、斑马线区域 %d 人。"
                         % (c.get("行人", 0), state.get("road_pedestrians", 0),
                            state.get("cross_pedestrians", 0)))
        if re.search(r"(车辆|车|堵|拥堵|通行)", q):
            cands.append("机动车 %d 辆、电动车 %d 辆，道路状态为「%s」，拥堵指数 %.2f。"
                         % (c.get("机动车", 0), c.get("电动车", 0),
                            state.get("congestion_level", "畅通"), state.get("congestion", 0)))
        if re.search(r"(告警|预警|事件|危险|风险)", q):
            if state.get("events"):
                cands.append("本时段触发 %d 条告警：%s。"
                             % (len(state["events"]),
                                "、".join(e["type"] for e in state["events"])))
            else:
                cands.append("当前时段没有新的告警，道路整体处于可控状态。")
        if re.search(r"(建议|怎么|如何|处理|措施)", q):
            tips = []
            if state.get("road_pedestrians"):
                tips.append("通过广播提醒行人不要穿越机动车道")
            if state.get("cross_pedestrians", 0) >= 8:
                tips.append("安排 1—2 名值班人员在斑马线两端引导分流")
            if state.get("congestion", 0) >= 0.6:
                tips.append("开放体育馆侧门作为临时疏散通道")
            if not tips:
                tips.append("维持当前通行方案，继续观察高峰时段流量变化")
            cands.append("处置建议：" + "；".join(tips) + "。")
        if re.search(r"(总结|概况|整体|态势)", q):
            cands.append(summary)

        if not cands:
            cands.append("当前系统检测到 %d 个目标（机动车 %d 辆、行人 %d 人、电动车 %d 辆），"
                         "道路状态「%s」。可以继续问我人数统计、拥堵情况或处置建议。"
                         % (state.get("total", 0), c.get("机动车", 0), c.get("行人", 0),
                            c.get("电动车", 0), state.get("congestion_level", "畅通")))
        return " ".join(cands)


class CozeLLM(object):
    """扣子（Coze）平台大模型接口"""

    name = "扣子大模型"

    def __init__(self, api_key, bot_id, timeout=12):
        self.api_key = api_key
        self.bot_id = bot_id
        self.timeout = timeout

    def _chat(self, prompt):
        import urllib.request
        url = "https://api.coze.cn/open_api/v2/chat"
        payload = {
            "bot_id": self.bot_id,
            "user": "campus_traffic",
            "query": prompt,
            "stream": False,
        }
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.api_key,
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for msg in data.get("messages", []):
            if msg.get("type") == "answer":
                return msg.get("content", "")
        return ""

    def narrate(self, state, summary):
        prompt = ("你是一名校园交通值班播报员。请用一句不超过 60 字的中文，"
                  "播报以下实时检测结果，语气平实、不要分点：\n" + summary)
        try:
            out = self._chat(prompt)
            return out or "【实时播报】" + summary
        except Exception:
            return "【实时播报（本地降级）】" + summary

    def answer(self, question, state, summary):
        prompt = ("你是校园交通智能感知系统的助手。以下是当前实时态势数据：\n%s\n\n"
                  "用户问题：%s\n请用简洁的中文回答，必要时给出处置建议，"
                  "不要编造数据之外的数字。" % (summary, question))
        try:
            return self._chat(prompt) or "（大模型未返回内容，已切换本地回答）"
        except Exception as exc:
            return "（大模型接口暂不可用：%s，已切换本地回答）" % type(exc).__name__


def create_llm(db):
    from .settings import Settings
    settings = Settings(db)
    key = settings.coze_api_key
    bot = settings.coze_bot_id
    if key and bot:
        return CozeLLM(key, bot)
    return TemplateLLM()
