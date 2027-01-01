# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · 生成 MANIFEST、SHA256SUMS、完整 ZIP、外部 sidecar 并独立解压复验。"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
PKG = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01"
ARCH = BASE / "11-archive"
VERIFY_ROOT = Path(r"E:\DLOS-POSTCORR01-ARCHIVE-VERIFY")
EXCLUDE_REL = {
    "09-evidence/archive-verification.json",
    "10-logs/build-archive.out",
}
sys.path.insert(0, str(BASE / "03-remediation-validation" / "candidate-code"))


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def collect() -> list[dict]:
    files = []
    for dp, dn, fns in os.walk(BASE):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".pytest_cache") and not (Path(dp) == BASE and d == "11-archive")]
        for fn in sorted(fns):
            if fn.endswith((".pyc", ".pyo")):
                continue
            p = Path(dp) / fn
            rel = p.relative_to(BASE).as_posix()
            if rel in EXCLUDE_REL:
                continue
            st = p.stat()
            files.append({"path": rel, "bytes": st.st_size, "sha256": sha256(p)})
    files.sort(key=lambda x: x["path"])
    return files


def zip_compress(path: str) -> tuple[int, int | None]:
    if ("/.git/objects/" in path or path.endswith((".zip", ".gguf", ".dll", ".exe", ".node", ".png", ".jpg"))
            or path.startswith("00-input-frozen/IMPLEMENTATION-01/")):
        return zipfile.ZIP_STORED, None
    return zipfile.ZIP_DEFLATED, 6


