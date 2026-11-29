"""检测器注册表：CHECKS 是报告「检测项」附录、UI 检测项清单与执行顺序的唯一来源。

DETECTORS 带档位标记（快速 / 画面 / 常跑），由 pipeline 按 mode 单点门控（检测器内部不再各判
一次 mode/decode，只保留 decode is None 的兜底），避免两处真值源漂移。
"""

from __future__ import annotations

from collections.abc import Callable

from videoqc.core.constants import TIER_ALWAYS, TIER_FAST, TIER_VIDEO
from videoqc.core.context import FileContext
from videoqc.core.detectors.audio import check_d06, check_d07, check_d08, check_d17
from videoqc.core.detectors.colorcast import check_d10, check_d11
from videoqc.core.detectors.corruption import check_d12, check_d15, check_d16
from videoqc.core.detectors.freeze import check_d05, check_d09
from videoqc.core.detectors.integrity import check_d01, check_d02, check_d13, check_d14
from videoqc.core.detectors.timing import check_d03, check_d04
from videoqc.core.model import Issue

Check = Callable[[FileContext], list[Issue]]

# (ID, 名称, 函数, 档位)：快速档 = 封装（读包头）+ 声音（音频解码）；画面档 = 逐帧解码
CHECKS: list[tuple[str, str, Check, str]] = [
    ("D01", "文件完整性", check_d01, TIER_FAST),
    ("D02", "音视频对齐", check_d02, TIER_FAST),
    ("D03", "跳秒", check_d03, TIER_FAST),
    ("D04", "时间戳异常", check_d04, TIER_FAST),
    ("D05", "画面冻结", check_d05, TIER_VIDEO),
    ("D06", "静音段", check_d06, TIER_FAST),
    ("D07", "音量异常", check_d07, TIER_FAST),
    ("D08", "无音轨", check_d08, TIER_FAST),
    ("D09", "黑场", check_d09, TIER_VIDEO),
    ("D10", "偏色", check_d10, TIER_VIDEO),
    ("D11", "曝光/纯色", check_d11, TIER_VIDEO),
    ("D12", "坏包", check_d12, TIER_FAST),
    ("D13", "素材口径提示", check_d13, TIER_ALWAYS),
    ("D14", "录制中断截断", check_d14, TIER_FAST),
    ("D15", "画面解码异常", check_d15, TIER_VIDEO),
    ("D16", "音频解码异常", check_d16, TIER_FAST),
    ("D17", "音频断点", check_d17, TIER_FAST),
]

# (函数, 档位)
DETECTORS: list[tuple[Check, str]] = [(fn, tier) for _, _, fn, tier in CHECKS]
