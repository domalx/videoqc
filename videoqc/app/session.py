"""单次运行的扫描结果容器（SPEC §6.1）。"""

from __future__ import annotations

from collections import Counter

from videoqc.core.model import FileResult
from videoqc.core.scan_mode import covers


class Session:
    def __init__(self) -> None:
        self._results: dict[str, FileResult] = {}

    def get(self, path: str) -> FileResult | None:
        return self._results.get(path)

    def put(self, r: FileResult) -> bool:
        """接受则存入并返回 True。先比档位覆盖，同级再比代次（SPEC §6.1）。

        档位不是深度关系（画面档不含封装检查），所以看集合包含而非大小。
        """
        old = self._results.get(r.path)
        if old is not None:
            # 已有结果覆盖更窄的档位时不许被盖掉（全量结果不能被快速/画面重扫抹掉）；
            # 两个窄档之间互不含对方，属于不同信息集，新结果直接替换旧的
            if old.mode != r.mode and covers(old.mode, r.mode):
                return False
            if r.mode == old.mode and r.generation <= old.generation:
                return False
        self._results[r.path] = r
        return True

    def clear(self) -> None:
        self._results.clear()

    def drop(self, paths) -> None:
        """重新扫描前丢掉这几条旧结果，避免界面显示上一轮的结论。"""
        for p in paths:
            self._results.pop(p, None)

    def all(self) -> list[FileResult]:
        return [self._results[p] for p in sorted(self._results)]

    def summary(self) -> dict:
        out = Counter(r.conclusion for r in self._results.values())
        kinds: Counter[str] = Counter()
        for r in self._results.values():
            kinds.update(i.kind for i in r.issues)
        return {
            "total": len(self._results),
            "passed": out["passed"],
            "warned": out["warned"],
            "failed": out["failed"],
            "unfinished": out["unfinished"],
            "kinds": dict(kinds),
        }