def main() -> int:
    ARCH.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print("collecting and hashing workspace files...", flush=True)
    files = collect()
    total_bytes = sum(f["bytes"] for f in files)
    manifest = {
        "schema": "dlos.postcorr01.manifest.v1",
        "package": PKG,
        "generated_utc": utcnow(),
        "root": str(BASE),
        "counts": {"files": len(files), "total_bytes": total_bytes},
        "exclusions": ["11-archive/*", "09-evidence/archive-verification.json",
                       "10-logs/build-archive.out", "__pycache__/*", "*.pyc", "*.pyo"],
        "files": files,
    }
    man_p = ARCH / "MANIFEST.json"
    man_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    man_sha, man_bytes = sha256(man_p), man_p.stat().st_size

    sums_lines = [f"{man_sha}  11-archive/MANIFEST.json"]
    sums_lines += [f"{f['sha256']}  {f['path']}" for f in files]
    sums_p = ARCH / "SHA256SUMS.txt"
    sums_p.write_text("\n".join(sums_lines) + "\n", encoding="utf-8", newline="\n")
    sums_sha, sums_bytes = sha256(sums_p), sums_p.stat().st_size
    print("files:", len(files), "bytes:", total_bytes, "hash time:", round(time.time() - t0, 1), "s", flush=True)

    zip_p = ARCH / (PKG + ".zip")
    t1 = time.time()
    with zipfile.ZipFile(zip_p, "w", allowZip64=True) as z:
        for f in files:
            ct, cl = zip_compress(f["path"])
            z.write(BASE / f["path"], arcname=f["path"], compress_type=ct, compresslevel=cl)
        z.write(man_p, arcname="11-archive/MANIFEST.json", compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        z.write(sums_p, arcname="11-archive/SHA256SUMS.txt", compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    zip_sha, zip_bytes = sha256(zip_p), zip_p.stat().st_size
    with zipfile.ZipFile(zip_p) as z:
        members = z.infolist()
        member_count = len(members)
        extracted_bytes = sum(m.file_size for m in members)
    sidecar = {
        "schema": "dlos.postcorr01.archive-sidecar.v1",
        "package": PKG,
        "generated_utc": utcnow(),
        "zip": {"path": zip_p.name, "sha256": zip_sha, "bytes": zip_bytes,
                "member_count": member_count, "uncompressed_bytes": extracted_bytes},
        "manifest": {"path": "11-archive/MANIFEST.json", "sha256": man_sha,
                     "bytes": man_bytes, "files": len(files)},
        "sha256sums": {"path": "11-archive/SHA256SUMS.txt", "sha256": sums_sha,
                       "bytes": sums_bytes, "lines": len(sums_lines)},
    }
    side_p = ARCH / (PKG + ".zip.sha256.json")
    side_p.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("zip:", zip_bytes, "B", member_count, "members, time:", round(time.time() - t1, 1), "s", flush=True)

    # 独立解压复验
    from jarvis.isolation import remove_isolated_tree
    if VERIFY_ROOT.exists():
        remove_isolated_tree(VERIFY_ROOT, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")
    VERIFY_ROOT.mkdir(parents=True)
    with zipfile.ZipFile(zip_p) as z:
        crc_bad = z.testzip()
        z.extractall(VERIFY_ROOT)
    name_to_sha = {f["path"]: f["sha256"] for f in files}
    name_to_sha["11-archive/MANIFEST.json"] = man_sha
    name_to_sha["11-archive/SHA256SUMS.txt"] = sums_sha
    mismatches, missing, extra = [], [], []
    for rel, expect in name_to_sha.items():
        p = VERIFY_ROOT / rel
        if not p.is_file():
            missing.append(rel)
            continue
        if sha256(p) != expect:
            mismatches.append(rel)
    for dp, _dn, fns in os.walk(VERIFY_ROOT):
        for fn in fns:
            rel = (Path(dp) / fn).relative_to(VERIFY_ROOT).as_posix()
            if rel not in name_to_sha:
                extra.append(rel)
    extracted_actual = sum(p.stat().st_size for p in VERIFY_ROOT.rglob("*") if p.is_file())
    checks = {
        "zip_crc_test": "OK" if crc_bad is None else f"BAD:{crc_bad}",
        "member_count": member_count,
        "expected_member_count": len(name_to_sha),
        "member_count_match": member_count == len(name_to_sha),
        "declared_uncompressed_bytes": extracted_bytes,
        "actual_extracted_bytes": extracted_actual,
        "bytes_match": extracted_bytes == extracted_actual,
        "manifest_sha_ok": sha256(VERIFY_ROOT / "11-archive" / "MANIFEST.json") == man_sha,
        "sha256sums_sha_ok": sha256(VERIFY_ROOT / "11-archive" / "SHA256SUMS.txt") == sums_sha,
        "missing": missing, "mismatches": mismatches, "extra": extra,
        "key_files_byte_identical": all(sha256(VERIFY_ROOT / k) == name_to_sha[k]
                                        for k in ("01-site-baseline/site-baseline.json",
                                                  "02-independent-copy/copy-reconciliation.json",
                                                  "04-integration-tests/gate-identity.json",
                                                  "05-production-protection/formal-protection-final.json",
                                                  "06-deployment-candidate/deployment-candidate.json",
                                                  "07-rollback/rollback-drill.json")),
    }
    checks["all_ok"] = (checks["zip_crc_test"] == "OK" and checks["member_count_match"]
                        and checks["bytes_match"] and checks["manifest_sha_ok"]
                        and checks["sha256sums_sha_ok"] and not missing and not mismatches and not extra
                        and checks["key_files_byte_identical"])
    remove_isolated_tree(VERIFY_ROOT, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")
    checks["verify_root_cleaned"] = not VERIFY_ROOT.exists()
    (BASE / "09-evidence" / "archive-verification.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.archive-verification.v1",
        "captured_utc": utcnow(),
        "zip_path": str(zip_p), "zip_sha256": zip_sha, "zip_bytes": zip_bytes,
        "checks": checks, "all_ok": checks["all_ok"] and checks["verify_root_cleaned"],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("ARCHIVE VERIFY all_ok=", checks["all_ok"] and checks["verify_root_cleaned"], "checks=", checks, flush=True)
    return 0 if (checks["all_ok"] and checks["verify_root_cleaned"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
