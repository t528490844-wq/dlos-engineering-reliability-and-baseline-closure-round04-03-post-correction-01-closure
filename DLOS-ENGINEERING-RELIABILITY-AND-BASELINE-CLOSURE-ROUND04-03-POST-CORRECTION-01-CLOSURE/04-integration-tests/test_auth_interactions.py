# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP03 AUTH-01 / AUTH-02 / AUTH-07 交互验证与正常启动链。

全部在独立复制测试根 E:\\DLOS-POSTCORR01-TEST 与只读候选代码上执行。
不启动正式生产版本、不修改正式目录与 22 项 ACL。
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
CAND = BASE / "03-remediation-validation" / "candidate-code"
OUT = BASE / "04-integration-tests"
LOGS = BASE / "10-logs"
FORMAL = Path(r"E:\Jarvis")
TEST_ROOT = Path(r"E:\DLOS-POSTCORR01-TEST")
PY = sys.executable
PORT = 8765
IDENTITY_KEYS = ("require_auth", "active_sessions", "session_ttl", "policies", "thresholds", "unlocked")

sys.path.insert(0, str(CAND))
from jarvis.isolation import disable_elevated_file_privileges, remove_isolated_tree  # noqa: E402

AUTH01: list[dict] = []
NORMAL: list[dict] = []
INTERACTIONS: list[dict] = []


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def code_snapshot(root: Path) -> dict:
    """与门禁脚本相同的代码快照算法。"""
    targets = []
    for sub in ("jarvis", "tests", ".uishot"):
        d = root / sub
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".py", ".js", ".css", ".html"):
                    targets.append(p)
    for name in ("config.toml", "app.py", "launch.pyw", "Jarvis.bat"):
        p = root / name
        if p.is_file():
            targets.append(p)
    targets = sorted(set(targets), key=lambda p: p.relative_to(root).as_posix())
    lines = [f"{p.relative_to(root).as_posix()}:{sha256(p)}" for p in targets]
    return {"file_count": len(lines),
            "digest_sha256": hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()}


def formal_light() -> dict:
    audit = FORMAL / "data" / "audit.jsonl"
    return {
        "audit_sha256": sha256(audit) if audit.exists() else None,
        "audit_records": len(audit.read_text(encoding="utf-8").splitlines()) if audit.exists() else 0,
        "config_exists": (FORMAL / "config.toml").exists(),
        "tmp_exists": (FORMAL / "tmp").exists(),
        "logs_exists": (FORMAL / "logs").exists(),
        "data_files": sorted(p.relative_to(FORMAL).as_posix() for p in (FORMAL / "data").rglob("*") if p.is_file()),
        "models": {p.name: [p.stat().st_size, p.stat().st_nlink]
                   for p in sorted((FORMAL / "models").iterdir()) if p.is_file()},
        "runtime": {p.name: [p.stat().st_size, p.stat().st_nlink]
                    for p in sorted((FORMAL / "runtime").iterdir()) if p.is_file()},
    }


def launch_env(root: Path, extra: dict | None = None) -> dict:
    env = dict(os.environ)
    env.update({
        "JARVIS_TEST_ROOT": str(root),
        "JARVIS_HEADLESS": "1",
        "JARVIS_NO_BALL": "1",
        "JARVIS_DEPS": r"E:\0\pydeps",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    })
    if extra:
        env.update(extra)
    return env


