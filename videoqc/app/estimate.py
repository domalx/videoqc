"""扫描耗时预估（UI 显示用，纯函数）。

常数是实测值（docs/SPEC.md §7.6）：视频解码 25.8× 实时、音频解码 1145× 实时、
读包头受磁盘吞吐限制。不除以 jobs——实测并行对解码零收益，宁可给上界。
"""

from __future__ import annotations

from collections.abc import Iterable

from videoqc.core.constants import (
    AUDIO_DECODE_SPEED,
    PROBE_FILE_SEC,
    READ_BYTES_PER_SEC,
    VIDEO_DECODE_SPEED,
)


def estimate_sec(
    scan_fast: bool, scan_video: bool, files: Iterable[tuple[float, float | None]]
) -> float | None:
    """files = [(文件字节数, 时长秒)]。

    任一时长未知返回 None（宁可不显示，也不给一个差一倍的数）。
    """
    if not scan_fast and not scan_video:
        return None
    total = 0.0
    for size, duration in files:
        if duration is None:
            return None
        if scan_fast:  # 探测 + 读包头 + 音频解码
            total += PROBE_FILE_SEC + size / READ_BYTES_PER_SEC + duration / AUDIO_DECODE_SPEED
        if scan_video:  # 逐帧解码（一趟拿全部画面事件与采样）
            total += duration / VIDEO_DECODE_SPEED
    return total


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
