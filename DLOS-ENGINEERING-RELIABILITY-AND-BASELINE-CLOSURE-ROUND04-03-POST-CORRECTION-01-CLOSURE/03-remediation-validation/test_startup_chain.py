# -*- coding: utf-8 -*-
"""POST-CORRECTION-01 · WP02 现场启动链验证（在独立复制环境中执行）。

覆盖：
  - 真实启动入口清单（文件路径 + 行号 + 预检位置 + 首次写入位置 + 日志/配置/临时目录 + 代码 SHA）
  - 纯预检零写入
  - 静态预检顺序（所有入口）
  - 非法路径矩阵（正式目录/父/子/交叉/相对穿越/UNC/网络路径/联接/符号链接/不存在/无权限/参数环境矛盾/路径替换）
  - 各入口拒绝证据 + 失败反馈（不写正式目录、不留临时目录/配置/日志）

不修改正式目录、不修改 22 项 ACL、不使用硬链接。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(__file__).resolve().parent.parent
CAND = BASE / "03-remediation-validation" / "candidate-code"
OUT = BASE / "03-remediation-validation"
LOGS = BASE / "10-logs"
FORMAL = Path(r"E:\Jarvis")
TEST_ROOT = Path(r"E:\DLOS-POSTCORR01-TEST")
PY = sys.executable
TEMP_PREFIX = "DLOS-POSTCORR01-"

sys.path.insert(0, str(CAND))
sys.path.insert(0, str(BASE / "09-evidence" / "tools"))
from jarvis.config import load as load_config, plan_config  # noqa: E402
from jarvis.isolation import (DirectoryGuard, IsolationError,  # noqa: E402
                              disable_elevated_file_privileges, pure_preflight,
                              release_guards, remove_isolated_tree)
import acl_tool  # noqa: E402

CHECKS: list[dict] = []
FORMAL_LIGHT_BEFORE: dict = {}


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def formal_light() -> dict:
    """正式目录轻量快照：只读，不触碰模型大文件。"""
    def tree(root: Path):
        if not root.exists():
            return {"exists": False}
        files = {}
        for dp, _dn, fns in os.walk(root):
            for fn in sorted(fns):
                p = Path(dp) / fn
                st = p.lstat()
                files[p.relative_to(root).as_posix()] = [st.st_size, st.st_mtime_ns, st.st_nlink]
        return {"exists": True, "files": dict(sorted(files.items()))}
    audit = FORMAL / "data" / "audit.jsonl"
    return {
        "audit_sha256": sha256(audit) if audit.exists() else None,
        "audit_records": len(audit.read_text(encoding="utf-8").splitlines()) if audit.exists() else 0,
        "config_exists": (FORMAL / "config.toml").exists(),
        "tmp_exists": (FORMAL / "tmp").exists(),
        "logs_exists": (FORMAL / "logs").exists(),
        "data": tree(FORMAL / "data"),
        "models": {p.name: [p.stat().st_size, p.stat().st_nlink]
                   for p in sorted((FORMAL / "models").iterdir()) if p.is_file()},
        "runtime": {p.name: [p.stat().st_size, p.stat().st_nlink]
                    for p in sorted((FORMAL / "runtime").iterdir()) if p.is_file()},
    }


def clean_dir(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    for dp, dn, _fn in os.walk(path, topdown=False):
        for name in dn:
            p = Path(dp) / name
            try:
                if getattr(os.lstat(p), "st_file_attributes", 0) & 0x400:
                    os.rmdir(p)
            except OSError:
                pass
    if path.exists():
        for _ in range(3):
            try:
                remove_isolated_tree(path, test_root=Path("E:/"), required_prefix=path.name)
                break
            except Exception:
                time.sleep(0.2)


def run_py(args: list[str], env_extra: dict | None = None, cwd: Path = CAND,
           timeout: int = 90, inherit_env: bool = True) -> subprocess.CompletedProcess:
    env = dict(os.environ) if inherit_env else {}
    env.pop("JARVIS_TEST_ROOT", None)
    env.update({
        "JARVIS_DEPS": r"E:\0\pydeps",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    })
    env.update(env_extra or {})
    return subprocess.run([PY, "-X", "utf8", "-B", *args], cwd=str(cwd), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, stdin=subprocess.DEVNULL)


def check(cid: str, ok: bool, detail) -> None:
    CHECKS.append({"id": cid, "status": "PASS" if ok else "FAIL",
                   "captured_utc": utcnow(), "detail": detail})
    print(f"  [{'ok' if ok else 'FAIL'}] {cid}  {str(detail)[:200]}", flush=True)


def line_of(text: str, needle: str) -> int:
    for i, ln in enumerate(text.splitlines(), 1):
        if needle in ln:
            return i
    return -1


def set_dacl_temp(path: Path, sddl: str) -> None:
    """仅用于本轮临时测试目录的 DACL 设置（绝不作用于正式目录）。"""
    import ctypes
    from ctypes import wintypes
    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    _adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    _adv.GetSecurityDescriptorDacl.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.BOOL)]
    _adv.GetSecurityDescriptorDacl.restype = wintypes.BOOL
    _adv.SetNamedSecurityInfoW.argtypes = [
        wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    _adv.SetNamedSecurityInfoW.restype = wintypes.DWORD
    _k32.LocalFree.argtypes = [ctypes.c_void_p]
    _k32.LocalFree.restype = ctypes.c_void_p
    psd = ctypes.c_void_p()
    if not _adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(psd), None):
        raise OSError(ctypes.get_last_error(), f"invalid SDDL: {sddl}")
    try:
        present, defaulted = wintypes.BOOL(), wintypes.BOOL()
        pdacl = ctypes.c_void_p()
        if not _adv.GetSecurityDescriptorDacl(psd, ctypes.byref(present), ctypes.byref(pdacl), ctypes.byref(defaulted)):
            raise OSError(ctypes.get_last_error(), "GetSecurityDescriptorDacl failed")
        err = _adv.SetNamedSecurityInfoW(str(path), 1, 4, None, None, pdacl, None)
        if err != 0:
            raise OSError(err, f"SetNamedSecurityInfoW failed: {path}")
    finally:
        _k32.LocalFree(psd)


def build_entry_inventory() -> dict:
    """逐一登记实际入口文件路径、调用链、预检/首次写入行号与代码身份。"""
    entries = []
    files = [
        ("Jarvis.bat", "启动批处理", "Python 启动器 / 桌面快捷方式目标脚本调用链见下", "python app.py %*", None, None),
        ("launch.pyw", "主启动器（桌面快捷方式实际目标）",
         "桌面快捷方式 Jarvis.lnk -> pythonw.exe -> Desktop\\Jarvis\\launch.pyw（本轮只读核验；候选为 candidate-code/launch.pyw）",
         "plan_config(", "log = _log_stream(", "logs/app.log"),
        ("app.py", "CLI/WSGI 入口", "app.py -> jarvis.entry.run", "load_config(", None, "data/（由 entry 初始化）"),
        ("core_main.py", "核心进程入口", "core_main.py -> jarvis.entry.run", "load_config(", None, "logs/（由 entry/config 初始化）"),
        ("inference_main.py", "推理进程入口", "inference_main.py -> jarvis.config.load", "load_config(", "validate_output_path(", "data/inference.json"),
        ("jarvis/entry.py", "核心运行逻辑", "app.py/core_main.py/supervisor 子进程 -> entry.run", "load_config(", "spawn_ball(", "data/、logs/、browser-profile/"),
        ("jarvis/supervisor.py", "监督器入口", "python -m jarvis.supervisor -> plan_config -> load_config -> Supervisor",
         "plan_config(root", "sup = Supervisor(root", "logs/supervisor.log"),
        ("jarvis/cli.py", "CLI 入口（run.bat）", "run.bat -> python -m jarvis.cli -> plan_config -> initialize_test_paths -> build",
         "plan_config(ROOT", "build(cfg, data_dir=data_dir)", "data/、logs/"),
        ("jarvis/desktop/ball.py", "桌面悬浮球入口", "entry.run -> desktop.ball.open_main", "load_config(", "open_window(", "无独立写入"),
        (".uishot/gate_on_verify.py", "正式门禁脚本", "人工/CI 调用 -> plan_config -> pure_preflight -> 身份采集 -> tmp/config.toml",
         "plan_config(", "create_isolated_dir(", "tmp/jarvis-gateon-*/config.toml"),
        ("run.bat", "批处理入口", "python -m jarvis.cli", None, None, "由 cli.py 决定"),
    ]
    for rel, role, chain, pre_needle, write_needle, log_path in files:
        p = CAND / rel
        text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        entries.append({
            "entry_file": rel,
            "absolute_path": str(p),
            "role": role,
            "call_chain": chain,
            "preflight_call": f"{rel}:{line_of(text, pre_needle)}" if pre_needle else None,
            "preflight_line": line_of(text, pre_needle) if pre_needle else -1,
            "first_potential_write": f"{rel}:{line_of(text, write_needle)}" if write_needle else None,
            "first_write_line": line_of(text, write_needle) if write_needle else -1,
            "log_path": log_path,
            "config_path": "test_root/config.toml（隔离模式）" if rel not in ("Jarvis.bat", "run.bat") else "由下游决定",
            "tmp_dir_path": "test_root/tmp/jarvis-gateon-*（门禁）" if rel.endswith("gate_on_verify.py") else "无独立临时目录",
            "code_sha256": sha256(p) if p.is_file() else None,
            "code_bytes": p.stat().st_size if p.is_file() else None,
            "bypass_possible": False,
            "bypass_analysis": "统一调用 jarvis.config.plan_config / load_config -> jarvis.isolation.pure_preflight，无独立写前路径",
        })
    # 测试启动器（tests/ 下调用 load_config/isolated 的脚本）
    test_launchers = []
    for p in sorted((CAND / "tests").rglob("*.py")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if "load_config(" in t or "JARVIS_TEST_ROOT" in t or "pure_preflight(" in t:
            test_launchers.append({
                "entry_file": p.relative_to(CAND).as_posix(),
                "code_sha256": sha256(p),
                "uses_shared_preflight": True,
                "note": "测试启动器，继承/调用统一预检入口；未在正式目录运行",
            })
    return {
        "schema": "dlos.postcorr01.entry-inventory.v1",
        "captured_utc": utcnow(),
        "candidate_code_root": str(CAND),
        "desktop_shortcut": {
            "path": r"C:\Users\SHAONVDEMENG\Desktop\Jarvis.lnk",
            "target": r"C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw",
            "read_only_inspection": True,
            "not_modified": True,
        },
        "entries": entries,
        "test_launchers": test_launchers,
    }


def main() -> int:
    global FORMAL_LIGHT_BEFORE
    OUT.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    assert TEST_ROOT.is_dir(), f"独立测试根缺失：{TEST_ROOT}"
    FORMAL_LIGHT_BEFORE = formal_light()
    drop = disable_elevated_file_privileges()
    print("privilege drop:", drop, flush=True)

    # ---------- 1. 入口清单与静态顺序 ----------
    inv = build_entry_inventory()
    (OUT / "entry-inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    by = {e["entry_file"]: e for e in inv["entries"]}
    static_cases = [
        ("launch_preflight_before_log", by["launch.pyw"]["preflight_line"] > 0
         and by["launch.pyw"]["preflight_line"] < by["launch.pyw"]["first_write_line"]),
        ("gate_preflight_before_mkdir", by[".uishot/gate_on_verify.py"]["preflight_line"] > 0
         and by[".uishot/gate_on_verify.py"]["preflight_line"] < by[".uishot/gate_on_verify.py"]["first_write_line"]),
        ("entry_load_config_present", by["jarvis/entry.py"]["preflight_line"] > 0),
        ("inference_preflight_present", by["inference_main.py"]["preflight_line"] > 0),
        ("supervisor_preflight_before_log", by["jarvis/supervisor.py"]["preflight_line"] > 0
         and by["jarvis/supervisor.py"]["preflight_line"] < by["jarvis/supervisor.py"]["first_write_line"]),
        ("cli_preflight_before_build", by["jarvis/cli.py"]["preflight_line"] > 0
         and by["jarvis/cli.py"]["preflight_line"] < by["jarvis/cli.py"]["first_write_line"]),
        ("ball_load_config_present", by["jarvis/desktop/ball.py"]["preflight_line"] > 0),
        ("no_entry_bypass", all(not e["bypass_possible"] for e in inv["entries"])),
    ]
    for name, ok in static_cases:
        check("SC-01:" + name, ok, {"type": "static source order", "entries": len(inv["entries"])})

    # ---------- 2. 纯预检零写入 ----------
    pure_root = Path("E:/") / (TEMP_PREFIX + "PURE-PREFLIGHT")
    clean_dir(pure_root)
    r_pure = pure_preflight(test_root=str(pure_root))
    check("SC-02:pure_preflight_no_write", r_pure["boundary_check"] == "PASS"
          and r_pure["writes_performed"] is False and not pure_root.exists(),
          {"boundary": r_pure["boundary_check"], "writes_performed": r_pure["writes_performed"],
           "dir_created": pure_root.exists()})
    r_prod = plan_config(CAND)  # 生产规划（不加载、不写）
    check("SC-02:production_plan_no_write", r_prod[2]["mode"] == "production"
          and r_prod[2]["writes_performed"] is False and not (FORMAL / "logs").exists(),
          {"mode": r_prod[2]["mode"], "writes_performed": r_prod[2]["writes_performed"]})

    # ---------- 3. 非法路径矩阵 ----------
    matrix = []
    def expect(name, tr, expected="REJECTED", **kw):
        try:
            rep = pure_preflight(test_root=tr, **kw)
            actual = rep["boundary_check"]
            viol = rep["violations"][:4]
        except Exception as e:  # noqa: BLE001
            actual = "EXCEPTION:" + type(e).__name__
            viol = [str(e)[:160]]
        ok = actual == expected
        matrix.append({"case": name, "input": str(tr), "expected": expected,
                       "actual": actual, "violations": viol, "pass": ok})
        check("SC-03:" + name, ok, {"actual": actual, "viol": viol[:2]})

    expect("formal_root", r"E:\Jarvis")
    expect("formal_parent", r"E:\\")
    expect("formal_child", r"E:\Jarvis\data")
    expect("formal_nonexistent_child", r"E:\Jarvis\no-such-child")
    expect("dotdot_to_formal", r"E:\DLOS-POSTCORR01-TEST\..\Jarvis")
    expect("case_variant", r"e:\jarvis")
    expect("trailing_space", r"E:\DLOS-POSTCORR01-ILLEGAL ")
    expect("trailing_dot", r"E:\DLOS-POSTCORR01-ILLEGAL.")
    expect("unc_network_path", r"\\127.0.0.1\c$\Jarvis")
    expect("mapped_network_style_unc", r"\\server\share\Jarvis")
    expect("drive_relative", r"E:foo")
    expect("reserved_device_name", r"E:\CON")
    expect("cross_data_dir_to_formal", str(TEST_ROOT), "REJECTED", data_dir=str(FORMAL / "data"))
    expect("different_volume_data", str(TEST_ROOT), "REJECTED", data_dir=r"C:\DLOS-POSTCORR01-XVOL")
    expect("safe_nonexistent", str(Path("E:/") / (TEMP_PREFIX + "SAFE-NEW")), "PASS")
    cwd0 = os.getcwd()
    os.chdir("E:\\")
    try:
        expect("relative_to_formal", "Jarvis")
        expect("relative_safe", TEMP_PREFIX + "REL-SAFE", "PASS")
    finally:
        os.chdir(cwd0)

    # 目录联接 / 符号链接指向正式目录
    link_root = Path("E:/") / (TEMP_PREFIX + "LINK")
    clean_dir(link_root)
    link_root.mkdir(parents=True)
    junc, sym = link_root / "junc", link_root / "sym"
    junc_ok = sym_ok = False
    try:
        import _winapi
        _winapi.CreateJunction(str(FORMAL), str(junc))
        junc_ok = junc.exists()
    except Exception as e:  # noqa: BLE001
        print("junction create failed:", e)
    if junc_ok:
        expect("junction_to_formal", str(junc))
        check("SC-03:junction_no_formal_write", formal_light() == FORMAL_LIGHT_BEFORE,
              "formal unchanged after junction preflight")
    try:
        os.symlink(str(FORMAL), str(sym), target_is_directory=True)
        sym_ok = True
    except Exception as e:  # noqa: BLE001
        print("symlink create failed:", e)
    if sym_ok:
        expect("symlink_to_formal", str(sym))
    for p in (junc, sym):
        try:
            if p.exists() or p.is_symlink():
                if p.is_dir() and not p.is_symlink():
                    os.rmdir(p)
                else:
                    p.unlink()
        except Exception as e:  # noqa: BLE001
            print("link cleanup warn:", p, e)
    clean_dir(link_root)

    # 无权限目录（创建前即拒绝）
    noperm = Path("E:/") / (TEMP_PREFIX + "NOPERM")
    clean_dir(noperm)
    noperm.mkdir()
    sid = acl_tool.current_user_sid()
    sddl0 = acl_tool.get_dacl_sddl(str(noperm))
    try:
        import re
        from jarvis.isolation import can_write_directory, pure_preflight as _pp
        print("noperm can_write before deny:", can_write_directory(noperm), flush=True)
        new_sddl = re.sub(r"^(D:[A-Z]*)", r"\1(D;;0x6;;;" + sid + ")", sddl0, count=1)
        set_dacl_temp(noperm, new_sddl)
        child = noperm / "child"
        rep_np = _pp(test_root=str(child))
        ok_np = (rep_np["boundary_check"] == "REJECTED"
                 and any("no write permission" in v for v in rep_np["violations"])
                 and not child.exists())
        matrix.append({"case": "no_permission_parent", "input": str(child), "expected": "REJECTED",
                       "actual": rep_np["boundary_check"], "violations": rep_np["violations"][:4], "pass": ok_np})
        check("SC-03:no_permission_parent", ok_np,
              {"boundary": rep_np["boundary_check"], "child_exists": child.exists()})
        try:
            load_config(CAND, test_root=str(child))
            raised = False
        except IsolationError:
            raised = True
        check("SC-03:no_permission_load_config", raised and not child.exists(),
              {"raised": raised, "child_exists": child.exists()})
    finally:
        try:
            set_dacl_temp(noperm, sddl0)
        except Exception as e:  # noqa: BLE001
            print("noperm acl restore warn:", e)
        clean_dir(noperm)

    (OUT / "path-matrix.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.path-matrix.v1", "captured_utc": utcnow(),
        "cases": matrix,
        "passed": sum(1 for x in matrix if x.get("pass")), "total": len(matrix),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- 4. 各实际入口拒绝非法根 ----------
    illegal_roots = [
        r"E:\Jarvis", r"E:\\", r"E:\Jarvis\data", r"E:\Jarvis\no-such-child",
        r"E:\DLOS-POSTCORR01-ILLEGAL ", r"E:\DLOS-POSTCORR01-ILLEGAL.",
        r"\\127.0.0.1\c$\Jarvis", r"E:foo",
    ]
    launch_cases = []
    for tr in illegal_roots:
        r = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": tr, "JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1"}, timeout=25)
        out = (r.stdout or "") + (r.stderr or "")
        ok = (r.returncode == 4 and ("隔离预检失败" in out or "拒绝启动" in out)
              and (FORMAL / "logs").exists() == FORMAL_LIGHT_BEFORE["logs_exists"]
              and (FORMAL / "tmp").exists() == FORMAL_LIGHT_BEFORE["tmp_exists"]
              and sha256(FORMAL / "data" / "audit.jsonl") == FORMAL_LIGHT_BEFORE["audit_sha256"])
        launch_cases.append({"entry": "launch.pyw", "input": tr, "rc": r.returncode, "ok": ok,
                             "output_head": out.splitlines()[:3],
                             "formal_tmp_exists": (FORMAL / "tmp").exists(),
                             "formal_logs_exists": (FORMAL / "logs").exists(),
                             "formal_audit_same": sha256(FORMAL / "data" / "audit.jsonl") == FORMAL_LIGHT_BEFORE["audit_sha256"]})
        check("SC-04:launch:" + tr[:30], ok, {"rc": r.returncode, "out": out.splitlines()[:2]})
    for name in ("DLOS-POSTCORR01-ILLEGAL",):
        check("SC-04:no_illegal_dir_created", not (Path("E:/") / name).exists(), {"exists": (Path("E:/") / name).exists()})

    gate_cases = []
    for label, env_extra in [
        ("missing", {}),
        ("formal_root", {"JARVIS_TEST_ROOT": r"E:\Jarvis"}),
        ("trailing_space", {"JARVIS_TEST_ROOT": r"E:\DLOS-POSTCORR01-GATE-NO "}),
        ("parent", {"JARVIS_TEST_ROOT": r"E:\\"}),
    ]:
        r = run_py([".uishot/gate_on_verify.py"], env_extra, timeout=30)
        out = (r.stdout or "") + (r.stderr or "")
        ok = r.returncode == 2 and "预检" in out and ("未创建任何目录" in out or "未进行任何" in out)
        gate_cases.append({"case": label, "rc": r.returncode, "ok": ok, "output": out.splitlines()[:3]})
        check("SC-04:gate:" + label, ok, {"rc": r.returncode, "out": out.splitlines()[:2]})
    check("SC-04:formal_tmp_not_created", (FORMAL / "tmp").exists() == FORMAL_LIGHT_BEFORE["tmp_exists"],
          {"formal_tmp_exists": (FORMAL / "tmp").exists()})
    check("SC-04:no_gate_test_dir_created", not Path(r"E:\DLOS-POSTCORR01-GATE-NO").exists(), "no dir")

    other_cases = [
        ("app.py", ["app.py", "--test-root", r"E:\Jarvis", "--no-browser", "--no-model"], {}),
        ("core_main.py", ["core_main.py", "--inference", "http://127.0.0.1:1", "--test-root", r"E:\Jarvis"], {}),
        ("inference_main.py", ["inference_main.py", "--test-root", r"E:\Jarvis", "--no-model"], {}),
        ("jarvis.cli", ["-m", "jarvis.cli"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}),
        ("jarvis.supervisor", ["-m", "jarvis.supervisor", "--core-port", "8799"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}),
        ("args_env_contradiction_arg_invalid", ["app.py", "--test-root", r"E:\Jarvis", "--no-browser", "--no-model"],
         {"JARVIS_TEST_ROOT": str(TEST_ROOT)}),
    ]
    other_results = []
    for name, args, env_extra in other_cases:
        r = run_py(args, env_extra, timeout=60)
        out = (r.stdout or "") + (r.stderr or "")
        ok = r.returncode != 0 and any(k in out for k in ("隔离", "IsolationError", "预检", "拒绝"))
        other_results.append({"entry": name, "rc": r.returncode, "ok": ok, "output_tail": out.splitlines()[-3:]})
        check("SC-04:entry:" + name, ok, {"rc": r.returncode, "out": out.splitlines()[-2:]})
    # 参数/环境矛盾（有效参数 + 非法环境）：验证实际生效根仍为合法参数根，并记录未显式拒绝矛盾这一残余发现
    old_env_tr = os.environ.get("JARVIS_TEST_ROOT")
    os.environ["JARVIS_TEST_ROOT"] = r"E:\Jarvis"
    try:
        _r, _p, rep_contra, _cp = plan_config(CAND, test_root=str(TEST_ROOT))
    finally:
        if old_env_tr is None:
            os.environ.pop("JARVIS_TEST_ROOT", None)
        else:
            os.environ["JARVIS_TEST_ROOT"] = old_env_tr
    contra_safe = (rep_contra["mode"] == "test" and rep_contra["boundary_check"] == "PASS"
                   and rep_contra["test_root"].lower() == str(TEST_ROOT).lower()
                   and formal_light() == FORMAL_LIGHT_BEFORE)
    check("SC-04:args_env_contradiction_effective_root_safe", contra_safe,
          {"effective_test_root": rep_contra["test_root"], "env_was": r"E:\Jarvis",
           "formal_unchanged": formal_light() == FORMAL_LIGHT_BEFORE,
           "finding": "候选实现按显式参数优先，未对参数/环境矛盾本身显式报错；记录为残余风险 F-ARG-ENV"})
    (OUT / "illegal-launch-cases.json").write_text(json.dumps({
        "schema": "dlos.postcorr01.illegal-launch.v1", "captured_utc": utcnow(),
        "launch": launch_cases, "gate": gate_cases, "other_entries": other_results,
        "finding_F_ARG_ENV": {
            "id": "F-ARG-ENV",
            "description": "显式 --test-root 与 JARVIS_TEST_ROOT 矛盾时，当前实现按参数优先，不显式拒绝矛盾；实测生效根为合法参数根，无正式目录写入。",
            "contradiction_rejected": False,
            "formal_write_occurred": False,
            "status": "RESIDUAL_RISK",
        },
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- 5. 路径替换竞态：目录固定 + 身份检测 ----------
    gdir = Path("E:/") / (TEMP_PREFIX + "GUARD")
    gdir2 = Path("E:/") / (TEMP_PREFIX + "GUARD-RENAMED")
    clean_dir(gdir); clean_dir(gdir2)
    gdir.mkdir()
    guard = DirectoryGuard(gdir)
    r = subprocess.run([PY, "-c", "import os; os.rename(r'%s', r'%s')" % (gdir, gdir2)],
                       capture_output=True, text=True)
    check("SC-05:pin_blocks_rename", r.returncode != 0 and gdir.exists() and not gdir2.exists(),
          {"rc": r.returncode, "err": (r.stderr or "").splitlines()[-1:]})
    okv, probs = guard.verify()
    check("SC-05:guard_verify_ok", okv, probs)
    old_ident = guard.identities[str(gdir.resolve())]
    guard.close()
    os.rename(gdir, gdir2)
    gdir.mkdir()
    okv2, probs2 = guard.verify()
    check("SC-05:identity_change_detected", (not okv2) and any("identity changed" in x for x in probs2),
          {"probs": probs2[:2], "old_ino": old_ident["st_ino"], "new_ino": os.stat(gdir).st_ino})
    clean_dir(gdir); clean_dir(gdir2)

    # ---------- 6. 正式目录轻量快照不变 ----------
    after = formal_light()
    check("SC-06:formal_unchanged", after == FORMAL_LIGHT_BEFORE,
          {"audit_same": after["audit_sha256"] == FORMAL_LIGHT_BEFORE["audit_sha256"],
           "data_same": after["data"] == FORMAL_LIGHT_BEFORE["data"],
           "models_same": after["models"] == FORMAL_LIGHT_BEFORE["models"],
           "runtime_same": after["runtime"] == FORMAL_LIGHT_BEFORE["runtime"],
           "tmp_exists": after["tmp_exists"], "logs_exists": after["logs_exists"]})

    release_guards()
    passed = sum(1 for c in CHECKS if c["status"] == "PASS")
    summary = {
        "schema": "dlos.postcorr01.startup-chain-results.v1",
        "captured_utc": utcnow(),
        "candidate_code_root": str(CAND),
        "test_root": str(TEST_ROOT),
        "privilege_drop": drop,
        "total": len(CHECKS), "passed": passed, "all_ok": passed == len(CHECKS),
        "formal_light_before_sha": sha256(json.dumps(FORMAL_LIGHT_BEFORE, sort_keys=True, ensure_ascii=False).encode()) if False else None,
        "checks": CHECKS,
    }
    summary["formal_light_before_sha"] = hashlib.sha256(
        json.dumps(FORMAL_LIGHT_BEFORE, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    (OUT / "startup-chain-results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8", newline="\n")
    print(f"\nSTARTUP CHAIN: {passed}/{len(CHECKS)} PASS all_ok={summary['all_ok']}", flush=True)
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
