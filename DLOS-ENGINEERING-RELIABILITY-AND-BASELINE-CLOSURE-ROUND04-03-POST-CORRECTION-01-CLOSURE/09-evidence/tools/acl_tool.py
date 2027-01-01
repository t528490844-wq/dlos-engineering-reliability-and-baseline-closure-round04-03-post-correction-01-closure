# -*- coding: utf-8 -*-
"""ACL 只读检查工具（本轮不修改任何 ACL；仅读取安全描述符）。

提供：
  - current_user_sid()
  - get_security_info(path) -> {dacl_sddl, owner_sid, control_flags, inheritance_protected, auto_inherited}
  - get_dacl_sddl(path)
"""
from __future__ import annotations

import ctypes
import re
import subprocess
from ctypes import wintypes

SE_FILE_OBJECT = 1
OWNER_SECURITY_INFORMATION = 0x00000001
DACL_SECURITY_INFORMATION = 0x00000004
SDDL_REVISION_1 = 1

SE_DACL_PRESENT = 0x0004
SE_DACL_DEFAULTED = 0x0008
SE_DACL_AUTO_INHERIT_REQ = 0x0100
SE_DACL_AUTO_INHERITED = 0x0400
SE_DACL_PROTECTED = 0x1000

_adv = ctypes.WinDLL("advapi32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

_adv.GetNamedSecurityInfoW.argtypes = [
    wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
]
_adv.GetNamedSecurityInfoW.restype = wintypes.DWORD
_adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
    ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p,
]
_adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype = wintypes.BOOL
_adv.GetSecurityDescriptorControl.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(wintypes.WORD), ctypes.POINTER(wintypes.DWORD),
]
_adv.GetSecurityDescriptorControl.restype = wintypes.BOOL
_adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
_adv.ConvertSidToStringSidW.restype = wintypes.BOOL
_k32.LocalFree.argtypes = [ctypes.c_void_p]
_k32.LocalFree.restype = ctypes.c_void_p


def current_user_sid() -> str:
    out = subprocess.run(["whoami", "/user"], capture_output=True).stdout.decode("gbk", "replace")
    m = re.search(r"S-1-[0-9-]+", out)
    if not m:
        raise RuntimeError("无法解析当前用户 SID")
    return m.group(0)


def _sid_to_str(psid) -> str:
    sptr = wintypes.LPWSTR()
    if not _adv.ConvertSidToStringSidW(psid, ctypes.byref(sptr)):
        raise OSError(ctypes.get_last_error(), "ConvertSidToStringSidW failed")
    try:
        return ctypes.wstring_at(sptr)
    finally:
        _k32.LocalFree(sptr)


def get_security_info(path: str) -> dict:
    """只读获取 DACL SDDL、所有者 SID 与控制标志。"""
    psd = ctypes.c_void_p()
    psid_owner = ctypes.c_void_p()
    err = _adv.GetNamedSecurityInfoW(
        str(path), SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
        ctypes.byref(psid_owner), None, None, None, ctypes.byref(psd),
    )
    if err != 0:
        raise OSError(err, f"GetNamedSecurityInfoW failed for {path}")
    try:
        sptr = wintypes.LPWSTR()
        if not _adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            psd, SDDL_REVISION_1, DACL_SECURITY_INFORMATION, ctypes.byref(sptr), None
        ):
            raise OSError(ctypes.get_last_error(), "ConvertSecurityDescriptorToStringSecurityDescriptorW failed")
        try:
            sddl = ctypes.wstring_at(sptr)
        finally:
            _k32.LocalFree(sptr)
        control = wintypes.WORD()
        rev = wintypes.DWORD()
        _adv.GetSecurityDescriptorControl(psd, ctypes.byref(control), ctypes.byref(rev))
        owner = _sid_to_str(psid_owner)
        return {
            "dacl_sddl": sddl,
            "owner_sid": owner,
            "control_flags": int(control.value),
            "inheritance_protected": bool(control.value & SE_DACL_PROTECTED),
            "auto_inherited": bool(control.value & SE_DACL_AUTO_INHERITED),
            "dacl_present": bool(control.value & SE_DACL_PRESENT),
        }
    finally:
        _k32.LocalFree(psd)


def get_dacl_sddl(path: str) -> str:
    return get_security_info(path)["dacl_sddl"]


def deny_ace_for_sid(dacl_sddl: str, sid: str) -> list[str]:
    """返回 DACL 中属于指定 SID 的 Deny ACE 列表（原始 ACE 文本）。"""
    return [a for a in re.findall(r"\([^()]*\)", dacl_sddl)
            if a.startswith("(D;") and a.rstrip(")").endswith(f";;;{sid}")]
