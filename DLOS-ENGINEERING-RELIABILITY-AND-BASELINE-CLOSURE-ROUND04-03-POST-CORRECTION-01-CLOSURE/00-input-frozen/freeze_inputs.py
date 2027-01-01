# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP00 输入冻结与前置交付身份核验。

只读核验两个前置交付（不修改）：
  - IMPLEMENTATION-01
  - CORRECTION-01
并冻结本轮使用的整改候选代码副本（从 CORRECTION-01/01-remediation 复制，含 .git，
不含 __pycache__/*.pyc），置只读。

输出：
  00-input-frozen/input-manifest.json
  03-remediation-validation/candidate-code/      （只读候选代码副本）
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DESK = Path(r"C:\Users\SHAONVDEMENG\Desktop")
IMPL01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01"
CORR01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01"
CAND = BASE / "03-remediation-validation" / "candidate-code"

EXPECT = {
    "impl01_zip_sha256": "1380e6f30e43b30cff55d3269d064f683ba3adebef0e55baf550aa7df8255e98",
    "impl01_zip_bytes": 412363,
    "impl01_files": 985,
    "impl01_bytes": 1039955432,
    "corr01_zip_sha256": "d91060b76bb1ede8280aface9acd18a1d60f17b78cdd8b3b47e9468f0cbd982e",
    "corr01_zip_bytes": 1069303258,
    "corr01_manifest_sha256": "955b655458bb2d62c8afdb77b78870ba9c2006d99e25ccba9a066b2a567c95cd",
    "corr01_manifest_bytes": 350175,
    "corr01_manifest_files": 1690,
    "corr01_sums_sha256": "6f5ab8f644c23b6fe13a2fc03f19844c3e4cf5b4c1015d7d4a37dce3b9ebc5db",
    "corr01_sums_bytes": 232769,
    "corr01_sums_lines": 1691,
}


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tree_stats(root: Path) -> dict:
    files = 0
    total = 0
    for p in root.rglob("*"):
        if p.is_file():
            files += 1
            total += p.stat().st_size
    return {"file_count": files, "total_bytes": total}


def main() -> int:
    out: dict = {"schema": "dlos.postcorr01.input-manifest.v1", "frozen_utc": utcnow()}

    # ---------- 1. IMPLEMENTATION-01 ----------
    impl_zip = IMPL01 / "04-archive" / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01.zip"
    impl_zip_sha = sha256(impl_zip)
    impl_zip_bytes = impl_zip.stat().st_size
    impl_dir = tree_stats(IMPL01)
    with zipfile.ZipFile(impl_zip) as z:
        bad = z.testzip()
        members = z.infolist()
        impl_zip_members = len(members)
        impl_uncompressed = sum(m.file_size for m in members)
    impl_checks = {
        "zip_path": str(impl_zip),
        "zip_sha256": impl_zip_sha,
        "zip_bytes": impl_zip_bytes,
        "zip_sha_ok": impl_zip_sha == EXPECT["impl01_zip_sha256"],
        "zip_bytes_ok": impl_zip_bytes == EXPECT["impl01_zip_bytes"],
        "zip_crc_test": "OK" if bad is None else f"BAD:{bad}",
        "zip_member_count": impl_zip_members,
        "zip_uncompressed_bytes": impl_uncompressed,
        "dir_file_count": impl_dir["file_count"],
        "dir_total_bytes": impl_dir["total_bytes"],
        "dir_files_ok": impl_dir["file_count"] == EXPECT["impl01_files"],
        "dir_bytes_ok": impl_dir["total_bytes"] == EXPECT["impl01_bytes"],
    }
    impl_checks["all_ok"] = all([impl_checks["zip_sha_ok"], impl_checks["zip_bytes_ok"],
                                 impl_checks["zip_crc_test"] == "OK",
                                 impl_checks["dir_files_ok"], impl_checks["dir_bytes_ok"]])
    out["implementation_01"] = impl_checks
    print("IMPL01:", {k: v for k, v in impl_checks.items() if k != "zip_path"})

    # ---------- 2. CORRECTION-01 ----------
    corr_zip = CORR01 / "07-archive" / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01.zip"
    corr_zip_sha = sha256(corr_zip)
    corr_zip_bytes = corr_zip.stat().st_size
    with zipfile.ZipFile(corr_zip) as z:
        bad = z.testzip()
        members = z.infolist()
        corr_members = len(members)
        corr_uncompressed = sum(m.file_size for m in members)
    man_p = CORR01 / "07-archive" / "MANIFEST.json"
    sums_p = CORR01 / "07-archive" / "SHA256SUMS.txt"
    man_sha, man_bytes = sha256(man_p), man_p.stat().st_size
    sums_sha, sums_bytes = sha256(sums_p), sums_p.stat().st_size
    man = json.loads(man_p.read_text(encoding="utf-8"))
    sums_lines = [ln for ln in sums_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # 全量校验 SHA256SUMS（1691 行）
    mismatches = []
    missing = []
    for ln in sums_lines:
        digest, rel = ln.split("  ", 1)
        rel = rel.strip()
        p = CORR01 / rel
        if not p.is_file():
            missing.append(rel)
            continue
        if sha256(p) != digest:
            mismatches.append(rel)
    corr_checks = {
        "zip_path": str(corr_zip),
        "zip_sha256": corr_zip_sha,
        "zip_bytes": corr_zip_bytes,
        "zip_sha_ok": corr_zip_sha == EXPECT["corr01_zip_sha256"],
        "zip_bytes_ok": corr_zip_bytes == EXPECT["corr01_zip_bytes"],
        "zip_crc_test": "OK" if bad is None else f"BAD:{bad}",
        "zip_member_count": corr_members,
        "zip_uncompressed_bytes": corr_uncompressed,
        "manifest_sha256": man_sha,
        "manifest_bytes": man_bytes,
        "manifest_sha_ok": man_sha == EXPECT["corr01_manifest_sha256"],
        "manifest_bytes_ok": man_bytes == EXPECT["corr01_manifest_bytes"],
        "manifest_files": len(man.get("files", [])),
        "manifest_files_ok": len(man.get("files", [])) == EXPECT["corr01_manifest_files"],
        "sums_sha256": sums_sha,
        "sums_bytes": sums_bytes,
        "sums_sha_ok": sums_sha == EXPECT["corr01_sums_sha256"],
        "sums_bytes_ok": sums_bytes == EXPECT["corr01_sums_bytes"],
        "sums_lines": len(sums_lines),
        "sums_lines_ok": len(sums_lines) == EXPECT["corr01_sums_lines"],
        "sums_verified": len(sums_lines) - len(missing) - len(mismatches),
        "sums_missing": missing,
        "sums_mismatch": mismatches,
    }
    corr_checks["all_ok"] = all([
        corr_checks["zip_sha_ok"], corr_checks["zip_bytes_ok"], corr_checks["zip_crc_test"] == "OK",
        corr_checks["manifest_sha_ok"], corr_checks["manifest_bytes_ok"], corr_checks["manifest_files_ok"],
        corr_checks["sums_sha_ok"], corr_checks["sums_bytes_ok"], corr_checks["sums_lines_ok"],
        not missing, not mismatches,
    ])
    out["correction_01"] = corr_checks
    print("CORR01:", {k: v for k, v in corr_checks.items() if k != "zip_path"})

    # ---------- 3. 冻结候选代码副本 ----------
    src = CORR01 / "01-remediation"
    if CAND.exists():
        # 仅清理本轮目录内已知候选副本（先恢复写权限再删）
        def _onerr(func, path, exc):
            os.chmod(path, stat.S_IWRITE)
            func(path)
        shutil.rmtree(CAND, onerror=_onerr)
    CAND.parent.mkdir(parents=True, exist_ok=True)

    def _ignore(d, names):
        return [n for n in names if n == "__pycache__" or n.endswith((".pyc", ".pyo"))]

    print("copying candidate code (from CORRECTION-01/01-remediation, incl .git)...")
    shutil.copytree(src, CAND, ignore=_ignore)
    files = []
    for p in sorted(CAND.rglob("*")):
        if p.is_file():
            rel = p.relative_to(CAND).as_posix()
            files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)})
    digest = hashlib.sha256("\n".join(f"{f['path']}:{f['sha256']}" for f in files).encode()).hexdigest()
    for p in CAND.rglob("*"):
        if p.is_file():
            try:
                os.chmod(p, stat.S_IREAD)
            except OSError:
                pass
    cand = {
        "source": str(src),
        "copy_path": str(CAND),
        "exclusions": ["__pycache__", "*.pyc", "*.pyo"],
        "includes_git_dir": (CAND / ".git").is_dir(),
        "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "digest_sha256": digest,
        "readonly_attribute_set": True,
    }
    out["candidate_code"] = cand
    out["candidate_code_files"] = files
    print("CAND:", {k: v for k, v in cand.items() if k != "files"})

    out["all_ok"] = bool(impl_checks["all_ok"] and corr_checks["all_ok"])
    (BASE / "00-input-frozen" / "input-manifest.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("ALL_OK:", out["all_ok"])
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