def run_py(args: list[str], env_extra: dict | None = None, timeout: int = 40) -> tuple[int, float, str]:
    env = dict(os.environ)
    env.update({"JARVIS_DEPS": r"E:\0\pydeps", "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    env.update(env_extra or {})
    t0 = time.time()
    r = subprocess.run([PY, "-X", "utf8", "-B", *args], cwd=str(CAND), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, stdin=subprocess.DEVNULL)
    return r.returncode, round(time.time() - t0, 2), (r.stdout or "") + (r.stderr or "")


def start_launch(root: Path) -> subprocess.Popen:
    return subprocess.Popen([PY, "-X", "utf8", "-B", "launch.pyw"], cwd=str(CAND),
                            env=launch_env(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def port_open(port: int = PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def http_get(path: str = "/api/auth/status", timeout: float = 1.5) -> tuple[int, str]:
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout) as r:
        return r.status, r.read(200000).decode("utf-8", "replace")


def is_jarvis(obj) -> bool:
    return (isinstance(obj, dict) and all(k in obj for k in IDENTITY_KEYS)
            and isinstance(obj.get("require_auth"), bool)
            and isinstance(obj.get("unlocked"), bool)
            and isinstance(obj.get("active_sessions"), int))


def wait_jarvis(timeout: float = 35.0) -> tuple[bool, float, int, str]:
    t0 = time.time()
    body = ""
    code = -1
    while time.time() - t0 < timeout:
        try:
            code, body = http_get(timeout=1.0)
            if code == 200 and is_jarvis(json.loads(body)):
                return True, round(time.time() - t0, 2), code, body
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
    return False, round(time.time() - t0, 2), code, body


def wait_closed(timeout: float = 15.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not port_open():
            return True
        time.sleep(0.25)
    return not port_open()


def shutdown_http() -> int:
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/shutdown", data=b"{}",
                                 method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status
    except Exception:  # noqa: BLE001
        return -1


def stop_proc(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=6)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
                proc.wait(timeout=6)
            except Exception:  # noqa: BLE001
                pass


def read_launch_log(root: Path) -> str:
    p = root / "logs" / "app.log"
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def start_dummy(kind: str) -> subprocess.Popen:
    if kind == "foreign_json":
        code = ("import http.server,json\n"
                "class H(http.server.BaseHTTPRequestHandler):\n"
                "    def do_GET(self):\n"
                "        b=json.dumps({'hello':'world'}).encode()\n"
                "        self.send_response(200);self.send_header('Content-Type','application/json')\n"
                "        self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)\n"
                "    def log_message(self,*a): pass\n"
                "http.server.HTTPServer(('127.0.0.1',8765),H).serve_forever()\n")
    elif kind == "http500":
        code = ("import http.server\n"
                "class H(http.server.BaseHTTPRequestHandler):\n"
                "    def do_GET(self):\n"
                "        b=b'{}'\n"
                "        self.send_response(500);self.send_header('Content-Length',str(len(b)))\n"
                "        self.end_headers();self.wfile.write(b)\n"
                "    def log_message(self,*a): pass\n"
                "http.server.HTTPServer(('127.0.0.1',8765),H).serve_forever()\n")
    else:  # tcp_not_ready
        code = ("import socket,time,threading\n"
                "s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)\n"
                "s.bind(('127.0.0.1',8765));s.listen(8)\n"
                "def hold(c):\n"
                "    time.sleep(30)\n"
                "    try: c.close()\n"
                "    except Exception: pass\n"
                "while True:\n"
                "    c,_=s.accept();threading.Thread(target=hold,args=(c,),daemon=True).start()\n")
    proc = subprocess.Popen([PY, "-B", "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        if port_open():
            break
        time.sleep(0.1)
    return proc


def rec(bucket: list[dict], sid: str, passed: bool, detail: dict) -> None:
    bucket.append({"id": sid, "passed": passed, "captured_utc": utcnow(), "detail": detail})
    print(f"  [{'ok' if passed else 'FAIL'}] {sid}  {json.dumps(detail, ensure_ascii=False)[:220]}", flush=True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    assert TEST_ROOT.is_dir(), "独立复制测试根缺失"
    recon = json.loads((BASE / "02-independent-copy" / "copy-reconciliation.json").read_text(encoding="utf-8"))
    assert recon["all_ok"] is True, "独立复制对账未通过，禁止启动测试"
    formal_before = formal_light()
    snap_start = code_snapshot(CAND)
    drop = disable_elevated_file_privileges()
    print("privilege drop:", drop, "snapshot start:", snap_start, flush=True)
    assert not port_open(), "8765 端口已被占用，先确认无残留服务"

    # ---------- A. 正常启动链（首次启动→页面→身份端点→单实例→日志→配置→正常退出→再次启动） ----------
    log_lines: list[str] = []
    def plog(s: str) -> None:
        log_lines.append(s)
        print(s, flush=True)

    p1 = start_launch(TEST_ROOT)
    up1, ready1, code1, body1 = wait_jarvis(40)
    page_code, page_len = -1, 0
    if up1:
        try:
            page_code, page_txt = http_get("/", timeout=3)
            page_len = len(page_txt)
        except Exception as e:  # noqa: BLE001
            plog("page fetch error: " + str(e))
    logtxt = read_launch_log(TEST_ROOT)
    rec(NORMAL, "N-01_first_launch_page_identity",
        up1 and p1.poll() is None and page_code == 200 and is_jarvis(json.loads(body1))
        and "隔离预检：mode=test" in logtxt,
        {"pid": p1.pid, "ready_s": ready1, "identity_http": code1, "page_http": page_code,
         "page_bytes": page_len, "identity_keys": sorted(json.loads(body1).keys()) if body1 else [],
         "log_has_preflight": "隔离预检：mode=test" in logtxt,
         "log_head": logtxt.splitlines()[:3]})
    plog("N-01 first launch ok=" + str(up1) + " page=" + str(page_code))

    # 配置加载与隔离报告（直接调用 plan_config 验证配置身份；不写入）
    sys.path.insert(0, str(CAND))
    from jarvis.config import plan_config
    _raw, _paths, rep, cfg_p = plan_config(CAND, test_root=str(TEST_ROOT))
    rec(NORMAL, "N-02_config_load_and_isolation",
        rep["mode"] == "test" and rep["boundary_check"] == "PASS"
        and rep["writes_performed"] is False and str(TEST_ROOT) in rep["test_root"],
        {"config_template": str(cfg_p), "config_sha256": sha256(cfg_p),
         "mode": rep["mode"], "boundary": rep["boundary_check"],
         "log_dir": str(_paths.logs), "data_dir": str(_paths.data),
         "browser_profile": str(_paths.browser_profile), "audit": str(_paths.audit)})

    # 单实例二次/多次启动
    rc2, _, out2 = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": str(TEST_ROOT),
                                           "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=25)
    logtxt = read_launch_log(TEST_ROOT)
    rec(AUTH01, "A-01_second_launch_single_instance",
        rc2 == 0 and p1.poll() is None and port_open() and "已在运行，唤起窗口" in logtxt,
        {"first_pid": p1.pid, "second_rc": rc2, "first_still_running": p1.poll() is None,
         "log_has_already_running": "已在运行，唤起窗口" in logtxt})
    rc3, _, _ = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": str(TEST_ROOT),
                                        "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=25)
    rec(AUTH01, "A-02_multiple_launch_single_instance", rc3 == 0 and p1.poll() is None and port_open(),
        {"third_rc": rc3, "first_pid": p1.pid, "first_still_running": p1.poll() is None})

    # 正常退出
    sc = shutdown_http()
    try:
        rc_exit = p1.wait(timeout=20)
    except subprocess.TimeoutExpired:
        rc_exit = None
        stop_proc(p1)
    closed = wait_closed(10)
    rec(AUTH01, "A-03_normal_exit", sc == 200 and closed,
        {"shutdown_http": sc, "exit_code": rc_exit, "port_closed": closed})

    # 再次启动（正常启动链收尾）
    p2 = start_launch(TEST_ROOT)
    up2, ready2, _, body2 = wait_jarvis(40)
    rec(NORMAL, "N-03_restart_after_normal_exit", up2 and p2.poll() is None and is_jarvis(json.loads(body2)),
        {"pid": p2.pid, "ready_s": ready2})
    shutdown_http()
    try:
        p2.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(p2)
    wait_closed(10)

    # 异常退出与恢复
    p3 = start_launch(TEST_ROOT)
    up3, ready3, _, _ = wait_jarvis(40)
    p3.kill()
    p3.wait(timeout=10)
    closed3 = wait_closed(10)
    p4 = start_launch(TEST_ROOT)
    up4, ready4, _, _ = wait_jarvis(40)
    rec(AUTH01, "A-04_abnormal_exit_and_recovery", up3 and closed3 and up4,
        {"first_up": up3, "ready_s": ready3, "port_closed_after_kill": closed3,
         "recovered_up": up4, "recovery_ready_s": ready4,
         "log_dir": str(TEST_ROOT / "logs"), "formal_logs_exists": (FORMAL / "logs").exists()})
    shutdown_http()
    try:
        p4.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(p4)
    wait_closed(10)

    # foreign 服务 / 身份端点异常 / 服务未就绪
    for kind, sid, expect in [
        ("foreign_json", "A-05_foreign_service", "非 Jarvis"),
        ("http500", "A-06_identity_endpoint_http500", "非 Jarvis"),
        ("tcp_not_ready", "A-07_service_not_ready", "非 Jarvis"),
    ]:
        dummy = start_dummy(kind)
        try:
            rc, el, _ = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": str(TEST_ROOT),
                                                "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=22)
            lt = read_launch_log(TEST_ROOT)
            rec(AUTH01, sid, rc == 2 and expect in lt,
                {"dummy": kind, "rc": rc, "elapsed_s": el, "log_has_reject": expect in lt})
        finally:
            stop_proc(dummy)
            wait_closed(5)

    p5 = start_launch(TEST_ROOT)
    up5, ready5, _, _ = wait_jarvis(40)
    rec(AUTH01, "A-08_recovery_after_foreign", up5, {"up": up5, "ready_s": ready5})
    shutdown_http()
    try:
        p5.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(p5)
    wait_closed(10)

    # ---------- B. 完整门禁（AUTH-02 身份头 + AUTH-07 独立复制模型运行） ----------
    ident_out = OUT / "gate-identity.json"
    env = dict(os.environ)
    env.update({"JARVIS_TEST_ROOT": str(TEST_ROOT), "JARVIS_DEPS": r"E:\0\pydeps",
                "JARVIS_GATE_IDENTITY_OUT": str(ident_out),
                "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    t0 = time.time()
    r = subprocess.run([PY, "-X", "utf8", "-B", ".uishot/gate_on_verify.py"], cwd=str(CAND), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    gate_out = (r.stdout or "") + (r.stderr or "")
    (LOGS / "gate-full.log").write_text(gate_out, encoding="utf-8")
    plog("gate rc=" + str(r.returncode) + " elapsed=" + str(round(time.time() - t0, 1)) +
         " tail=" + str(gate_out.strip().splitlines()[-3:]))
    ident = json.loads(ident_out.read_text(encoding="utf-8")) if ident_out.is_file() else {}
    gate_ok = (r.returncode == 0 and "通过 14 / 14" in gate_out and ident.get("end_snapshot_match") is True
               and ident.get("git_head") == "e0171d8d45b189ed1034cab2a69570ecee786b44"
               and ident.get("unavailable_fields") == []
               and ident.get("test_code_snapshot", {}).get("digest_sha256") == snap_start["digest_sha256"])
    rec(NORMAL, "N-04_gate_full_independent_copy", gate_ok,
        {"rc": r.returncode, "elapsed_s": round(time.time() - t0, 1),
         "gate_14_of_14": "通过 14 / 14" in gate_out,
         "end_snapshot_match": ident.get("end_snapshot_match"),
         "git_head": ident.get("git_head"), "branch": ident.get("branch"),
         "version_string": ident.get("version_string"),
         "nearest_tag": ident.get("nearest_tag"), "tag_equals_head": ident.get("tag_equals_head"),
         "test_code_snapshot": ident.get("test_code_snapshot"),
         "test_config_identity": ident.get("test_config_identity"),
         "start_time_utc": ident.get("start_time_utc"), "end_time_utc": ident.get("end_time_utc")})
    wait_closed(5)

    # ---------- C. 六项交互测试 ----------
    # I-01 AUTH-01 第二次启动与 AUTH-07 预检
    pi = start_launch(TEST_ROOT)
    upi, _, _, _ = wait_jarvis(40)
    rci, _, outi = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": str(TEST_ROOT),
                                           "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=25)
    lti = read_launch_log(TEST_ROOT)
    rec(INTERACTIONS, "I-01_auth01_second_launch_with_auth07_preflight",
        upi and rci == 0 and "隔离预检：mode=test" in lti and "已在运行，唤起窗口" in lti
        and pi.poll() is None,
        {"first_pid": pi.pid, "second_rc": rci, "log_preflight": "隔离预检：mode=test" in lti,
         "log_single_instance": "已在运行，唤起窗口" in lti})
    shutdown_http()
    try:
        pi.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(pi)
    wait_closed(10)

    # I-02 AUTH-02 身份采集与 AUTH-07 测试根
    tci = ident.get("test_config_identity") or {}
    iso_path = tci.get("isolated_config_path", "")
    rec(INTERACTIONS, "I-02_auth02_identity_with_auth07_test_root",
        gate_ok and iso_path.lower().startswith(str(TEST_ROOT).lower())
        and tci.get("template_config_sha256") == sha256(CAND / "config.toml")
        and ident.get("test_code_snapshot") == snap_start,
        {"isolated_config_path": iso_path, "template_sha": tci.get("template_config_sha256"),
         "snapshot_match": ident.get("test_code_snapshot") == snap_start})

    # I-03 AUTH-01 异常退出与日志隔离
    pab = start_launch(TEST_ROOT)
    upab, _, _, _ = wait_jarvis(40)
    pab.kill()
    pab.wait(timeout=10)
    lab = read_launch_log(TEST_ROOT)
    rec(INTERACTIONS, "I-03_auth01_abnormal_exit_log_isolation",
        upab and (TEST_ROOT / "logs" / "app.log").is_file() and "隔离预检" in lab
        and not (FORMAL / "logs").exists() and formal_light()["audit_sha256"] == formal_before["audit_sha256"],
        {"test_log": str(TEST_ROOT / "logs" / "app.log"), "formal_logs_exists": (FORMAL / "logs").exists(),
         "formal_audit_same": formal_light()["audit_sha256"] == formal_before["audit_sha256"]})
    wait_closed(10)

    # I-04 AUTH-02 测试结束身份复核
    snap_end = code_snapshot(CAND)
    cfg_end = sha256(CAND / "config.toml")
    rec(INTERACTIONS, "I-04_auth02_end_identity_recheck",
        snap_start == snap_end and cfg_end == sha256(CAND / "config.toml")
        and ident.get("end_snapshot_match") is True,
        {"snapshot_start": snap_start, "snapshot_end": snap_end,
         "config_sha256": cfg_end, "gate_end_snapshot_match": ident.get("end_snapshot_match")})

    # I-05 非法路径启动时的身份记录
    before_i5 = formal_light()
    rc_bad, _, out_bad = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": r"E:\Jarvis",
                                                 "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=25)
    after_i5 = formal_light()
    rec(INTERACTIONS, "I-05_illegal_path_with_identity_record",
        rc_bad == 4 and "隔离预检失败" in out_bad and before_i5 == after_i5
        and snap_start == code_snapshot(CAND),
        {"rc": rc_bad, "output_head": out_bad.splitlines()[:2],
         "formal_unchanged": before_i5 == after_i5,
         "candidate_snapshot": snap_start["digest_sha256"]})

    # I-06 测试根复制失败时的启动拒绝（不完整复制根）
    incomplete = Path(r"E:\DLOS-POSTCORR01-COPYFAIL")
    if incomplete.exists():
        remove_isolated_tree(incomplete, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")
    incomplete.mkdir(parents=True)
    (incomplete / "models").mkdir()
    (incomplete / "runtime").mkdir()
    (incomplete / "config.toml").write_text((CAND / "config.toml").read_text(encoding="utf-8"), encoding="utf-8")
    before_i6 = formal_light()
    r_i6 = subprocess.run([PY, "-X", "utf8", "-B", ".uishot/gate_on_verify.py"], cwd=str(CAND),
                          env={**launch_env(incomplete), "JARVIS_GATE_IDENTITY_OUT": ""},
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    out_i6 = (r_i6.stdout or "") + (r_i6.stderr or "")
    leftover = list((incomplete / "tmp").glob("jarvis-gateon-*")) if (incomplete / "tmp").exists() else []
    rec(INTERACTIONS, "I-06_copy_incomplete_startup_reject",
        r_i6.returncode != 0 and "模型加载失败" in out_i6 and len(leftover) == 0
        and before_i6 == formal_light(),
        {"rc": r_i6.returncode, "model_missing": True, "tmp_leftover": len(leftover),
         "formal_unchanged": before_i6 == formal_light(),
         "out_tail": out_i6.strip().splitlines()[-3:],
         "copy_reconciliation_gate": recon["all_ok"]})
    remove_isolated_tree(incomplete, test_root=Path("E:/"), required_prefix="DLOS-POSTCORR01-")

    formal_after = formal_light()
    formal_unchanged = formal_after == formal_before
    all_ok = (all(x["passed"] for x in NORMAL) and all(x["passed"] for x in AUTH01)
              and all(x["passed"] for x in INTERACTIONS) and formal_unchanged)
    ev = {
        "schema": "dlos.postcorr01.auth-interactions.v1",
        "captured_utc": utcnow(),
        "candidate_code_root": str(CAND),
        "test_root": str(TEST_ROOT),
        "privilege_drop": drop,
        "copy_reconciliation_all_ok": recon["all_ok"],
        "normal_startup": NORMAL,
        "auth01": AUTH01,
        "interactions": INTERACTIONS,
        "formal_before": formal_before,
        "formal_after": formal_after,
        "formal_unchanged": formal_unchanged,
        "summary": {"normal": f"{sum(x['passed'] for x in NORMAL)}/{len(NORMAL)}",
                    "auth01": f"{sum(x['passed'] for x in AUTH01)}/{len(AUTH01)}",
                    "interactions": f"{sum(x['passed'] for x in INTERACTIONS)}/{len(INTERACTIONS)}"},
        "all_ok": all_ok,
    }
    (OUT / "auth-interactions.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8", newline="\n")
    (LOGS / "auth-interactions.out").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    print("AUTH INTERACTIONS:", ev["summary"], "formal_unchanged=", formal_unchanged, "all_ok=", all_ok, flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
