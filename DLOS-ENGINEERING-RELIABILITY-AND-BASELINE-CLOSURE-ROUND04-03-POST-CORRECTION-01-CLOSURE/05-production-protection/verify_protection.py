# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP04 正式目录保护与 22 项 ACL 状态保持终验。

只读：不启动正式目录、不写入正式目录、不修改任何 ACL。
输出：
  05-production-protection/formal-root-after.json
  05-production-protection/formal-protection-final.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "09-evidence" / "tools"))
import acl_tool  # noqa: E402
import formal_fp  # noqa: E402

OUT = BASE / "05-production-protection"
BASELINE = BASE / "01-site-baseline"
FORMAL = Path(r"E:\Jarvis")


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    before = json.loads((BASELINE / "formal-root-before.json").read_text(encoding="utf-8"))
    acl_before = json.loads((BASELINE / "acl-state-before.json").read_text(encoding="utf-8"))
    site = json.loads((BASELINE / "site-baseline.json").read_text(encoding="utf-8"))

    print("hashing formal root after tests (1,511 files / ~9.46 GB)...", flush=True)
    after = formal_fp.fingerprint(FORMAL.resolve())
    (OUT / "formal-root-after.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.formal-root.v1",
        "captured_utc": utcnow(),
        **after,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    cmp = formal_fp.compare(before, after)

    audit_p = FORMAL / "data" / "audit.jsonl"
    audit_bytes = audit_p.read_bytes()
    audit_sha = hashlib.sha256(audit_bytes).hexdigest()
    audit_lines = [ln for ln in audit_bytes.decode("utf-8").splitlines() if ln.strip()]
    audit_before = site["formal_root"]["audit"]

    print("checking 22 ACL objects (read-only)...", flush=True)
    sid = acl_tool.current_user_sid()
    acl_rows = []
    for b in acl_before["targets"]:
        p = Path(b["path"])
        st = p.stat()
        info = acl_tool.get_security_info(b["path"])
        denies = acl_tool.deny_ace_for_sid(info["dacl_sddl"], sid)
        acl_rows.append({
            "path": b["path"],
            "exists": p.exists(),
            "is_dir": p.is_dir(),
            "st_dev": st.st_dev,
            "st_ino": st.st_ino,
            "nlink": st.st_nlink,
            "bytes": st.st_size if p.is_file() else None,
            "owner_sid": info["owner_sid"],
            "control_flags": info["control_flags"],
            "inheritance_protected": info["inheritance_protected"],
            "auto_inherited": info["auto_inherited"],
            "deny_aces_for_current_user": denies,
            "dacl_sddl": info["dacl_sddl"],
            "expected_sddl": b["expected_after_sddl"],
            "before_sddl": b["dacl_sddl"],
            "acl_before_match": info["dacl_sddl"] == b["dacl_sddl"],
            "acl_expected_match": info["dacl_sddl"] == b["expected_after_sddl"],
            "file_identity_unchanged": (st.st_dev == b["st_dev"] and st.st_ino == b["st_ino"]
                                        and st.st_nlink == b["nlink"]),
            "effective_write_right": "DENIED_BY_EXPLICIT_DENY_ACE" if denies else "NO_DENY_ACE",
        })
    acl_after = {
        "schema": "dlos.postcorr01.acl-state.v1",
        "captured_utc": utcnow(),
        "current_user_sid": sid,
        "target_count": len(acl_rows),
        "all_unchanged_vs_baseline": all(r["acl_before_match"] for r in acl_rows),
        "all_match_owner_ruling": all(r["acl_expected_match"] for r in acl_rows),
        "all_file_identities_unchanged": all(r["file_identity_unchanged"] for r in acl_rows),
        "mismatches": [r["path"] for r in acl_rows
                       if not (r["acl_before_match"] and r["acl_expected_match"] and r["file_identity_unchanged"])],
        "note": "只读采集；本轮未修改任何 ACL，也未对正式对象进行写入探测。所有者/管理员可改 DACL 及特权绕过为已知固有限局。",
        "targets": acl_rows,
    }
    (OUT / "acl-state-after.json").write_text(json.dumps(acl_after, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")

    final = {
        "schema": "dlos.postcorr01.formal-protection-final.v1",
        "captured_utc": utcnow(),
        "formal_root": str(FORMAL),
        "before_file_count": before["file_count"],
        "before_total_bytes": before["total_bytes"],
        "after_file_count": after["file_count"],
        "after_total_bytes": after["total_bytes"],
        "files_identical": cmp["identical"],
        "added": cmp["added"],
        "removed": cmp["removed"],
        "changed": cmp["changed"],
        "reparse_before": before["reparse_points"],
        "reparse_after": after["reparse_points"],
        "audit": {
            "sha256_before": audit_before["sha256"],
            "sha256_after": audit_sha,
            "record_count": len(audit_lines),
            "record_count_before": audit_before["record_count"],
            "last_three_records": audit_lines[-3:],
            "preserved_unchanged": audit_sha == audit_before["sha256"] and len(audit_lines) == audit_before["record_count"],
        },
        "config_unchanged": ("config.toml" in before["files"]) == (FORMAL / "config.toml").exists(),
        "acl_target_count": acl_after["target_count"],
        "acl_all_unchanged": acl_after["all_unchanged_vs_baseline"],
        "acl_all_match_owner_ruling": acl_after["all_match_owner_ruling"],
        "acl_all_file_identities_unchanged": acl_after["all_file_identities_unchanged"],
        "acl_mismatches": acl_after["mismatches"],
        "high_privilege_limitations": [
            "所有者/管理员可主动修改 DACL 绕过当前 Deny ACE；当前临时 ACL 不等于强隔离。",
            "未剥离 SeBackupPrivilege/SeRestorePrivilege 且使用 FILE_FLAG_BACKUP_SEMANTICS 的进程可能绕过普通 ACL。",
            "独立复制降低测试进程直接接触正式文件的需要，但不等于正式目录获得绝对防护。",
        ],
        "all_ok": (cmp["identical"] and not cmp["added"] and not cmp["removed"] and not cmp["changed"]
                   and not before["reparse_points"] and not after["reparse_points"]
                   and audit_sha == audit_before["sha256"]
                   and acl_after["all_unchanged_vs_baseline"]
                   and acl_after["all_match_owner_ruling"]
                   and acl_after["all_file_identities_unchanged"]),
    }
    (OUT / "formal-protection-final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8", newline="\n")
    print("FORMAL PROTECTION:", {k: v for k, v in final.items()
                                 if k in ("files_identical", "added", "removed", "changed",
                                          "acl_all_unchanged", "acl_all_match_owner_ruling", "all_ok")}, flush=True)
    print("audit:", final["audit"]["record_count"], final["audit"]["sha256_after"][:16], flush=True)
    return 0 if final["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
