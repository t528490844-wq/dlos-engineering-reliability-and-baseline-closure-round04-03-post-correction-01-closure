# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 正式现场只读身份核验

- 源码目录：`C:\Users\SHAONVDEMENG\Desktop\Jarvis`（存在=True）
- 正式数据目录：`E:\Jarvis`（存在=True）
- Git HEAD `e0171d8d45b189ed1034cab2a69570ecee786b44`、分支 `master`、tracked 差异 0 B、staged 差异 0 B
- 未跟踪文件 5172 个、忽略未跟踪 25539 个；分布 `{"deliver": 4483, "\"deliver": 684, "q12": 4, "tests": 1}`
- 版本 `0.35.8`、`git describe` `v0.35.8-5-ge0171d8`、tag 指向与领先提交见 04 报告
- 启动器身份：`launch.pyw` `13802eba9f6f…`、`app.py` `a3f40a2bce6a…`、`Jarvis.bat` `ef23432afbaa…`、`run.bat` `8fbc5d4849b4…`；`jarvis/isolation.py` 存在=False
- 桌面快捷方式：`C:\Users\SHAONVDEMENG\Desktop\Jarvis.lnk`（2453 B，SHA `3464bdd2b097…`）→ `C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`，只读检查未修改
- 进程与端口：基线采集时 8765 无监听；发现 3 个上一轮测试遗留 `llama-server.exe`（PID 24524, 14720, 27324，命令行均指向旧测试根 `E:\DLOS-IMPL01-CORR01-GATE-TEST`），已记录并终止，未触碰正式服务（详见 `01-site-baseline/process-cleanup.json`）
- 正式目录全量指纹：1511 文件 / 9465126632 B；重解析点 0
- `audit.jsonl`：142 条、SHA `8f196894d078…`；最后 3 条历史启动记录完整保留
- 22 项 ACL：22 项，全部匹配 Owner 裁定状态 `True`
- 与 history 对照（`site-vs-history.json`）：文件数/总字节/逐文件 SHA 与历史终验完全一致，changed/added/removed 均为 0，无需要解释的现场差异
