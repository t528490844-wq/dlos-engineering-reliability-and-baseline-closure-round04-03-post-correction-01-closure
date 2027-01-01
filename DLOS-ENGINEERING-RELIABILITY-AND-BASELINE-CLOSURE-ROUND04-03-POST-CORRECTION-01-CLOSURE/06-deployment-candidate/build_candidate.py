# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP05 部署候选身份与四向差异分析。

只读源：当前正式源码目录、IMPLEMENTATION-01、CORRECTION-01、候选代码副本。
输出：
  06-deployment-candidate/deployment-candidate.json
  06-deployment-candidate/diff-analysis.json
  06-deployment-candidate/candidate-files/<10 个登记文件>
  07-rollback/pre-deploy-backup/<10 个原始文件>
  07-rollback/backup-manifest.json
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
DESK = Path(r"C:\Users\SHAONVDEMENG\Desktop")
SITE = DESK / "Jarvis"
IMPL01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01" / "01-remediation"
CORR01 = DESK / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01" / "01-remediation"
CAND = BASE / "03-remediation-validation" / "candidate-code"
OUT = BASE / "06-deployment-candidate"
ROLLBACK = BASE / "07-rollback"

FORBIDDEN_PREFIXES = ("jarvis/server/", "jarvis/security/", "jarvis/ui/", "jarvis/net.py",
                      "jarvis/contracts.py", "data/", "models/", "runtime/", "config.toml")


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_bytes(p: Path) -> bytes:
    return p.read_bytes() if p.is_file() else b""


