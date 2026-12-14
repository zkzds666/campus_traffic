# -*- coding: utf-8 -*-
"""
权重导出：把训练出来的 best.pt 装进系统，并写一份模型信息给界面/论文用。

做的事：
    1. 复制权重到 models/（默认 best.pt，界面启动时自动优先加载它）
    2. 读取 runs/<name>/summary.json 的指标与 dataset/stats.json 的数据集统计
    3. 生成 models/model_info.json，供「模型管理」页面显示真实指标
    4. 可选 --verify：用 ultralytics 加载一次，确认权重没坏

用法：
    python tools/export_weights.py --ckpt runs/campus_v1/weights/best.pt
    python tools/export_weights.py --ckpt runs/campus_v1/weights/best.pt --name best.pt --verify
    python tools/export_weights.py --ckpt runs/campus_v1/weights/last.pt --name yolov8n.pt
"""
import argparse
import json
import os
import shutil
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from app.config import MODEL_DIR


def find_latest_ckpt():
    """在 runs/ 下找最近修改的 best.pt"""
    runs = os.path.join(BASE, "runs")
    if not os.path.isdir(runs):
        return None
    best, best_ts = None, 0
    for root, _dirs, files in os.walk(runs):
        for f in files:
            if f in ("best.pt", "last.pt"):
                p = os.path.join(root, f)
                ts = os.path.getmtime(p)
                if f == "best.pt" and ts > best_ts:
                    best, best_ts = p, ts
    return best


def read_json(path):
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def read_names(data_yaml):
    """从 data.yaml 里取类别名（不依赖 pyyaml：按行解析）"""
    names = []
    if not os.path.isfile(data_yaml):
        return names
    in_names = False
    with open(data_yaml, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            raw = line.rstrip("\n")
            if raw.strip().startswith("names:"):
                in_names = True
                continue
            if in_names:
                if raw.startswith("  ") and ":" in raw:
                    names.append(raw.split(":", 1)[1].strip())
                elif raw.strip():
                    break
    return names


def main():
    ap = argparse.ArgumentParser(description="把训练权重装进系统")
    ap.add_argument("--ckpt", help="训练产出的 best.pt（默认自动找 runs 下最新的）")
    ap.add_argument("--name", default="best.pt", help="放到 models/ 下的文件名")
    ap.add_argument("--data", default=os.path.join(BASE, "dataset", "data.yaml"))
    ap.add_argument("--verify", action="store_true", help="用 ultralytics 加载验证")
    args = ap.parse_args()

    ckpt = args.ckpt or find_latest_ckpt()
    if not ckpt or not os.path.isfile(ckpt):
        print("找不到权重文件。请先训练，或用 --ckpt 指定路径。")
        print("    python tools/train.py --data dataset/data.yaml --epochs 50")
        return 2

    os.makedirs(MODEL_DIR, exist_ok=True)
    dst = os.path.join(MODEL_DIR, args.name)
    shutil.copy2(ckpt, dst)
    size_mb = round(os.path.getsize(dst) / 1024.0 / 1024.0, 2)
    print("权重已复制：%s → %s（%.2f MB）" % (ckpt, dst, size_mb))

    run_dir = os.path.dirname(os.path.dirname(ckpt))
    summary = read_json(os.path.join(run_dir, "summary.json"))
    stats = read_json(os.path.join(BASE, "dataset", "stats.json"))
    names = read_names(args.data) or ["行人", "机动车", "电动车"]

    info = {
        "model": summary.get("model", "yolov8n.pt"),
        "weights": os.path.basename(dst),
        "weights_path": dst.replace("\\", "/"),
        "size_mb": size_mb,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "imgsz": summary.get("imgsz", 640),
        "epochs": summary.get("epochs", 50),
        "train_seconds": summary.get("train_seconds"),
        "map50": summary.get("map50"),
        "map50_95": summary.get("map50_95"),
        "per_class_ap50": summary.get("per_class", {}),
        "classes": names,
        "dataset": {
            "images": stats.get("images", {}),
            "per_class": stats.get("per_class", {}),
            "boxes_total": stats.get("boxes_total"),
            "split": stats.get("split", {}),
        },
        "note": "由 tools/export_weights.py 生成；界面「模型管理」页读取此文件",
    }

    info_path = os.path.join(MODEL_DIR, "model_info.json")
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print("模型信息已写入：%s" % info_path)
    if info["map50"] is not None:
        print("   mAP@0.5 = %s ／ mAP@0.5:0.95 = %s"
              % (info["map50"], info["map50_95"]))

    if args.verify:
        try:
            from ultralytics import YOLO
            m = YOLO(dst)
            _ = m.names
            print("验证通过：权重可以正常加载，类别 %s" % list(m.names.values()))
        except Exception as exc:
            print("验证失败（不影响文件，但运行时会回退仿真模式）：%s: %s"
                  % (type(exc).__name__, exc))

    print("\n启动系统即可自动使用真实模型：")
    print("   python run.py    # 设置里「检测器模式」选择「自动」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
