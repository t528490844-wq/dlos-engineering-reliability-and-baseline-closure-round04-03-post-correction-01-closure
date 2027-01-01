# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 全启动入口清单（文件路径 + 行号）

| 入口文件 | 预检调用位置 | 首次潜在写入位置 | 日志路径 | 候选代码 SHA-256 |
|---|---|---|---|---|
| Jarvis.bat | Jarvis.bat:10 | 无直接写入 | — | 2ea1d215dc89… |
| launch.pyw | launch.pyw:135 | launch.pyw:155 | logs/app.log | ca3718022c69… |
| app.py | app.py:-1 | 无直接写入 | data/（由 entry 初始化） | d20de4013547… |
| core_main.py | core_main.py:-1 | 无直接写入 | logs/（由 entry/config 初始化） | 54da9661268c… |
| inference_main.py | inference_main.py:62 | inference_main.py:68 | data/inference.json | f3e9d7ee07c4… |
| jarvis/entry.py | jarvis/entry.py:164 | jarvis/entry.py:128 | data/、logs/、browser-profile/ | 66f0a1f6c65d… |
| jarvis/supervisor.py | jarvis/supervisor.py:366 | jarvis/supervisor.py:379 | logs/supervisor.log | c216d04dad6e… |
| jarvis/cli.py | jarvis/cli.py:130 | jarvis/cli.py:137 | data/、logs/ | 3fce2b68c248… |
| jarvis/desktop/ball.py | jarvis/desktop/ball.py:500 | jarvis/desktop/ball.py:501 | 无独立写入 | 4c4ce4d4c978… |
| .uishot/gate_on_verify.py | .uishot/gate_on_verify.py:275 | .uishot/gate_on_verify.py:307 | tmp/jarvis-gateon-*/config.toml | 85713b835953… |
| run.bat | 无（由下游） | 无直接写入 | 由 cli.py 决定 | c09f770dfefc… |

- 桌面快捷方式：`C:\Users\SHAONVDEMENG\Desktop\Jarvis.lnk` → `C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`（只读核验，未修改）
- 测试启动器：登记 5 个调用统一预检入口的 `tests/*.py`（详见 `entry-inventory.json`）
- 所有入口均经 `jarvis.config.plan_config` / `load_config` → `jarvis.isolation.pure_preflight`，`bypass_possible=False`；P0-A（`launch.pyw`）与 P0-B（`gate_on_verify.py`）修复行序已实测
