# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-POST-CORRECTION-01

生成时间（UTC）：2027-01-01T06:22:46Z  |  执行方：开发  |  最终决策权：Owner  |  独立审查：GPT

## AUTH-01 单实例保持性

| 场景 ID | 结果 | 实测细节 |
|---|---|---|
| A-01_second_launch_single_instance | PASS | {'first_pid': 43404, 'second_rc': 0, 'first_still_running': True, 'log_has_already_running': True} |
| A-02_multiple_launch_single_instance | PASS | {'third_rc': 0, 'first_pid': 43404, 'first_still_running': True} |
| A-03_normal_exit | PASS | {'shutdown_http': 200, 'exit_code': 0, 'port_closed': True} |
| A-04_abnormal_exit_and_recovery | PASS | {'first_up': True, 'ready_s': 6.71, 'port_closed_after_kill': True, 'recovered_up': True, 'recovery_ready_s': 4.25, 'log_dir': 'E:\\DLOS-POSTCORR01-TE |
| A-05_foreign_service | PASS | {'dummy': 'foreign_json', 'rc': 2, 'elapsed_s': 0.23, 'log_has_reject': True} |
| A-06_identity_endpoint_http500 | PASS | {'dummy': 'http500', 'rc': 2, 'elapsed_s': 0.24, 'log_has_reject': True} |
| A-07_service_not_ready | PASS | {'dummy': 'tcp_not_ready', 'rc': 2, 'elapsed_s': 1.8, 'log_has_reject': True} |
| A-08_recovery_after_foreign | PASS | {'up': True, 'ready_s': 6.89} |

- 均记录 PID、返回码、身份端点响应与启动结果；未用页面标题代替身份判定，未改端口 8765 或 WebSocket 契约
- 服务就绪窗口与身份伪装风险保留说明：foreign 服务返回 rc=2 且记录“非 Jarvis”，未把任意 200 响应当作 Jarvis
