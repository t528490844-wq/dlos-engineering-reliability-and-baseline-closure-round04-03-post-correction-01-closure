# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP00 正式现场只读基线核验。

只读：不修改 C:\\Users\\SHAONVDEMENG\\Desktop\\Jarvis 与 E:\\Jarvis 的任何文件/ACL。
输出：
  01-site-baseline/site-baseline.json
  01-site-baseline/formal-root-before.json
  01-site-baseline/acl-state-before.json
  01-site-baseline/site-vs-history.json
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "09-evidence" / "tools"))
import acl_tool  # noqa: E402
import formal_fp  # noqa: E402

DESK = Path(r"C:\Users\SHAONVDEMENG\Desktop")
SRC = DESK / "Jarvis"
FORMAL = Path(r"E:\Jarvis")
CORR01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01"
IMPL01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01"
OUT = BASE / "01-site-baseline"


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 90) -> tuple[int, str, str]:
    r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, timeout=timeout)
    return (r.returncode,
            r.stdout.decode("utf-8", "replace"),
            r.stderr.decode("utf-8", "replace"))


def git(repo: Path, *args: str) -> tuple[str, int]:
    rc, out, err = run(["git", *args], cwd=repo)
    return out.strip(), rc


def source_repo_state() -> dict:
    repo = SRC.resolve()
    head, _ = git(repo, "rev-parse", "HEAD")
    branch, _ = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    diff_numstat, _ = git(repo, "diff", "--numstat")
    staged_numstat, _ = git(repo, "diff", "--cached", "--numstat")
    rc_d, diff_text, _ = run(["git", "diff"], cwd=repo)
    rc_s, staged_text, _ = run(["git", "diff", "--cached"], cwd=repo)
    untracked_raw, _ = git(repo, "ls-files", "--others", "--exclude-standard")
    untracked = [x for x in untracked_raw.splitlines() if x]
    ignored_raw, _ = git(repo, "ls-files", "--others", "--ignored", "--exclude-standard")
    ignored = [x for x in ignored_raw.splitlines() if x]
    tag_at_head, _ = git(repo, "tag", "--points-at", "HEAD")
    describe, _ = git(repo, "describe", "--tags", "--always")
    nearest_tag, _ = git(repo, "describe", "--tags", "--abbrev=0")
    tag_commit, _ = git(repo, "rev-parse", f"{nearest_tag}^{{commit}}") if nearest_tag else ("", 1)
    ahead, _ = git(repo, "rev-list", "--count", f"{nearest_tag}..HEAD") if nearest_tag else ("", 1)
    top_untracked: dict[str, int] = {}
    for u in untracked:
        k = u.split("/", 1)[0]
        top_untracked[k] = top_untracked.get(k, 0) + 1

    init_p = repo / "jarvis" / "__init__.py"
    version = None
    if init_p.is_file():
        for line in init_p.read_text(encoding="utf-8").splitlines():
            if line.startswith("__version__"):
                version = line.split("=", 1)[1].strip().strip('"').strip("'")

    key_files = ["config.toml", "launch.pyw", "app.py", "core_main.py", "inference_main.py",
                 "Jarvis.bat", "run.bat", "jarvis/__init__.py", "jarvis/config.py", "jarvis/entry.py",
                 "jarvis/cli.py", "jarvis/supervisor.py", "jarvis/isolation.py",
                 ".uishot/gate_on_verify.py", "assets/jarvis.ico"]
    key_sha = {}
    for rel in key_files:
        p = repo / rel
        key_sha[rel] = {"exists": p.is_file(),
                        "sha256": sha256(p) if p.is_file() else None,
                        "bytes": p.stat().st_size if p.is_file() else None}

    return {
        "path_requested": r"C:\Users\SHAONVDEMENG\Desktop\Jarvis",
        "path_resolved": str(repo),
        "exists": repo.is_dir(),
        "head": head,
        "branch": branch,
        "tracked_diff_bytes": len(diff_text.encode("utf-8")),
        "tracked_diff_numstat": diff_numstat,
        "staged_diff_bytes": len(staged_text.encode("utf-8")),
        "staged_diff_numstat": staged_numstat,
        "untracked_file_count": len(untracked),
        "untracked_list_sha256": hashlib.sha256("\n".join(untracked).encode("utf-8")).hexdigest(),
        "untracked_top_level": dict(sorted(top_untracked.items(), key=lambda x: -x[1])),
        "untracked_sample": untracked[:10],
        "ignored_untracked_count": len(ignored),
        "tag_at_head": [t for t in tag_at_head.splitlines() if t],
        "git_describe": describe,
        "nearest_tag": nearest_tag,
        "nearest_tag_commit": tag_commit,
        "tag_equals_head": head == tag_commit,
        "head_commits_ahead_of_tag": ahead,
        "version_string": version,
        "version_source": "jarvis/__init__.py",
        "key_files": key_sha,
    }


