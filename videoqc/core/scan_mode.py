"""扫描档位：mode 字符串 ↔ 检测组集合。

mode 取值：`"fast"`（封装 + 声音）、`"video"`（只画面）、`"full"`（两组都跑）、`"none"`（未扫）。
两组不是深度关系（画面档不含封装检查），所以一律用集合包含判断，不能比大小。
"""

from __future__ import annotations

from videoqc.core.constants import TIER_FAST, TIER_VIDEO

_GROUPS: dict[str, frozenset[str]] = {
    "fast": frozenset({TIER_FAST}),
    "video": frozenset({TIER_VIDEO}),
    "full": frozenset({TIER_FAST, TIER_VIDEO}),
    "none": frozenset(),
    "": frozenset(),
}

LABELS = {"fast": "快检", "video": "画面", "full": "全量", "none": "—", "": "—"}


def groups(mode: str | None) -> frozenset[str]:
    return _GROUPS.get(mode or "", frozenset())


def covers(done: str | None, wanted: str | None) -> bool:
    """已有结果 done 是否已覆盖 wanted（全量覆盖快速与画面，反之不成立）。"""
    return groups(done) >= groups(wanted) and bool(groups(wanted))


def has(done: str | None, tier: str) -> bool:
    return tier in groups(done)


def mode_of(scan_fast: bool, scan_video: bool) -> str | None:
    """UI 两个复选框 / config 两个开关 → mode；都不选返回 None（调用方拒绝开始）。"""
    if scan_fast and scan_video:
        return "full"
    if scan_fast:
        return "fast"
    if scan_video:
        return "video"
    return None


def label(mode: str | None) -> str:
    return LABELS.get(mode or "", "—")
