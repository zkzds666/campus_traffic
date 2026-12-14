# -*- coding: utf-8 -*-
"""
数据集整理工具：把「图片 + 标注」整理成 YOLOv8 可直接训练的目录结构。

支持两种标注格式：
    voc   —— LabelImg 默认的 Pascal VOC（每张图一个 .xml）
    yolo  —— YOLO 格式（每张图一个 .txt，内容为 `类别 cx cy w h`，均已归一化）

做的事：
    1. 配对图片与标注，缺图 / 缺标 / 解析失败的样本单独列出来（不混进训练集）
    2. 校验类别名与坐标范围，越界框自动裁剪到 [0,1]
    3. 按 8:1:1（可调）划分 train / val / test，划分用固定随机种子，可复现
    4. 复制到 dataset/images|labels/{train,val,test}
    5. 生成 dataset/data.yaml（训练直接用的配置文件）
    6. 输出 dataset/stats.json 与终端统计表（写论文「数据集」小节直接可用）

用法：
    # LabelImg 的 VOC 标注
    python tools/prepare_dataset.py --images dataset/raw --labels dataset/raw \
        --format voc --out dataset

    # 已经是 YOLO 标注
    python tools/prepare_dataset.py --images dataset/raw --labels dataset/labels \
        --format yolo --out dataset

    # 只检查、不写文件
    python tools/prepare_dataset.py --images dataset/raw --labels dataset/raw --dry-run
"""
import argparse
import json
import os
import random
import shutil
import sys
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp")
DEFAULT_CLASSES = ["行人", "机动车", "电动车"]


# ------------------------------------------------------------------ 解析
def read_voc(xml_path, class_map):
    """Pascal VOC → [(cls_id, cx, cy, w, h), ...]"""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    size = root.find("size")
    if size is None:
        raise ValueError("缺少 <size> 节点，无法归一化")
    img_w = float(size.findtext("width") or 0)
    img_h = float(size.findtext("height") or 0)
    if img_w <= 0 or img_h <= 0:
        raise ValueError("图片宽高非法")
    boxes = []
    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip()
        if name not in class_map:
            continue
        bnd = obj.find("bndbox")
        if bnd is None:
            continue
        x1 = float(bnd.findtext("xmin"))
        y1 = float(bnd.findtext("ymin"))
        x2 = float(bnd.findtext("xmax"))
        y2 = float(bnd.findtext("ymax"))
        x1, y1 = max(0.0, x1), max(0.0, y1)
        x2, y2 = min(img_w, x2), min(img_h, y2)
        bw, bh = x2 - x1, y2 - y1
        if bw <= 1 or bh <= 1:
            continue
        boxes.append((class_map[name],
                      (x1 + bw / 2.0) / img_w, (y1 + bh / 2.0) / img_h,
                      bw / img_w, bh / img_h))
    return boxes


