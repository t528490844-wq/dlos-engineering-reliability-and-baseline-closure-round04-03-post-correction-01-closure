# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## ACL 状态保持报告（Owner D-01）

- 目标数：22；当前用户 SID `S-1-5-21-110481005-1684135374-2650112510-1001`；所有者 SID 与文件身份前后一致 `True`
- `all_unchanged_vs_baseline=True`、`all_match_owner_ruling=True`、mismatches 0
- 本轮未移除/新增/修改任何 ACL Deny、继承、所有者或正式目录权限；未将临时 ACL 改为永久策略
- 有效写权限由当前用户前置显式 Deny ACE 决定；本轮未对正式对象做写入探测（避免任何写入测试）

| 对象 | 目录 | inode | 所有者 RID | 自动继承 | 有效写权限 | D-01 比对 |
|---|---|---|---|---|---|---|
| models | True | 5348024557530669 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| runtime | True | 1125899906870854 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| backend-manifest.json | False | 1125899906870857 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| display-data.json | False | 1125899906870858 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| engine-protocol-server-artifacts.json | False | 1125899906870859 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| ggml-base.dll | False | 1125899906870860 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| ggml-cpu.dll | False | 1125899906870861 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| ggml-vulkan.dll | False | 1125899906870862 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| ggml_llamacpp.dll | False | 1125899906870863 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| liblmstudio_bindings_vulkan.node | False | 1125899906870864 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llama-common.dll | False | 1125899906870865 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llama-server-impl.dll | False | 1125899906870866 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llama-server.exe | False | 1125899906870867 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llama.dll | False | 1125899906870868 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llm_engine.dll | False | 1125899906870869 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| llm_engine_vulkan.node | False | 1125899906870870 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| lmstudiocore.dll | False | 1125899906870871 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| MSVCP140.dll | False | 1125899906870872 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| mtmd.dll | False | 1125899906870873 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| VCOMP140.dll | False | 1125899906870874 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| VCRUNTIME140.dll | False | 1125899906870875 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |
| VCRUNTIME140_1.dll | False | 1125899906870876 | 1001 | True | DENIED_BY_EXPLICIT_DENY_ACE | MATCH |

### 高权限限制
- 所有者/管理员可主动修改 DACL 绕过当前 Deny ACE；当前临时 ACL 不等于强隔离。
- 未剥离 SeBackupPrivilege/SeRestorePrivilege 且使用 FILE_FLAG_BACKUP_SEMANTICS 的进程可能绕过普通 ACL。
- 独立复制降低测试进程直接接触正式文件的需要，但不等于正式目录获得绝对防护。
