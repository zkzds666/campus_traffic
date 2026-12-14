# 校园交通智能感知与预警系统

> 基于 YOLOv8 的校园交通智能感知与预警系统 · 本科毕业设计作品
> 福州外语外贸学院 · 智能工程学院 · 人工智能（专升本） · 郑凯 · 指导教师：张宏展 教授

用一套桌面程序完成「**看得懂 → 判得准 → 说得出 → 用得上**」的完整闭环：

```
摄像头/视频/图片
      │  OpenCV 读取
      ▼
┌─────────────────────────────────────────────┐
│ 感知层  YOLOv8n 目标检测  车辆 / 行人 / 电动车 │
├─────────────────────────────────────────────┤
│ 决策层  规则引擎  越界 / 聚集 / 拥堵 / 逆行    │
├─────────────────────────────────────────────┤
│ 交互层  扣子大模型播报与问答 + PyQt5 桌面界面   │
└─────────────────────────────────────────────┘
```

---

## 一、快速开始

### 方式 A：双击桌面图标（推荐）

桌面上已创建快捷方式 **「校园交通感知」**，图标就是系统标识（黑色圆角块 + 取景框）。
双击直接启动，没有黑框（用 `pythonw.exe` 运行 `run.py`）。

> 快捷方式坏了就删掉，重新生成：
> ```powershell
> # 图标
> E:\anaconda3\envs\lstm_env\python.exe tools\make_icon.py
> # 快捷方式（把目标改成你的路径即可）
> ```
> 图标文件在 `assets/app.ico`，窗口标题栏与任务栏也会用它。

### 方式 B：双击 `启动.bat`

脚本会自动挑一个装好 PyQt5 的 Python，本机选中的是
`E:\anaconda3\envs\lstm_env\python.exe`。**启动没反应时用它**——它会显示报错信息。

### 方式 C：命令行

```bash
cd campus_traffic
E:\anaconda3\envs\lstm_env\python.exe run.py
```

### 本机环境现状（已装好，可直接用真实模型）

| 组件 | 版本 | 位置 |
| --- | --- | --- |
| Python | 3.9.23 | `E:\anaconda3\envs\lstm_env` |
| PyTorch | 2.8.0+cpu | 同上（CPU 版，无需显卡） |
| Ultralytics | 8.4.234 | 同上 |
| PyQt5 | 5.15.11 | 同上 |
| OpenCV | 5.1.0 | 同上 |
| 权重 | `models/yolov8n.pt`（6.5 MB，COCO 官方） | 项目内 |

> 另一个环境 `E:\anaconda3`（Python 3.7）也能跑界面，但 **装不了 ultralytics**（要求 ≥3.8），
> 所以真实模型走 `lstm_env`。两个环境界面完全一样，没装 ultralytics 时自动退回仿真模式。

### 演示账号

| 角色 | 账号 | 密码 | 可见范围 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `admin123` | 全部 10 个页面 |
| 普通用户 | `user` | `user123` | 总览、实时监控、智能问答、告警中心 |

登录页只填账号密码，角色由账号决定；早期版本的三级角色账号
启动时会自动迁移为普通用户，不用手工改库。

> 首次运行会在 `data/` 下自动创建 `campus.db`，并写入 7 天演示数据
> （告警 72 条、逐时流量、操作日志），界面打开即有内容。

---

## 一·五、界面预览

界面沿用 **DSH（DeepSeek Harness）设计系统**的令牌：Segoe UI 字体栈、
neutral-bluish 中性色阶、细描边分层（1px `rgba(0,0,0,.06)`）、近黑主按钮、
品牌蓝 `#4176E6` 作唯一强调色。字号阶梯放大到 32 / 16 / 15 / 13 / 12px。
每页内容可滚动，窗口按屏幕自适应（最大 1440×900）。

| 登录（极简表单） | 总览看板 |
| --- | --- |
| ![登录](docs/screenshots/00_login.png) | ![总览](docs/screenshots/01_dashboard.png) |

| 实时监控（检测叠加） | 智能问答 |
| --- | --- |
| ![监控](docs/screenshots/02_monitor.png) | ![问答](docs/screenshots/03_assistant.png) |

| 告警中心 | 数据分析 |
| --- | --- |
| ![告警](docs/screenshots/04_alerts.png) | ![分析](docs/screenshots/05_analytics.png) |

