# -*- coding: utf-8 -*-
"""正式目录全量指纹工具（只读，不修改任何文件）。"""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fingerprint(root: Path) -> dict:
    """遍历 root 下全部普通文件，返回 path -> {bytes, sha256} 与汇总。

    同时记录重解析点（符号链接/目录联接）与非常规文件，便于发现伪装。
    """
    root = Path(root)
    files: dict[str, dict] = {}
    reparse: list[str] = []
    other: list[str] = []
    for dp, dn, fns in os.walk(root):
        dn.sort()
        for name in list(dn):
            p = Path(dp) / name
            try:
                st = p.lstat()
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & 0x400):
                reparse.append(p.relative_to(root).as_posix())
        for fn in sorted(fns):
            p = Path(dp) / fn
            rel = p.relative_to(root).as_posix()
            try:
                st = p.lstat()
            except OSError as e:
                other.append(f"{rel}: lstat failed {e}")
                continue
            if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & 0x400):
                reparse.append(rel)
                continue
            if not stat.S_ISREG(st.st_mode):
                other.append(rel)
                continue
            files[rel] = {"bytes": st.st_size, "sha256": sha256_file(p)}
    return {
        "root": str(root),
        "file_count": len(files),
        "total_bytes": sum(v["bytes"] for v in files.values()),
        "reparse_points": reparse,
        "non_regular": other,
        "files": files,
    }


def compare(before: dict, after: dict) -> dict:
    b, a = before["files"], after["files"]
    added = sorted(set(a) - set(b))
    removed = sorted(set(b) - set(a))
    changed = sorted(k for k in (set(a) & set(b))
                     if a[k]["sha256"] != b[k]["sha256"] or a[k]["bytes"] != b[k]["bytes"])
    return {
        "before_file_count": before["file_count"],
        "before_total_bytes": before["total_bytes"],
        "after_file_count": after["file_count"],
        "after_total_bytes": after["total_bytes"],
        "added": added,
        "removed": removed,
        "changed": changed,
        "identical": not (added or removed or changed),
    }
