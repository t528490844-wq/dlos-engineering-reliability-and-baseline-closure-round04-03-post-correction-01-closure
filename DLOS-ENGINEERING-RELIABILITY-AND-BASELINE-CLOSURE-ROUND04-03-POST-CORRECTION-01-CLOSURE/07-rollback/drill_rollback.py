# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP05 独立测试环境完整回滚演练。

流程：构建模拟现场 -> 应用候选 -> 验证 -> 版本不匹配停止条件验证 -> 回滚 -> 前后 SHA 对账。
绝不触碰正式源码目录与 E:\\Jarvis。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
ROLLBACK = BASE / "07-rollback"
CAND_FILES = BASE / "06-deployment-candidate" / "candidate-files"
BACKUP = ROLLBACK / "pre-deploy-backup"
LOGS = BASE / "10-logs"
SITE = Path(r"C:\Users\SHAONVDEMENG\Desktop\Jarvis")
FORMAL = Path(r"E:\Jarvis")
TARGET = Path(r"E:\DLOS-POSTCORR01-ROLLBACK-SITE")
PY = sys.executable

sys.path.insert(0, str(BASE / "03-remediation-validation" / "candidate-code"))
from jarvis.isolation import remove_isolated_tree  # noqa: E402


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def snapshot(root: Path) -> dict:
    out = {}
    for dp, dn, fns in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for fn in fns:
            if fn.endswith((".pyc", ".pyo")):
                continue
            p = Path(dp) / fn
            out[p.relative_to(root).as_posix()] = sha256(p)
    return dict(sorted(out.items()))


