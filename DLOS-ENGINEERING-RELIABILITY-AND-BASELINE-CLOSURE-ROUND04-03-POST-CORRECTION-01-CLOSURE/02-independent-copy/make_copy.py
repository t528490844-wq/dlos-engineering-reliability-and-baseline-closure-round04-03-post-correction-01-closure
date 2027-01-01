# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP01 独立复制测试环境建立。

默认隔离路线（Owner D-02 选择 A）：独立复制。
  - 新建全新测试根 E:\\DLOS-POSTCORR01-TEST（不复用旧测试根，不在正式目录内）
  - 复制模型/运行时/配置（禁止硬链接；复制失败或哈希不一致即失败）
  - 逐文件 SHA-256 全量核验（来源、流式写入、目标回读三方一致）
  - 证明文件对象独立（nlink=1、inode 不同、非重解析点、samefile=False）

输出：
  02-independent-copy/copy-manifest.json
  02-independent-copy/copy-reconciliation.json
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "02-independent-copy"
CAND = BASE / "03-remediation-validation" / "candidate-code"
FORMAL = Path(r"E:\Jarvis")
TEST_ROOT = Path(r"E:\DLOS-POSTCORR01-TEST")

REPARSE_ATTR = 0x400


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_reparse(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE_ATTR)


def copy_and_hash(src: Path, dst: Path) -> dict:
    h = hashlib.sha256()
    total = 0
    with src.open("rb") as fi, dst.open("wb") as fo:
        while True:
            b = fi.read(1 << 20)
            if not b:
                break
            h.update(b)
            fo.write(b)
            total += len(b)
    stream_sha = h.hexdigest()
    # 目标回读
    h2 = hashlib.sha256()
    with dst.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h2.update(b)
    return {"stream_sha256": stream_sha, "dest_readback_sha256": h2.hexdigest(), "bytes_written": total}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if TEST_ROOT.exists():
        print(f"REFUSE: 测试根已存在，禁止复用：{TEST_ROOT}")
        return 2
    created_utc = utcnow()
    print(f"creating new test root {TEST_ROOT} ...")
    for sub in ("models", "runtime", "data", "logs", "browser-profile", "cache", "outputs", "deps", "tmp"):
        (TEST_ROOT / sub).mkdir(parents=True, exist_ok=True)
    root_st = TEST_ROOT.stat()

    # 复制清单
    items: list[tuple[str, Path, Path]] = []
    # 1) 模型
    model_src = FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf"
    items.append(("model", model_src, TEST_ROOT / "models" / "Qwen3-8B-Q4_K_M.gguf"))
    # 2) 运行时（排除日志文件）
    rt_src = FORMAL / "runtime"
    rt_files = sorted(p for p in rt_src.iterdir() if p.is_file() and p.suffix.lower() != ".log")
    for p in rt_files:
        items.append(("runtime", p, TEST_ROOT / "runtime" / p.name))
    # 3) 配置（冻结候选副本）
    items.append(("config", CAND / "config.toml", TEST_ROOT / "config.toml"))

    records = []
    t0 = datetime.now(timezone.utc)
    for cat, src, dst in items:
        sst = src.lstat()
        src_sha = sha256(src)
        r = copy_and_hash(src, dst)
        dst_sha = sha256(dst)
        dst_st = dst.lstat()
        rec = {
            "category": cat,
            "source": str(src),
            "source_bytes": sst.st_size,
            "source_sha256": src_sha,
            "source_st_dev": sst.st_dev,
            "source_st_ino": sst.st_ino,
            "source_nlink": sst.st_nlink,
            "dest": str(dst),
            "dest_bytes": dst_st.st_size,
            "dest_sha256": dst_sha,
            "dest_st_dev": dst_st.st_dev,
            "dest_st_ino": dst_st.st_ino,
            "dest_nlink": dst_st.st_nlink,
            "dest_is_reparse": is_reparse(dst_st),
            "same_file_object": (sst.st_dev == dst_st.st_dev and sst.st_ino == dst_st.st_ino),
            "stream_sha256": r["stream_sha256"],
            "dest_readback_sha256": r["dest_readback_sha256"],
            "sha_consistent": (src_sha == r["stream_sha256"] == dst_sha == r["dest_readback_sha256"]),
            "object_independent": (dst_st.st_nlink == 1 and not is_reparse(dst_st)
                                   and not (sst.st_dev == dst_st.st_dev and sst.st_ino == dst_st.st_ino)),
        }
        rec["result"] = "PASS" if (rec["sha_consistent"] and rec["object_independent"]) else "FAIL"
        records.append(rec)
        print(f"[{cat}] {src.name}: {rec['source_bytes']} B sha={src_sha[:12]} "
              f"indep={rec['object_independent']} result={rec['result']}")
    t1 = datetime.now(timezone.utc)
    copy_seconds = round((t1 - t0).total_seconds(), 2)

    # 对账
    expected_dest = {str(r["dest"]) for r in records}
    actual_dest = set()
    for dp, dn, fns in os.walk(TEST_ROOT):
        for fn in fns:
            actual_dest.add(str(Path(dp) / fn))
    missing = sorted(expected_dest - actual_dest)
    extra = sorted(actual_dest - expected_dest)
    mismatch = [r["dest"] for r in records if not r["sha_consistent"]]
    failed = [r["dest"] for r in records if r["result"] != "PASS"]
    src_bytes = sum(r["source_bytes"] for r in records)
    dst_bytes = sum(r["dest_bytes"] for r in records)
    recon = {
        "schema": "dlos.postcorr01.copy-reconciliation.v1",
        "captured_utc": utcnow(),
        "test_root": str(TEST_ROOT),
        "test_root_identity": {"st_dev": root_st.st_dev, "st_ino": root_st.st_ino, "volume": os.path.splitdrive(str(TEST_ROOT))[0]},
        "created_utc": created_utc,
        "copy_started_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "copy_finished_utc": t1.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "copy_seconds": copy_seconds,
        "categories": {
            "model": sum(1 for r in records if r["category"] == "model"),
            "runtime": sum(1 for r in records if r["category"] == "runtime"),
            "config": sum(1 for r in records if r["category"] == "config"),
            "test_data": 0,
        },
        "test_data_note": "冻结候选输入 01-remediation 不含 data/ 目录；测试数据由隔离初始化在测试根 data/ 下创建，无外部测试数据依赖。",
        "excluded_from_runtime": ["runtime/*.log（运行日志，非运行依赖）"],
        "source_file_count": len(records),
        "dest_file_count": len(actual_dest),
        "source_total_bytes": src_bytes,
        "dest_total_bytes": dst_bytes,
        "count_match": len(records) == len(actual_dest),
        "bytes_match": src_bytes == dst_bytes,
        "sha_mismatch": mismatch,
        "missing": missing,
        "extra": extra,
        "failed": failed,
        "all_independent": all(r["object_independent"] for r in records),
        "all_sha_consistent": all(r["sha_consistent"] for r in records),
        "hardlink_used": any(r["dest_nlink"] != 1 for r in records),
        "all_ok": (not missing and not extra and not mismatch and not failed
                   and len(records) == len(actual_dest) and src_bytes == dst_bytes
                   and all(r["object_independent"] for r in records)),
    }
    (OUT / "copy-manifest.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.copy-manifest.v1",
        "captured_utc": utcnow(),
        "test_root": str(TEST_ROOT),
        "files": records,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (OUT / "copy-reconciliation.json").write_text(json.dumps(recon, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8", newline="\n")
    print("RECON:", {k: v for k, v in recon.items() if k not in ("test_root_identity",)})
    return 0 if recon["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