def formal_state() -> dict:
    root = FORMAL.resolve()
    audit_p = root / "data" / "audit.jsonl"
    audit_bytes = audit_p.read_bytes()
    audit_lines = [ln for ln in audit_bytes.decode("utf-8").splitlines() if ln.strip()]
    tail = []
    for ln in audit_lines[-3:]:
        try:
            d = json.loads(ln)
            tail.append({k: d.get(k) for k in list(d)[:8]})
        except Exception as e:  # noqa: BLE001
            tail.append({"parse_error": str(e)})
    key_files = [
        "models/Qwen3-8B-Q4_K_M.gguf",
        "runtime/llama-server.exe",
        "runtime/backend-manifest.json",
        "runtime/llama-server.log",
        "data/audit.jsonl",
        "data/audit.key",
        "data/identity.json",
        "data/memory.db",
        "data/tasks.db",
    ]
    key_sha = {}
    for rel in key_files:
        p = root / rel
        key_sha[rel] = {"exists": p.is_file(),
                        "sha256": sha256(p) if p.is_file() else None,
                        "bytes": p.stat().st_size if p.is_file() else None}
    return {
        "path_requested": r"E:\Jarvis",
        "path_resolved": str(root),
        "exists": root.is_dir(),
        "audit": {
            "path": str(audit_p),
            "bytes": len(audit_bytes),
            "sha256": hashlib.sha256(audit_bytes).hexdigest(),
            "record_count": len(audit_lines),
            "last_three_records": tail,
        },
        "key_files": key_sha,
    }


def shortcut_state() -> dict:
    lnk = DESK / "Jarvis.lnk"
    if not lnk.is_file():
        return {"exists": False, "path": str(lnk)}
    b = lnk.read_bytes()
    target_script = ""
    for off in (0, 1):
        t = b[off:].decode("utf-16-le", "ignore")
        m = re.search(r"[A-Za-z]:[\\/][^\x00\"<>|]+?launch\.pyw", t)
        if m:
            target_script = m.group(0)
            break
    target_exe = ""
    for off in (0, 1):
        t = b[off:].decode("utf-16-le", "ignore")
        m = re.search(r"[A-Za-z]:[\\/][^\x00\"<>|]+?pythonw\.exe", t)
        if m:
            target_exe = m.group(0)
            break
    st = lnk.stat()
    return {
        "exists": True,
        "path": str(lnk),
        "bytes": len(b),
        "sha256": hashlib.sha256(b).hexdigest(),
        "mtime_utc": datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_executable": target_exe.replace("\\", "/") if target_exe else None,
        "target_script": target_script,
    }


def process_state() -> dict:
    rc, out, _ = run(["tasklist", "/FO", "CSV", "/NH"])
    procs = []
    for ln in out.splitlines():
        parts = [p.strip('"') for p in ln.split('","')]
        if len(parts) >= 2 and any(k in parts[0].lower() for k in ("python", "llama-server")):
            procs.append({"image": parts[0], "pid": parts[1]})
    rc2, out2, _ = run(["netstat", "-ano"])
    listen = [ln.strip() for ln in out2.splitlines() if ":8765" in ln]
    return {"matching_processes": procs, "port_8765_lines": listen}


