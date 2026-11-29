"""扫描耗时预估（UI 显示用，纯函数）。

常数是实测值（docs/SPEC.md §7.6）：视频解码 25.8× 实时、音频解码 1145× 实时、
读包头受磁盘吞吐限制。快检段（探测/读包/音频解码）随 jobs 近似线性分摊，实测
jobs=1→2 提速 1.63×（tests/data 197MB+24 小片：6.6s → 4.0s），故按 0.6/并发 折算；
画面解码是 CPU 全饱和，实测并行零收益，不折算。
"""

from __future__ import annotations

from collections.abc import Iterable

from videoqc.core.constants import (
    AUDIO_DECODE_SPEED,
    PROBE_FILE_SEC,
    READ_BYTES_PER_SEC,
    VIDEO_DECODE_SPEED,
)

_PARALLEL_GAIN = 0.6  # 每个额外并发进程带来的快检段提速（实测 0.63）


def _speedup(jobs: int) -> float:
    return 1.0 + _PARALLEL_GAIN * (max(1, jobs) - 1)


def estimate_sec(
    scan_fast: bool,
    scan_video: bool,
    files: Iterable[tuple[float, float | None]],
    jobs: int = 1,
) -> float | None:
    """files = [(文件字节数, 时长秒)]；jobs 只分摊快检段（见模块说明）。

    任一时长未知返回 None（宁可不显示，也不给一个差一倍的数）。
    """
    if not scan_fast and not scan_video:
        return None
    fast_share = 0.0
    total = 0.0
    for size, duration in files:
        if duration is None:
            return None
        if scan_fast:  # 探测 + 读包头 + 音频解码
            fast_share += PROBE_FILE_SEC + size / READ_BYTES_PER_SEC + duration / AUDIO_DECODE_SPEED
        if scan_video:  # 逐帧解码（一趟拿全部画面事件与采样）
            total += duration / VIDEO_DECODE_SPEED
    return total + fast_share / _speedup(jobs)


def fmt_duration(sec: float | None) -> str:
    """1 分 04 秒 / 23 分 52 秒 / 2 时 05 分；未知或 0 显示 —。"""
    if not sec:
        return "—"
    s = round(sec)
    if s < 60:
        return f"{s} 秒"
    if s < 3600:
        return f"{s // 60} 分 {s % 60:02d} 秒"
    return f"{s // 3600} 时 {s % 3600 // 60:02d} 分"