| 模型管理 | 规则配置 |
| --- | --- |
| ![模型](docs/screenshots/06_model.png) | ![规则](docs/screenshots/07_rules.png) |

| 用户管理 | 操作日志 |
| --- | --- |
| ![用户](docs/screenshots/08_users.png) | ![日志](docs/screenshots/09_logs.png) |

| 系统设置 | 真实 YOLOv8 检测（图片源） |
| --- | --- |
| ![设置](docs/screenshots/10_settings.png) | ![真实检测](docs/screenshots/11_real_yolo.png) |

侧栏可折叠为纯图标条（78px），缩小窗口或专注看数据时用：

![侧栏折叠](docs/screenshots/12_sidebar_collapsed.png)

### 暗色模式

提供浅色 / 暗色两套主题，右上角的 ☾ / ☀ 图标一键切换，选择会记进数据库，下次启动自动沿用。

| 暗色 · 总览 | 暗色 · 实时监控 |
| --- | --- |
| ![暗色总览](docs/screenshots/dark/01_dashboard.png) | ![暗色监控](docs/screenshots/dark/02_monitor.png) |

| 暗色 · 登录 | 暗色 · 系统设置 |
| --- | --- |
| ![暗色登录](docs/screenshots/dark/00_login.png) | ![暗色设置](docs/screenshots/dark/10_settings.png) |

---

## 二、没有 GPU / 没有权重也能跑

系统对外只暴露一个「检测器」接口，内部有两种实现，启动时自动选择：

| 检测器 | 触发条件 | 说明 |
| --- | --- | --- |
| `YoloDetector` | 安装了 `ultralytics` 且 `models/` 或工作目录下有 `yolov8n.pt` | 真实 YOLOv8 推理，COCO 类别映射为本项目的车/人/电动车 |
| `DemoDetector` | 上述条件不满足 | 内置仿真场景，自己生成路口画面与目标轨迹，输出结构与真模型完全一致 |

因此：**答辩现场没网、没显卡、权重丢了，程序照样能完整演示**
（检测框、计数、越界/拥堵告警、大模型问答、图表统计都会动）。
装上 ultralytics 后，同一套界面直接切到真实推理，无需改任何上层代码。

---

## 二·五、真实 YOLOv8：本机已经能用了

模型和依赖都装好了，**现在就能在界面里跑真实检测**，三步：

1. 双击 `启动.bat`
2. 「系统设置 → 视频源」选 `图片文件夹`，路径填 `dataset/samples`（已放两张测试照片），
   或选 `视频文件` 指向你自己的校园视频 / `摄像头 / RTSP`（本机摄像头填 `0`）
3. 保存 → 回到「实时监控」，画面出现检测框，左下角显示 `YOLOv8 检测`

> 当前 `models/yolov8n.pt` 是 **COCO 官方权重**（80 类，代码里映射成 行人/机动车/电动车）。
> 能直接出效果，但没在你的校园数据上微调过，精度和英文类映射都还有提升空间——
> 这正是论文里「官方权重 vs 自建微调」对比实验的对照组。

### 想训练自己的模型（完整 8 步）

见 [docs/真实模型接入.md](docs/真实模型接入.md)，命令速查：

```bash
# 本机 GitHub 直连不通，权重用镜像（已提前下好，重装时用）
# https://ghfast.top/https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt

E:\anaconda3\envs\lstm_env\python.exe tools\collect_frames.py --video 校园监控.mp4 --out dataset/raw
#   用 LabelImg 标注：类别叫 行人 / 机动车 / 电动车
E:\anaconda3\envs\lstm_env\python.exe tools\prepare_dataset.py --images dataset/raw --labels dataset/raw --format voc --out dataset
E:\anaconda3\envs\lstm_env\python.exe tools\train.py --data dataset/data.yaml --epochs 50 --batch 8
E:\anaconda3\envs\lstm_env\python.exe tools\export_weights.py --ckpt runs/campus_v1/weights/best.pt
```

### 工具清单（tools/）

