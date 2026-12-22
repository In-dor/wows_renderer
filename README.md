<div align="center">

# NoneBot Plugin WoWs Minimap Renderer

_✨ 战舰世界小地图回放渲染插件 ✨_

<p align="center">
  <a href="https://github.com/nonebot/nonebot2">
    <img src="https://img.shields.io/badge/nonebot-v2-red.svg" alt="nonebot">
  </a>
  <a href="https://python.org">
    <img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="python">
  </a>
</p>

</div>

本插件用于接收群聊中的 `.wowsreplay` 回放文件，并调用 `minimap_renderer` 引擎将其渲染为 **2.4K 超高清战报全景长图**与**战局小地图动态视频**。支持 **Docker 远程渲染** 和 **本地直接渲染** 两种模式。

## 📖 功能特点

- **自动识别**: 监听群聊消息，自动捕获 `.wowsreplay` 后缀文件。
- **📊 2.4K 战报全景长图**: 收到回放后秒级（~5秒）生成并发送官方结算风格 2.4K 超高清战报长图，适配 `minimap-renderer v1.0.0` 升级特性：包含双列基础/裸经验、协助点亮与潜在伤害、防空击落、击沉、伤害占比条、主炮明细（含主炮击穿统计 ID 修复）、Hero 核心指标卡、车队分队标识、**760×760 战术航迹小地图**、**双层血量/比分/DPM 时间轴**（含关键事件与传奇舰长天赋标记）、含无线电快捷指令的**双行局内通讯记录**，以及行动模式五星结算与目标清单（多波次自适应排版）。
- **🎬 小地图对局回放视频**: 采用上游 **原生 16:9（默认 `1920x1080`）** 宽屏 `LayoutMetrics` 布局并兼容 **`1.55–2.40`** 宽高比（`1920x1200` / `1360x850` 等 8:5 分辨率继续可用）；渲染全局小地图动态轨迹与战术 HUD（顶栏存活舰种阵列、三段半透明战术卡片、5×8 勋带网格、描边防重叠水平舰名与可回复血量槽、淡出航迹、实时隐蔽/射程/RPF 圈、潜艇深度条/声呐 ping/漏油及风暴/飞艇/军备竞赛增益/导弹/雷区等机制层、虚线环烟幕、AP/SAP 弹道与声导鱼雷光环、无线电 `[CMD]` 与消耗品打断识别）。编码管线支持已编译 FFmpeg 编码器列表缓存、探测失败诊断、CPU AV1 优先 `libsvtav1`、硬件加速（QSV / VAAPI / NVENC / AMF）与多倍速平滑补帧（Windows 下自动跳过 VAAPI）。
- **🎮 版本兼容与架构升级**: 已适配上游 **`minimap-renderer v1.0.0` (`6f5f9aeb06`)**（支持 WoWS **`0.11.6–15.11.0`** 回放，已恢复 10 张在 14.6 中移除的历史活动地图，Python **`3.10+`**，Pillow `9.2–12.x` 兼容）。58 个历史版本的协议收敛为声明式 `ProtocolProfile` + 去重 `defs_store` + S3 压缩 JSON delta 与 `importlib.resources.files()` 资源加载（仓库资源对象数从 `12056` 精简约半数）；内置 **`zh / en / ja / ko`** 四语离线 i18n 词表与字体（无需 `global.mo`）；移除 `hanzidentifier` 与 `langdetect` 依赖；并结合 LRU 图层缓存与 LIFO RGB 帧缓冲池复用提升解析与渲染稳定性及效率。
- **透传范围说明**: 当前插件配置透传 `fps`、`speed`、`resolution`、`quality`、`interpolation`、`codec`、`encoder` 参数（`no_report` 固定为 `"true"`，无 `RENDER_NO_REPORT` 环境变量）；Docker HTTP API（`POST /render`）额外接受 `no_report` 表单参数并默认追加 `--no-builds`；上游 `v1.0.0` 新增的 `--compact-ops`（行动波次折叠）、`--lang`、`--anon` / `--anon-keep-self`（隐私脱敏）、`--start` / `--end`（片段截取）、`--slowmo-kills`、`--timeline`、`--trail-seconds`、`--hide-*`、`--no-chat`、`--no-quick-cmd`、`--team-tracers`、`--enable-b-mechanics`、`--aspect`、`--no-hud` 及 `--replay-red` 双视角/批量渲染等目前为**上游 CLI 原生能力**，尚未通过本插件配置或 HTTP API 暴露。
- **双模式部署**:
  - 🐳 **Docker 模式 (推荐)**: 渲染服务独立运行，环境隔离，提供 `/render` 与 `/report` API，不阻塞 Bot 进程，更新方便。
  - 💻 **本地模式**: 直接调用本地 Python 环境，适合简单部署或调试。
