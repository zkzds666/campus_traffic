# -*- coding: utf-8 -*-
"""
取帧层（帧源）：把「画面从哪里来」与「模型怎么处理」解耦。

  VideoFileSource  —— 本地视频文件（.mp4/.avi/.mov），可循环播放
  CameraSource     —— 本机摄像头或 RTSP 视频流
  ImageDirSource   —— 图片文件夹，按顺序轮播

监控线程只依赖 read()/release() 两个方法，因此换源不需要改界面与规则层。
仿真模式下不创建帧源（frame_source = None），检测器自己生成画面。
"""
import os
import time

try:
    import cv2
except Exception:                                     # pragma: no cover
    cv2 = None

from .geometry import FRAME_H, FRAME_W


class _BaseSource(object):
    name = "视频源"
    desc = ""

    def read(self):
        """返回一帧 BGR 图像；返回 None 表示当前没有画面"""
        raise NotImplementedError

    def release(self):
        pass

    @property
    def available(self):
        return True


class VideoFileSource(_BaseSource):
    def __init__(self, path, loop=True, target_fps=18):
        self.path = path
        self.loop = loop
        self.name = os.path.basename(path) if path else "视频文件"
        self.desc = path
        self._cap = None
        self._last = 0.0
        self._interval = 1.0 / max(1, target_fps)
        self._open()

    def _open(self):
        if cv2 is None or not self.path or not os.path.isfile(self.path):
            self._cap = None
            return
        self._cap = cv2.VideoCapture(self.path)
        if not self._cap.isOpened():
            self._cap = None

    @property
    def available(self):
        return self._cap is not None

    def read(self):
        if self._cap is None:
            return None
        now = time.time()
        if now - self._last < self._interval:
            time.sleep(max(0.0, self._interval - (now - self._last)))
        self._last = time.time()
        ok, frame = self._cap.read()
        if not ok:
            if self.loop:
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self._cap.read()
            if not ok:
                return None
        return frame

    def release(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class CameraSource(_BaseSource):
    """摄像头或 RTSP 流。index 可以是 0/1，也可以是 rtsp:// 地址"""

    def __init__(self, index=0, target_fps=18):
        self.index = index
        self.name = "摄像头 / 视频流"
        self.desc = str(index)
        self._cap = None
        self._last = 0.0
        self._interval = 1.0 / max(1, target_fps)
        self._open()

    def _open(self):
        if cv2 is None:
            return
        try:
            src = int(self.index)
        except (TypeError, ValueError):
            src = self.index
        cap = cv2.VideoCapture(src)
        self._cap = cap if cap.isOpened() else None

    @property
    def available(self):
        return self._cap is not None

    def read(self):
        if self._cap is None:
            return None
        now = time.time()
        if now - self._last < self._interval:
            time.sleep(max(0.0, self._interval - (now - self._last)))
        self._last = time.time()
        ok, frame = self._cap.read()
        return frame if ok else None

    def release(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class ImageDirSource(_BaseSource):
    """图片文件夹轮播，适合用截图做离线演示"""

    EXTS = (".jpg", ".jpeg", ".png", ".bmp")

    def __init__(self, folder, target_fps=6):
        self.folder = folder
        self.name = "图片文件夹"
        self.desc = folder
        self._files = []
        self._i = 0
        self._interval = 1.0 / max(1, target_fps)
        self._last = 0.0
        if os.path.isdir(folder):
            for f in sorted(os.listdir(folder)):
                if f.lower().endswith(self.EXTS):
                    self._files.append(os.path.join(folder, f))

    @property
    def available(self):
        return bool(self._files) and cv2 is not None

    def read(self):
        if not self.available:
            return None
        now = time.time()
        if now - self._last < self._interval:
            time.sleep(max(0.0, self._interval - (now - self._last)))
        self._last = time.time()
        path = self._files[self._i % len(self._files)]
        self._i += 1
        img = cv2.imread(path)
        return img


class NullSource(_BaseSource):
    """无信号：返回一张提示画面，避免界面卡在上一帧"""

    name = "无信号"
    desc = "未配置可用视频源"

    def __init__(self, text="没有可用视频源"):
        self.text = text
        self._frame = None

    @property
    def available(self):
        return False

    def read(self):
        if self._frame is None and cv2 is not None:
            import numpy as np
            frame = np.full((FRAME_H, FRAME_W, 3), 16, np.uint8)
            cv2.putText(frame, "NO SIGNAL", (FRAME_W // 2 - 150, FRAME_H // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.4, (90, 100, 120), 3, cv2.LINE_AA)
            self._frame = frame
        return self._frame


def create_source(source_type, arg, target_fps=18):
    """按配置创建帧源；返回 (source, 提示信息)。source 为 None 表示仿真模式"""
    source_type = (source_type or "demo").lower()
    if source_type == "demo":
        return None, "仿真场景（内置生成）"
    if source_type == "camera":
        src = CameraSource(arg if arg not in ("", None) else 0, target_fps)
        if src.available:
            return src, "摄像头已连接：%s" % src.desc
        return NullSource("摄像头打开失败"), "摄像头打开失败（可能是被占用或没有权限）"
    if source_type == "file":
        src = VideoFileSource(arg, loop=True, target_fps=target_fps)
        if src.available:
            return src, "视频文件已载入：%s" % src.name
        return NullSource("视频文件无法打开"), "视频文件无法打开：%s" % (arg or "未填写路径")
    if source_type == "images":
        src = ImageDirSource(arg)
        if src.available:
            return src, "图片序列已载入：%d 张" % len(src._files)
        return NullSource("图片文件夹为空"), "图片文件夹不可用：%s" % (arg or "未填写路径")
    return None, "未知视频源类型，回退仿真场景"
