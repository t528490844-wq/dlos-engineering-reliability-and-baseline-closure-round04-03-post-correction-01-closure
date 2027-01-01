# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 回滚方案与独立环境演练

### 登记与顺序
- 备份清单：`07-rollback/backup-manifest.json`（10 个登记文件，原文件存于 `07-rollback/pre-deploy-backup/`）
- 部署顺序：写前全量 SHA 校验 → 仅替换 10 个登记文件 → 写后逐文件 SHA 校验
- 回滚顺序：写前校验当前为候选 SHA → 9 个文件按原始字节恢复、1 个新增文件 `jarvis/isolation.py` 精确删除 → 写后 SHA 与原始基线对账
- 停止条件：任一登记文件版本不匹配即零写入停止（rc=3，`version_mismatch_no_writes`）；目标非 `DLOS-POSTCORR01-*` 前缀或为正式目录即拒绝（rc=2）
- 快捷方式恢复：本轮未修改快捷方式（`C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`，2453 B，SHA `3464bdd2b097…`）；如未来获准变更，需按此原始目标与哈希恢复
- 禁止事项遵守：仅精确登记文件、无宽泛递归删除、无整目录覆盖、不在正式目录演练

### 独立测试环境演练结果（`E:\DLOS-POSTCORR01-ROLLBACK-SITE`，演练后已精确清理）
| 阶段 | 结果 |
|---|---|
| 模拟现场基线 | 17 文件，快照 SHA `233496fc12b6…` |
| 应用候选 | rc=0，10/10 匹配，未登记文件变更 0 |
| 功能验证 | 候选 `launch.pyw` 拒绝正式根 rc=4；`jarvis/isolation.py` 从目标目录加载 `True` |
| 版本不匹配停止 | rc=3，零写入 `True` |
| 回滚 | rc=0，恢复 10/10，新增文件移除 `True`，快照与基线一致 `True` |
| 正式目录与清理 | 正式目录未变 `True`；模拟现场已清理 `True` |

`all_ok=True`