def read_yolo(txt_path):
    """YOLO txt → [(cls_id, cx, cy, w, h), ...]，越界坐标裁剪"""
    boxes = []
    with open(txt_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 5:
                continue
            cls_id = int(float(parts[0]))
            cx, cy, bw, bh = [float(v) for v in parts[1:5]]
            cx = min(1.0, max(0.0, cx))
            cy = min(1.0, max(0.0, cy))
            bw = min(1.0, max(0.001, bw))
            bh = min(1.0, max(0.001, bh))
            boxes.append((cls_id, cx, cy, bw, bh))
    return boxes


def label_path_for(img_path, labels_dir, fmt):
    stem = os.path.splitext(os.path.basename(img_path))[0]
    ext = ".xml" if fmt == "voc" else ".txt"
    return os.path.join(labels_dir, stem + ext)


# ------------------------------------------------------------------ 主流程
def main():
    ap = argparse.ArgumentParser(description="把 VOC / YOLO 标注整理成 YOLOv8 数据集")
    ap.add_argument("--images", required=True, help="图片目录")
    ap.add_argument("--labels", required=True, help="标注目录（xml 或 txt）")
    ap.add_argument("--format", default="voc", choices=["voc", "yolo"])
    ap.add_argument("--out", default=os.path.join(BASE, "dataset"))
    ap.add_argument("--classes", default=",".join(DEFAULT_CLASSES),
                    help="类别名，顺序即类别 id，用英文逗号分隔")
    ap.add_argument("--val", type=float, default=0.1, help="验证集比例")
    ap.add_argument("--test", type=float, default=0.1, help="测试集比例")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--move", action="store_true", help="移动文件而不是复制（省空间）")
    ap.add_argument("--dry-run", action="store_true", help="只检查不写文件")
    args = ap.parse_args()

    classes = [c.strip() for c in args.classes.split(",") if c.strip()]
    class_map = dict((name, i) for i, name in enumerate(classes))
    print("类别：%s" % "  ".join("%d=%s" % (i, n) for i, n in enumerate(classes)))

    if not os.path.isdir(args.images):
        print("图片目录不存在：%s" % args.images)
        return 2
    if not os.path.isdir(args.labels):
        print("标注目录不存在：%s" % args.labels)
        return 2

    imgs = [f for f in sorted(os.listdir(args.images))
            if f.lower().endswith(IMG_EXTS)]
    print("发现图片 %d 张，开始配对标注…" % len(imgs))

    samples = []          # [(img_path, [boxes])]
    missing_label = []
    empty_label = []
    bad_label = []
    for f in imgs:
        img_path = os.path.join(args.images, f)
        lbl = label_path_for(img_path, args.labels, args.format)
        if not os.path.isfile(lbl):
            missing_label.append(f)
            continue
        try:
            boxes = read_voc(lbl, class_map) if args.format == "voc" else read_yolo(lbl)
        except Exception as exc:
            bad_label.append((f, str(exc)))
            continue
        if not boxes:
            empty_label.append(f)
            continue
        samples.append((img_path, boxes))

    # ------------------------------ 统计
    per_class = [0] * len(classes)
    for _p, boxes in samples:
        for b in boxes:
            if 0 <= b[0] < len(per_class):
                per_class[b[0]] += 1
    total_boxes = sum(per_class)
    print("\n有效样本 %d 张 / 目标 %d 个" % (len(samples), total_boxes))
    for i, name in enumerate(classes):
        print("   %-6s %5d 个" % (name, per_class[i]))
    if total_boxes == 0:
        print("\n没有任何有效标注，请检查 --format 是否与标注文件一致。")
        return 3
    print("\n缺标注：%d 张　空标注：%d 张　标注损坏：%d 张"
          % (len(missing_label), len(empty_label), len(bad_label)))
    for f in missing_label[:5]:
        print("   [无标注] %s" % f)
    for f, err in bad_label[:5]:
        print("   [解析失败] %s → %s" % (f, err))

    # ------------------------------ 划分
    rnd = random.Random(args.seed)
    rnd.shuffle(samples)
    n = len(samples)
    n_test = int(round(n * args.test))
    n_val = int(round(n * args.val))
    n_train = n - n_val - n_test
    parts = {"train": samples[:n_train],
             "val": samples[n_train:n_train + n_val],
             "test": samples[n_train + n_val:]}
    print("\n划分结果：train %d ／ val %d ／ test %d（seed=%d）"
          % (n_train, n_val, n_test, args.seed))

    stats = {
        "classes": classes,
        "per_class": dict((classes[i], per_class[i]) for i in range(len(classes))),
        "images": dict((k, len(v)) for k, v in parts.items()),
        "boxes_total": total_boxes,
        "missing_label": len(missing_label),
        "empty_label": len(empty_label),
        "bad_label": len(bad_label),
        "split": {"val": args.val, "test": args.test, "seed": args.seed},
    }

    if args.dry_run:
        print("\n[dry-run] 未写入任何文件。")
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    # ------------------------------ 落盘
    for split in ("train", "val", "test"):
        for sub in ("images", "labels"):
            d = os.path.join(args.out, sub, split)
            if os.path.isdir(d):
                shutil.rmtree(d)
            os.makedirs(d)

    for split, items in parts.items():
        for img_path, boxes in items:
            stem = os.path.splitext(os.path.basename(img_path))[0]
            ext = os.path.splitext(img_path)[1].lower()
            dst_img = os.path.join(args.out, "images", split, stem + ext)
            dst_lbl = os.path.join(args.out, "labels", split, stem + ".txt")
            if args.move:
                shutil.move(img_path, dst_img)
            else:
                shutil.copy2(img_path, dst_img)
            with open(dst_lbl, "w", encoding="utf-8") as f:
                for b in boxes:
                    f.write("%d %.6f %.6f %.6f %.6f\n" % b)

    yaml_path = os.path.join(args.out, "data.yaml")
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write("# 由 tools/prepare_dataset.py 自动生成\n")
        f.write("path: %s\n" % os.path.abspath(args.out).replace("\\", "/"))
        f.write("train: images/train\nval: images/val\ntest: images/test\n")
        f.write("\nnc: %d\nnames:\n" % len(classes))
        for i, name in enumerate(classes):
            f.write("  %d: %s\n" % (i, name))

    with open(os.path.join(args.out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print("\n已生成：")
    print("   %s" % yaml_path)
    print("   %s/stats.json" % args.out)
    print("   %s/images|labels/{train,val,test}" % args.out)
    print("\n下一步：python tools/train.py --data %s --epochs 50" % yaml_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
