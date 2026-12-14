@echo off
chcp 936 >nul
title 校园交通模型训练工具
cd /d "%~dp0"
set "PY=E:\anaconda3\envs\lstm_env\python.exe"
echo ============ 训练工具 ============
echo 1. 抽帧        python tools\collect_frames.py --video 你的视频.mp4 --out dataset\raw
echo 2. 整理数据集  python tools\prepare_dataset.py --images dataset\raw --labels dataset\raw --format voc --out dataset
echo 3. 训练        python tools\train.py --data dataset\data.yaml --epochs 50 --batch 8
echo 4. 导出权重    python tools\export_weights.py --ckpt runs\campus_v1\weights\best.pt
echo.
echo 当前环境是否可训练：
"%PY%" -c "import ultralytics;print('  OK, ultralytics', ultralytics.__version__)" 2>nul
if errorlevel 1 echo   [否] 该环境没有 ultralytics
echo.
echo 直接运行第 3 步（用现有数据）：按任意键继续，否则关闭窗口
pause >nul
"%PY%" tools\train.py --data dataset\data.yaml --epochs 50 --batch 8
pause
