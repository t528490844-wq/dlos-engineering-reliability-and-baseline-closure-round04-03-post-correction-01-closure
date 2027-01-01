# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 启动链验证报告（独立复制环境）

- 总计：`58/58 PASS`，`all_ok=True`；运行身份特权剥离 `{'dropped': ['SeBackupPrivilege', 'SeRestorePrivilege', 'SeTakeOwnershipPrivilege'], 'not_present': [], 'errors': [], 'available': True}`
- 路径矩阵：`20/20 PASS`（正式根/父/子/不存在子项、`..` 穿越、大小写变体、尾随空格/点、UNC/网络路径、驱动器相对、保留设备名、跨目录/跨卷 data、相对路径、目录联接、符号链接、无权限父目录、安全不存在路径）
- 非法入口拒绝：launch 8 例全 rc=4；门禁 4 例全 rc=2；其他入口 6 例（含参数/环境矛盾）全部拒绝或限定于合法根；正式 `tmp`/`logs` 未创建、audit 未变
- 路径替换竞态：`DirectoryGuard` 不带 `FILE_SHARE_DELETE` 句柄阻止外部重命名（WinError 32）；关闭句柄后身份变化通过 st_dev/st_ino 检出
- 失败反馈：错误信息含具体违规路径与原因，未写正式目录、未留错误配置

### 残余发现 F-ARG-ENV
显式 `--test-root` 与环境变量 `JARVIS_TEST_ROOT` 矛盾时，候选实现按显式参数优先、不显式拒绝矛盾；实测有效根为合法参数根、无正式写入，但不符合“矛盾即拒绝”的严格期望，作为部署阻断/需裁定项保留（见 18 报告）。

### 检查汇总（路径矩阵明细见 `03-remediation-validation/path-matrix.json`）
| 检查 ID | 状态 | 细节 |
|---|---|---|
| SC-01:launch_preflight_before_log | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:gate_preflight_before_mkdir | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:entry_load_config_present | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:inference_preflight_present | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:supervisor_preflight_before_log | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:cli_preflight_before_build | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:ball_load_config_present | PASS | {'type': 'static source order', 'entries': 11} |
| SC-01:no_entry_bypass | PASS | {'type': 'static source order', 'entries': 11} |
| SC-02:pure_preflight_no_write | PASS | {'boundary': 'PASS', 'writes_performed': False, 'dir_created': False} |
| SC-02:production_plan_no_write | PASS | {'mode': 'production', 'writes_performed': False} |
| SC-04:launch:E:\Jarvis | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root_equals_prod_root: E:\\Jarvis']} |
| SC-04:launch:E:\\ | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root_is_ancestor_of_prod_root: E:\\ contains E:\\Jarvis']} |
| SC-04:launch:E:\Jarvis\data | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root_inside_prod_root: E:\\Jarvis\\data vs E:\\Jarvis']} |
| SC-04:launch:E:\Jarvis\no-such-child | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root_inside_prod_root: E:\\Jarvis\\no-such-child vs E:\\Jarvis']} |
| SC-04:launch:E:\DLOS-POSTCORR01-ILLEGAL  | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', "  - test_root: component with trailing space/dot rejected: 'DLOS-POSTCORR0 |
| SC-04:launch:E:\DLOS-POSTCORR01-ILLEGAL. | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', "  - test_root: component with trailing space/dot rejected: 'DLOS-POSTCORR0 |
| SC-04:launch:\\127.0.0.1\c$\Jarvis | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root: UNC/network path rejected: \\\\127.0.0.1\\c$\\Jarvis']} |
| SC-04:launch:E:foo | PASS | {'rc': 4, 'out': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root: drive-relative path rejected: E:foo']} |
| SC-04:no_illegal_dir_created | PASS | {'exists': False} |
| SC-04:gate:missing | PASS | {'rc': 2, 'out': ['  [FAIL] 正式门禁必须在隔离测试根下运行：请设置 JARVIS_TEST_ROOT（预检未执行；未创建任何目录、未写任何配置）']} |
| SC-04:gate:formal_root | PASS | {'rc': 2, 'out': ['  [FAIL] 隔离预检失败，拒绝执行（未创建任何目录/配置）：', '  - test_root_equals_prod_root: E:\\Jarvis']} |
| SC-04:gate:trailing_space | PASS | {'rc': 2, 'out': ['  [FAIL] 隔离预检失败，拒绝执行（未创建任何目录/配置）：', "  - test_root: component with trailing space/dot rejected: 'DLOS |
| SC-04:gate:parent | PASS | {'rc': 2, 'out': ['  [FAIL] 隔离预检失败，拒绝执行（未创建任何目录/配置）：', '  - test_root_is_ancestor_of_prod_root: E:\\ contains E:\\Jarvis |
| SC-04:formal_tmp_not_created | PASS | {'formal_tmp_exists': False} |
| SC-04:no_gate_test_dir_created | PASS | no dir |
| SC-04:entry:app.py | PASS | {'rc': 1, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:entry:core_main.py | PASS | {'rc': 1, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:entry:inference_main.py | PASS | {'rc': 1, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:entry:jarvis.cli | PASS | {'rc': 4, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:entry:jarvis.supervisor | PASS | {'rc': 4, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:entry:args_env_contradiction_arg_invalid | PASS | {'rc': 1, 'out': ['  - audit: E:\\Jarvis\\data\\audit.jsonl intersects prod_root E:\\Jarvis', '  - models: no write perm |
| SC-04:args_env_contradiction_effective_root_safe | PASS | {'effective_test_root': 'E:\\DLOS-POSTCORR01-TEST', 'env_was': 'E:\\Jarvis', 'formal_unchanged': True, 'finding': '候选实现按 |
| SC-05:pin_blocks_rename | PASS | {'rc': 1, 'err': ["PermissionError: [WinError 32] 另一个程序正在使用此文件，进程无法访问。: 'E:\\\\DLOS-POSTCORR01-GUARD' -> 'E:\\\\DLOS-POS |
| SC-05:guard_verify_ok | PASS | [] |
| SC-05:identity_change_detected | PASS | {'probs': ['test_root: identity changed 14309747575755868591:1407374883817700 -> 14309747575755868591:1407374883817701 a |
| SC-06:formal_unchanged | PASS | {'audit_same': True, 'data_same': True, 'models_same': True, 'runtime_same': True, 'tmp_exists': False, 'logs_exists': F |