def acl_state() -> dict:
    sid = acl_tool.current_user_sid()
    applied = json.loads((CORR01 / "05-evidence" / "wp02-acl-applied.json").read_text(encoding="utf-8"))
    backup = json.loads((CORR01 / "04-rollback" / "acl-backup" / "formal-acl-before.json").read_text(encoding="utf-8"))
    targets = []
    for ent in applied["applied"]:
        path = ent["path"]
        p = Path(path)
        rec = {
            "path": path,
            "expected_after_sddl": ent["after"],
            "expected_before_sddl": backup["targets"].get(path, {}).get("sddl") if isinstance(backup.get("targets"), dict) else None,
            "applied_mask": ent.get("mask"),
            "applied_inherit": ent.get("inherit"),
            "exists": p.exists(),
        }
        if p.exists():
            st = p.stat()
            info = acl_tool.get_security_info(path)
            denies = acl_tool.deny_ace_for_sid(info["dacl_sddl"], sid)
            rec.update({
                "is_dir": p.is_dir(),
                "st_dev": st.st_dev,
                "st_ino": st.st_ino,
                "nlink": st.st_nlink,
                "bytes": st.st_size if p.is_file() else None,
                "dacl_sddl": info["dacl_sddl"],
                "owner_sid": info["owner_sid"],
                "control_flags": info["control_flags"],
                "inheritance_protected": info["inheritance_protected"],
                "auto_inherited": info["auto_inherited"],
                "deny_aces_for_current_user": denies,
                "matches_expected": info["dacl_sddl"] == ent["after"],
                "matches_before": info["dacl_sddl"] == rec["expected_before_sddl"],
            })
        else:
            rec["matches_expected"] = False
        targets.append(rec)
    return {
        "schema": "dlos.postcorr01.acl-state.v1",
        "captured_utc": utcnow(),
        "current_user_sid": sid,
        "target_count": len(targets),
        "all_match_expected": all(t.get("matches_expected") for t in targets),
        "mismatches": [t["path"] for t in targets if not t.get("matches_expected")],
        "note": "只读采集；本轮未修改任何 ACL。有效写权限由当前用户 SID 的显式 Deny ACE 决定；本轮未对正式对象做写入探测。",
        "targets": targets,
    }


