"""
editor_integrator.py — Seamless Auto-Load Integration for FastCut Pro
Detects running NLEs (DaVinci Resolve, Adobe Premiere Pro) completely in-process
without flashing console windows, and loads exported timelines (.fcpxml / .xml)
or clean media files (.mp4) directly into the open tool.
"""

import os
import sys
import time
import subprocess
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List

logger = logging.getLogger("fastcut.integrator")

# Win32 APIs
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    VK_CONTROL = 0x11
    VK_SHIFT = 0x10
    VK_RETURN = 0x0D
    VK_V = 0x56
    VK_I = 0x49
    KEYEVENTF_KEYUP = 0x0002

    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [
            ('dwSize', wintypes.DWORD),
            ('cntUsage', wintypes.DWORD),
            ('th32ProcessID', wintypes.DWORD),
            ('th32DefaultHeapID', ctypes.c_void_p),
            ('th32ModuleID', wintypes.DWORD),
            ('cntThreads', wintypes.DWORD),
            ('th32ParentProcessID', wintypes.DWORD),
            ('pcPriClassBase', ctypes.c_long),
            ('dwFlags', wintypes.DWORD),
            ('szExeFile', ctypes.c_char * 260)
        ]


def ensure_desktop_access():
    if sys.platform != "win32":
        return None
    try:
        hwinsta = user32.OpenWindowStationW("WinSta0", False, 0x0000037F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
        hdesk = user32.OpenDesktopW("Default", 0, False, 0x000001FF)
        return hdesk
    except Exception as e:
        logger.debug(f"ensure_desktop_access note: {e}")
        return None


def detect_open_editors() -> List[Dict[str, Any]]:
    """
    Detects running editing applications (Resolve.exe, Adobe Premiere Pro.exe)
    100% in-process via Win32 Toolhelp snapshot.
    NEVER spawns subprocesses, cmd.exe, or conhost.exe.
    """
    if sys.platform != "win32":
        return []

    editors = []
    try:
        hSnapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if hSnapshot and hSnapshot != -1:
            pe = PROCESSENTRY32()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
            if kernel32.Process32First(hSnapshot, ctypes.byref(pe)):
                while True:
                    exe = pe.szExeFile.decode('latin-1', errors='ignore')
                    exe_lower = exe.lower()
                    if 'resolve' in exe_lower and exe_lower.endswith('.exe'):
                        editors.append({
                            'type': 'davinci',
                            'name': 'DaVinci Resolve',
                            'pid': pe.th32ProcessID,
                            'exe': exe
                        })
                    elif 'premiere' in exe_lower and exe_lower.endswith('.exe'):
                        editors.append({
                            'type': 'premiere',
                            'name': 'Adobe Premiere Pro',
                            'pid': pe.th32ProcessID,
                            'exe': exe
                        })
                    if not kernel32.Process32Next(hSnapshot, ctypes.byref(pe)):
                        break
            kernel32.CloseHandle(hSnapshot)
            return editors
    except Exception as e:
        logger.debug(f"Toolhelp detection note: {e}")

    # Fallback to psutil if available
    try:
        import psutil
        for p in psutil.process_iter(['pid', 'name']):
            try:
                name = (p.info['name'] or '').lower()
                if name == 'resolve.exe' or name.startswith('resolve'):
                    editors.append({
                        'type': 'davinci',
                        'name': 'DaVinci Resolve',
                        'pid': p.info['pid'],
                        'exe': p.info['name']
                    })
                elif 'premiere' in name and name.endswith('.exe'):
                    editors.append({
                        'type': 'premiere',
                        'name': 'Adobe Premiere Pro',
                        'pid': p.info['pid'],
                        'exe': p.info['name']
                    })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass

    return editors


def find_editor_window(editor_type: str, target_pid: Optional[int] = None):
    """
    Finds the main top-level visible window for the editor.
    """
    if sys.platform != "win32":
        return None
    
    hdesk = ensure_desktop_access()
    found_windows = []

    def enum_cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        title = buff.value
        title_lower = title.lower()

        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        cls_lower = cls.value.lower()

        # Ignore web browsers and file explorers that might match title
        if any(b in cls_lower for b in ["chrome", "mozilla", "cabinetwclass", "edge"]):
            return True

        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

        if target_pid and pid.value == target_pid:
            found_windows.append((hwnd, title, pid.value))
        elif editor_type == "davinci" and ("davinci resolve" in title_lower or "resolve" in title_lower):
            found_windows.append((hwnd, title, pid.value))
        elif editor_type == "premiere" and "premiere" in title_lower:
            found_windows.append((hwnd, title, pid.value))
        return True

    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    cb = EnumWindowsProc(enum_cb)
    if hdesk:
        user32.EnumDesktopWindows(hdesk, cb, 0)
    else:
        user32.EnumWindows(cb, 0)

    return found_windows[0][0] if found_windows else None


def bring_window_to_foreground(hwnd) -> bool:
    if not hwnd or sys.platform != "win32":
        return False
    try:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        foreground_hwnd = user32.GetForegroundWindow()
        if foreground_hwnd == hwnd:
            return True

        foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
        current_thread = kernel32.GetCurrentThreadId()
        if foreground_thread != current_thread:
            user32.AttachThreadInput(foreground_thread, current_thread, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            user32.AttachThreadInput(foreground_thread, current_thread, False)
        else:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        return True
    except Exception as e:
        logger.debug(f"bring_window_to_foreground note: {e}")
        return False


def send_key_combo(*keys):
    if sys.platform != "win32":
        return
    for k in keys:
        user32.keybd_event(k, 0, 0, 0)
        time.sleep(0.02)
    time.sleep(0.04)
    for k in reversed(keys):
        user32.keybd_event(k, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.02)


def set_clipboard_text(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        pass
    return False


def try_davinci_script_import(target_path: Path, is_timeline: bool) -> bool:
    """
    Tries to connect to DaVinci Resolve Studio using fuscript.
    Returns True if successfully imported via API.
    """
    fuscript_candidates = [
        Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fuscript.exe"),
        Path(r"C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\fuscript.exe")
    ]
    fuscript_bin = next((c for c in fuscript_candidates if c.exists()), None)
    if not fuscript_bin:
        return False

    clean_target = str(target_path.resolve()).replace("\\", "/")
    script_code = f"""
    local target = [===[{clean_target}]===]
    local is_tl = {'true' if is_timeline else 'false'}
    local r = bmd.scriptapp('Resolve')
    if not r then os.exit(1) end
    local pm = r:GetProjectManager()
    if not pm then os.exit(2) end
    local p = pm:GetCurrentProject()
    if not p then os.exit(3) end
    local mp = p:GetMediaPool()
    if not mp then os.exit(4) end

    if is_tl then
        local tl = mp:ImportTimelineFromFile(target, {{importSourceClips = true}})
        if tl then
            p:SetCurrentTimeline(tl)
            r:OpenPage("edit")
            os.exit(0)
        else
            os.exit(5)
        end
    else
        local items = mp:ImportMedia({{target}})
        if items and #items > 0 then
            r:OpenPage("edit")
            os.exit(0)
        else
            os.exit(6)
        end
    end
    """

    try:
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        res = subprocess.run(
            [str(fuscript_bin), "-x", script_code],
            capture_output=True,
            text=True,
            timeout=4,
            creationflags=creationflags
        )
        return res.returncode == 0
    except Exception:
        return False


def import_to_davinci_resolve(target_path: Path, is_timeline: bool, pid: Optional[int] = None) -> Dict[str, Any]:
    """
    Imports timeline or media into DaVinci Resolve.
    Tries Scripting API first; falls back to window automation.
    """
    target_path = Path(target_path).resolve()
    if not target_path.exists():
        return {"status": "error", "message": f"Target file does not exist: {target_path}"}

    # 1. Try DaVinci Resolve Scripting API (fuscript)
    try:
        if try_davinci_script_import(target_path, is_timeline):
            return {
                "status": "success",
                "tool": "DaVinci Resolve",
                "method": "api",
                "is_timeline": is_timeline,
                "message": "Directly imported into active DaVinci Resolve project via API!"
            }
    except Exception as e:
        logger.debug(f"DaVinci scripting attempt note: {e}")

    # 2. UI Automation Fallback (works with both Free & Studio)
    hwnd = find_editor_window("davinci", pid)
    if not hwnd:
        return {
            "status": "partial",
            "tool": "DaVinci Resolve",
            "message": "DaVinci Resolve is open. In Resolve, press Ctrl+Shift+I to import."
        }

    bring_window_to_foreground(hwnd)
    time.sleep(0.35)

    set_clipboard_text(str(target_path))

    if is_timeline:
        # Import Timeline: Ctrl + Shift + I
        send_key_combo(VK_CONTROL, VK_SHIFT, VK_I)
    else:
        # Import Media: Ctrl + I
        send_key_combo(VK_CONTROL, VK_I)

    # Wait for file open dialog
    time.sleep(0.45)

    # Paste file path and press Enter
    send_key_combo(VK_CONTROL, VK_V)
    time.sleep(0.15)
    send_key_combo(VK_RETURN)

    # If FCPXML, confirm Load XML dialog if presented
    if is_timeline:
        time.sleep(0.45)
        send_key_combo(VK_RETURN)

    return {
        "status": "success",
        "tool": "DaVinci Resolve",
        "method": "automation",
        "is_timeline": is_timeline,
        "message": "Directly loaded into DaVinci Resolve!"
    }


def import_to_premiere_pro(target_path: Path, is_timeline: bool, pid: Optional[int] = None) -> Dict[str, Any]:
    """
    Imports sequence XML or media into Adobe Premiere Pro.
    """
    target_path = Path(target_path).resolve()
    if not target_path.exists():
        return {"status": "error", "message": f"Target file does not exist: {target_path}"}

    premiere_candidates = [
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2026\Adobe Premiere Pro.exe"),
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2025\Adobe Premiere Pro.exe"),
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2024\Adobe Premiere Pro.exe"),
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2023\Adobe Premiere Pro.exe"),
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2022\Adobe Premiere Pro.exe"),
        Path(r"C:\Program Files\Adobe\Adobe Premiere Pro CC\Adobe Premiere Pro.exe"),
    ]
    adobe_dir = Path(r"C:\Program Files\Adobe")
    if adobe_dir.exists():
        for p in adobe_dir.glob("**/Adobe Premiere Pro.exe"):
            if p not in premiere_candidates:
                premiere_candidates.append(p)
    premiere_bin = next((c for c in premiere_candidates if c.exists()), None)

    hwnd = find_editor_window("premiere", pid)
    if hwnd:
        bring_window_to_foreground(hwnd)
        time.sleep(0.3)

    if premiere_bin:
        try:
            creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            subprocess.Popen([str(premiere_bin), str(target_path)], creationflags=creationflags)
            return {
                "status": "success",
                "tool": "Adobe Premiere Pro",
                "method": "cli",
                "is_timeline": is_timeline,
                "message": "Directly loaded sequence into Adobe Premiere Pro!"
            }
        except Exception as e:
            logger.debug(f"Premiere CLI note: {e}")

    if hwnd:
        set_clipboard_text(str(target_path))
        send_key_combo(VK_CONTROL, VK_I)
        time.sleep(0.4)
        send_key_combo(VK_CONTROL, VK_V)
        time.sleep(0.15)
        send_key_combo(VK_RETURN)
        return {
            "status": "success",
            "tool": "Adobe Premiere Pro",
            "method": "automation",
            "is_timeline": is_timeline,
            "message": "Directly loaded sequence into Adobe Premiere Pro!"
        }

    return {
        "status": "partial",
        "tool": "Adobe Premiere Pro",
        "message": "Adobe Premiere Pro is running. In Premiere, choose File > Import."
    }


def auto_load_exported_files(
    resolve_fcpxml: Optional[str] = None,
    premiere_xml: Optional[str] = None,
    clean_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    Main entry point: detects open editors and directly loads the appropriate file.
    """
    editors = detect_open_editors()
    if not editors:
        return {
            "status": "no_editor_open",
            "message": "No open editing tool detected."
        }

    for editor in editors:
        if editor['type'] == 'davinci':
            if resolve_fcpxml and Path(resolve_fcpxml).exists():
                return import_to_davinci_resolve(Path(resolve_fcpxml), is_timeline=True, pid=editor.get('pid'))
            elif clean_file and Path(clean_file).exists():
                return import_to_davinci_resolve(Path(clean_file), is_timeline=False, pid=editor.get('pid'))
        elif editor['type'] == 'premiere':
            if premiere_xml and Path(premiere_xml).exists():
                return import_to_premiere_pro(Path(premiere_xml), is_timeline=True, pid=editor.get('pid'))
            elif clean_file and Path(clean_file).exists():
                return import_to_premiere_pro(Path(clean_file), is_timeline=False, pid=editor.get('pid'))

    return {
        "status": "no_match",
        "message": "Running editor did not match exported format."
    }
