"""D12 坏包 / D15 画面解码错误 / D16 音频解码错误。

三者分开：坏包只需读包头（快速档），解码错误要完整解码一遍（画面档 / 快速档的音频部分）。
"""

from __future__ import annotations

from videoqc.core.constants import CORRUPT_RATIO_HIGH
from videoqc.core.context import FileContext
from videoqc.core.model import Issue, fmt_tc

_VIDEO_ERROR_HIGH = 50  # 视频解码错误超过这个数量视为持续花屏


def check_d12(ctx: FileContext) -> list[Issue]:
    """坏包：只看包级 C 位，不解码。"""
    return _corrupt(ctx)


def check_d15(ctx: FileContext) -> list[Issue]:
    """画面解码错误（花屏/码流损坏）。"""
    ev = ctx.decode
    if ev is None or not ev.video_errors:
        return []
    sev = "high" if ev.video_errors > _VIDEO_ERROR_HIGH else "medium"
    times = ev.video_error_times
    return [
        Issue(
            "decode_errors",
            sev,
            f"视频解码错误 {ev.video_errors} 处（疑似花屏/码流损坏）{_span(times)}",
            detail=" | ".join(ev.errors[:3]),
            start=min(times) if times else None,
            end=max(times) if times else None,
            evidence={
                "decode_errors": ev.video_errors,
                "corrupt_flags": ctx.packets.corrupt_flags if ctx.packets else 0,
                "first_sec": _round(min(times) if times else None),
                "last_sec": _round(max(times) if times else None),
            },
        )
    ]


def check_d16(ctx: FileContext) -> list[Issue]:
    """音频解码错误（爆音/丢帧）。"""
    ev = ctx.decode
    if ev is None or not ev.audio_errors:
        return []
    times = ev.audio_error_times
    return [
        Issue(
            "audio_decode_errors",
            "medium",
            f"音频解码错误 {ev.audio_errors} 处（爆音/丢帧）{_span(times)}",
            detail=" | ".join(ev.errors[:3]),
            start=min(times) if times else None,
            end=max(times) if times else None,
            evidence={
                "audio_decode_errors": ev.audio_errors,
                "first_sec": _round(min(times) if times else None),
                "last_sec": _round(max(times) if times else None),
            },
        )
    ]


def _corrupt(ctx: FileContext) -> list[Issue]:
    packets = ctx.packets
    corrupt = packets.corrupt_flags if packets else 0
    if not corrupt:
        return []
    total = len(packets.pts) if packets else 0
    ratio = corrupt / total if total else 1.0
    # 单个 C 位在 mpegts/无线回传里很常见，不能一个包就把整片判成 failed
    severe = corrupt >= 4 or ratio > CORRUPT_RATIO_HIGH
    times = packets.corrupt_pts if packets else []
    first = times[0] if times else None
    last = packets.corrupt_last_ts if packets else None
    return [
        Issue(
            "corrupt_packet",
            "high" if severe else "medium",
            f"视频包标记损坏 {corrupt}/{total}（{ratio:.3%}）{_where(first, last)}",
            detail="包级 C 位，常见于传输丢包；少量时画面未必可见",
            start=first,
            end=last if first is not None else None,
            evidence={
                "corrupt_flags": corrupt,
                "packets": total,
                "ratio": round(ratio, 5),
                "first_sec": _round(first),
                "last_sec": _round(last),
                "busiest_sec": _busiest(times) if times else None,
            },
        )
    ]


def _where(first: float | None, last: float | None) -> str:
    """标题里的位置尾巴：首处必给，末处只在真的跳得远时给。"""
    if first is None:
        return ""
    tail = f"，首处 {fmt_tc(first)}"
    return tail + (f"，末处 {fmt_tc(last)}" if last is not None and last > first else "")


def _busiest(times: list[float], window: float = 5.0) -> float | None:
    """坏包最密集的 5s 窗口起点（times 已排序）：跳过去看得最快。"""
    best_n, best_at, lo = 0, None, 0
    for hi, t in enumerate(times):
        while t - times[lo] > window:
            lo += 1
        if hi - lo + 1 > best_n:
            best_n, best_at = hi - lo + 1, times[lo]
    return round(best_at, 3) if best_at is not None else None


def _span(times: list[float]) -> str:
    """错误行的时间估计（ffmpeg 报错不带时间戳，按最近一个采样点估，误差 ≤ 采样间隔）。"""
    return f"，首处 {fmt_tc(min(times))}" if times else ""


def _round(t: float | None) -> float | None:
    return round(t, 3) if t is not None else None