| 脚本 | 作用 |
| --- | --- |
| `collect_frames.py` | 从监控视频按间隔抽帧，作为标注素材 |
| `prepare_dataset.py` | VOC/YOLO 标注 → 校验 → 8:1:1 划分 → `data.yaml` + `stats.json` |
| `train.py` | YOLOv8 微调，输出 `weights/best.pt` 与 mAP 摘要 |
| `export_weights.py` | 权重装进 `models/` 并写 `model_info.json`（界面读取） |
| `make_test_video.py` | 生成测试视频，用于验证「视频文件」帧源 |
| `preview.py` / `selftest.py` | 离屏渲染全部页面 / 25 项功能自检 |
| `annotation_guide.md` | 标注规范（类别定义、画框规则、数量配比） |

### 两个已知限制（答辩时老师可能问）

1. **ROI 是写死的默认机位**：禁行区 / 斑马线区域按 `rules.py` 里 `ROAD_ZONE`、`CROSS_ZONE`
   的归一化坐标划定（默认对应东门路口 960×540 机位）。换机位要在那里改几行。
2. **越界 / 拥堵判定依赖画面里的“车道”位置**：换成完全不同的视角（比如俯拍操场），
   规则会误判——这也说明「规则引擎的阈值与区域需要按场景标定」，可以作为论文的不足与展望。

---

## 三、功能页面（按角色分级）

```
监控中心     总览看板 / 实时监控 / 智能问答
安全事件     告警中心 / 数据分析
模型与规则   模型管理 / 规则配置
系统管理     用户管理 / 操作日志 / 系统设置     ← 仅管理员
数据分析 / 模型管理 / 规则配置                     ← 仅管理员
```

| 页面 | 主要能力 |
| --- | --- |
| 总览看板 | 4 个关键指标、24 小时流量曲线、告警类型环形图、最新告警、运行状态 |
| 实时监控 | 16:9 视频区 + 检测框/区域叠加 + 实时计数 + 实时事件流 + 目标明细，支持暂停、抓拍 |
| 智能问答 | 结合当前画面的自然语言问答，5 个快捷问题，右侧实时态势快照 |
| 告警中心 | 类型/等级/状态/关键词四维筛选，详情面板，标记处理，导出 CSV |
| 数据分析 | 流量趋势、按天告警柱状图、路段排行、自动生成的 3 条分析结论 |
| 模型管理 | mAP、推理耗时、模型体积、类别分布、50 轮训练记录 |
| 规则配置 | 四条规则的开关与阈值，保存后**立即**作用于推理线程 |
| 用户管理 | 管理员 / 普通用户两级账号增删启停、权限矩阵 |
| 操作日志 | 全量操作审计、关键词检索、导出 |
| 系统设置 | 视频源、置信度、IoU、数据保留、扣子 API Key / Bot ID、连接测试 |

---

## 三·五、界面设计规范（论文「界面设计」小节可直接引用）

| 项目 | 取值 | 来源 |
| --- | --- | --- |
| 字体栈 | `-apple-system, 'Segoe UI', 'PingFang SC', …` | DSH design-platform |
| 页面底色 | `#F9FAFB`（neutral-bluish-50） | 同上 |
| 卡片 | `#FFFFFF` + 1px `rgba(0,0,0,.05)` 描边 + 16px 圆角 | 同上 |
| 主文字 | `#0F1115`（neutral-bluish-1000） | 同上 |
| 次要/说明 | `#61666B` / `#81858C` | 同上 |
| 主按钮 | 近黑 `#0F1115`，白字，10px 圆角 | 主操作唯一且醒目 |
| 强调色 | 品牌蓝 `#4176E6`（deepseek-500） | 只用于链接、选中、图表序列 |
| 语义色 | 绿 `#22C55E` 橙 `#F59E0B` 红 `#EF4444` 紫 `#7C3AED` | 告警等级与状态 |
| 字号阶梯 | 32 / 16 / 15 / 13 / 12 px | 页面标题 / 卡片标题 / 正文 / 次要 / 说明 |
| 控件高度 | 输入框与按钮 40px | 触控友好 |
| 圆角 | 卡片 16px，控件 10px，徽标 9px | 与 DSH 半径刻度一致 |
| 导航 | 白色侧栏（248px）+ 分组标题 + 分组分隔线 + 灰色选中块 | 两级：4 组 10 页 |
| 导航图标 | 20px 线性图标，QPainter 现绘（未选中灰 / 选中近黑） | 零图片资源 |
| 折叠态 | 78px 纯图标条，悬停显示 tooltip，`QVariantAnimation` 170ms 缓动 | 由侧栏底部按钮切换 |
| 滚动 | 每页内容区独立滚动 | 内容再多也不压缩控件 |
| 主题 | 浅色 / 暗色两套令牌，`app/config.py` 里各定义一次 | 切换只换调色板 + 样式表 |

