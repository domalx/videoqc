"""检测项选择面板（左下角）：两组独立复选框 + 耗时预估 + 开始检测。

两组不是深度关系：快速档 = 封装（读包头）+ 声音（音频解码），画面档 = 逐帧解码。
所以两卡可以同时勾选，也可以只勾一个；都不勾时不给开始（SPEC §7.7）。
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from videoqc.app.estimate import estimate_sec, fmt_duration
from videoqc.core.constants import TIER_FAST, TIER_VIDEO
from videoqc.core.detectors import CHECKS
from videoqc.core.scan_mode import mode_of

# UI 短名：报告与 `CHECKS` 仍用全名（音视频对齐、无音轨…），这里只为卡片里放得下
SHORT_NAMES = {
    "D01": "文件完整",
    "D02": "音画对齐",
    "D03": "跳秒",
    "D04": "时间戳",
    "D05": "画面冻结",
    "D06": "静音段",
    "D07": "音量异常",
    "D08": "缺音轨",
    "D09": "黑场",
    "D10": "偏色",
    "D11": "曝光/纯色",
    "D12": "坏包",
    "D14": "录制截断",
    "D15": "画面解码",
    "D16": "音频解码",
    "D17": "音频断点",
}
# 卡片里的排列顺序（沿用已确认的样稿；按档位过滤，新增检测项自动排在末尾）
_ORDER = {
    "fast": ["D01", "D02", "D03", "D04", "D08", "D12", "D14", "D06", "D07", "D16", "D17"],
    "video": ["D05", "D09", "D10", "D11", "D15"],
}

_QSS = """
QFrame#card { border:1px solid #dfe3e8; border-radius:6px; background:#ffffff; }
QFrame#card[on="true"] { border:1px solid #2f6feb; background:#f4f8ff; }
QLabel#title { font-size:10.5pt; font-weight:600; color:#2b2f36; }
QLabel#title[on="false"] { color:#98a2ae; }
QLabel#sub { font-size:9pt; color:#8b96a3; }
QLabel#item { font-size:9pt; color:#3a4049; padding:2px 2px 2px 0; }
QLabel#item[on="false"] { color:#aab3bd; }
QLabel#warn { font-size:9pt; color:#c26a00; }
QLabel#eta { font-size:10.5pt; font-weight:600; color:#2b2f36; }
QLabel#hint { font-size:9pt; color:#8b96a3; }
QCheckBox#box { font-size:10.5pt; font-weight:600; color:#2b2f36; }
QPushButton#start, QPushButton#start:enabled {
    background:#2f6feb; color:#ffffff; border:0; border-radius:4px;
    padding:6px 16px; font-size:10pt; font-weight:600;
}
QPushButton#start:hover { background:#2b64d6; }
QPushButton#start:disabled { background:#c9d3e0; color:#ffffff; }
QPushButton#stop {
    background:#ffffff; color:#b3261e; border:1px solid #d8dde4; border-radius:4px;
    padding:6px 14px; font-size:10pt;
}
QPushButton#stop:hover { border-color:#b3261e; }
QPushButton#stop:disabled { color:#c3c8cf; border-color:#e4e8ed; }
"""


def _items(tier: str) -> list[str]:
    order = {cid: i for i, cid in enumerate(_ORDER.get(tier, []))}
    picked = [cid for cid, _n, _f, t in CHECKS if t == tier]
    picked.sort(key=lambda cid: order.get(cid, len(order)))
    names = {cid: name for cid, name, _f, _t in CHECKS}
    return [SHORT_NAMES.get(cid, names[cid]) for cid in picked]


def _hms(sec: float) -> str:
    s = round(sec)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class _Card(QFrame):
    """一张档位卡：勾选框 + 标题 + 副标题（项数/耗时）+ 项目网格。"""

    def __init__(self, title: str, items: list[str], columns: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._items: list[QLabel] = []
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 10)
        v.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.box = QCheckBox(title)
        self.box.setObjectName("box")
        head.addWidget(self.box)
        self.sub = QLabel()
        self.sub.setObjectName("sub")
        head.addWidget(self.sub)
        head.addStretch(1)
        v.addLayout(head)

        grid = QGridLayout()
        grid.setContentsMargins(2, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(2)
        for n, text in enumerate(items):
            lab = QLabel(text)
            lab.setObjectName("item")
            grid.addWidget(lab, n // columns, n % columns)
            self._items.append(lab)
        for c in range(columns):
            grid.setColumnStretch(c, 1)
        v.addLayout(grid)
        v.addStretch(1)

    def set_sub(self, text: str) -> None:
        self.sub.setText(text)

    def apply_state(self) -> None:
        on = self.box.isChecked()
        for w in (self, self.box, *self._items):
            w.setProperty("on", "true" if on else "false")
            w.style().unpolish(w)
            w.style().polish(w)


class ScanOptionsPanel(QWidget):
    scan_requested = Signal(str)  # mode: "fast" / "video" / "full"
    stop_requested = Signal()
    selection_changed = Signal(bool, bool)  # scan_fast, scan_video
    # 底栏左半边只能缩短（Ignored + 省略号），否则窗口窄时会把按钮挤出可视区

    def __init__(
        self, parent=None, *, scan_fast: bool = True, scan_video: bool = True, jobs: int = 1
    ) -> None:
        super().__init__(parent)
        self.setStyleSheet(_QSS)
        self._files: list[tuple[float, float | None]] = []
        self._jobs = jobs
        self._busy = False

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 6, 0, 0)
        v.setSpacing(6)
        head = QLabel("检测项")
        head.setObjectName("title")
        v.addWidget(head)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.fast_card = _Card("快速", _items(TIER_FAST), 4)
        self.video_card = _Card("画面", _items(TIER_VIDEO), 2)
        row.addWidget(self.fast_card, 1)
        row.addWidget(self.video_card, 1)
        v.addLayout(row)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.setContentsMargins(2, 0, 0, 0)
        self.lbl_files = QLabel()
        self.lbl_files.setObjectName("hint")
        self.lbl_files.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_miss = QLabel()
        self.lbl_miss.setObjectName("warn")
        self.lbl_miss.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_eta = QLabel()
        self.lbl_eta.setObjectName("eta")
        self.btn_start = QPushButton("开始检测")
        self.btn_start.setObjectName("start")
        self.btn_start.setFixedWidth(104)
        self.btn_start.setEnabled(False)
        self.btn_stop = QPushButton("停止")
        self.btn_stop.setObjectName("stop")
        self.btn_stop.setFixedWidth(72)
        self.btn_stop.setEnabled(False)  # 常驻可见，只在扫描中可点
        bar.addWidget(self.lbl_files)
        bar.addWidget(self.lbl_miss)
        bar.addStretch(1)
        bar.addWidget(self.lbl_eta)
        bar.addWidget(self.btn_start)
        bar.addWidget(self.btn_stop)
        v.addLayout(bar)

        self.fast_card.box.setChecked(scan_fast)
        self.video_card.box.setChecked(scan_video)
        for card in (self.fast_card, self.video_card):
            card.box.toggled.connect(self._on_toggle)
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop.clicked.connect(self.stop_requested.emit)
        self._refresh()

    # ---- 对外 ----
    def selection(self) -> tuple[bool, bool]:
        return self.fast_card.box.isChecked(), self.video_card.box.isChecked()

    def mode(self) -> str | None:
        return mode_of(*self.selection())

    def set_targets(self, files: Iterable[tuple[float, float | None]]) -> None:
        self._files = list(files)
        self._refresh()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.btn_stop.setEnabled(busy)
        for card in (self.fast_card, self.video_card):
            card.box.setEnabled(not busy)
        self.btn_start.setEnabled(not busy and self.mode() is not None)
        self.lbl_miss.setText("扫描中…" if busy else self._miss_text())

    # ---- 内部 ----
    def _on_toggle(self, _checked: bool) -> None:
        self._refresh()
        self.selection_changed.emit(*self.selection())

    def _on_start(self) -> None:
        mode = self.mode()
        if mode is not None:
            self.scan_requested.emit(mode)

    def _miss_text(self) -> str:
        fast, video = self.selection()
        miss = [
            name
            for on, name in (
                (fast, f"快速 {len(self.fast_card._items)} 项"),
                (video, f"画面 {len(self.video_card._items)} 项"),
            )
            if not on
        ]
        return "· 未检 " + "、".join(miss) if miss else ""

    def _refresh(self) -> None:
        known = [(size, dur) for size, dur in self._files if dur is not None]
        fast = self.fast_card.box.isChecked()
        video = self.video_card.box.isChecked()
        total = estimate_sec(fast, video, known, self._jobs) if known else None  # 没一个时长已知就不猜
        self.fast_card.set_sub(
            f"· 封装 + 声音 · {len(self.fast_card._items)} 项 · {fmt_duration(estimate_sec(True, False, known, self._jobs))}"
        )
        self.video_card.set_sub(
            f"· 逐帧解码 · {len(self.video_card._items)} 项 · {fmt_duration(estimate_sec(False, True, known, self._jobs))}"
        )
        for card in (self.fast_card, self.video_card):
            card.apply_state()

        n = len(self._files)
        if not n:
            self.lbl_files.setText("未选择文件")
        else:
            secs = sum(d for _s, d in known)
            unknown = "" if len(known) == n else f"（{n - len(known)} 个时长未知）"
            self.lbl_files.setText(f"{n} 个文件 · {_hms(secs)}{unknown}")
        self.lbl_eta.setText(f"预计 {fmt_duration(total)}" if total is not None else "")
        self.lbl_miss.setText("扫描中…" if self._busy else self._miss_text())
        # 时长没探测完也要能点：ETA 只是预估，不该挡住开工（空目录由 scan() 给提示）
        self.btn_start.setEnabled(not self._busy and self.mode() is not None)
        self.btn_start.setToolTip(
            "至少勾选一组检测项" if self.mode() is None else "按勾选的档位检测（已有结果会被复用）"
        )
