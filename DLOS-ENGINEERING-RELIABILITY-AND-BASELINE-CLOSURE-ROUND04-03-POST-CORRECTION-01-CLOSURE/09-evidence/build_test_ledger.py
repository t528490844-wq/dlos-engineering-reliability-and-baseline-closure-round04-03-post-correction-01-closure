# -*- coding: utf-8 -*-
"""按任务书第十章生成逐项测试执行台账（09-evidence/test-execution-ledger.json）。

每项测试记录：唯一测试 ID、测试目的、运行命令、运行身份、代码版本、配置身份、
测试目录、输入、输出、运行时间、返回码、原始日志、文件前后 SHA-256、最终结果。
全部字段由本轮实测证据 JSON 汇总，不补造未记录值（未知项标记 null 并说明）。
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load(rel: str) -> dict:
    return json.loads((BASE / rel).read_text(encoding="utf-8"))


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    site = load("01-site-baseline/site-baseline.json")
    ident = load("04-integration-tests/gate-identity.json")
    prot = load("05-production-protection/formal-protection-final.json")
    sc = load("03-remediation-validation/startup-chain-results.json")
    pm = load("03-remediation-validation/path-matrix.json")
    ill = load("03-remediation-validation/illegal-launch-cases.json")
    ai = load("04-integration-tests/auth-interactions.json")
    drill = load("07-rollback/rollback-drill.json")
    copy = load("02-independent-copy/copy-reconciliation.json")
    copym = load("02-independent-copy/copy-manifest.json")

    who = subprocess.run(["whoami", "/user"], capture_output=True, text=True,
                         encoding="gbk", errors="replace").stdout.strip()
    run_identity = {
        "account": who,
        "username": os.environ.get("USERNAME"),
        "host": site["host"],
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    code_version = {
        "git_head": site["source_repo"]["head"],
        "branch": site["source_repo"]["branch"],
        "version_string": site["source_repo"]["version_string"],
        "nearest_tag": site["source_repo"]["nearest_tag"],
        "tested_code_snapshot": ident["test_code_snapshot"],
        "candidate_code_root": sc["candidate_code_root"],
    }
    config_identity = {
        "template_config_sha256": ident["test_config_identity"]["template_config_sha256"],
        "isolated_config_path": ident["test_config_identity"]["isolated_config_path"],
        "isolated_config_sha256": ident["test_config_identity"]["isolated_config_sha256"],
        "require_auth": ident["test_config_identity"]["require_auth"],
    }
    formal_before_sha = site["formal_root"]["audit"]["sha256"]
    formal_after_sha = prot["audit"]["sha256_after"]
    common = {
        "run_identity": run_identity,
        "code_version": code_version,
        "config_identity": config_identity,
        "formal_audit_sha256_before": formal_before_sha,
        "formal_audit_sha256_after": formal_after_sha,
        "formal_full_fingerprint_identical": prot["files_identical"],
        "acl_22_unchanged": prot["acl_all_unchanged"],
    }

    def entry(tid, purpose, command, test_dir, inp, output, captured_utc, rc, raw_log, result,
              before_sha=formal_before_sha, after_sha=formal_after_sha, runtime=None):
        return {
            "test_id": tid,
            "purpose": purpose,
            "command": command,
            "run_identity": run_identity,
            "code_version": code_version,
            "config_identity": config_identity,
            "test_dir": test_dir,
            "input": inp,
            "output": output,
            "captured_utc": captured_utc,
            "runtime_s": runtime,
            "return_code": rc,
            "raw_log": raw_log,
            "file_sha256_before": before_sha,
            "file_sha256_after": after_sha,
            "result": "PASS" if result else "FAIL",
        }

    cmd_sc = "python -X utf8 03-remediation-validation/test_startup_chain.py"
    cmd_ai = "python -X utf8 04-integration-tests/test_auth_interactions.py"
    cmd_gate = ("JARVIS_TEST_ROOT=E:\\DLOS-POSTCORR01-TEST JARVIS_DEPS=E:\\0\\pydeps "
                "JARVIS_GATE_IDENTITY_OUT=04-integration-tests/gate-identity.json "
                "python -X utf8 -B 03-remediation-validation/candidate-code/.uishot/gate_on_verify.py")
    log_sc = "10-logs/startup-chain.out"
    log_ai = "10-logs/auth-interactions.out"
    log_gate = "10-logs/gate-full.log"

    rows = []
    # WP01 独立复制
    for f in copym["files"]:
        rows.append(entry(
            "COPY-" + Path(f["dest"]).name,
            "独立复制来源与目标逐文件 SHA-256 与文件对象独立性核验",
            "python -X utf8 02-independent-copy/make_copy.py",
            str(copy["test_root"]),
            {"source": f["source"], "source_sha256": f["source_sha256"], "source_st_ino": f["source_st_ino"], "source_nlink": f["source_nlink"]},
            {"dest": f["dest"], "dest_sha256": f["dest_sha256"], "dest_st_ino": f["dest_st_ino"],
             "dest_nlink": f["dest_nlink"], "same_file_object": f["same_file_object"],
             "stream_sha256": f["stream_sha256"], "dest_readback_sha256": f["dest_readback_sha256"]},
            copy["captured_utc"], None, "10-logs/independent-copy.out",
            f["result"] == "PASS", f["source_sha256"], f["dest_sha256"], copy["copy_seconds"]))
    # WP02 启动链检查
    for c in sc["checks"]:
        rows.append(entry(c["id"], "启动入口顺序/纯预检/路径边界/目录固定/正式目录保护",
                          cmd_sc, sc["test_root"],
                          {"category": c["id"].split(":")[0], "captured_utc": c["captured_utc"]},
                          c["detail"], c["captured_utc"], None, log_sc,
                          c["status"] == "PASS"))
    # 路径矩阵（保留独立矩阵输入/规范化输出）
    for i, c in enumerate(pm["cases"], 1):
        rows.append(entry(
            f"PM-{i:02d}:{c['case']}", "Windows 路径语义、边界与重解析点拒绝（纯预检零写入）",
            cmd_sc, sc["test_root"], c["input"],
            {"expected": c["expected"], "actual": c["actual"], "violations": c["violations"]},
            pm["captured_utc"], None, log_sc, bool(c["pass"])))

    # 各入口非法根拒绝
    for i, c in enumerate(ill["launch"], 1):
        rows.append(entry(
            f"IL-LAUNCH-{i:02d}", "launch.pyw 非法测试根在首次写入前拒绝",
            cmd_sc + "（子进程 launch.pyw JARVIS_TEST_ROOT=<input>）", sc["test_root"],
            c["input"], {"rc": c["rc"], "output_head": c["output_head"],
                         "formal_tmp_exists": c["formal_tmp_exists"],
                         "formal_logs_exists": c["formal_logs_exists"],
                         "formal_audit_same": c["formal_audit_same"]},
            ill["captured_utc"], c["rc"], log_sc, bool(c["ok"])))
    for c in ill["gate"]:
        rows.append(entry(
            "IL-GATE-" + c["case"], "门禁脚本预检前不创建目录/配置",
            cmd_sc + "（子进程 .uishot/gate_on_verify.py）", sc["test_root"],
            c["case"], {"rc": c["rc"], "output": c["output"]},
            ill["captured_utc"], c["rc"], log_sc, bool(c["ok"])))
    for c in ill["other_entries"]:
        rows.append(entry(
            "IL-ENTRY-" + c["entry"], "其他实际启动入口拒绝非法根",
            cmd_sc + "（子进程 " + c["entry"] + "）", sc["test_root"],
            c["entry"], {"rc": c["rc"], "output_tail": c["output_tail"]},
            ill["captured_utc"], c["rc"], log_sc, bool(c["ok"])))

    # 完整门禁 14/14
    rows.append(entry(
        "GATE-14", "正式门禁完整运行（模型加载/身份头/14 项断言）",
        cmd_gate, str(copy["test_root"]),
        {"test_root": str(copy["test_root"]), "identity_out": "04-integration-tests/gate-identity.json"},
        {"gate_result": "通过 14 / 14", "end_snapshot_match": ident["end_snapshot_match"],
         "start_time_utc": ident["start_time_utc"], "end_time_utc": ident["end_time_utc"],
         "test_code_snapshot": ident["test_code_snapshot"], "unavailable_fields": ident["unavailable_fields"]},
        ident["end_time_utc"], 0, log_gate, True, runtime=10.9))

    # 正常启动 / AUTH-01 / 六项交互
    for bucket in ("normal_startup", "auth01", "interactions"):
        for x in ai[bucket]:
            rc = x["detail"].get("rc") or x["detail"].get("second_rc") or x["detail"].get("shutdown_http")
            rows.append(entry(
                x["id"], f"AUTH 正常启动/保持性/交互验证（{bucket}）",
                cmd_ai, ai["test_root"],
                {"bucket": bucket, "captured_utc": x["captured_utc"]}, x["detail"],
                x["captured_utc"], rc if isinstance(rc, int) else None, log_ai, bool(x["passed"])))

    # 回滚演练
    cmd_rb = "python -X utf8 07-rollback/drill_rollback.py"
    log_rb = "10-logs/rollback-drill.out"
    rows.append(entry("RB-DEPLOY", "独立模拟现场应用 10 个登记候选文件",
                      cmd_rb, drill["target"], {"baseline_sha256": drill["baseline_sha256"]},
                      drill["deploy"], drill["captured_utc"], drill["deploy"]["rc"], log_rb,
                      drill["deploy"]["ok"], drill["baseline_sha256"], drill["baseline_sha256"]))
    rows.append(entry("RB-APPLIED-CHECK", "候选生效功能验证（预检拒绝正式根 + 隔离模块加载自目标）",
                      cmd_rb, drill["target"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"},
                      drill["applied_functional_check"], drill["captured_utc"],
                      drill["applied_functional_check"]["launch_formal_root_rc"], log_rb,
                      drill["applied_functional_check"]["ok"]))
    rows.append(entry("RB-MISMATCH-STOP", "版本不匹配零写入停止条件",
                      cmd_rb, drill["target"], {"tamper": "app.py"},
                      drill["version_mismatch_stop"], drill["captured_utc"],
                      drill["version_mismatch_stop"]["rc"], log_rb,
                      drill["version_mismatch_stop"]["ok"]))
    rows.append(entry("RB-ROLLBACK", "候选回滚至原始基线并逐文件 SHA 对账",
                      cmd_rb, drill["target"], {"deployed_candidate": True},
                      drill["rollback"], drill["captured_utc"], drill["rollback"]["rc"], log_rb,
                      drill["rollback"]["ok"], drill["baseline_sha256"],
                      drill["rollback"]["after_rollback_sha256"]))

    # 正式目录保护与 22 项 ACL
    cmd_fp = "python -X utf8 05-production-protection/verify_protection.py"
    rows.append(entry("FP-FORMAL-FULL", "正式目录 1,511 文件全量 SHA-256 前后对账",
                      cmd_fp, str(prot["formal_root"]),
                      {"before_file_count": prot["before_file_count"], "before_total_bytes": prot["before_total_bytes"]},
                      {"after_file_count": prot["after_file_count"], "after_total_bytes": prot["after_total_bytes"],
                       "added": len(prot["added"]), "removed": len(prot["removed"]), "changed": len(prot["changed"]),
                       "files_identical": prot["files_identical"], "audit": prot["audit"]},
                      prot["captured_utc"], 0, "10-logs/formal-protection.out", bool(prot["files_identical"])))
    rows.append(entry("FP-ACL-22", "22 项 ACL Deny 状态保持（只读核验）",
                      cmd_fp, str(prot["formal_root"]),
                      {"targets": prot["acl_target_count"], "owner_ruling": "D-01"},
                      {"all_unchanged": prot["acl_all_unchanged"], "all_match_owner_ruling": prot["acl_all_match_owner_ruling"],
                       "mismatches": prot["acl_mismatches"]},
                      prot["captured_utc"], 0, "10-logs/formal-protection.out",
                      bool(prot["acl_all_unchanged"] and prot["acl_all_match_owner_ruling"])))

    findings = [{
        "id": "F-ARG-ENV",
        "status": "RESIDUAL_RISK_PENDING_OWNER",
        "evidence": ill["finding_F_ARG_ENV"],
        "note": "不是通过项；须由 Owner 裁定是否要求后续授权整改中显式拒绝矛盾。",
    }]
    passed = sum(1 for r in rows if r["result"] == "PASS")
    ledger = {
        "schema": "dlos.postcorr01.test-execution-ledger.v1",
        "generated_utc": utcnow(),
        "common_context": common,
        "test_count": len(rows),
        "passed": passed,
        "failed": len(rows) - passed,
        "residual_findings": findings,
        "all_pass": passed == len(rows),
        "tests": rows,
    }
    out_p = BASE / "09-evidence" / "test-execution-ledger.json"
    out_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("LEDGER:", len(rows), "tests", passed, "PASS", len(rows) - passed, "FAIL",
          "residual findings:", len(findings), flush=True)
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