def compare_with_history(formal_full: dict, formal: dict, shortcut: dict, src: dict, acl: dict) -> dict:
    hist_final = json.loads((CORR01 / "05-evidence" / "wp05-formal-protection-final.json").read_text(encoding="utf-8"))
    hist_before = json.loads((CORR01 / "05-evidence" / "formal-root-before.json").read_text(encoding="utf-8"))
    hist_acl = json.loads((CORR01 / "05-evidence" / "wp02-acl-applied.json").read_text(encoding="utf-8"))
    out = {
        "history_source": str(CORR01 / "05-evidence" / "wp05-formal-protection-final.json"),
        "formal_file_count_now": formal_full["file_count"],
        "formal_total_bytes_now": formal_full["total_bytes"],
        "formal_file_count_history": hist_final.get("after_file_count"),
        "formal_total_bytes_history": hist_final.get("after_total_bytes"),
        "formal_count_matches_history": formal_full["file_count"] == hist_final.get("after_file_count"),
        "formal_bytes_matches_history": formal_full["total_bytes"] == hist_final.get("after_total_bytes"),
        "audit_sha_now": formal["audit"]["sha256"],
        "audit_sha_history": hist_final.get("audit", {}).get("sha256_after"),
        "audit_matches_history": formal["audit"]["sha256"] == hist_final.get("audit", {}).get("sha256_after"),
        "audit_records_now": formal["audit"]["record_count"],
        "audit_records_history": hist_final.get("audit", {}).get("record_count"),
        "acl_targets_now": acl["target_count"],
        "acl_all_match_history_expected": acl["all_match_expected"],
        "shortcut_sha_now": shortcut.get("sha256"),
        "shortcut_matches_history": shortcut.get("target_script") ==
            json.loads((CORR01 / "05-evidence" / "desktop-shortcut-entry.json").read_text(encoding="utf-8")).get("target_script_parsed"),
        "source_head_now": src["head"],
        "source_head_history": json.loads((CORR01 / "05-evidence" / "prior-git-state.json").read_text(encoding="utf-8")).get("source", {}).get("head"),
    }
    # 逐文件与历史 formal-root-before 比对（用于解释任何差异）
    hist_files = hist_before.get("files", {})
    now_files = formal_full["files"]
    added = sorted(set(now_files) - set(hist_files))
    removed = sorted(set(hist_files) - set(now_files))
    changed = sorted(k for k in set(now_files) & set(hist_files)
                     if now_files[k]["sha256"] != hist_files[k]["sha256"] or now_files[k]["bytes"] != hist_files[k]["bytes"])
    out["vs_history_formal_before"] = {
        "history_captured_utc": hist_before.get("captured_utc"),
        "added": added, "removed": removed, "changed": changed,
        "identical": not (added or removed or changed),
    }
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    print("resolving paths...")
    assert SRC.resolve().is_dir(), SRC
    assert FORMAL.resolve().is_dir(), FORMAL

    print("collecting source repo state...")
    src = source_repo_state()

    print("hashing formal root (1,511 files / ~9.46 GB)...")
    fp = formal_fp.fingerprint(FORMAL.resolve())
    (OUT / "formal-root-before.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.formal-root.v1",
        "captured_utc": utcnow(),
        **fp,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("formal files:", fp["file_count"], "bytes:", fp["total_bytes"], "reparse:", len(fp["reparse_points"]))

    formal = formal_state()
    shortcut = shortcut_state()
    procs = process_state()
    print("collecting ACL state (22 targets, read-only)...")
    acl = acl_state()
    (OUT / "acl-state-before.json").write_text(json.dumps(acl, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    print("acl all_match_expected:", acl["all_match_expected"], "mismatches:", acl["mismatches"])

    vs = compare_with_history(fp, formal, shortcut, src, acl)
    (OUT / "site-vs-history.json").write_text(json.dumps(vs, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")

    baseline = {
        "schema": "dlos.postcorr01.site-baseline.v1",
        "captured_utc": utcnow(),
        "host": socket.gethostname(),
        "user": os.environ.get("USERNAME"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "source_repo": src,
        "formal_root": formal,
        "formal_fingerprint_summary": {
            "file_count": fp["file_count"],
            "total_bytes": fp["total_bytes"],
            "reparse_points": fp["reparse_points"],
            "non_regular": fp["non_regular"],
        },
        "desktop_shortcut": shortcut,
        "processes_and_ports": procs,
        "acl_state": {
            "target_count": acl["target_count"],
            "all_match_expected": acl["all_match_expected"],
            "mismatches": acl["mismatches"],
            "current_user_sid": acl["current_user_sid"],
        },
        "vs_history": vs,
    }
    (OUT / "site-baseline.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    print("source head:", src["head"], "branch:", src["branch"], "diff bytes:", src["tracked_diff_bytes"],
          "staged:", src["staged_diff_bytes"], "untracked:", src["untracked_file_count"])
    print("audit records:", formal["audit"]["record_count"], "sha:", formal["audit"]["sha256"][:16])
    print("shortcut:", shortcut.get("target_script"))
    print("procs:", procs["matching_processes"])
    print("vs history identical:", vs["vs_history_formal_before"]["identical"],
          "changed:", vs["vs_history_formal_before"]["changed"],
          "added:", vs["vs_history_formal_before"]["added"],
          "removed:", vs["vs_history_formal_before"]["removed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
