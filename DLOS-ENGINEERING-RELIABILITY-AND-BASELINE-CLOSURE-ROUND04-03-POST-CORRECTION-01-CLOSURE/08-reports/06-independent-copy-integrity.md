# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 独立复制完整性报告（Owner D-02 路线 A）

- 新测试根：`E:\DLOS-POSTCORR01-TEST`；身份 st_dev=14309747575755868591、st_ino=1688849860528194、卷=E:
- 创建时间（UTC）：`2027-01-01T05:53:23Z`；复制耗时 182.63 s
- 独立工作区位置：不在正式数据目录/正式源码目录/GLM 研究目录/开发活跃工作区/历史冻结包内，未复用其他测试任务可写目录

| 类别 | 正式/冻结来源 | 测试副本 | 文件数 | 字节 | SHA-256 | 结果 |
|---|---|---|---|---|---|---|
| 模型文件 | `E:\Jarvis\models\Qwen3-8B-Q4_K_M.gguf` | `E:\DLOS-POSTCORR01-TEST\models\...` | 1 | 5,027,783,488 | `d98cdcbd03e1…` | PASS |
| 运行时 | `E:\Jarvis\runtime\*`（排除 `*.log`） | `E:\DLOS-POSTCORR01-TEST\runtime\*` | 20 | 64,582,207 | 逐文件全量匹配 | PASS |
| 配置 | 冻结候选 `03-remediation-validation/candidate-code/config.toml` | `E:\DLOS-POSTCORR01-TEST\config.toml` | 1 | 19,494 | `b1cddce6ee07…` | PASS |
| 测试数据 | 冻结输入不含 `data/`；由隔离初始化在测试根创建 | 测试根 `data/` | 0 | 0 | N/A | 不适用 |

- 对账：来源 22 文件 / 5092385189 B；目标 22 文件 / 5092385189 B
- 缺失 0、多余 0、SHA 不一致 0、失败 0
- 逐文件来源 SHA、流式写入 SHA、目标回读 SHA 三方一致 `True`；`copy_reconciliation.json all_ok=True`
- 复制失败/哈希不一致/隔离预检失败即停止测试（门禁 `I-06` 对不完整复制根实测拒绝）