- **自动清理**: 渲染与战报生成完成后自动清理所有临时文件，节省磁盘空间。
- **灵活配置**: 支持自定义是否仅出战报、是否渲染视频、超时时间、分辨率及视频参数。

## 💿 安装

### 1. 放置插件文件

本插件暂未发布到 PyPI，请使用以下方式手动安装：

1.  下载本仓库的 `wows_renderer` 文件夹。
2.  将其放入你的 NoneBot 项目的 `src/plugins` 目录中（或者任何你配置的插件目录）。

结构示例：

```text
你的Bot项目/
├── .env
├── bot.py
├── src/
│   └── plugins/
│       └── wows_renderer/  <-- 放置在这里
│           ├── __init__.py
│           ├── config.py
│           └── ...
```

### 2. 加载插件

先在 NoneBot 环境中安装插件依赖：

```bash
pip install -r requirements.txt
```

只要将插件文件夹放入了 NoneBot 能够自动加载的目录（通常是 `src/plugins`），插件就会自动加载，无需手动修改 `bot.py`。

> 注意：如果你的 Bot 配置了其他插件目录，请确保 `wows_renderer` 放在正确的位置。

## ⚙️ 配置指南

在 NoneBot2 项目的 `.env` 文件中添加以下配置。根据你选择的部署模式，配置会有所不同。

### 全局配置 (通用)

| 配置项                    | 类型 | 默认值                   | 说明                                           |
| :------------------------ | :--- | :----------------------- | :--------------------------------------------- |
| `RENDER_TIMEOUT`          | int  | 600                      | 渲染超时时间(秒)，建议设大一点以防长局渲染失败 |
| `RENDER_FPS`              | int  | 60                       | 输出视频帧率                                   |
| `RENDER_SPEED`            | float| 15                       | 延时播放倍速                                   |
| `RENDER_RESOLUTION`       | str  | 1920x1080                | 输出分辨率，正偶数宽高且宽高比需在 1.55–2.40 之间（如 1920x1080、1920x1200、1360x850） |
| `RENDER_QUALITY`          | int  | 8                        | 编码质量，范围 1-10                            |
| `RENDER_INTERPOLATION`    | str  | native                   | 插值模式：native/blend/motion/duplicate        |
| `RENDER_CODEC`            | str  | h264                     | 视频编码格式：h264/h265/av1                    |
| `RENDER_ENCODER`          | str  | auto                     | 编码后端：auto/cpu/nvenc/qsv/vaapi/amf         |
| `ENABLE_BATTLE_REPORT`    | bool | true                     | 是否生成并发送 2.4K 战报全景长图               |
| `ENABLE_VIDEO_RENDER`     | bool | true                     | 是否渲染战局小地图动态视频                     |
| `RENDER_REPORT_ONLY`      | bool | false                    | 是否仅生成战报长图 (跳过视频渲染)              |
| `WOWS_RENDER_TEMP_PATH`   | Path | cache/wows_render/temp   | 下载回放文件的临时目录                         |
| `WOWS_RENDER_OUTPUT_PATH` | Path | cache/wows_render/output | 输出视频的存储目录                             |
| `MAX_CONCURRENT_RENDERS`  | int  | 0                        | Bot 端最大并发渲染数，0 表示不限制              |
| `MAX_REPLAY_SIZE_MB`      | int  | 100                      | 最大回放文件大小                               |
| `MAX_VIDEO_SIZE_MB`       | int  | 300                      | 最大渲染结果及发送视频大小                     |
| `MAX_REPORT_SIZE_MB`      | int  | 30                       | 最大战报长图大小限制                           |
| `ENABLE_CLEANUP`          | bool | true                     | 是否在处理结束后清理临时文件                   |

