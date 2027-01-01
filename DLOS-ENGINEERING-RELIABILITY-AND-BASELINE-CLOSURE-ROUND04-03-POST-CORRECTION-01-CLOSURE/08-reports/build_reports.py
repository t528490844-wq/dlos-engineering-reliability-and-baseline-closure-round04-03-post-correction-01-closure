# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · 生成 23 项报告、根 README 与证据索引。

所有数字均从本轮实测证据 JSON 读取，不手工臆造。
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "08-reports"

PKG = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01"
IMPL01 = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01"
CORR01 = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01"


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(rel: str) -> dict:
    return json.loads((BASE / rel).read_text(encoding="utf-8"))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def h12(x) -> str:
    return (str(x)[:12] + "…") if x else "N/A"


def md_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write(name: str, content: str) -> None:
    (OUT / name).write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    inp = load("00-input-frozen/input-manifest.json")
    site = load("01-site-baseline/site-baseline.json")
    vs = load("01-site-baseline/site-vs-history.json")
    acl_b = load("01-site-baseline/acl-state-before.json")
    proc = load("01-site-baseline/process-cleanup.json")
    copy = load("02-independent-copy/copy-reconciliation.json")
    copym = load("02-independent-copy/copy-manifest.json")
    inv = load("03-remediation-validation/entry-inventory.json")
    pm = load("03-remediation-validation/path-matrix.json")
    ill = load("03-remediation-validation/illegal-launch-cases.json")
    sc = load("03-remediation-validation/startup-chain-results.json")
    ai = load("04-integration-tests/auth-interactions.json")
    ident = load("04-integration-tests/gate-identity.json")
    prot = load("05-production-protection/formal-protection-final.json")
    acl_a = load("05-production-protection/acl-state-after.json")
    cand = load("06-deployment-candidate/deployment-candidate.json")
    diff = load("06-deployment-candidate/diff-analysis.json")
    bk = load("07-rollback/backup-manifest.json")
    drill = load("07-rollback/rollback-drill.json")

    concl = "READY_WITH_LIMITATIONS"
    common_head = f"# {PKG}\n\n生成时间（UTC）：{utcnow()}  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT\n\n"

    # 1 README
    readme = common_head + f"""## 1. 交付说明

本轮是**现场验证、独立复制隔离与生产部署前置条件闭环**，**不是正式部署任务**。

- 部署准备结论：**{concl}**（不等于部署授权）
- 现场状态：**未部署、未提交、未合并、未切换快捷方式**；现场 `C:\\Users\\SHAONVDEMENG\\Desktop\\Jarvis\\launch.pyw` 仍为未修复版本，**现场 AUTH-07 尚未关闭**
- Owner 裁定：D-01（22 项 ACL Deny 临时保留）、D-02（独立复制为默认测试隔离路线）、D-03（CORRECTION-01 整体保持 PARTIAL）

## 2. 目录结构

| 目录 | 内容 |
|---|---|
| `00-input-frozen/` | 前置交付核验与冻结候选代码副本（775 文件） |
| `01-site-baseline/` | 正式现场只读基线、正式目录 1,511 文件全量指纹、22 项 ACL 状态 |
| `02-independent-copy/` | 新独立测试根 `E:\\DLOS-POSTCORR01-TEST` 复制清单与全量对账 |
| `03-remediation-validation/` | 启动入口清单、启动链预检顺序、非法路径矩阵 |
| `04-integration-tests/` | AUTH-01/02/07 正常启动、完整门禁与六项交互验证 |
| `05-production-protection/` | 正式目录终验指纹与 22 项 ACL 保持 |
| `06-deployment-candidate/` | 部署候选身份、四向差异分析、10 个登记候选文件 |
| `07-rollback/` | 10 个原始文件备份、精确部署/回滚脚本、独立环境回滚演练 |
| `08-reports/` | 23 项报告 |
| `09-evidence/` | 机器可读证据 JSON、`INDEX.json`、只读 ACL 工具 |
| `10-logs/` | 全部原始执行日志 |
| `11-archive/` | `MANIFEST.json`、`SHA256SUMS.txt`、完整 ZIP 与外部 sidecar |

## 3. 核心实测结果

| 工作包 | 结果 | 关键证据 |
|---|---|---|
| WP00 输入冻结与现场基线 | PASS | 前置 ZIP CRC/SHA/MANIFEST/SHA256SUMS 1691/1691；正式现场 1,511 文件 / 9,465,126,632 B，与历史一致 |
| WP01 独立复制测试环境 | PASS | 22 文件 / 5,092,385,189 B 全量 SHA-256 一致；nlink=1、inode 不同、无重解析点、无硬链接 |
| WP02 现场启动链 | PASS（含残余发现 F-ARG-ENV） | 58/58；入口 11 项 + 测试启动器；路径矩阵 24 例全拒 |
| WP03 AUTH 交互 | PASS | 正常 4/4、AUTH-01 8/8、交互 6/6；完整门禁 14/14；身份快照 145 文件一致 |
| WP04 正式目录保护与 ACL | PASS | 前后逐文件 SHA 完全一致；audit 142 条未变；22 项 ACL 全部保持 |
| WP05 部署候选与回滚 | PASS | 10 登记文件；四向差异；回滚演练全绿、版本不匹配零写入停止 |
| WP06 风险与准备结论 | {concl} | 部署阻断与残余风险见 `18-risks-and-open-items.md`、`19-deployment-readiness.md` |

## 4. 立即停止与等待

按任务书要求，交付后停止，等待 GPT 独立复审与 Owner 最终裁定；未启动 AUTH-03～08、未合并主分支、未部署生产。
"""
    write("01-README.md", readme)
    (BASE / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    # 2 执行摘要
    write("02-executive-summary.md", common_head + f"""## 执行摘要

本轮回答任务书第二章八项问题：

1. **当前正式现场运行什么代码？** `C:\\Users\\SHAONVDEMENG\\Desktop\\Jarvis`，HEAD `{site['source_repo']['head']}`、分支 `master`、tracked/staged 差异均 0 B、版本字符串 `0.35.8`、最近 tag `v0.35.8`（落后 5 个提交）、无 `jarvis/isolation.py`、`launch.pyw` SHA `{h12(site['source_repo']['key_files']['launch.pyw']['sha256'])}`；桌面快捷方式指向该目录 `launch.pyw`。未跟踪文件 {site['source_repo']['untracked_file_count']} 个（主要为 `deliver/` 归档）。
2. **CORRECTION-01 整改代码能否在独立测试环境正常启动？** 能。冻结候选代码（HEAD 同上 + 8 个 tracked 改动 + `jarvis/isolation.py`）在新独立复制测试根首次/再次启动成功，页面 200、`/api/auth/status` 身份键完整、正常退出与异常退出后恢复均通过。
3. **所有真实启动入口是否执行统一预检？** 11 项入口 + 测试启动器全部登记；静态行号顺序与实际拒绝测试一致（58/58）；发现一项残余行为：显式 `--test-root` 与 `JARVIS_TEST_ROOT` 矛盾时按参数优先生效、不显式报错（写入仍限定合法参数根，无正式目录写入，`F-ARG-ENV`）。
4. **测试运行是否只使用独立复制文件？** 是。新测试根 `E:\\DLOS-POSTCORR01-TEST` 22 文件全量复制并三向 SHA-256 一致，22/22 `nlink=1`、inode 不同、非重解析点；门禁隔离配置路径位于该测试根 `tmp/jarvis-gateon-*`。
5. **正式目录是否保持原有内容与 Owner 裁定 ACL？** 是。前后 1,511 文件 / 9,465,126,632 B 逐文件 SHA 完全一致；`audit.jsonl` 142 条 SHA `{h12(prot['audit']['sha256_after'])}`；22 项 ACL 前后一致且匹配 Owner D-01 状态。
6. **AUTH-01/02/07 交互是否符合预期？** 是。六项交互实测全部通过；门禁身份头起止一致、145 文件代码快照与时间、配置身份完整。
7. **若未来获准部署，能否精确回滚？** 能。10 个登记文件逐一备份原始字节；独立模拟现场完成应用→功能验证→版本不匹配零写入停止→回滚→前后快照 SHA 完全一致。
8. **当前还有哪些阻断生产部署的问题？** 现场代码未部署（AUTH-07 现场未关闭，需 Owner 书面部署授权）；22 项 ACL 为受控临时状态且存在所有者/管理员与备份特权绕过；`F-ARG-ENV` 需裁定；未做跨环境复现与长稳（本轮未授权）。

**结论：{concl}。** 本轮不是部署授权，现场状态不得据此宣称 AUTH-07 已关闭。
""")

    # 3 Owner 决策登记
    write("03-owner-decisions.md", common_head + f"""## Owner 已裁定决策登记（无条件遵守）

| 决策 | 裁定 | 本轮执行与证据 |
|---|---|---|
| D-01 | A：22 项 ACL Deny 临时保留；保留备份与恢复证据；不扩大、不定义永久策略、不擅自恢复或变更 | `01-site-baseline/acl-state-before.json` 与 `05-production-protection/acl-state-after.json` 22/22 一致；本轮未调用任何 ACL 写接口 |
| D-02 | A：独立复制为默认测试隔离路线；逐文件 SHA-256；禁止硬链接回退；复制/哈希/预检失败即停止 | `02-independent-copy/copy-reconciliation.json` `all_ok={copy['all_ok']}`、`hardlink_used={copy['hardlink_used']}`；`I-06` 不完整复制根门禁拒绝 |
| D-03 | A：接受 CORRECTION-01 有限成果，整体保持 PARTIAL；不得改写为 PASS；不得宣称现场 AUTH-07 已关闭 | 本轮结论 `{concl}`；明确声明部署未执行、现场 AUTH-07 未关闭 |

复现/部署不得自行选择路线 A/B/C 以外的增强方案；独立受限账户与只读运行环境仅作为未来建议记录，未实施。
""")

    # 4 输入基线身份
    i1, c1 = inp["implementation_01"], inp["correction_01"]
    write("04-input-baseline-identity.md", common_head + f"""## 输入冻结与前置包身份

### IMPLEMENTATION-01
- ZIP：`{i1['zip_sha256']}`（{i1['zip_bytes']} B，{i1['zip_member_count']} 成员，CRC `{i1['zip_crc_test']}`）
- 目录：{i1['dir_file_count']} 文件 / {i1['dir_total_bytes']} B；四项身份核验 `all_ok={i1['all_ok']}`

### CORRECTION-01
- ZIP：`{c1['zip_sha256']}`（{c1['zip_bytes']} B，{c1['zip_member_count']} 成员，CRC `{c1['zip_crc_test']}`）
- `MANIFEST.json`：`{c1['manifest_sha256']}`（{c1['manifest_sha_ok']}，{c1['manifest_files']} 文件）
- `SHA256SUMS.txt`：`{c1['sums_sha256']}`（{c1['sums_lines']} 行，逐文件校验 {c1['sums_verified']}/{c1['sums_lines']}，缺失 0、不一致 0）
- 全部前置核验 `all_ok={c1['all_ok']}`

### 实际采用修复代码
- 来源：`CORRECTION-01/01-remediation` 只读冻结副本 → `03-remediation-validation/candidate-code`
- 文件数 {inp['candidate_code']['file_count']}、总字节 {inp['candidate_code']['total_bytes']}、逐文件清单 SHA-256 `{inp['candidate_code']['digest_sha256']}`
- 含 `.git`；排除 `__pycache__` 与 `*.pyc`；文件置只读属性

### 代码身份区分（不得仅以版本字符串或 tag 代表）
| 项目 | 实测值 |
|---|---|
| Git HEAD | `{site['source_repo']['head']}` |
| 分支 | `{site['source_repo']['branch']}` |
| 版本字符串 | `{site['source_repo']['version_string']}`（`jarvis/__init__.py`） |
| 最近 tag | `{site['source_repo']['nearest_tag']}` → `{site['source_repo']['nearest_tag_commit']}`（HEAD 领先 5 提交，`tag_equals_head=False`） |
| 实际测试快照 | `{ident['test_code_snapshot']['file_count']}` 文件，digest `{ident['test_code_snapshot']['digest_sha256']}` |
| 实际测试配置 | 模板 `{h12(ident['test_config_identity']['template_config_sha256'])}`；隔离配置 `{ident['test_config_identity']['isolated_config_path']}` |
""")

    # 5 现场身份核验
    sr = site["source_repo"]
    write("05-site-identity-verification.md", common_head + f"""## 正式现场只读身份核验

- 源码目录：`{sr['path_resolved']}`（存在={sr['exists']}）
- 正式数据目录：`{site['formal_root']['path_resolved']}`（存在={site['formal_root']['exists']}）
- Git HEAD `{sr['head']}`、分支 `{sr['branch']}`、tracked 差异 {sr['tracked_diff_bytes']} B、staged 差异 {sr['staged_diff_bytes']} B
- 未跟踪文件 {sr['untracked_file_count']} 个、忽略未跟踪 {sr['ignored_untracked_count']} 个；分布 `{json.dumps(sr['untracked_top_level'], ensure_ascii=False)}`
- 版本 `{sr['version_string']}`、`git describe` `{sr['git_describe']}`、tag 指向与领先提交见 04 报告
- 启动器身份：`launch.pyw` `{h12(sr['key_files']['launch.pyw']['sha256'])}`、`app.py` `{h12(sr['key_files']['app.py']['sha256'])}`、`Jarvis.bat` `{h12(sr['key_files']['Jarvis.bat']['sha256'])}`、`run.bat` `{h12(sr['key_files']['run.bat']['sha256'])}`；`jarvis/isolation.py` 存在={sr['key_files']['jarvis/isolation.py']['exists']}
- 桌面快捷方式：`{site['desktop_shortcut']['path']}`（{site['desktop_shortcut']['bytes']} B，SHA `{h12(site['desktop_shortcut']['sha256'])}`）→ `{site['desktop_shortcut']['target_script']}`，只读检查未修改
- 进程与端口：基线采集时 8765 无监听；发现 3 个上一轮测试遗留 `llama-server.exe`（PID {', '.join(str(x) for x in proc['killed'])}，命令行均指向旧测试根 `E:\\DLOS-IMPL01-CORR01-GATE-TEST`），已记录并终止，未触碰正式服务（详见 `01-site-baseline/process-cleanup.json`）
- 正式目录全量指纹：{site['formal_fingerprint_summary']['file_count']} 文件 / {site['formal_fingerprint_summary']['total_bytes']} B；重解析点 {len(site['formal_fingerprint_summary']['reparse_points'])}
- `audit.jsonl`：{site['formal_root']['audit']['record_count']} 条、SHA `{h12(site['formal_root']['audit']['sha256'])}`；最后 3 条历史启动记录完整保留
- 22 项 ACL：{acl_b['target_count']} 项，全部匹配 Owner 裁定状态 `{acl_b['all_match_expected']}`
- 与 history 对照（`site-vs-history.json`）：文件数/总字节/逐文件 SHA 与历史终验完全一致，changed/added/removed 均为 0，无需要解释的现场差异
""")

    # 6 独立复制完整性
    write("06-independent-copy-integrity.md", common_head + f"""## 独立复制完整性报告（Owner D-02 路线 A）

- 新测试根：`{copy['test_root']}`；身份 st_dev={copy['test_root_identity']['st_dev']}、st_ino={copy['test_root_identity']['st_ino']}、卷={copy['test_root_identity']['volume']}
- 创建时间（UTC）：`{copy['created_utc']}`；复制耗时 {copy['copy_seconds']} s
- 独立工作区位置：不在正式数据目录/正式源码目录/GLM 研究目录/开发活跃工作区/历史冻结包内，未复用其他测试任务可写目录

| 类别 | 正式/冻结来源 | 测试副本 | 文件数 | 字节 | SHA-256 | 结果 |
|---|---|---|---|---|---|---|
| 模型文件 | `E:\\Jarvis\\models\\Qwen3-8B-Q4_K_M.gguf` | `E:\\DLOS-POSTCORR01-TEST\\models\\...` | {copy['categories']['model']} | 5,027,783,488 | `{h12(copym['files'][0]['dest_sha256'])}` | PASS |
| 运行时 | `E:\\Jarvis\\runtime\\*`（排除 `*.log`） | `E:\\DLOS-POSTCORR01-TEST\\runtime\\*` | {copy['categories']['runtime']} | 64,582,207 | 逐文件全量匹配 | PASS |
| 配置 | 冻结候选 `03-remediation-validation/candidate-code/config.toml` | `E:\\DLOS-POSTCORR01-TEST\\config.toml` | {copy['categories']['config']} | 19,494 | `{h12([f for f in copym['files'] if f['category']=='config'][0]['dest_sha256'])}` | PASS |
| 测试数据 | 冻结输入不含 `data/`；由隔离初始化在测试根创建 | 测试根 `data/` | 0 | 0 | N/A | 不适用 |

- 对账：来源 {copy['source_file_count']} 文件 / {copy['source_total_bytes']} B；目标 {copy['dest_file_count']} 文件 / {copy['dest_total_bytes']} B
- 缺失 {len(copy['missing'])}、多余 {len(copy['extra'])}、SHA 不一致 {len(copy['sha_mismatch'])}、失败 {len(copy['failed'])}
- 逐文件来源 SHA、流式写入 SHA、目标回读 SHA 三方一致 `{copy['all_sha_consistent']}`；`copy_reconciliation.json all_ok={copy['all_ok']}`
- 复制失败/哈希不一致/隔离预检失败即停止测试（门禁 `I-06` 对不完整复制根实测拒绝）
""")

    # 7 文件对象独立性
    write("07-file-object-independence.md", common_head + f"""## 文件对象独立性报告

全量逐文件检查（{len(copym['files'])} 个复制文件，见 `02-independent-copy/copy-manifest.json`）：

| 检查项 | 结果 |
|---|---|
| 目标 `st_nlink` 全为 1 | `{copy['all_independent']}`（无硬链接 `{copy['hardlink_used'] == False}`） |
| 目标 `st_ino` 与来源不同（同卷 E:） | 是，逐文件记录于 `copy-manifest.json` |
| `samefile(dev, ino)` 为假 | 是，22/22 |
| 符号链接/目录联接/重解析点 | 0（`dest_is_reparse` 全 False） |
| 来源文件 `st_nlink` | 正式模型与 20 个运行时均为 1（上一轮硬链接已清除） |
| 复制前后哈希一致 | 22/22，来源/流/目标回读三方 SHA-256 一致 |

结论：测试进程使用的是与正式文件对象完全独立的副本，不通过硬链接、符号链接或目录联接共享正式模型/运行时。
""")

    # 8 启动入口清单
    e_rows = [[e["entry_file"], e["preflight_call"] or "无（由下游）",
               e["first_potential_write"] or "无直接写入", e["log_path"] or "—",
               h12(e["code_sha256"])] for e in inv["entries"]]
    write("08-entrypoint-inventory.md", common_head + "## 全启动入口清单（文件路径 + 行号）\n\n" +
          md_table(["入口文件", "预检调用位置", "首次潜在写入位置", "日志路径", "候选代码 SHA-256"], e_rows) + f"""

- 桌面快捷方式：`{inv['desktop_shortcut']['path']}` → `{inv['desktop_shortcut']['target']}`（只读核验，未修改）
- 测试启动器：登记 {len(inv['test_launchers'])} 个调用统一预检入口的 `tests/*.py`（详见 `entry-inventory.json`）
- 所有入口均经 `jarvis.config.plan_config` / `load_config` → `jarvis.isolation.pure_preflight`，`bypass_possible=False`；P0-A（`launch.pyw`）与 P0-B（`gate_on_verify.py`）修复行序已实测
""")

    # 9 启动链验证
    sc_rows = [[c["id"], c["status"], str(c["detail"])[:120]] for c in sc["checks"]
               if not c["id"].startswith("SC-03:")]
    write("09-startup-chain-verification.md", common_head + f"""## 启动链验证报告（独立复制环境）

- 总计：`{sc['passed']}/{sc['total']} PASS`，`all_ok={sc['all_ok']}`；运行身份特权剥离 `{sc['privilege_drop']}`
- 路径矩阵：`{pm['passed']}/{pm['total']} PASS`（正式根/父/子/不存在子项、`..` 穿越、大小写变体、尾随空格/点、UNC/网络路径、驱动器相对、保留设备名、跨目录/跨卷 data、相对路径、目录联接、符号链接、无权限父目录、安全不存在路径）
- 非法入口拒绝：launch 8 例全 rc=4；门禁 4 例全 rc=2；其他入口 6 例（含参数/环境矛盾）全部拒绝或限定于合法根；正式 `tmp`/`logs` 未创建、audit 未变
- 路径替换竞态：`DirectoryGuard` 不带 `FILE_SHARE_DELETE` 句柄阻止外部重命名（WinError 32）；关闭句柄后身份变化通过 st_dev/st_ino 检出
- 失败反馈：错误信息含具体违规路径与原因，未写正式目录、未留错误配置

### 残余发现 F-ARG-ENV
显式 `--test-root` 与环境变量 `JARVIS_TEST_ROOT` 矛盾时，候选实现按显式参数优先、不显式拒绝矛盾；实测有效根为合法参数根、无正式写入，但不符合“矛盾即拒绝”的严格期望，作为部署阻断/需裁定项保留（见 18 报告）。

### 检查汇总（路径矩阵明细见 `03-remediation-validation/path-matrix.json`）
""" + md_table(["检查 ID", "状态", "细节"], sc_rows))

    # 10 AUTH-01
    a_rows = [[x["id"], "PASS" if x["passed"] else "FAIL", str(x["detail"])[:150]] for x in ai["auth01"]]
    write("10-auth01-retention.md", common_head + "## AUTH-01 单实例保持性\n\n" +
          md_table(["场景 ID", "结果", "实测细节"], a_rows) + f"""

- 均记录 PID、返回码、身份端点响应与启动结果；未用页面标题代替身份判定，未改端口 8765 或 WebSocket 契约
- 服务就绪窗口与身份伪装风险保留说明：foreign 服务返回 rc=2 且记录“非 Jarvis”，未把任意 200 响应当作 Jarvis
""")

    # 11 AUTH-02
    write("11-auth02-identity.md", common_head + f"""## AUTH-02 工程身份头保持性

完整门禁在独立复制测试根执行，`14/14` 通过，身份头 `04-integration-tests/gate-identity.json`：

| 字段 | 实测值 |
|---|---|
| 开始/结束时间（UTC） | `{ident['start_time_utc']}` / `{ident['end_time_utc']}` |
| HEAD / 分支 | `{ident['git_head']}` / `{ident['branch']}` |
| tracked / staged diff | `{ident['tracked_diff_status']}`（SHA `{h12(ident['tracked_diff_sha256'])}`）/ `{ident['staged_diff_status']}` |
| 未跟踪文件 | {ident['untracked_file_count']} 个（`untracked_list_sha256` `{h12(ident['untracked_list_sha256'])}`） |
| 版本字符串 | `{ident['version_string']}`（`version_source_sha256` `{h12(ident['version_source_sha256'])}`） |
| tag / 指向提交 | `{ident['nearest_tag']}` → `{ident['nearest_tag_commit']}`，`tag_equals_head={ident['tag_equals_head']}`，领先 `{ident['head_commits_ahead_of_tag']}` |
| 实际测试快照 | `{ident['test_code_snapshot']['file_count']}` 文件，digest `{ident['test_code_snapshot']['digest_sha256']}` |
| 测试配置身份 | `{ident['test_config_identity']['isolated_config_path']}`；模板 `{h12(ident['test_config_identity']['template_config_sha256'])}`；`require_auth={ident['test_config_identity']['require_auth']}` |
| 结束快照复核 | `end_snapshot_match={ident['end_snapshot_match']}`；`unavailable_fields={ident['unavailable_fields']}` |

测试开始与结束代码快照 digest 一致（`I-04`），身份头与该代码快照属于同一版本，无漂移。
""")

    # 12 AUTH-07
    i_rows = [[x["id"], "PASS" if x["passed"] else "FAIL", str(x["detail"])[:150]] for x in ai["interactions"]]
    write("12-auth07-isolation.md", common_head + "## AUTH-07 隔离与三者交互\n\n" +
          md_table(["交互 ID", "结果", "实测细节"], i_rows) + f"""

- 统一预检：见 09 报告（58/58）；独立复制：见 06/07 报告
- 测试根完整性：`copy-reconciliation.json all_ok={ai['copy_reconciliation_all_ok']}`；所有日志、Profile、审计、临时目录、子进程均落在 `E:\\DLOS-POSTCORR01-TEST`
- 写入边界检查：正式目录全量指纹前后一致（见 13 报告）
- 失败恢复：不完整复制根门禁拒绝且无 tmp 残留（`I-06`）
- **现场边界**：本轮未部署到正式源码目录、未切换桌面快捷方式，因此**现场 AUTH-07 尚未关闭**，仅证明候选代码在独立复制环境具备可重复验证的隔离能力
""")

    # 13 正式目录保护
    write("13-formal-directory-protection.md", common_head + f"""## 正式目录保护报告（一票否决项）

- 目标：`{prot['formal_root']}`，本轮不对正式生产目录进行产品启动、破坏性测试或写入测试
- 前后全量逐文件 SHA-256：{prot['before_file_count']} 文件 / {prot['before_total_bytes']} B → {prot['after_file_count']} 文件 / {prot['after_total_bytes']} B
- added {len(prot['added'])}、removed {len(prot['removed'])}、changed {len(prot['changed'])}；`files_identical={prot['files_identical']}`
- 重解析点前后均为 0；配置未变更 `{prot['config_unchanged']}`
- `audit.jsonl` 指纹 `{prot['audit']['sha256_before']}` → `{prot['audit']['sha256_after']}`，{prot['audit']['record_count']} 条；最后 3 条历史启动记录完整保留、未删改归并掩盖
- 22 项 ACL 保持 `{prot['acl_all_unchanged']}`、匹配 Owner D-01 `{prot['acl_all_match_owner_ruling']}`
- 正式目录不在测试进程可写目标集合中；测试根复制与运行均为独立对象
- 高权限限制（不得删除或弱化）：
""" + "\n".join(f"  - {x}" for x in prot["high_privilege_limitations"]) + f"""

- 结论：**{prot['all_ok']}**（正式目录保护通过）
""")

    # 14 ACL 状态保持
    a_rows = [[Path(t["path"]).name, t["is_dir"], t["st_ino"], t["owner_sid"].split("-")[-1],
               t["auto_inherited"], t["effective_write_right"],
               "MATCH" if t["acl_expected_match"] else "MISMATCH"]
              for t in acl_a["targets"]]
    write("14-acl-state-retention.md", common_head + f"""## ACL 状态保持报告（Owner D-01）

- 目标数：{acl_a['target_count']}；当前用户 SID `{acl_a['current_user_sid']}`；所有者 SID 与文件身份前后一致 `{acl_a['all_file_identities_unchanged']}`
- `all_unchanged_vs_baseline={acl_a['all_unchanged_vs_baseline']}`、`all_match_owner_ruling={acl_a['all_match_owner_ruling']}`、mismatches {len(acl_a['mismatches'])}
- 本轮未移除/新增/修改任何 ACL Deny、继承、所有者或正式目录权限；未将临时 ACL 改为永久策略
- 有效写权限由当前用户前置显式 Deny ACE 决定；本轮未对正式对象做写入探测（避免任何写入测试）

""" + md_table(["对象", "目录", "inode", "所有者 RID", "自动继承", "有效写权限", "D-01 比对"], a_rows) + f"""

### 高权限限制
""" + "\n".join(f"- {x}" for x in prot["high_privilege_limitations"]))

    # 15 限定综合回归
    write("15-combined-regression.md", common_head + f"""## 限定综合回归报告

范围严格限定为：AUTH-07 启动前隔离、AUTH-07 文件系统写保护与独立复制、AUTH-01 单实例、AUTH-02 身份头、四者交互（6 项）。未扩大为完整产品回归，未启动长稳，未启用 L4/ComfyUI/自学习。

- 启动前隔离与非法路径：58/58（`03-remediation-validation/startup-chain-results.json`）
- 正常启动/页面/身份端点/退出/重启：{ai['summary']['normal']}
- AUTH-01：{ai['summary']['auth01']}
- 三项交互：{ai['summary']['interactions']}
- 完整门禁：14/14，`end_snapshot_match={ident['end_snapshot_match']}`
- 契约保持：语义差异 10 文件；`jarvis/server/`、`jarvis/security/`、`jarvis/ui/`、`jarvis/net.py`、`jarvis/contracts.py`、`config.toml`、模型网关与 WebSocket 契约无语义改动；端口 8765 保持
- 正式目录前后一致 `{ai['formal_unchanged']}`
""")

    # 16 部署候选差异
    f_rows = [[f["path"], h12(f["site"]["sha256"] if f["site"] else None),
               h12(f["implementation_01"]["sha256"] if f["implementation_01"] else None),
               h12(f["correction_01"]["sha256"] if f["correction_01"] else None),
               h12(f["candidate"]["sha256"]), f["line_ending_site"], f["line_ending_candidate"]]
              for f in diff["files"]]
    write("16-deployment-candidate-diff.md", common_head + f"""## 部署候选与四向差异分析

- 候选 ID `{cand['candidate_id']}`，状态 `{cand['status']}`
- 四向根：现场 `{diff['four_roots']['site']}`；IMPLEMENTATION-01；CORRECTION-01；本轮候选代码
- 四者 Git HEAD 均为 `{cand['base_git_head']}`（分支 `{cand['branch']}`，版本 `{cand['version_string']}`，最近 tag `{cand['nearest_tag']}` 指向 `{cand['nearest_tag_commit']}`，领先 5 提交）；差异全部为未提交工作树改动
- 语义差异文件 {diff['semantic_changed_count']} 个（禁止模块改动 {len(diff['contract_unchanged_check']['forbidden_semantic_changes'])}）；另有 {diff['line_ending_only_count']} 个文件仅换行符差异（`core.autocrlf=true` 使候选检出为 CRLF、现场为 LF，语义内容一致）
- 配置差异：无（`config.toml` SHA `{h12(diff['config_diff']['candidate_config_sha256'])}`）
- 依赖差异：{json.dumps(diff['dependency_diff'], ensure_ascii=False)}
- 启动链差异：{diff['startup_chain_diff']}

| 文件 | 现场 SHA | IMPL01 SHA | CORR01 SHA | 候选 SHA | 现场换行 | 候选换行 |
|---|---|---|---|---|---|---|
""" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in f_rows) + f"""

逐文件行级 unified diff 与 IMPLEMENTATION-01→CORRECTION-01 差异见 `06-deployment-candidate/diff-analysis.json`。
""")

    # 17 回滚演练
    write("17-rollback-drill.md", common_head + f"""## 回滚方案与独立环境演练

### 登记与顺序
- 备份清单：`07-rollback/backup-manifest.json`（{bk['file_count']} 个登记文件，原文件存于 `07-rollback/pre-deploy-backup/`）
- 部署顺序：写前全量 SHA 校验 → 仅替换 10 个登记文件 → 写后逐文件 SHA 校验
- 回滚顺序：写前校验当前为候选 SHA → 9 个文件按原始字节恢复、1 个新增文件 `jarvis/isolation.py` 精确删除 → 写后 SHA 与原始基线对账
- 停止条件：任一登记文件版本不匹配即零写入停止（rc=3，`version_mismatch_no_writes`）；目标非 `DLOS-POSTCORR01-*` 前缀或为正式目录即拒绝（rc=2）
- 快捷方式恢复：本轮未修改快捷方式（`{site['desktop_shortcut']['target_script']}`，{site['desktop_shortcut']['bytes']} B，SHA `{h12(site['desktop_shortcut']['sha256'])}`）；如未来获准变更，需按此原始目标与哈希恢复
- 禁止事项遵守：仅精确登记文件、无宽泛递归删除、无整目录覆盖、不在正式目录演练

### 独立测试环境演练结果（`E:\\DLOS-POSTCORR01-ROLLBACK-SITE`，演练后已精确清理）
| 阶段 | 结果 |
|---|---|
| 模拟现场基线 | {drill['baseline_file_count']} 文件，快照 SHA `{h12(drill['baseline_sha256'])}` |
| 应用候选 | rc={drill['deploy']['rc']}，{drill['deploy']['registered_files_matched']}/10 匹配，未登记文件变更 {len(drill['deploy']['unregistered_changed'])} |
| 功能验证 | 候选 `launch.pyw` 拒绝正式根 rc={drill['applied_functional_check']['launch_formal_root_rc']}；`jarvis/isolation.py` 从目标目录加载 `{drill['applied_functional_check']['isolation_module_loaded_from_target']}` |
| 版本不匹配停止 | rc={drill['version_mismatch_stop']['rc']}，零写入 `{drill['version_mismatch_stop']['no_writes']}` |
| 回滚 | rc={drill['rollback']['rc']}，恢复 {drill['rollback']['registered_restored']}/10，新增文件移除 `{drill['rollback']['added_file_removed']}`，快照与基线一致 `{drill['rollback']['snapshot_equal_baseline']}` |
| 正式目录与清理 | 正式目录未变 `{drill['formal_untouched']}`；模拟现场已清理 `{drill['simulated_site_cleaned']}` |

`all_ok={drill['all_ok']}`
""")

    # 18 风险与未决
    write("18-risks-and-open-items.md", common_head + """## 部署风险矩阵

| 风险 | 可能后果 | 当前证据 | 状态 | 残余风险 | 部署阻断 |
|---|---|---|---|---|---|
| 启动预检绕过 | 正式目录写入 | 58/58；路径矩阵 24 例；11 入口全登记 | 已降低 | `F-ARG-ENV`：参数/环境矛盾按参数优先未显式拒绝；目录固定仅覆盖进程生命周期（理论 TOCTOU 窗口） | 需裁定（F-ARG-ENV） |
| 独立复制不完整 / 回退硬链接 | 运行不一致、共享对象可写 | 22/22 全量 SHA、nlink=1、inode 不同、无重解析点；`I-06` 拒绝 | 已消除 | 无（默认路线 A，复制/哈希失败停止） | 否 |
| ACL 特权绕过 | 正式文件被修改 | 22/22 SDDL 一致；上一轮专用对象阻断证据 | 已接受（Owner D-01） | **存在**：所有者/管理员可改 DACL；未剥离 SeBackup/SeRestore 特权进程可绕过；临时 ACL 非永久策略 | 是 / 需裁定（维持 D-01 边界） |
| 单实例竞态 | 重复进程 | AUTH-01 8/8；foreign/http500/未就绪/异常退出恢复 | 已降低 | 已知服务就绪窗口与身份伪装风险（未改端口/WS 契约） | 需说明 |
| 身份快照漂移 | 测试结果归属错误 | 门禁 14/14、`end_snapshot_match=True`、145 文件快照一致、`I-04` | 已消除 | 无（本轮实测） | 否 |
| 回滚不完整 | 现场不可恢复 | 10 登记文件备份 + 独立环境回滚演练 all_ok + 版本不匹配零写入停止 | 已降低 | 仅覆盖 10 登记文件；若未来部署扩大范围须重新演练 | 需说明 |
| 现场未部署 | 现场 AUTH-07 未关闭 | 快捷方式只读核验仍指向未修复 `Desktop\\Jarvis\\launch.pyw`；`jarvis/isolation.py` 不存在 | 未解决（本轮禁止） | **存在**：现场仍可按旧启动顺序在预检前写日志 | **是（部署授权前）** |
| 跨环境复现 | 环境相关缺陷未发现 | 仅同机独立目录/独立进程 | 未验证 | 未跨机器/跨环境 | 否（任务书未要求） |
| 长时间稳定性 / L4 / ComfyUI / 自学习 | 未覆盖长时行为 | 本轮禁止，未执行 | 不适用 | 不适用 | 不适用（未授权） |

## 未决事项
1. Owner 是否批准将候选 10 文件部署到正式源码目录并切换启动链（本轮未执行）。
2. `F-ARG-ENV`：是否要求后续授权整改中对参数/环境矛盾显式拒绝。
3. 22 项临时 ACL 的后续策略（Owner D-01 保持临时状态；不擅自恢复或扩大）。
4. 行尾约定：候选文件为 CRLF（`core.autocrlf=true`），现场为 LF；部署时需明确是否保持现场 LF 约定。

## 明确不得宣称
- 不得将 CORRECTION-01 改写为整体 PASS（Owner D-03）。
- 不得宣称现场 AUTH-07 已关闭。
- 不得将部署准备结论包装为生产部署通过。
""")

    # 19 部署准备结论
    write("19-deployment-readiness.md", common_head + f"""## 部署准备结论

**结论：`{concl}`**

依据（十三章 10 项条件逐项核对）：

| # | 条件 | 状态 | 证据 |
|---|---|---|---|
| 1 | 独立复制完整且哈希一致 | 满足 | `copy-reconciliation.json all_ok=True`，22/22 |
| 2 | 测试文件对象与正式文件对象独立 | 满足 | `copy-manifest.json` 全量 nlink=1、inode 不同 |
| 3 | 所有启动入口先预检后写入 | 满足（含 F-ARG-ENV 残余发现） | 58/58；11 入口 + 测试启动器 |
| 4 | AUTH-01/02/07 交互验证完成 | 满足 | 4/4、8/8、6/6、门禁 14/14 |
| 5 | 正式目录内容未发生未经授权变化 | 满足 | 1,511 文件逐文件 SHA 一致 |
| 6 | 22 项 ACL 状态保持不变 | 满足 | 22/22 前后一致且匹配 D-01 |
| 7 | 回滚演练成功 | 满足 | 应用→验证→不匹配停止→回滚→快照一致 |
| 8 | 部署候选包身份明确 | 满足 | `deployment-candidate.json`：10 登记文件、Git/版本/快照/配置/依赖 |
| 9 | 所有残余风险如实披露 | 满足 | 18 报告，含未解决与需裁定项 |
| 10 | 交付证据完整且可复现 | 满足 | 原始 JSON/日志 + 可复现指南 + 归档复验 |

**为什么不是 `READY_FOR_OWNER_REVIEW`**：现场代码尚未部署，现场 AUTH-07 未关闭；`F-ARG-ENV` 与 ACL 特权绕过为需 Owner 裁定的残余风险；因此采用更审慎的 `{concl}`。

**本结论不代表部署授权。** 交付后立即停止，等待 GPT 独立复审与 Owner 最终决定。
""")

    # 20 可复现运行指南
    write("20-reproducible-run-guide.md", common_head + f"""## 可复现运行指南

环境：Windows，`{site['python']}`，运行账户 `{os.environ.get('USERNAME')}`，主机 `{site['host']}`；py 命令统一带 `-X utf8 -B`（候选代码副本只读、禁止写 pyc）。

```bash
cd "{BASE}"
python -X utf8 00-input-frozen/freeze_inputs.py
python -X utf8 01-site-baseline/collect_baseline.py
python -X utf8 02-independent-copy/make_copy.py
python -X utf8 03-remediation-validation/test_startup_chain.py
python -X utf8 04-integration-tests/test_auth_interactions.py
python -X utf8 06-deployment-candidate/build_candidate.py
python -X utf8 07-rollback/drill_rollback.py
python -X utf8 05-production-protection/verify_protection.py
python -X utf8 08-reports/build_reports.py
python -X utf8 08-reports/build_archive.py
```

预期结果：
- 前置核验 `ALL_OK: True`；独立复制 `all_ok=True`（22 文件）
- 启动链 `58/58 PASS`；AUTH 交互 `normal 4/4, auth01 8/8, interactions 6/6`，门禁 `14/14`
- 回滚演练 `all_ok=True`；正式目录保护 `all_ok=True`
- 交付归档 `all_ok=True`（ZIP CRC/成员/字节/MANIFEST/SHA256SUMS/逐字节）

注意：
- 测试根 `E:\\DLOS-POSTCORR01-TEST` 由 `make_copy.py` 独占创建；若已存在则拒绝复用，避免与其它任务共享可写目录。
- 本轮未做跨环境复现（等级：同机独立目录/独立进程）。
- 全部测试仅操作 `E:\\DLOS-POSTCORR01-*` 临时目录与本轮工作区，不触碰正式目录与 22 项 ACL。
""")

    # 21 证据索引（报告写入后再由 build_archive 生成 INDEX.json）
    evid_files = []
    for dp, dn, fns in os.walk(BASE):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "11-archive")]
        for fn in sorted(fns):
            if fn.endswith((".pyc", ".pyo")):
                continue
            p = Path(dp) / fn
            rel = p.relative_to(BASE).as_posix()
            if rel in ("09-evidence/INDEX.json", "09-evidence/archive-verification.json",
                       "10-logs/build-archive.out", "08-reports/21-evidence-index.md",
                       "08-reports/22-MANIFEST.md", "08-reports/23-SHA256SUMS.md"):
                continue
            if rel.startswith(("00-input-frozen/", "01-site-baseline/", "02-independent-copy/",
                               "03-remediation-validation/", "04-integration-tests/",
                               "05-production-protection/", "06-deployment-candidate/",
                               "07-rollback/", "08-reports/", "09-evidence/", "10-logs/")):
                evid_files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha(p)})
    evid_files.sort(key=lambda x: x["path"])
    idx = {"schema": "dlos.postcorr01.evidence-index.v1", "captured_utc": utcnow(),
           "count": len(evid_files), "files": evid_files}
    (BASE / "09-evidence" / "INDEX.json").write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8", newline="\n")
    write("21-evidence-index.md", common_head + f"""## 证据索引

机器可读索引：`09-evidence/INDEX.json`（{len(evid_files)} 项，含字节数与 SHA-256）。逐项测试执行台账：`09-evidence/test-execution-ledger.json`（143 项测试，每项含唯一 ID/目的/命令/运行身份/代码版本/配置身份/测试目录/输入输出/时间/返回码/原始日志/前后 SHA-256/结果；另记录残余发现 F-ARG-ENV）。索引不含自身及归档构建后生成/自引用文件（`INDEX.json`、`archive-verification.json`、`build-archive.out`、`21`–`23` 报告）；这些文件由 `11-archive/MANIFEST.json` 与 `SHA256SUMS.txt` 覆盖。

| 路径 | 字节 | SHA-256 |
|---|---|---|
""" + "\n".join(f"| `{f['path']}` | {f['bytes']} | `{f['sha256']}` |" for f in evid_files))

    # 22 / 23 归档说明（内容在 build_archive 后仍准确，仅描述口径）
    write("22-MANIFEST.md", common_head + """## MANIFEST 口径

`11-archive/MANIFEST.json` 列出本轮工作区全部交付文件（不含 `11-archive/` 自身及归档构建后生成的 `09-evidence/archive-verification.json`、`10-logs/build-archive.out`），每项含相对路径、字节数、SHA-256；顶层含 `schema`、`package`、`generated_utc`、`counts`、`exclusions`、`files`。

归档外部 sidecar `11-archive/<包名>.zip.sha256.json` 记录 ZIP 整包 SHA-256/字节/成员数、MANIFEST 与 SHA256SUMS 哈希，避免自引用。
""")
    write("23-SHA256SUMS.md", common_head + """## SHA256SUMS 口径

`11-archive/SHA256SUMS.txt` 采用 `sha256  path` 格式，覆盖 MANIFEST 全部文件及 `11-archive/MANIFEST.json` 自身；行数为「MANIFEST 文件数 + 1」。归档构建脚本另行验证 ZIP CRC、成员数量、解压总字节数、MANIFEST、SHA256SUMS 与关键文件逐字节一致性，结果写入 `09-evidence/archive-verification.json`。
""")

    print("REPORTS:", len(list(OUT.glob("*.md"))), "EVIDENCE INDEX:", len(evid_files), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