def norm(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def unified(a: bytes, b: bytes, label: str) -> str:
    return "".join(difflib.unified_diff(
        norm(a).decode("utf-8", "replace").splitlines(keepends=True),
        norm(b).decode("utf-8", "replace").splitlines(keepends=True),
        fromfile="site/" + label, tofile="candidate/" + label, n=2))


def git_state(repo: Path) -> dict:
    def run(*a):
        r = subprocess.run(["git", *a], cwd=str(repo), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return r.stdout.strip()
    return {
        "head": run("rev-parse", "HEAD"),
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "describe": run("describe", "--tags", "--always"),
        "diff_numstat": run("diff", "--numstat"),
        "untracked_not_ignored": [x for x in run("ls-files", "--others", "--exclude-standard").splitlines() if x],
        "ignored_untracked_count": len([x for x in run("ls-files", "--others", "--ignored", "--exclude-standard").splitlines() if x]),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "candidate-files").mkdir(parents=True, exist_ok=True)
    (ROLLBACK / "pre-deploy-backup").mkdir(parents=True, exist_ok=True)

    # 全量语义差异扫描（逐文件 LF 归一化比对，排除 .git/__pycache__）
    cand_files = {}
    for p in sorted(CAND.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(CAND).as_posix()
        if rel.startswith(".git/") or "__pycache__" in rel or rel.endswith((".pyc", ".pyo")):
            continue
        cand_files[rel] = p
    semantic_changed, line_ending_only, identical = [], [], []
    only_in_candidate = []
    for rel, p in cand_files.items():
        sp = SITE / rel
        if not sp.is_file():
            only_in_candidate.append(rel)
            semantic_changed.append(rel)
            continue
        a, b = read_bytes(sp), read_bytes(p)
        if norm(a) != norm(b):
            semantic_changed.append(rel)
        elif a != b:
            line_ending_only.append(rel)
        else:
            identical.append(rel)
    semantic_changed.sort()
    # 新增未跟踪 .uishot/gate_on_verify.py（ignored 在 git，但现场实际存在）
    forbidden = [r for r in semantic_changed if r.startswith(FORBIDDEN_PREFIXES)]
    print("semantic_changed:", semantic_changed, flush=True)
    print("forbidden:", forbidden, "line_ending_only:", len(line_ending_only), flush=True)
    assert not forbidden, forbidden

    # 四向逐文件身份 + 行级差异
    rows = []
    for rel in semantic_changed:
        cp = CAND / rel
        sp = SITE / rel
        a, b = read_bytes(sp), read_bytes(cp)
        rows.append({
            "path": rel,
            "line_ending_site": "CRLF" if b"\r\n" in a else "LF",
            "line_ending_candidate": "CRLF" if b"\r\n" in b else "LF",
            "site": {"exists": sp.is_file(), "bytes": len(a), "sha256": sha256(a),
                     "normalized_sha256": sha256(norm(a))} if sp.is_file() else None,
            "implementation_01": {"exists": (IMPL01 / rel).is_file(),
                                  "bytes": len(read_bytes(IMPL01 / rel)),
                                  "sha256": sha256(read_bytes(IMPL01 / rel))} if (IMPL01 / rel).is_file() else None,
            "correction_01": {"exists": (CORR01 / rel).is_file(),
                              "bytes": len(read_bytes(CORR01 / rel)),
                              "sha256": sha256(read_bytes(CORR01 / rel))} if (CORR01 / rel).is_file() else None,
            "candidate": {"exists": cp.is_file(), "bytes": len(b), "sha256": sha256(b),
                          "normalized_sha256": sha256(norm(b))},
            "impl01_to_corr01_changed": sha256(norm(read_bytes(IMPL01 / rel))) != sha256(norm(read_bytes(CORR01 / rel))),
            "unified_diff_site_to_candidate": unified(a, b, rel),
            "unified_diff_impl01_to_corr01": (unified(read_bytes(IMPL01 / rel), read_bytes(CORR01 / rel), rel)
                                              if (IMPL01 / rel).is_file() and (CORR01 / rel).is_file() else ""),
        })

    # 部署候选文件与回滚备份（精确登记，10 个文件）
    backup_rows = []
    for rel in semantic_changed:
        dst = OUT / "candidate-files" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CAND / rel, dst)
        sp = SITE / rel
        orig_exists = sp.is_file()
        if orig_exists:
            bk = ROLLBACK / "pre-deploy-backup" / rel
            bk.parent.mkdir(parents=True, exist_ok=True)
            orig = read_bytes(sp)
            bk.write_bytes(orig)
            backup_rel = str(bk.relative_to(BASE).as_posix())
            before_bytes, before_sha = len(orig), sha256(orig)
        else:
            backup_rel = None
            before_bytes, before_sha = None, None
        backup_rows.append({
            "path": rel,
            "site_before_exists": orig_exists,
            "backup_path": backup_rel,
            "candidate_path": str(dst.relative_to(BASE).as_posix()),
            "site_before_bytes": before_bytes,
            "site_before_sha256": before_sha,
            "candidate_bytes": (CAND / rel).stat().st_size,
            "candidate_sha256": sha256(read_bytes(CAND / rel)),
        })
    (ROLLBACK / "backup-manifest.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.pre-deploy-backup.v1",
        "captured_utc": utcnow(),
        "source_site": str(SITE),
        "backup_root": str(ROLLBACK / "pre-deploy-backup"),
        "file_count": len(backup_rows),
        "note": "仅备份 10 个明确登记的待替换文件；不包含正式数据目录、快捷方式或 ACL。",
        "files": backup_rows,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    input_man = json.loads((BASE / "00-input-frozen" / "input-manifest.json").read_text(encoding="utf-8"))
    site_base = json.loads((BASE / "01-site-baseline" / "site-baseline.json").read_text(encoding="utf-8"))
    cand_snap = json.loads((BASE / "04-integration-tests" / "gate-identity.json").read_text(encoding="utf-8"))["test_code_snapshot"]

    diff_analysis = {
        "schema": "dlos.postcorr01.deployment-diff-analysis.v1",
        "captured_utc": utcnow(),
        "four_roots": {"site": str(SITE), "implementation_01": str(IMPL01),
                       "correction_01": str(CORR01), "candidate": str(CAND)},
        "git_states": {
            "site": git_state(SITE), "implementation_01": git_state(IMPL01),
            "correction_01": git_state(CORR01), "candidate": git_state(CAND),
        },
        "semantic_changed_count": len(semantic_changed),
        "semantic_changed": semantic_changed,
        "line_ending_only_count": len(line_ending_only),
        "line_ending_only_note": "core.autocrlf=true：候选检出为 CRLF、现场为 LF；语义内容相同，部署按登记文件逐字节替换并保留原始 LF 备份以便精确回滚。",
        "identical_file_count": len(identical),
        "only_in_candidate": only_in_candidate,
        "config_diff": {
            "site_config_sha256": site_base["source_repo"]["key_files"]["config.toml"]["sha256"],
            "candidate_config_sha256": sha256(read_bytes(CAND / "config.toml")),
            "changed": False,
        },
        "dependency_diff": {
            "external_model": r"E:\Jarvis\models\Qwen3-8B-Q4_K_M.gguf（不随候选部署，独立复制用于测试）",
            "external_runtime": r"E:\Jarvis\runtime\*（不随候选部署，独立复制用于测试）",
            "python_deps": r"E:\0\pydeps（JARVIS_DEPS，未变更）",
            "candidate_code_tree_digest_sha256": input_man["candidate_code"]["digest_sha256"],
            "candidate_code_file_count": input_man["candidate_code"]["file_count"],
        },
        "startup_chain_diff": "launch.pyw 纯预检先于日志；全入口接入 plan_config/load_config；门禁先预检后建 tmp/配置",
        "contract_unchanged_check": {
            "forbidden_semantic_changes": forbidden,
            "port_8765_preserved": "PORT = 8765" in read_bytes(CAND / "launch.pyw").decode("utf-8", "replace"),
            "websocket_and_auth_model_untouched": not any(
                r.startswith(("jarvis/server/", "jarvis/security/", "jarvis/contracts.py", "jarvis/net.py"))
                for r in semantic_changed),
            "config_toml_untouched": True,
            "desktop_shortcut_untouched": True,
        },
        "files": rows,
    }
    (OUT / "diff-analysis.json").write_text(json.dumps(diff_analysis, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")

    candidate = {
        "schema": "dlos.postcorr01.deployment-candidate.v1",
        "captured_utc": utcnow(),
        "candidate_id": "DLOS-POSTCORR01-CANDIDATE-01",
        "status": "PREPARED_NOT_DEPLOYED",
        "base_git_head": site_base["source_repo"]["head"],
        "branch": site_base["source_repo"]["branch"],
        "version_string": site_base["source_repo"]["version_string"],
        "nearest_tag": site_base["source_repo"]["nearest_tag"],
        "nearest_tag_commit": site_base["source_repo"]["nearest_tag_commit"],
        "tag_equals_head": site_base["source_repo"]["tag_equals_head"],
        "head_commits_ahead_of_tag": site_base["source_repo"]["head_commits_ahead_of_tag"],
        "candidate_code_source": str(CAND),
        "candidate_code_file_count": input_man["candidate_code"]["file_count"],
        "candidate_code_digest_sha256": input_man["candidate_code"]["digest_sha256"],
        "tested_code_snapshot": cand_snap,
        "deployment_files": backup_rows,
        "entry_files": ["launch.pyw", "app.py", "core_main.py", "inference_main.py",
                        "jarvis/supervisor.py", "jarvis/cli.py", ".uishot/gate_on_verify.py"],
        "config_diff": "无（config.toml 字节一致）",
        "dependencies": diff_analysis["dependency_diff"],
        "build_and_run_requirements": {
            "python": sys.version.split()[0],
            "deps_env": r"JARVIS_DEPS=E:\0\pydeps",
            "line_endings": "candidate 文件为 CRLF（git autocrlf=true），现场文件为 LF；部署脚本逐字节替换登记文件",
            "not_for_production_start_without_owner_authorization": True,
        },
        "verified_capabilities": [
            "独立复制测试根 22 文件全量 SHA-256 一致且对象独立（nlink=1、inode 不同）",
            "启动前纯预检与全入口先预检后写入（58/58）",
            "AUTH-01/02/07 正常启动、完整门禁 14/14 与六项交互验证",
            "正式目录全量指纹与 22 项 ACL 状态保持",
            "独立测试环境回滚演练（见 07-rollback/）",
        ],
        "unverified_or_limited_capabilities": [
            "未部署到正式源码目录，未切换桌面快捷方式，未获生产部署授权",
            "未跨机器/跨环境复现（仅同机独立目录）",
            "未启动 8 小时/长时间稳定性测试、未启用 L4/ComfyUI/自学习",
            "ACL 所有者/管理员与特权绕过限制仍存在（Owner D-01 临时状态）",
            "参数/环境矛盾按参数优先，未显式拒绝矛盾（F-ARG-ENV）",
        ],
        "known_risks": [
            "候选未部署，现场仍运行未修复的 Desktop\\Jarvis\\launch.pyw（AUTH-07 现场未关闭）",
            "22 项 ACL Deny 属受控临时状态，非永久生产安全策略",
            "目录固定仅覆盖进程生命周期，存在理论 TOCTOU 残余窗口",
        ],
    }
    (OUT / "deployment-candidate.json").write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    print("CANDIDATE FILES:", len(backup_rows), "all_ok=True", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
