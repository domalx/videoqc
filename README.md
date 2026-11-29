# videoqc · 录像质量检测工具

批量检查录像（H.264/MP4），把跳秒、卡顿、黑场、静音、坏包、截断、偏色定位到秒，输出 Markdown/JSON 报告。

- 免安装：解压即用，自带 Python 运行时与 ffmpeg，不装 VC 运行库
- 两种用法：桌面 GUI（列表 + 播放器 + 问题面板）/ `--headless` 命令行
- 面向场景：安防/直播/会议录像的交付前自检

## 快速开始

解压 `videoqc-0.5.2-win64.zip` 到任意目录（路径可含中文和空格），双击 `videoqc.exe`：

1. 「选择目录…」→ 勾「快速」/「画面」→「开始检测」（右侧显示预计耗时）
2. 点问题行，右侧播放器跳到该时间点（`F3` 逐个跳）
3. 「导出报告」生成 `.md` + 同名 `.json`

命令行：

```bat
videoqc.exe --headless D:\录像 --fast              :: 只读包头 + 解音轨，秒级
videoqc.exe --headless D:\录像 -o report.md        :: 全量：解码画面与音量
videoqc.exe --headless D:\录像 --min-severity high :: 只列 high 级问题
videoqc.exe --headless --version
```

退出码：`0` 全部通过 · `1` 有未通过（警告也算）· `2` 运行错误（参数/ffmpeg 缺失/目录不可读）。

## 检测项

| ID | 检测项 | 档位 | 说明 |
|----|--------|:--:|------|
| D01 | 文件完整性 | 快速 | 能不能探测、有没有视频流、扩展名与容器是否一致 |
| D02 | 音视频对齐 | 快速 | 两轨时长差、起点偏移超过 `av_offset_sec` |
| D03 | 跳秒 | 快速 | PTS 空洞（录制卡顿丢帧；阈值随帧间隔抖动自适应） |
| D04 | 时间戳异常 | 快速 | DTS 回退、重复 PTS、帧率不符、疑似 VFR |
| D05 | 画面冻结 | 画面 | `freezedetect`；同期也静音时只记 info（暂停/加载画面） |
| D06 | 静音段 | 快速 | `silencedetect`，≥`silence_min_sec`（只解音轨，不解画面） |
| D07 | 音量异常 | 快速 | 整体偏小、整片无声（需 ≥80% 时长判为静音）、削波（按真峰） |
| D08 | 无音轨 | 快速 | 容器里没有音频流（`require_audio=false` 时不报） |
| D09 | 黑场 | 画面 | `blackdetect`，全片黑场会单独提示 |
| D10 | 偏色 | 画面 | 抽样帧的颜色偏移 |
| D11 | 曝光/纯色 | 画面 | 过暗、过曝、纯色无纹理、纯色屏（绿屏/蓝屏） |
| D12 | 坏包 | 快速 | 包标志为 `C`（Corrupt）的比例与计数 |
| D13 | 素材口径提示 | 始终 | HDR、旋转元数据、非方形像素、色彩未标注、低采样率/多声道（不算缺陷） |
| D14 | 录制中断截断 | 快速 | 视频末帧比视频流时长早 `truncation_gap_sec`（音轨比视频长不算） |
| D15 | 画面解码异常 | 画面 | 逐帧解码时视频报错数超过阈值（花屏/马赛克） |
| D16 | 音频解码异常 | 快速 | 解音轨时的音频报错数（多为编码器写坏的坏帧） |
| D17 | 音频断点 | 快速 | 音频包时间轴上的空档 > 0.5s（掉音）；剪辑切点与尾部收尾自动排除 |

耗时：**快速**只读包头 + 解音轨，几百 GB 的库也是分钟级；**画面**要逐帧解码，735s/720p 实测 8s（只解参考帧），长片按比例，4K/HEVC 更慢。两档可任意组合。

## 配置

