"""档位选择与耗时预估（SPEC §7.6）：纯函数，不起 GUI、不跑 ffmpeg。"""

from __future__ import annotations

import pytest

from videoqc.app.estimate import estimate_sec, fmt_duration
from videoqc.core.constants import (
    AUDIO_DECODE_SPEED,
    PROBE_FILE_SEC,
    READ_BYTES_PER_SEC,
    VIDEO_DECODE_SPEED,
)
from videoqc.core.scan_mode import covers, groups, has, label, mode_of


def test_mode_of_covers_and_labels():
    assert mode_of(True, True) == "full"
    assert mode_of(True, False) == "fast"
    assert mode_of(False, True) == "video"
    assert mode_of(False, False) is None
    # 两组不是深度关系：画面档不含封装检查，互相都覆盖不了对方
    assert covers("full", "fast") and covers("full", "video")
    assert not covers("video", "fast") and not covers("fast", "video")
    assert not covers(None, "fast") and not covers("full", None)
    assert has("full", "video") and has("fast", "fast") and not has("video", "fast")
    assert groups("none") == frozenset()
    assert (label("fast"), label("video"), label("full"), label(None)) == (
        "快检",
        "画面",
        "全量",
        "—",
    )


def test_estimate_adds_only_selected_tiers():
    size, dur = 3e9, 300.0
    fast = estimate_sec(True, False, [(size, dur)])
    video = estimate_sec(False, True, [(size, dur)])
    both = estimate_sec(True, True, [(size, dur)])
    assert fast is not None and video is not None and both is not None
    assert both == pytest.approx(fast + video)
    assert video == pytest.approx(dur / VIDEO_DECODE_SPEED)
    assert fast == pytest.approx(
        PROBE_FILE_SEC + size / READ_BYTES_PER_SEC + dur / AUDIO_DECODE_SPEED
    )
    assert estimate_sec(False, False, [(size, dur)]) is None  # 都没勾 → 没有可估的
    assert estimate_sec(True, True, [(size, None)]) is None  # 时长未知 → 不给数（宁缺勿错）


def test_estimate_audio_part_matches_measured_speed():
    """4 小时 AAC 素材实测音频解码墙钟 ~7.4s（1145× 实时），常数不能漂。"""
    size, dur = 1e9, 8525.0
    fast = estimate_sec(True, False, [(size, dur)]) or 0.0
    audio_part = fast - PROBE_FILE_SEC - size / READ_BYTES_PER_SEC
    assert 5.0 <= audio_part <= 12.0


def test_fast_tier_is_far_cheaper_than_video_on_real_material():
    """真实素材（5.5GB / 8525s）：快速档约 17s，画面档 330s，差一个量级以上。"""
    files = [(5.5e9, 8525.0)]
    fast = estimate_sec(True, False, files) or 0.0
    video = estimate_sec(False, True, files) or 0.0
    assert 10 < fast < 25
    assert video > fast * 15


def test_fmt_duration():
    assert fmt_duration(None) == "—" and fmt_duration(0) == "—"
    assert fmt_duration(9) == "9 秒"
    assert fmt_duration(64) == "1 分 04 秒"
    assert fmt_duration(1432) == "23 分 52 秒"
    assert fmt_duration(7500) == "2 时 05 分"