---

### 🐳 部署模式 A：Docker 服务 (推荐)

此模式下，渲染器作为一个独立的 HTTP 服务运行。Bot 通过 API 调用渲染服务。

**1. 启动渲染服务**

在插件目录的 `docker/` 下提供了 `docker-compose.yml`。
你可以将 `docker` 目录复制到服务器任意位置，然后运行：

```bash
cd docker
docker compose up -d
```

服务默认仅监听宿主机 `127.0.0.1:8089`，不会直接暴露到公网。跨主机部署时应通过带 TLS、请求体限制和限流的反向代理访问。

建议在 `docker/.env` 中设置访问令牌：

```dotenv
RENDERER_API_TOKEN="请替换为足够长的随机字符串"
```

**2. 插件配置 (.env)**

```dotenv
# 远程渲染 API 地址
# 注意：如果 Bot 也在 Docker 中，请使用宿主机 IP 或容器名 (如 http://wows-renderer-service:8000)
RENDERER_API_ENDPOINT="http://127.0.0.1:8089"
# 必须与 Docker 服务的 RENDERER_API_TOKEN 一致；服务未设置令牌时可省略
RENDERER_API_TOKEN="请替换为足够长的随机字符串"

# 可选：覆盖上游渲染器默认参数
RENDER_FPS=60
RENDER_SPEED=15
RENDER_RESOLUTION="1920x1080"
RENDER_QUALITY=8
RENDER_INTERPOLATION="native"
RENDER_CODEC="h264"
RENDER_ENCODER="auto"
```

`native` 模式要求 `RENDER_FPS` 不低于 `RENDER_SPEED`。默认使用原生 16:9 `1920x1080`，同时继续兼容 `1920x1200` / `1360x850`（8:5）及其他宽高比在 `1.55–2.40` 范围内的正偶数分辨率；更快、更小的输出可使用 `30 FPS / 15x / 1360x850 / quality 7 / native`（或 16:9 下的 `1280x720`）。

`RENDER_ENCODER=auto` 会实测 NVENC、QSV、VAAPI 和 AMF，并在硬件或驱动不可用时回退到 CPU。显式选择硬件后端时，初始化失败会直接终止渲染。`h264` 兼容性最好，`h265` 和 `av1` 通常有更高压缩率，但播放环境支持度较低。

本仓库 Docker 配置默认映射 Intel 核显的 `/dev/dri/renderD128`，并通过 `RENDER_GROUP_ID` 授予非 root 服务用户访问权限。部署前运行 `getent group render | cut -d: -f3` 获取宿主机 render 组 GID；如果不是 `105`，在 `docker/.env` 中设置对应值。设备路径不同时还需设置 `VAAPI_DEVICE`。镜像固定使用 Debian 12，以保留 Coffee Lake 核显所需的 Intel Media SDK 兼容运行时。

Intel UHD P630 硬件支持 H.264/H.265 编码，但不支持 AV1 硬件编码。本镜像安装完整的 Intel 媒体驱动，H.264/H.265 VAAPI 均已在当前 E-2176M NAS 实测可用。建议保留 `RENDER_ENCODER=auto`：QSV 初始化失败后会继续测试 VAAPI，均不可用时才回退 CPU。也可以显式设置 `RENDER_ENCODER=vaapi`，但后端不可用时渲染会直接失败。

**3. HTTP API 端点说明**

Docker 镜像封装了以下 FastAPI 端点：

- `GET /`：健康检查接口，返回 `{"status": "ok", "service": "wows-minimap-renderer"}`。
- `POST /report`：战报长图生成接口。
  - 参数：`replay`（Form-Data，上传 `.wowsreplay` 二进制回放文件）。
  - 返回：2.4K 战报全景 PNG 图片文件（Content-Type: `image/png`）。
  - 特性：独立轻量调用，约 5 秒内极速生成，不耗费视频渲染时间。