def run_apply(mode: str, report_path: Path) -> tuple[int, dict]:
    r = subprocess.run([PY, "-X", "utf8", "-B", str(ROLLBACK / "apply_registered.py"),
                        "--mode", mode, "--target", str(TARGET), "--report", str(report_path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    rep = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
    return r.returncode, rep


def main() -> int:
    ROLLBACK.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    man = json.loads((ROLLBACK / "backup-manifest.json").read_text(encoding="utf-8"))
    rows = man["files"]
    ev = {"schema": "dlos.postcorr01.rollback-drill.v1", "captured_utc": utcnow(),
          "target": str(TARGET), "formal_untouched": True, "all_ok": False}

    # 0. 正式目录轻量基线
    formal_audit_before = sha256(FORMAL / "data" / "audit.jsonl")
    formal_tmp_before = (FORMAL / "tmp").exists()
    formal_logs_before = (FORMAL / "logs").exists()

    # 1. 构建模拟现场（只读复制现场最小可运行骨架 + 9 个原始登记文件）
    if TARGET.exists():
        remove_isolated_tree(TARGET, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")
    TARGET.mkdir(parents=True)
    for name in ("config.toml", "app.py", "core_main.py", "inference_main.py",
                 "launch.pyw", "Jarvis.bat", "run.bat"):
        shutil.copyfile(SITE / name, TARGET / name)
    (TARGET / "jarvis").mkdir()
    for p in sorted((SITE / "jarvis").glob("*.py")):
        shutil.copyfile(p, TARGET / "jarvis" / p.name)
    for f in rows:
        if f["site_before_exists"]:
            dst = TARGET / f["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BACKUP / f["path"], dst)
        else:
            assert not (TARGET / f["path"]).exists()
    baseline = snapshot(TARGET)
    ev["baseline_file_count"] = len(baseline)
    ev["baseline_sha256"] = hashlib.sha256("\n".join(f"{k}:{v}" for k, v in baseline.items()).encode()).hexdigest()
    print("baseline built:", len(baseline), "files", flush=True)

    # 2. 应用候选
    rc_dep, rep_dep = run_apply("deploy", ROLLBACK / "drill-deploy-report.json")
    after_deploy = snapshot(TARGET)
    dep_ok = (rc_dep == 0 and rep_dep.get("ok") is True
              and all(after_deploy.get(f["path"]) == f["candidate_sha256"] for f in rows))
    ev["deploy"] = {"rc": rc_dep, "ok": dep_ok,
                    "registered_files_matched": sum(1 for f in rows if after_deploy.get(f["path"]) == f["candidate_sha256"]),
                    "unregistered_changed": sorted(k for k in set(baseline) | set(after_deploy)
                                                   if k not in {f["path"] for f in rows}
                                                   and baseline.get(k) != after_deploy.get(k))}
    print("deploy:", ev["deploy"], flush=True)

    # 3. 验证候选行为生效（纯预检拒绝正式根）
    env = dict(os.environ)
    env.update({"JARVIS_TEST_ROOT": r"E:\Jarvis", "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1",
                "JARVIS_DEPS": r"E:\0\pydeps", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    r = subprocess.run([PY, "-X", "utf8", "-B", "launch.pyw"], cwd=str(TARGET), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    out = (r.stdout or "") + (r.stderr or "")
    r_imp = subprocess.run([PY, "-X", "utf8", "-B", "-c", "import jarvis.isolation as i; print(i.__file__)"],
                           cwd=str(TARGET), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
    ev["applied_functional_check"] = {
        "launch_formal_root_rc": r.returncode,
        "preflight_reject": "隔离预检失败" in out,
        "isolation_module_loaded_from_target": r_imp.stdout.strip().lower().startswith(str(TARGET).lower()),
        "isolation_module_path": r_imp.stdout.strip(),
    }
    ev["applied_functional_check"]["ok"] = (r.returncode == 4 and ev["applied_functional_check"]["preflight_reject"]
                                            and ev["applied_functional_check"]["isolation_module_loaded_from_target"])
    print("applied check:", ev["applied_functional_check"], flush=True)

    # 4. 版本不匹配停止条件（单文件篡改后再部署，必须零写入拒绝）
    victim = TARGET / "app.py"
    victim.write_bytes(victim.read_bytes() + b"\n# tamper-for-mismatch-drill\n")
    tamper_sha = sha256(victim)
    rc_mis, rep_mis = run_apply("deploy", ROLLBACK / "drill-mismatch-report.json")
    after_mismatch = snapshot(TARGET)
    mismatch_ok = (rc_mis == 3 and rep_mis.get("stopped_reason") == "version_mismatch_no_writes"
                   and after_mismatch["app.py"] == tamper_sha
                   and after_mismatch["launch.pyw"] == after_deploy["launch.pyw"])
    ev["version_mismatch_stop"] = {"rc": rc_mis, "stopped_reason": rep_mis.get("stopped_reason"),
                                   "no_writes": after_mismatch["app.py"] == tamper_sha, "ok": mismatch_ok}
    print("mismatch stop:", ev["version_mismatch_stop"], flush=True)
    # 恢复该登记文件为候选字节，使回滚可继续
    shutil.copyfile(CAND_FILES / "app.py", victim)

    # 5. 回滚
    rc_rb, rep_rb = run_apply("rollback", ROLLBACK / "drill-rollback-report.json")
    after_rollback = snapshot(TARGET)
    restored_exact = (after_rollback == baseline)
    ev["rollback"] = {
        "rc": rc_rb, "ok": rc_rb == 0 and rep_rb.get("ok") is True and restored_exact,
        "registered_restored": sum(1 for f in rows
                                   if (after_rollback.get(f["path"]) == f["site_before_sha256"]
                                       if f["site_before_exists"] else f["path"] not in after_rollback)),
        "added_file_removed": "jarvis/isolation.py" not in after_rollback,
        "snapshot_equal_baseline": restored_exact,
        "baseline_sha256": ev["baseline_sha256"],
        "after_rollback_sha256": hashlib.sha256("\n".join(f"{k}:{v}" for k, v in after_rollback.items()).encode()).hexdigest(),
    }
    print("rollback:", ev["rollback"], flush=True)

    # 6. 正式目录轻量复核 + 精确清理模拟现场
    ev["formal_untouched"] = (sha256(FORMAL / "data" / "audit.jsonl") == formal_audit_before
                              and (FORMAL / "tmp").exists() == formal_tmp_before
                              and (FORMAL / "logs").exists() == formal_logs_before)
    remove_isolated_tree(TARGET, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")
    ev["simulated_site_cleaned"] = not TARGET.exists()
    ev["all_ok"] = (dep_ok and ev["applied_functional_check"]["ok"] and mismatch_ok
                    and ev["rollback"]["ok"] and ev["formal_untouched"] and ev["simulated_site_cleaned"])
    (ROLLBACK / "rollback-drill.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8", newline="\n")
    print("ROLLBACK DRILL all_ok=", ev["all_ok"], flush=True)
    return 0 if ev["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
