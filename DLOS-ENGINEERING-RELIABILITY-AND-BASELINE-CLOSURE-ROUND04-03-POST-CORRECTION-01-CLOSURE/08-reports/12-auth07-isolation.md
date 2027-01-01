# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## AUTH-07 隔离与三者交互

| 交互 ID | 结果 | 实测细节 |
|---|---|---|
| I-01_auth01_second_launch_with_auth07_preflight | PASS | {'first_pid': 43904, 'second_rc': 0, 'log_preflight': True, 'log_single_instance': True} |
| I-02_auth02_identity_with_auth07_test_root | PASS | {'isolated_config_path': 'E:\\DLOS-POSTCORR01-TEST\\tmp\\jarvis-gateon-28140-cbec8ef8\\config.toml', 'template_sha': 'b1cddce6ee07cc8285b3d6910ad95b65 |
| I-03_auth01_abnormal_exit_log_isolation | PASS | {'test_log': 'E:\\DLOS-POSTCORR01-TEST\\logs\\app.log', 'formal_logs_exists': False, 'formal_audit_same': True} |
| I-04_auth02_end_identity_recheck | PASS | {'snapshot_start': {'file_count': 145, 'digest_sha256': '43addf9fa7f5d634c7366bba5413b06926e47b3a2f40262deb0f4bd19d7913b2'}, 'snapshot_end': {'file_co |
| I-05_illegal_path_with_identity_record | PASS | {'rc': 4, 'output_head': ['隔离预检失败，拒绝启动（未进行任何文件写入）：', '  - test_root_equals_prod_root: E:\\Jarvis'], 'formal_unchanged': True, 'candidate_snapshot': '4 |
| I-06_copy_incomplete_startup_reject | PASS | {'rc': 1, 'model_missing': True, 'tmp_leftover': 0, 'formal_unchanged': True, 'out_tail': ['  加载真实模型…', "  [FAIL] 模型加载失败：BackendError: 模型 Qwen3-8B 配置了 |

- 统一预检：见 09 报告（58/58）；独立复制：见 06/07 报告
- 测试根完整性：`copy-reconciliation.json all_ok=True`；所有日志、Profile、审计、临时目录、子进程均落在 `E:\DLOS-POSTCORR01-TEST`
- 写入边界检查：正式目录全量指纹前后一致（见 13 报告）
- 失败恢复：不完整复制根门禁拒绝且无 tmp 残留（`I-06`）
- **现场边界**：本轮未部署到正式源码目录、未切换桌面快捷方式，因此**现场 AUTH-07 尚未关闭**，仅证明候选代码在独立复制环境具备可重复验证的隔离能力
