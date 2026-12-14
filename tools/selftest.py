# -*- coding: utf-8 -*-
"""
功能自检（开发用）：离屏跑一遍关键交互，检查权限、问答、规则保存、告警处置。

用法： python tools/selftest.py
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from PyQt5.QtWidgets import QApplication

from app.core.db import Database
from app.state import AppState
from app.theme import apply_theme
from app.ui.main_window import MainWindow

OK, FAIL = [], []


def check(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + (("  " + extra) if extra else ""))


def pump(app, sec=0.8):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    db = Database()

    print("\n== 1. 登录与权限 ==")
    st = AppState(db)
    check("错误密码被拒绝", st.login("admin", "wrong") is False)
    check("正确密码可登录", st.login("user", "user123") is True)
    check("普通用户不能进数据分析", st.can("analytics") is False)
    check("普通用户可以进实时监控", st.can("monitor") is True)

    win = MainWindow(st)
    win.resize(1360, 820)
    win.show()
    pump(app, 1.0)

    navs = list(win.sidebar.buttons.keys())
    check("普通用户导航只有 4 项", len(navs) == 4, str(navs))
    win.switch_page("analytics")
    check("越权跳转被拦截", win.current_key != "analytics", "当前=%s" % win.current_key)

    print("\n== 2. 实时检测链路 ==")
    win.switch_page("monitor")
    pump(app, 1.5)
    st_latest = st.latest_state
    check("检测线程有输出", bool(st_latest), "目标 %d 个" % st_latest.get("total", 0))
    check("帧率正常", st_latest.get("fps", 0) > 3, "%.1f FPS" % st_latest.get("fps", 0))
    page = win.pages["monitor"]
    check("画面已渲染", page.video.pixmap() is not None and not page.video.pixmap().isNull())
    check("检测明细表有行", page.table.rowCount() > 0, "%d 行" % page.table.rowCount())

    print("\n== 3. 告警链路 ==")
    pump(app, 6.0)
    recent = db.recent_alerts(5)
    check("规则引擎产出告警", len(recent) > 0, "最近 %d 条" % len(recent))
    print("     最新：%s / %s / %s" % (recent[0]["type"], recent[0]["level"], recent[0]["location"]))
    check("告警地点已规范", recent[0]["location"] in
          ("东门主干道", "图书馆路口", "第一食堂门前", "体育馆停车场入口",
           "宿舍区十字路口", "教学楼连廊"), recent[0]["location"])

    win.switch_page("alerts")
    pump(app, 0.8)
    ap = win.pages["alerts"]
    check("告警表格有数据", ap.table.rowCount() > 0, "%d 行" % ap.table.rowCount())
    target_id = ap.rows[0]["id"]
    before = ap.rows[0]["status"]
    ap.handle("已处理")
    pump(app, 0.3)
    row = db._one("SELECT status,handler FROM alerts WHERE id=?", (target_id,))
    after = row["status"] if row else "?"
    check("告警可标记处理", after == "已处理",
          "#%d  %s → %s（%s）" % (target_id, before, after, row["handler"] if row else ""))

    print("\n== 4. 智能问答（本地模板引擎）==")
    win.switch_page("assistant")
    pump(app, 0.5)
    asst = win.pages["assistant"]
    n0 = asst.msgs.count()
    asst.send("现在有多少人和车？")
    pump(app, 1.2)
    check("问答新增气泡", asst.msgs.count() > n0, "消息数 %d" % asst.msgs.count())
    check("答案是本地引擎", st.llm.name == "本地模板引擎", st.llm.name)

    win.shutdown()

    print("\n== 5. 管理员全量页面 ==")
    st2 = AppState(db)
    st2.login("admin", "admin123")
    win2 = MainWindow(st2)
    win2.resize(1360, 820)
    win2.show()
    pump(app, 0.8)
    check("管理员导航 10 项", len(win2.sidebar.buttons) == 10,
          str(len(win2.sidebar.buttons)))
    for key in list(win2.sidebar.buttons.keys()):
        win2.switch_page(key)
        pump(app, 0.25)
    win2.switch_page("rules")
    rp = win2.pages["rules"]
    rp.spins["congestion_vehicles"].setValue(9)
    rp.save()
    check("规则阈值可保存", st2.rule_cfg.congestion_vehicles == 9,
          "阈值=%d" % st2.rule_cfg.congestion_vehicles)
    rp.spins["congestion_vehicles"].setValue(7)
    rp.save()
    win2.switch_page("settings")
    win2.pages["settings"].save()
    check("设置可保存", db.get("source") != "", db.get("source"))
    win2.switch_page("users")
    check("用户表有管理员与普通用户", win2.pages["users"].table.rowCount() >= 2,
          "%d 个账号" % win2.pages["users"].table.rowCount())

    print("\n== 5.5 主题切换 ==")
    from app import theme as _theme
    win2.switch_page("settings")
    pump(app, 0.4)
    before = _theme.MODE
    win2.set_theme("dark" if before == "light" else "light")
    pump(app, 1.2)
    check("主题已切换", _theme.MODE != before, "%s → %s" % (before, _theme.MODE))
    check("切换后页面重建", win2.current_key == "settings" and len(win2.pages) >= 1,
          "页面数 %d" % len(win2.pages))
    check("主题已写入设置", db.get("theme") == _theme.MODE, db.get("theme"))
    win2.set_theme("light")
    pump(app, 0.8)
    win2.shutdown()

    print("\n== 6. 真实视频源链路（用占位检测器模拟 YOLO 输出）==")
    from app.core.detector import Detection
    from app.core.source import VideoFileSource

    class StubDetector(object):
        """替身：模拟 YOLOv8 在任意真实画面上输出两个目标"""
        name = "Stub YOLOv8"
        is_demo = False
        model_desc = "stub detector"
        weights = "stub.pt"
        conf, iou = 0.45, 0.45

        def detect(self, frame):
            h, w = frame.shape[:2]
            return [Detection("机动车", 0.91, int(w * 0.2), int(h * 0.62), 100, 54, 11),
                    Detection("行人", 0.84, int(w * 0.55), int(h * 0.55), 22, 48, 12)]

    clip = os.path.join(BASE, "data", "test_clip.mp4")
    if os.path.isfile(clip):
        st3_db = db
        st3_db.set("source_type", "file")
        st3_db.set("source_arg", clip)
        st3_db.set("detector_mode", "demo")
        st3 = AppState(st3_db)
        st3.login("admin", "admin123")
        check("帧源已按配置创建", st3.source is not None,
              st3.source_hint)
        st3.detector = StubDetector()
        win3 = MainWindow(st3)
        win3.resize(1360, 820)
        win3.show()
        win3.switch_page("monitor")
        pump(app, 3.0)
        s3 = st3.latest_state
        check("真实视频在播", bool(s3) and s3.get("total", 0) >= 2,
              "目标 %d 个" % s3.get("total", 0))
        check("规则层收到检测结果",
              s3.get("counts", {}).get("机动车", 0) >= 1,
              str(s3.get("counts")))
        mp = win3.pages["monitor"]
        check("监控页有画面", mp.video.pixmap() is not None
              and not mp.video.pixmap().isNull())
        win3.shutdown()
        st3.source and st3.source.release()

        # 坏路径应降级而不是崩溃
        st3_db.set("source_type", "file")
        st3_db.set("source_arg", os.path.join(BASE, "data", "no_such.mp4"))
        st4 = AppState(st3_db)
        check("坏路径降级为无信号源", st4.source is not None
              and not st4.source.available, st4.source_hint)
    else:
        print("  （跳过：缺少 data/test_clip.mp4，可先运行 tools/make_test_video.py）")

    print("\n== 7. 画面几何：规则按真实分辨率判区域 ==")
    import numpy as np
    from app.core.detector import Detection, draw_overlay
    from app.core.geometry import SceneGeometry
    from app.core.rules import RuleConfig, RuleEngine

    def _det(cls_, cx_, cy_, tid):
        return Detection(cls_, 0.9, cx_ - 10, cy_ - 20, 20, 40, tid)

    geo720 = SceneGeometry(1280, 720)
    check("几何按真实尺寸缩放",
          abs(geo720.road_px[0][1] - 0.5407 * 720) < 0.01 and geo720.width == 1280,
          "road_top=%.1f" % geo720.road_px[0][1])
    check("车道分界随分辨率缩放",
          geo720.lane_direction(360) == 1 and geo720.lane_direction(576) == -1,
          "split=%.1f" % geo720.lane_split_px)

    eng = RuleEngine(RuleConfig(ped_boundary_frames=6, cooldown=0))
    s_above = eng.update([_det("行人", 640, int(720 * 0.52), 1)], geo720)
    check("720p 禁区上方不计入越界", s_above["road_pedestrians"] == 0,
          str(s_above["road_pedestrians"]))
    eng = RuleEngine(RuleConfig(ped_boundary_frames=1, cooldown=0))
    s_in = eng.update([_det("行人", 640, int(720 * 0.60), 2)], geo720)
    check("720p 车道内正常计入并告警",
          s_in["road_pedestrians"] == 1 and len(s_in["events"]) >= 1,
          str(s_in["road_pedestrians"]))
    geo960 = SceneGeometry(960, 540)
    eng = RuleEngine(RuleConfig(ped_boundary_frames=1, cooldown=0))
    s_960 = eng.update([_det("行人", 480, int(540 * 0.60), 3)], geo960)
    check("960×540 照旧正确", s_960["road_pedestrians"] == 1,
          str(s_960["road_pedestrians"]))
    canvas = np.zeros((720, 1280, 3), np.uint8)
    img_out = draw_overlay(canvas, [_det("行人", 640, int(720 * 0.52), 4)],
                           flashing=True, geometry=geo720)
    check("叠加绘制接收 720p 几何", img_out.shape == canvas.shape)

    print("\n== 8. 帧管线（纯 Python）与入库端口 ==")
    from app.core.pipeline import FrameResult, Pipeline
    from app.core.sink import AlertSink

    class FakeDB(object):
        def __init__(self, fail=False):
            self.alerts, self.logs, self.fail = [], [], fail

        def add_alert(self, type_, level, location, obj="", value="", detail="", ts=None):
            if self.fail:
                raise RuntimeError("disk full")
            self.alerts.append((type_, level, location, obj))
            return len(self.alerts)

        def add_log(self, user, role, action, target="", result="成功"):
            if self.fail:
                raise RuntimeError("disk full")
            self.logs.append((user, role, action, target))

    frame = np.zeros((720, 1280, 3), np.uint8)
    engine = RuleEngine(RuleConfig(ped_boundary_frames=1, cooldown=0))
    pipe = Pipeline(engine, location="东门主干道", channel="CAM-01")
    res = pipe.tick(frame, [_det("行人", 640, int(720 * 0.60), 7)],
                    detector_name="Stub YOLOv8", fps=17.5)
    check("Pipeline.tick 返回 FrameResult",
          isinstance(res, FrameResult) and res.overlay.shape == frame.shape,
          "overlay %s" % (res.overlay.shape,))
    check("规则事件进入 FrameResult 且带 fps",
          len(res.events) == 1 and res.state["fps"] == 17.5,
          "events=%d fps=%s" % (len(res.events), res.state["fps"]))

    fake = FakeDB()
    AlertSink(fake).store(res)
    check("AlertSink 入库并回填 id",
          len(res.stored_events) == 1 and res.stored_events[0]["id"] == 1
          and len(fake.logs) == 1 and not res.errors,
          "stored=%d logs=%d errors=%d" % (len(res.stored_events), len(fake.logs), len(res.errors)))

    engine2 = RuleEngine(RuleConfig(ped_boundary_frames=1, cooldown=0))
    res2 = Pipeline(engine2).tick(frame, [_det("行人", 640, int(720 * 0.60), 8)],
                                  detector_name="Stub", fps=10.0)
    AlertSink(FakeDB(fail=True)).store(res2)
    check("入库失败不再被静默吞掉", len(res2.errors) == 1 and not res2.stored_events,
          res2.errors[0] if res2.errors else "none")

    print("\n== 9. 运行时服务 / 设置 schema / 实测数据写入 ==")
    import tempfile
    import datetime as _dt
    from app.core.recorder import TrafficRecorder
    from app.core.runtime import RuntimeService

    s = st2.settings
    check("Settings 读取类型化默认值",
          s.detect_conf == 0.45 and s.source_type in s.SOURCE_TYPES
          and s.theme in ("light", "dark") and s.data_keep_days >= 1,
          "conf=%s src=%s" % (s.detect_conf, s.source_type))

    class FakeWorker(object):
        def __init__(self):
            self.source, self.detector, self.engine = None, None, None

        def set_source(self, src):
            self.source = src

        def set_detector(self, det):
            self.detector = det

        def set_engine(self, eng):
            self.engine = eng

    tmp_path = os.path.join(tempfile.gettempdir(), "campus_selftest_%d.db" % os.getpid())
    if os.path.exists(tmp_path):
        os.remove(tmp_path)
    tdb = Database(tmp_path)
    rt = RuntimeService(tdb)
    fw = FakeWorker()
    rt.attach_worker(fw)
    before_src = fw.source
    tdb.set("source_type", "file")
    tdb.set("source_arg", os.path.join(BASE, "data", "test_clip.mp4"))
    rt.apply_settings()
    check("apply_settings 重建并推给监视线程",
          fw.source is not before_src and fw.detector is rt.detector,
          "src=%s" % getattr(fw.source, "name", "?"))

    rt.rule_cfg.congestion_vehicles = 11
    rt.save_rule_config()
    rt2 = RuntimeService(tdb)
    check("规则配置可持久化", rt2.rule_cfg.congestion_vehicles == 11,
          "阈值=%d" % rt2.rule_cfg.congestion_vehicles)

    rec = TrafficRecorder(tdb, flush_seconds=0.0)
    rec.observe({"counts": {"机动车": 4, "电动车": 2, "行人": 9}, "congestion": 0.5})
    rec.flush()
    now = _dt.datetime.now()
    row = tdb._one("SELECT vehicles,pedestrians,congestion FROM stats_hourly"
                   " WHERE day=? AND hour=?",
                   (now.strftime("%Y-%m-%d"), now.hour))
    check("TrafficRecorder 写入当前小时实测数据",
          row is not None and row["vehicles"] == 6 and row["pedestrians"] == 9,
          str(row))

    tdb.close()

    # 还原为演示配置，避免影响下次启动
    db.set("source_type", "demo")
    db.set("source_arg", "")
    db.set("detector_mode", "auto")

    print("\n结果：通过 %d 项，失败 %d 项" % (len(OK), len(FAIL)))
    if FAIL:
        print("失败项：", "、".join(FAIL))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
