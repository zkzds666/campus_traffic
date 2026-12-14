# -*- coding: utf-8 -*-
"""生成一段测试视频（用仿真场景渲染），用于验证「视频文件」帧源链路。
用法： python tools/make_test_video.py [输出路径] [秒数]
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import cv2

from app.core.detector import DemoDetector
from app.core.geometry import FRAME_H, FRAME_W


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "data", "test_clip.mp4")
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
    det = DemoDetector()
    fps = 18
    writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (FRAME_W, FRAME_H))
    for _ in range(int(fps * seconds)):
        frame, _dets = det.infer()
        writer.write(frame)
    writer.release()
    print("saved:", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
