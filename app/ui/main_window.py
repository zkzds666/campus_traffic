# -*- coding: utf-8 -*-
"""主窗口：左侧两级导航 + 顶部信息栏 + 页面堆栈 + 底部状态栏。"""
import importlib
from datetime import datetime

from PyQt5.QtCore import (QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer,
                          QVariantAnimation, pyqtSignal)
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter
from PyQt5.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel,
                             QMainWindow, QPushButton, QScrollArea, QStackedWidget,
                             QVBoxLayout, QWidget)

from ..config import APP_NAME, C, NAV_GROUPS, ROLES, VERSION
from ..core.monitor import MonitorWorker
from ..core.recorder import TrafficRecorder
from . import icons
from .widgets import divider, hbox, label, restyle, vbox

PAGE_MODULES = {
    "dashboard": ("app.ui.pages.dashboard", "DashboardPage"),
    "monitor": ("app.ui.pages.monitor", "MonitorPage"),
    "assistant": ("app.ui.pages.assistant", "AssistantPage"),
    "alerts": ("app.ui.pages.alerts", "AlertsPage"),
    "analytics": ("app.ui.pages.analytics", "AnalyticsPage"),
    "model": ("app.ui.pages.model", "ModelPage"),
    "rules": ("app.ui.pages.rules", "RulesPage"),
    "users": ("app.ui.pages.users", "UsersPage"),
    "logs": ("app.ui.pages.logs", "LogsPage"),
    "settings": ("app.ui.pages.settings", "SettingsPage"),
}

PAGE_TITLES = {
    "dashboard": ("总览看板", "监控中心 / 总览看板"),
    "monitor": ("实时监控", "监控中心 / 实时监控"),
    "assistant": ("智能问答", "监控中心 / 智能问答"),
    "alerts": ("告警中心", "安全事件 / 告警中心"),
    "analytics": ("数据分析", "安全事件 / 数据分析"),
    "model": ("模型管理", "模型与规则 / 模型管理"),
    "rules": ("规则配置", "模型与规则 / 规则配置"),
    "users": ("用户管理", "系统管理 / 用户管理"),
    "logs": ("操作日志", "系统管理 / 操作日志"),
    "settings": ("系统设置", "系统管理 / 系统设置"),
}


class NavButton(QAbstractButton):
    """侧栏导航项：自绘图标 + 文字，支持折叠态与悬停/选中"""

    HEIGHT = 44
    RADIUS = 10

    def __init__(self, key, title, parent=None):
        super(NavButton, self).__init__(parent)
        self.key = key
        self.title = title
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(title)
        self.setFixedHeight(self.HEIGHT)
        self.collapsed = False
        self._hover = False

    def set_collapsed(self, flag):
        if self.collapsed != flag:
            self.collapsed = flag
            self.update()

    def enterEvent(self, ev):
        self._hover = True
        self.update()
        super(NavButton, self).enterEvent(ev)

    def leaveEvent(self, ev):
        self._hover = False
        self.update()
        super(NavButton, self).leaveEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        checked = self.isChecked()

        # 背景：选中灰块 / 悬停更淡的灰
        if checked or self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(C["fill"] if checked else C["hover"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0, 1, 0, -1),
                              self.RADIUS, self.RADIUS)

        color = C["text"] if (checked or self._hover) else C["text_2"]
        pm = icons.pixmap(self.key, color if (checked or self._hover) else C["text_3"], 20)
        if self.collapsed:
            x = (self.width() - 20) / 2.0
        else:
            x = 16.0
        y = (self.height() - 20) / 2.0
        p.drawPixmap(QRectF(x, y, 20, 20), pm, QRectF(pm.rect()))

        if not self.collapsed:
            p.setPen(QColor(color))
            f = QFont(self.font())
            f.setPixelSize(15)
            f.setWeight(QFont.DemiBold if checked else QFont.Normal)
            p.setFont(f)
            p.drawText(QRectF(46, 0, self.width() - 56, self.height()),
                       Qt.AlignVCenter | Qt.AlignLeft, self.title)