`config.json` 与 `videoqc.exe` 同级，缺失或某项非法时用默认值并在 stderr 提示，不会自动改写文件。常用项：

| 键 | 默认 | 含义 |
|----|------|------|
| `extensions` | 12 种常见后缀 | 扫哪些文件 |
| `jobs` | 2 | 并发分析数（GUI 播放时自动降 1） |
| `freeze_min_sec` / `black_min_sec` / `silence_min_sec` | 2.0 / 0.5 / 3.0 | 判缺陷的最短持续时长 |
| `silence_db` | -50 | 静音阈值 |
| `av_offset_sec` / `truncation_gap_sec` | 0.5 / 2.0 | 音画对齐容差 / 判截断的尾部空洞 |
| `color_cast_threshold` | 25 | 偏色阈值（0–255 色偏量） |
| `require_audio` | true | false = 没有音轨也不算缺陷 |
| `skip_nonref` | true | 画面档只解参考帧（快 1.45×；坏包文件自动改回逐帧全解） |
| `report_dir` | `reports` | 报告默认目录（相对程序根） |

完整键表与取值范围见 [`docs/SPEC.md`](docs/SPEC.md) §3。

## 开发

Windows x64 + Python 3.13（PyInstaller 不支持交叉编译）：

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

把 `ffmpeg.exe`、`ffprobe.exe` 放进 `bin/`（[gyan.dev essentials](https://www.gyan.dev/ffmpeg/builds/) 解压后取 `bin\` 下这两个）。共 211MB，超 GitHub 单文件上限，所以不入库——刚 clone 下来 `bin/` 一定是空的。版本不固定，9.x essentials 都能过测试。

```bat
.venv\Scripts\python tests\make_fixtures.py    :: 生成测试素材（约 30s）
.venv\Scripts\python -m ruff check .           :: 门禁一
.venv\Scripts\python -m mypy videoqc           :: 门禁二
.venv\Scripts\python -m pytest -q              :: 门禁三，期望 164 passed
```

`tests/data/*.mp4` 是生成物不入库；`tests/data/*.log` 是 ffmpeg stderr 金样，必须入库。缺 `bin/` 或夹具时测试直接失败，不是跳过。

出包：`.venv\Scripts\python packaging\build_portable.py`（PyInstaller + 自检 + sha256），版本号三处一致：`videoqc/version.py`、`pyproject.toml`、`packaging/version_info.txt`。

## 目录

```
videoqc/         程序包（ui → app → core → media 四层）
docs/            DESIGN.md（为什么这么做）、SPEC.md（具体怎么做）、CHANGELOG.md（各版本改了什么）
AGENTS.md        硬规则：门禁命令、版本与改动记录约定、别做的事
packaging/       打包脚本、spec、许可证
tests/           单元测试与夹具生成脚本
bin/             ffmpeg/ffprobe（不入库）
dist/            打包产物（不入库）
```

## 已知限制

- 逐帧步进吸附关键帧，落点可能差 0–2s（GOP 决定）
- VFR / 慢动作素材的 PTS 空洞可能被报为跳秒，报告里同时给 `vfr_suspected` 提示
- 画面档只解参考帧（`skip_nonref`），B 帧内的花屏可能漏；全量档见到坏包标志自动改回逐帧全解
- 单次建议 ≤20 个文件（目录是递归枚举的，指一个大目录会把子目录一并捞进来）
- 分析结果不缓存，重开程序要重新扫

## 许可

videoqc 以 **GPL-3.0-only** 发布，全文见 [`LICENSE`](LICENSE)。分发修改版或二进制时请同步提供对应源码。

随包分发的第三方组件：FFmpeg（GPLv3，静态构建、独立进程调用）、Qt/PySide6（LGPLv3，动态链接）、Python（PSF）。全文见包内 `licenses/`，归属与版本见 `licenses/THIRD-PARTY.md`。