- `POST /render`：小地图视频渲染接口。
  - 参数：`replay` 以及可选的渲染参数（`fps`, `speed`, `resolution`, `quality`, `interpolation`, `codec`, `encoder`, `no_report`）；其中 `resolution` 默认 `1920x1080`（接受 `1.55–2.40` 宽高比的正偶数分辨率）。
  - 返回：小地图对局回放 MP4 视频文件（Content-Type: `video/mp4`）。
  - 特性：`no_report` 默认为 `true`，避免视频渲染完成后重复生成战报；服务端同时自动向上游追加 `--no-builds`，避免生成无用的 `*-builds.json` 文件或触发 ShipBuilder 警告。

---

### 💻 部署模式 B：本地渲染

此模式下，Bot 直接调用本地安装的 `minimap_renderer`（要求 Python **3.10+**）。需要确保本地环境已安装 FFmpeg 和相关依赖。

**1. 环境准备**

确保本地 Python 版本为 **3.10+** 且系统已安装 `ffmpeg`。然后安装渲染器核心库（`minimap-renderer v1.0.0` 已移除 `hanzidentifier` 与 `langdetect` 依赖）：

```bash
# 确保 pip 升级到最新
pip install --upgrade pip
# 安装当前维护的渲染器
pip install --upgrade --force-reinstall git+https://github.com/In-dor/minimap_renderer.git
```

**2. 插件配置 (.env)**

```dotenv
# 渲染器项目路径 (通常设为 nonebot 运行目录或任意存在的目录即可，用作工作目录)
RENDERER_PROJECT_PATH="/path/to/your/bot/run/dir"

# (可选) 指定 Python 解释器路径
# 如果不指定，默认会尝试在 RENDERER_PROJECT_PATH/venv 下寻找，否则使用当前 Python 解释器
# RENDERER_PYTHON_PATH="/path/to/venv/bin/python"

# 渲染参数与 Docker 模式相同，插件会转换为上游 CLI 参数
RENDER_FPS=60
RENDER_SPEED=15
RENDER_RESOLUTION="1920x1080"
RENDER_QUALITY=8
RENDER_INTERPOLATION="native"
RENDER_CODEC="h264"
RENDER_ENCODER="auto"
```

## 🚀 使用方法

1.  将机器人拉入群聊。
2.  发送 `.wowsreplay` 结尾的战舰世界回放文件。
3.  机器人回复收到回放并开始下载。
4.  约 5 秒内，机器人会率先发出 **2.4K 战报全景长图**。
5.  对局小地图视频渲染完成后，机器人紧接着发送 **MP4 动态轨迹视频**。

若仅需生成战报长图而无需渲染视频，可在配置中开启 `RENDER_REPORT_ONLY=true`。

渲染期间，终端会实时显示上游渲染器的百分比、已完成/总迭代数、耗时、预计剩余时间和 `it/s`。Docker 模式可使用 `docker compose logs -f` 查看；本地模式直接显示在 Bot 终端。`it/s` 表示渲染循环速度，不是输出视频的播放帧率。

## ❓ 常见问题 (FAQ)

**Q: Docker 模式下 Bot 提示 "Connection refused"?**
A: 请检查 `.env` 中的 `RENDERER_API_ENDPOINT`。

- 如果 Bot 在宿主机运行，渲染器在 Docker，使用 `http://localhost:8089`。
- 如果 Bot 也在 Docker 容器中，不能用 localhost，请使用 `http://宿主机IP:8089` 或者确保它们在同一个 Docker Network 下使用容器名通信。

**Q: 渲染失败，日志显示 "No such file or directory: 'ffmpeg'"?**
A: 本地模式需要手动安装 FFmpeg 并添加到系统环境变量 PATH 中。Docker 模式镜像内已预装 FFmpeg。

**Q: 渲染速度很慢？**
A: 渲染过程是计算密集型的。

- Docker 模式：检查宿主机 CPU 和内存负载。
- 确保分配了足够的内存，处理长录像可能需要较多内存。

**Q: 如何更新渲染器？**

- **Docker 模式**:
  ```bash
  cd docker
  # 构建时会自动检测并安装 minimap_renderer 默认分支的最新提交
  docker build -t wows-renderer-service:latest .
  docker compose up -d
  ```
- **本地模式**:
  ```bash
  pip install --upgrade --force-reinstall git+https://github.com/In-dor/minimap_renderer.git
  ```

## 📝 许可证

MIT
