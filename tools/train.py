# -*- coding: utf-8 -*-
"""
训练入口：在自建校园数据集上微调 YOLOv8n。

依赖（体积较大，需联网安装）：
    pip install ultralytics

用法：
    # 1) 先在 COCO 预训练权重上做全网络微调（推荐先冻结主干试一轮）
    python tools/train.py --data dataset/data.yaml --epochs 50 --imgsz 640 \
        --batch 8 --device cpu --name campus_v1

    # 2) 有显卡时
    python tools/train.py --data dataset/data.yaml --epochs 80 --batch 16 --device 0

    # 3) 只训检测头（冻结主干，速度快、显存小，适合先跑通）
    python tools/train.py --data dataset/data.yaml --epochs 30 --freeze 10

训练产物（默认）：
    runs/campus_v1/weights/best.pt      最优权重
    runs/campus_v1/weights/last.pt      最后一轮权重
    runs/campus_v1/summary.json         指标摘要（给界面和论文用）
    runs/campus_v1/results.csv          每轮指标曲线

训练完执行：python tools/export_weights.py --ckpt runs/campus_v1/weights/best.pt
"""
import argparse
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)


def require_ultralytics():
    try:
        import ultralytics
        return ultralytics
    except Exception as exc:
        print("=" * 66)
        print("没有检测到 ultralytics，无法训练。")
        print("请先安装（需联网，约 2 GB）：")
        print("    pip install ultralytics")
        print("在校园网/离线环境可以：")
        print("    pip download ultralytics torch torchvision -d wheels")
        print("    然后在有网的机器上 pip install --no-index -f wheels ultralytics")
        print("当前错误：%s: %s" % (type(exc).__name__, exc))
        print("=" * 66)
        return None


def main():
    ap = argparse.ArgumentParser(description="在自建校园数据集上微调 YOLOv8")
    ap.add_argument("--data", default=os.path.join(BASE, "dataset", "data.yaml"),
                    help="data.yaml 路径")
    ap.add_argument("--model", default="yolov8n.pt",
                    help="基础权重：yolov8n.pt 或已有微调权重")
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default="cpu", help="cpu 或 0（第一块显卡）")
    ap.add_argument("--freeze", type=int, default=0, help="冻结前 N 层（0=不冻结）")
    ap.add_argument("--patience", type=int, default=15, help="早停轮数")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--name", default="campus_v1", help="本次训练名称")
    ap.add_argument("--project", default=os.path.join(BASE, "runs"))
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()

    ultralytics = require_ultralytics()
    if ultralytics is None:
        return 2
    if not os.path.isfile(args.data):
        print("找不到数据配置：%s" % args.data)
        print("请先运行：python tools/prepare_dataset.py --images ... --labels ... --format voc")
        return 3

    from ultralytics import YOLO

    print("训练配置")
    print("   数据配置 : %s" % args.data)
    print("   基础权重 : %s" % args.model)
    print("   轮数/尺寸: %d epochs / %d px" % (args.epochs, args.imgsz))
    print("   batch/设备: %d / %s" % (args.batch, args.device))
    print("   冻结层数 : %d" % args.freeze)
    print("-" * 66)

    t0 = time.time()
    model = YOLO(args.model)
    model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        freeze=args.freeze if args.freeze > 0 else None,
        patience=args.patience,
        workers=args.workers,
        project=args.project,
        name=args.name,
        exist_ok=True,
        seed=args.seed,
        pretrained=True,
        optimizer="auto",
        cos_lr=True,
        plots=True,
        verbose=True,
    )
    cost = time.time() - t0

    # ---------------- 验证集复测，指标写入 summary.json
    metrics = model.val(data=args.data, split="val", imgsz=args.imgsz,
                        device=args.device, verbose=False)
    summary = {
        "model": args.model,
        "data": args.data,
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "device": str(args.device),
        "freeze": args.freeze,
        "train_seconds": round(cost, 1),
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "map50": round(float(metrics.box.map50), 4),
        "map50_95": round(float(metrics.box.map), 4),
        "per_class": {},
    }
    names = getattr(metrics, "names", {}) or {}
    try:
        for i, ap50 in enumerate(metrics.box.ap50):
            summary["per_class"][names.get(i, str(i))] = round(float(ap50), 4)
    except Exception:
        pass

    run_dir = os.path.join(args.project, args.name)
    os.makedirs(run_dir, exist_ok=True)
    out = os.path.join(run_dir, "summary.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("-" * 66)
    print("训练完成，用时 %.1f 分钟" % (cost / 60.0))
    print("   mAP@0.5      : %.4f" % summary["map50"])
    print("   mAP@0.5:0.95 : %.4f" % summary["map50_95"])
    print("   指标摘要     : %s" % out)
    print("\n下一步（把权重装进系统）：")
    print("   python tools/export_weights.py --ckpt %s"
          % os.path.join(run_dir, "weights", "best.pt"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
