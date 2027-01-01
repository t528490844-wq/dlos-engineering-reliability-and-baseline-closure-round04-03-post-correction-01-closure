# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## 部署候选与四向差异分析

- 候选 ID `DLOS-POSTCORR01-CANDIDATE-01`，状态 `PREPARED_NOT_DEPLOYED`
- 四向根：现场 `C:\Users\SHAONVDEMENG\Desktop\Jarvis`；IMPLEMENTATION-01；CORRECTION-01；本轮候选代码
- 四者 Git HEAD 均为 `e0171d8d45b189ed1034cab2a69570ecee786b44`（分支 `master`，版本 `0.35.8`，最近 tag `v0.35.8` 指向 `6be35dc0552ed5daf01a59b7eec2023b00fc3d7f`，领先 5 提交）；差异全部为未提交工作树改动
- 语义差异文件 10 个（禁止模块改动 0）；另有 150 个文件仅换行符差异（`core.autocrlf=true` 使候选检出为 CRLF、现场为 LF，语义内容一致）
- 配置差异：无（`config.toml` SHA `b1cddce6ee07…`）
- 依赖差异：{"external_model": "E:\\Jarvis\\models\\Qwen3-8B-Q4_K_M.gguf（不随候选部署，独立复制用于测试）", "external_runtime": "E:\\Jarvis\\runtime\\*（不随候选部署，独立复制用于测试）", "python_deps": "E:\\0\\pydeps（JARVIS_DEPS，未变更）", "candidate_code_tree_digest_sha256": "561528886fbe7406f796731c74475a576fc2ffc0b26cacdf3802751fe22f89a7", "candidate_code_file_count": 775}
- 启动链差异：launch.pyw 纯预检先于日志；全入口接入 plan_config/load_config；门禁先预检后建 tmp/配置

| 文件 | 现场 SHA | IMPL01 SHA | CORR01 SHA | 候选 SHA | 现场换行 | 候选换行 |
|---|---|---|---|---|---|---|
| .uishot/gate_on_verify.py | 6330fcec66ab… | cb50e59b2120… | 85713b835953… | 85713b835953… | LF | LF |
| app.py | a3f40a2bce6a… | d20de4013547… | d20de4013547… | d20de4013547… | CRLF | CRLF |
| core_main.py | 4645a7d42056… | a5cb9d0e8034… | 54da9661268c… | 54da9661268c… | LF | CRLF |
| inference_main.py | 2b3433455042… | 9dfe58a03f7b… | f3e9d7ee07c4… | f3e9d7ee07c4… | LF | CRLF |
| jarvis/cli.py | dd6113e4af2e… | c3790513717c… | 3fce2b68c248… | 3fce2b68c248… | LF | CRLF |
| jarvis/config.py | 6da0e27d65b7… | 3f9ba558d2c8… | 0769bb3f7310… | 0769bb3f7310… | LF | CRLF |
| jarvis/entry.py | 4d237e525631… | aa268788dd45… | 66f0a1f6c65d… | 66f0a1f6c65d… | LF | CRLF |
| jarvis/isolation.py | N/A | da94d3d688dd… | 96187093f321… | 96187093f321… | LF | LF |
| jarvis/supervisor.py | 4c1fcdc8cba9… | 30a3f3422638… | c216d04dad6e… | c216d04dad6e… | LF | CRLF |
| launch.pyw | 13802eba9f6f… | 35ac6c65144b… | ca3718022c69… | ca3718022c69… | CRLF | CRLF |

逐文件行级 unified diff 与 IMPLEMENTATION-01→CORRECTION-01 差异见 `06-deployment-candidate/diff-analysis.json`。
