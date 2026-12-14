# -*- coding: utf-8 -*-
"""
抽帧工具：从校园监控视频里按间隔截取画面，作为自建数据集的原始素材。

用法：
    python tools/collect_frames.py --video data/test_clip.mp4 --out dataset/raw \
        --every 15 --limit 300
    python tools/collect_frames.py --videos-video-dir D:\\campus_videos --out dataset/raw --every 30

参数：
    --video        单个视频文件
    --video-dir    一个目录下的所有视频（批量抽帧）
    --out          输出目录（默认 dataset/raw）
    --every        每 N 帧取一张（默认 15，约等于 1 秒 1—2 张）
    --limit        每个视频最多取多少张（默认 300）
    --size         可选，抽帧后缩放到的长边（默认不缩放，保留原始分辨率）
"""
import argparse
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

try:
    import cv2
except Exception:
    cv2 = None

VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv")


def collect_one(video, out_dir, every, limit, target_size=None):
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        print("  [跳过] 打不开：%s" % video)
        return 0
    stem = os.path.splitext(os.path.basename(video))[0]
    stem = "".join(ch for ch in stem if ch.isalnum() or ch in "-_") or "video"
    saved, idx, frame_no = 0, 0, 0
    while saved < limit:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_no % every == 0:
            if target_size:
                h, w = frame.shape[:2]
                scale = target_size / float(max(h, w))
                if scale < 1.0:
                    frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
            name = "%s_%06d.jpg" % (stem, idx)
            cv2.imwrite(os.path.join(out_dir, name), frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
            saved += 1
            idx += 1
        frame_no += 1
    cap.release()
    print("  %-40s 抽出 %3d 张" % (os.path.basename(video), saved))
    return saved


def main():
    ap = argparse.ArgumentParser(description="从监控视频抽帧，作为标注素材")
    ap.add_argument("--video", help="单个视频文件")
    ap.add_argument("--video-dir", help="视频目录（批量）")
    ap.add_argument("--out", default=os.path.join(BASE, "dataset", "raw"))
    ap.add_argument("--every", type=int, default=15)
    ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--size", type=int, default=0)
    args = ap.parse_args()

    if cv2 is None:
        print("缺少 opencv-python，请先安装：pip install opencv-python")
        return 2
    if not args.video and not args.video_dir:
        ap.print_help()
        return 1

    os.makedirs(args.out, exist_ok=True)
    videos = []
    if args.video:
        videos.append(args.video)
    if args.video_dir:
        for f in sorted(os.listdir(args.video_dir)):
            if f.lower().endswith(VIDEO_EXTS):
                videos.append(os.path.join(args.video_dir, f))

    print("抽帧参数：每 %d 帧取 1 张，单视频上限 %d 张 → %s"
          % (args.every, args.limit, args.out))
    total = 0
    for v in videos:
        total += collect_one(v, args.out, args.every, args.limit, args.size or None)
    print("\n完成：共 %d 张，输出目录 %s" % (total, args.out))
    print("下一步：用 LabelImg 标注，类别名请使用「行人 / 机动车 / 电动车」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