### 主题机制

`app/config.py` 里定义了 `LIGHT` / `DARK` 两套调色板，key 完全一致；
`C` 是一个可变对象，切换主题时原地替换内容，所有 `C["x"]` 立即取到新值。

切换动作（`MainWindow.set_theme`）：

1. `theme.set_mode()` 重建 QSS 并 `app.setStyleSheet()` —— 所有标准控件瞬间换色
2. 重新生成勾选框 / 箭头图标（暗色下主色反转，勾应为深色）
3. 侧栏的标识、分隔线、折叠按钮等内联样式重新上色
4. **重建当前页面** —— 自绘图表（折线/柱状/环形）重新取色，不残留旧主题颜色

图标不依赖图片资源：侧栏 10 个导航图标、勾选框、上下箭头、折叠箭头以及应用标识
（取景框 + 识别点）都在 `app/ui/icons.py` 里用 QPainter 现绘，
因此整个项目**零外部资源文件**也能保持统一观感，且换主题色不用换图。

---

## 四、目录结构

```
campus_traffic/
├── run.py                     启动入口（登录 ↔ 主窗口切换）
├── requirements.txt
├── app/
│   ├── config.py              角色权限、导航结构、配色
│   ├── theme.py               全局 QSS 样式
│   ├── state.py               运行时状态（登录用户、服务装配）
│   ├── core/
│   │   ├── source.py          取帧层：视频文件 / 摄像头 / 图片序列 / 无信号
│   │   ├── detector.py        检测层：YOLOv8 + 仿真检测器 + 标注绘制
│   │   ├── rules.py           决策层：4 条规则 + 跟踪 + 冷却
│   │   ├── monitor.py         采集线程：取帧→检测→研判→信号
│   │   ├── llm.py             交互层：扣子大模型 + 本地模板降级
│   │   └── db.py              SQLite 持久层 + 演示数据
│   └── ui/
│       ├── widgets.py         卡片 / 折线 / 柱状 / 环形 / 视频 / 表格
│       ├── login.py           登录页
│       ├── main_window.py     两级导航主窗口
│       └── pages/             10 个功能页面
├── assets/                    应用图标 app.ico / app_256.png
├── models/                    权重目录（best.pt 优先生效）+ model_info.json
├── dataset/                   数据集（脚本生成的 images/labels/data.yaml）
├── runs/                      训练产物（best.pt、results.csv、summary.json）
├── data/                      SQLite 数据库
├── exports/                   CSV 与抓拍图输出
└── tools/                     抽帧、整理数据集、训练、导出权重、自检脚本
```

---

## 五、四类预警规则（对应论文第四章）

| 规则 | 触发条件 | 默认阈值 | 可解释输出 |
| --- | --- | --- | --- |
| R1 区域越界 | 行人进入机动车道且连续帧数达标 | 6 帧 | 目标编号 + 停留帧数 |
| R2 人员聚集 | 斑马线区域内行人数超阈值 | 8 人 | 区域人数 + 建议分流 |
| R3 道路拥堵 | 车道车辆数达标且连续 5 帧满足 | 7 辆 | 车辆数 + 拥堵指数 |
| R4 逆行告警 | 位移方向与车道方向夹角超阈值 | 120° | 目标 + 位移速度 |

同类告警有 20 秒冷却，避免刷屏；阈值全部可在「规则配置」里改，
方便在论文里做「不同阈值下的准确率 / 误报率」对比实验。

---

## 六、接大模型（可选）

「系统设置 → 大模型接口」填 Coze API Key 与 Bot ID，点「保存设置」即生效。
不填也没关系：`llm.py` 会自动降级到本地模板引擎，问答仍然有合理回答。

---

## 七、开发自检

```bash
# 1) 离屏渲染全部页面，输出到 tools/shots/（检查排版是否溢出）
python tools/preview.py

# 2) 25 项功能自检：登录权限、检测链路、告警处置、问答、规则保存、
#    真实视频源链路（用占位检测器模拟 YOLO 输出）、坏路径降级
python tools/selftest.py
```

无窗口运行，不需要显示器，适合改完代码后快速回归。