class Sidebar(QFrame):
    """侧栏：分组 + 图标导航，可折叠为纯图标条"""

    EXPANDED = 248
    COLLAPSED = 78

    def __init__(self, window, parent=None):
        super(Sidebar, self).__init__(parent)
        self.setObjectName("Sidebar")
        self.window_ref = window
        self.buttons = {}
        self.group_labels = []
        self.group_lines = []
        self.collapsed = False
        self.setFixedWidth(self.EXPANDED)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

        lay = vbox(self, (0, 0, 0, 0), 0)

        # ---------- 品牌区 ----------
        brand = QFrame()
        brand.setObjectName("BrandBox")
        brand.setFixedHeight(76)
        self.brand_row = hbox(brand, (18, 18, 14, 10), 10)
        self.logo = QLabel()
        self.logo.setFixedSize(34, 34)
        self._set_logo()
        self.brand_row.addWidget(self.logo)
        self.brand_text = QWidget()
        btl = vbox(self.brand_text, (0, 0, 0, 0), 1)
        self.brand_title = label("校园交通感知", 16, C["text"], True)
        self.brand_sub = label("Campus Traffic", 12, C["text_3"])
        btl.addWidget(self.brand_title)
        btl.addWidget(self.brand_sub)
        self.brand_row.addWidget(self.brand_text, 1)
        lay.addWidget(brand)

        # ---------- 导航区 ----------
        scroll = QScrollArea()
        scroll.setObjectName("NavScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("#NavScroll{background:transparent; border:none;}")
        inner = QWidget()
        inner.setObjectName("NavInner")
        inner.setStyleSheet("#NavInner{background:transparent;}")
        self.nav_layout = vbox(inner, (12, 4, 12, 12), 2)

        first = True
        for group_name, items in NAV_GROUPS:
            allowed = [it for it in items if window.state.can(it[0])]
            if not allowed:
                continue
            if not first:
                line = QFrame()
                line.setFixedHeight(1)
                line.setObjectName("NavSep")
                line.setStyleSheet("background:%s;" % C["line_soft"])
                self.nav_layout.addSpacing(6)
                self.nav_layout.addWidget(line)
                self.group_lines.append(line)
                self.nav_layout.addSpacing(2)
            first = False

            title = label(group_name, 12, C["text_3"], True)
            title.setContentsMargins(6, 12, 0, 6)
            self.group_labels.append(title)
            self.nav_layout.addWidget(title)

            for key, title_text, _sub in allowed:
                btn = NavButton(key, title_text)
                btn.clicked.connect(lambda _=False, k=key: window.switch_page(k))
                self.buttons[key] = btn
                self.nav_layout.addWidget(btn)

        self.nav_layout.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        # ---------- 折叠按钮 ----------
        self.toggle = QPushButton("收起侧栏")
        self.toggle.setCursor(Qt.PointingHandCursor)
        self.toggle.setFixedHeight(38)
        self.toggle.setIconSize(QSize(16, 16))
        self.toggle.setIcon(QIcon(icons.chevron_pixmap(True, C["text_2"], 16)))
        self.toggle.setStyleSheet(
            "QPushButton{text-align:left; background:transparent; border:none;"
            " border-radius:9px; color:%s; font-size:13px; padding-left:14px;}"
            "QPushButton:hover{background:%s; color:%s;}"
            % (C["text_2"], C["fill"], C["text"]))
        self.toggle.clicked.connect(self.toggle_collapsed)
        self._style_toggle(False)
        wrap = QWidget()
        wl = hbox(wrap, (12, 2, 12, 6), 0)
        wl.addWidget(self.toggle)
        lay.addWidget(wrap)

        # ---------- 底部版本信息 ----------
        self.foot = QFrame()
        self.foot.setObjectName("SidebarFoot")
        fl = vbox(self.foot, (22, 10, 12, 12), 2)
        self.foot_lines = [label(VERSION, 12, C["text_3"]),
                           label("福州外语外贸学院", 12, C["text_3"])]
        for w in self.foot_lines:
            fl.addWidget(w)
        lay.addWidget(self.foot)

    # ------------------------------------------------------------ 主题
    def _set_logo(self):
        self.logo.setPixmap(icons.logo_pixmap(
            34, C["text"], C["card"]).scaled(
            34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def apply_theme(self):
        """主题切换后刷新侧栏里写死的颜色"""
        self._set_logo()
        for ln in self.group_lines:
            ln.setStyleSheet("background:%s;" % C["line_soft"])
        for lb in self.group_labels:
            lb.setStyleSheet("color:%s; font-size:12px; font-weight:600;"
                             " background:transparent;" % C["text_3"])
        self._style_toggle(self.collapsed)
        restyle(self.brand_title, 16, C["text"], True)
        restyle(self.brand_sub, 12, C["text_3"])
        for lb in self.foot_lines:
            restyle(lb, 12, C["text_3"])
        for btn in self.buttons.values():
            btn.update()
        # 主题切换后强制重绘品牌区与整条侧栏，避免残留旧主题的像素
        for w in (self.logo, self.brand_text, self.foot) + tuple(self.foot_lines):
            w.update()
            w.repaint()
        self.update()
        self.repaint()

    # ------------------------------------------------------------ 折叠
    def toggle_collapsed(self):
        self.set_collapsed(not self.collapsed)

    def set_collapsed(self, flag):
        target = self.COLLAPSED if flag else self.EXPANDED
        self._anim.stop()
        self._anim.setStartValue(self.width())
        self._anim.setEndValue(target)
        self._anim.start()
        self.collapsed = flag

    def _on_anim(self, value):
        w = int(value)
        self.setFixedWidth(w)
        narrow = w < 150
        for btn in self.buttons.values():
            btn.set_collapsed(narrow)
        for lb in self.group_labels:
            lb.setVisible(not narrow)
        for ln in self.group_lines:
            ln.setVisible(narrow)
        self.brand_text.setVisible(not narrow)
        self.foot_lines[1].setVisible(not narrow)
        self.foot.setVisible(not narrow)
        self._style_toggle(narrow)
        # 折叠态下品牌区只留标识，水平居中
        if narrow:
            self.brand_row.setContentsMargins(0, 18, 0, 10)
            self.brand_row.setSpacing(0)
            self.brand_row.setAlignment(self.logo, Qt.AlignHCenter)
        else:
            self.brand_row.setContentsMargins(18, 18, 14, 10)
            self.brand_row.setAlignment(self.logo, Qt.AlignLeft)

    def _style_toggle(self, narrow):
        if narrow:
            self.toggle.setText("")
            self.toggle.setIcon(QIcon(icons.chevron_pixmap(False, C["text_2"], 16)))
            self.toggle.setStyleSheet(
                "QPushButton{background:transparent; border:none; border-radius:9px;"
                " padding:0px;}"
                "QPushButton:hover{background:%s;}" % C["fill"])
        else:
            self.toggle.setText("收起侧栏")
            self.toggle.setIcon(QIcon(icons.chevron_pixmap(True, C["text_2"], 16)))
            self.toggle.setStyleSheet(
                "QPushButton{text-align:left; background:transparent; border:none;"
                " border-radius:9px; color:%s; font-size:13px; padding-left:14px;}"
                "QPushButton:hover{background:%s; color:%s;}"
                % (C["text_2"], C["fill"], C["text"]))

    def set_active(self, key):
        for k, btn in self.buttons.items():
            btn.setChecked(k == key)


class Header(QFrame):
    def __init__(self, window, parent=None):
        super(Header, self).__init__(parent)
        self.setObjectName("Header")
        self.window_ref = window
        self.setFixedHeight(76)
        lay = hbox(self, (26, 12, 24, 10), 14)

        box = QWidget()
        bl = vbox(box, (0, 0, 0, 0), 2)
        self.title = label("监控中心", 14, C["text_2"], True)
        self.path = label("总览看板", 13, C["text_3"])
        bl.addWidget(self.title)
        bl.addWidget(self.path)
        lay.addWidget(box)
        lay.addStretch(1)

        self.clock = label("", 13, C["text_2"])
        lay.addWidget(self.clock)

        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("IconBtn")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.setFixedSize(34, 34)
        self.theme_btn.setIconSize(QSize(18, 18))
        self.theme_btn.clicked.connect(window.toggle_theme)
        lay.addWidget(self.theme_btn)

        role = ROLES[window.state.role]
        chip = QLabel(role["name"])
        chip.setObjectName("RoleChip")
        chip.setStyleSheet("background:%s; color:%s; border-radius:12px;"
                           " padding:6px 14px; font-size:13px; font-weight:600;"
                           % (C["brand_soft"], C["brand"]))
        self.role_chip = chip
        lay.addWidget(chip)

        self.user_name = label(window.state.display_name, 14, C["text"], True)
        lay.addWidget(self.user_name)

        self.logout = QPushButton("退出")
        self.logout.setObjectName("Ghost")
        self.logout.setFixedHeight(40)
        self.logout.setCursor(Qt.PointingHandCursor)
        self.logout.clicked.connect(window.do_logout)
        lay.addWidget(self.logout)

        self.apply_theme()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._tick()

    def _tick(self):
        self.clock.setText(datetime.now().strftime("%Y-%m-%d  %H:%M:%S"))

    def apply_theme(self):
        from .. import theme as _t
        dark = _t.is_dark()
        self.theme_btn.setIcon(QIcon(icons.theme_pixmap(not dark, C["text_2"], 18)))
        self.theme_btn.setToolTip("切换到浅色模式" if dark else "切换到暗色模式")
        restyle(self.title, 14, C["text_2"], True)
        restyle(self.path, 13, C["text_3"])
        restyle(self.clock, 13, C["text_2"])
        restyle(getattr(self, "user_name", None), 14, C["text"], True)
        if getattr(self, "role_chip", None) is not None:
            self.role_chip.setStyleSheet(
                "background:%s; color:%s; border-radius:12px;"
                " padding:6px 14px; font-size:13px; font-weight:600;"
                % (C["brand_soft"], C["brand"]))

    def set_title(self, title, path):
        parts = path.split(" / ")
        self.title.setText(parts[0] if parts else path)
        self.path.setText(" / ".join(parts[1:]) if len(parts) > 1 else "")


class Toast(QLabel):
    """右下角轻提示"""

    def __init__(self, parent):
        super(Toast, self).__init__(parent)
        self.setVisible(False)
        self.setWordWrap(True)
        self.setStyleSheet(
            "background:#1B2A3A; color:#FFFFFF; border-radius:8px;"
            " padding:10px 16px; font-size:12px;")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def show_text(self, text, ms=2600):
        self.setText(text)
        self.adjustSize()
        pw = self.parent().width()
        ph = self.parent().height()
        self.move(pw - self.width() - 24, ph - self.height() - 44)
        self.setVisible(True)
        self.raise_()
        self.timer.start(ms)


class MainWindow(QMainWindow):
    logged_out = pyqtSignal()

    def __init__(self, state, parent=None):
        super(MainWindow, self).__init__(parent)
        self.state = state
        self.pages = {}
        self.current_key = None
        self.setWindowTitle("%s %s" % (APP_NAME, VERSION))
        self.resize(1360, 820)
        self.setMinimumSize(1180, 720)
        self.recorder = None
        self._start_monitor()
        self._build()

    # ------------------------------------------------------------ 构建
    def _build(self):
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = hbox(root, (0, 0, 0, 0), 0)

        self.sidebar = Sidebar(self)
        lay.addWidget(self.sidebar)

        right = QWidget()
        rl = vbox(right, (0, 0, 0, 0), 0)
        self.header = Header(self)
        rl.addWidget(self.header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("Stack")
        rl.addWidget(self.stack, 1)

        self.status = QFrame()
        self.status.setObjectName("StatusBar")
        self.status.setFixedHeight(40)
        sl = hbox(self.status, (26, 0, 24, 4), 16)
        self.status_left = label("系统就绪", 12, C["text_3"])
        self.status_mid = label("检测器：%s" % self.state.detector.name, 12, C["text_3"])
        self.status_right = label("数据库：正常", 12, C["text_3"])
        sl.addWidget(self.status_left)
        sl.addWidget(self.status_mid)
        sl.addStretch(1)
        sl.addWidget(self.status_right)
        rl.addWidget(self.status)

        lay.addWidget(right, 1)
        self.toast_widget = Toast(root)

        first = None
        for group, items in NAV_GROUPS:
            for key, _t, _s in items:
                if self.state.can(key):
                    first = first or key
        self.switch_page(first or "dashboard")

    # ------------------------------------------------------------ 页面
    def _page(self, key):
        if key not in self.pages:
            mod_name, cls_name = PAGE_MODULES[key]
            mod = importlib.import_module(mod_name)
            page = getattr(mod, cls_name)(self)
            self.pages[key] = page
            self.stack.addWidget(page)
        return self.pages[key]

    def switch_page(self, key):
        if not key or not self.state.can(key):
            self.toast("当前角色无权访问该页面")
            return
        page = self._page(key)
        self.stack.setCurrentWidget(page)
        self.current_key = key
        self.sidebar.set_active(key)
        title, path = PAGE_TITLES[key]
        self.header.set_title(title, path)
        if hasattr(page, "on_show"):
            page.on_show()

    def toggle_theme(self):
        from .. import theme as _t
        self.set_theme("light" if _t.is_dark() else "dark")

    def set_theme(self, mode):
        """浅色 / 暗色切换：换样式表 + 重建页面（自绘图表重新取色）"""
        from .. import theme as _t
        if _t.MODE == mode:
            return
        new = _t.set_mode(mode)
        self.state.db.set("theme", new)
        self.sidebar.apply_theme()
        self.header.apply_theme()
        self._rebuild_pages()
        self.toast("已切换到%s模式" % ("浅色" if new == "light" else "暗色"))

    def _rebuild_pages(self):
        current = self.current_key
        for key in list(self.pages.keys()):
            page = self.pages.pop(key)
            self.stack.removeWidget(page)
            page.setParent(None)
            page.deleteLater()
        self.current_key = None
        self.switch_page(current or "dashboard")

    def toast(self, text):
        self.toast_widget.show_text(text)

    def set_status(self, text):
        self.status_left.setText(text)

    # ------------------------------------------------------------ 监测线程
    def _start_monitor(self):
        st = self.state
        rt = st.runtime
        self.monitor = MonitorWorker(
            rt.detector, rt.engine, st.db,
            location="东门主干道", target_fps=18,
            source=rt.source, parent=self)
        st.monitor = self.monitor
        rt.attach_worker(self.monitor)
        self.recorder = TrafficRecorder(st.db)
        self.monitor.state_ready.connect(self._on_state)
        self.monitor.state_ready.connect(self.recorder.observe)
        self.monitor.alert_raised.connect(self._on_alert)
        self.monitor.fps_changed.connect(self._on_fps)
        self.monitor.worker_error.connect(self._on_worker_error)
        self.monitor.start()

    def _on_state(self, state):
        self.state.latest_state = state
        self.status_mid.setText("检测器：%s ｜ 目标 %d" % (self.state.detector.name, state["total"]))

    def _on_fps(self, fps):
        self.status_right.setText("数据库：正常 ｜ 推理 %.1f FPS" % fps)

    def _on_alert(self, ev):
        # 页面自己通过 BasePage.on_show 订阅 alert_raised；这里只负责全局提示，
        # 不再向页面转发（否则同一条告警会被计两次）。
        if self.current_key not in ("monitor", "alerts", "dashboard"):
            self.toast("【%s】%s — %s" % (ev["level"], ev["type"], ev["location"]))

    def _on_worker_error(self, msg):
        self.toast("告警入库异常：%s" % msg[:60])

    # ------------------------------------------------------------ 生命周期
    def do_logout(self):
        self.shutdown()
        self.logged_out.emit()
        self.close()

    def shutdown(self):
        if getattr(self, "monitor", None) is not None:
            self.monitor.stop()
            self.monitor.wait(1200)
            self.monitor = None
        if getattr(self, "recorder", None) is not None:
            self.recorder.flush()
        if getattr(self.state, "runtime", None) is not None:
            self.state.runtime.detach_worker()
        self.state.logout()

    def closeEvent(self, ev):
        self.shutdown()
        super(MainWindow, self).closeEvent(ev)
