"""
desktop_app.py — Native Desktop Application Runner for FastCut
Launches the FastAPI backend in a background thread and displays a native, borderless/standalone
Microsoft Edge WebView2 desktop window without browser chrome.
Supports drag-and-drop onto .exe and command line file arguments.
"""

import os
import sys
import time
import socket
import urllib.parse
import threading
import subprocess
import webbrowser
from pathlib import Path
import uvicorn
import webview

# Handle PyInstaller frozen environment
if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(sys._MEIPASS)
    APP_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    APP_DIR = Path(__file__).resolve().parent

if str(BUNDLE_DIR) not in sys.path:
    sys.path.insert(0, str(BUNDLE_DIR))

import server
import editor_integrator
import filmcraft_builder

DEFAULT_SERVER_PORT = 8586
SERVER_HOST = "127.0.0.1"

LOG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "FastCut" / "logs"
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass
LOG_FILE = LOG_DIR / "desktop_app.log"


def log_message(msg: str):
    try:
        from datetime import datetime
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def _native_open(target_path: Path):
    if sys.platform == "win32":
        os.startfile(str(target_path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target_path)])
    else:
        subprocess.Popen(["xdg-open", str(target_path)])

def _native_reveal(target_path: Path):
    if sys.platform == "win32":
        subprocess.Popen(["explorer.exe", f"/select,{str(target_path)}"])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(target_path)])
    else:
        parent = target_path.parent if target_path.is_file() else target_path
        subprocess.Popen(["xdg-open", str(parent)])


class DesktopAPI:
    """API exposed to JavaScript inside WebView2 / WebEngine"""
    def __init__(self, window):
        self._window = window

    def minimize(self):
        if self._window:
            self._window.minimize()

    def toggle_maximize(self):
        if self._window:
            if getattr(self._window, "is_maximized", False):
                self._window.restore()
                self._window.is_maximized = False
            else:
                self._window.maximize()
                self._window.is_maximized = True

    def close(self):
        log_message("DesktopAPI.close invoked")
        try:
            server.cleanup_subprocesses()
        except Exception:
            pass
        if self._window:
            self._window.destroy()
        os._exit(0)

    def open_url(self, url: str):
        """Opens external URLs (like Buy Me a Coffee) in default browser"""
        try:
            webbrowser.open(url)
            return {"status": "success"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_folder(self, folder_type="cuts"):
        try:
            cfg = server.load_config()
            cfg_export = cfg.get("export_dir", "").strip()
            if cfg_export:
                target = Path(cfg_export).resolve()
            else:
                target = (APP_DIR / "cuts").resolve()
            target.mkdir(parents=True, exist_ok=True)
            _native_open(target)
            return {"status": "success", "folder": str(target)}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_file_location(self, file_path=""):
        try:
            if not file_path:
                return self.open_folder()
            p = Path(file_path).resolve()
            if p.exists() and p.is_file():
                _native_reveal(p)
            elif p.exists():
                _native_open(p)
            else:
                if p.parent.exists():
                    _native_open(p.parent)
                else:
                    return self.open_folder()
            return {"status": "success"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def detect_editors(self):
        try:
            return {"status": "success", "editors": editor_integrator.detect_open_editors()}
        except Exception as e:
            return {"status": "error", "message": str(e), "editors": []}

    def auto_load_editor(self, payload=None):
        try:
            if isinstance(payload, dict):
                fcpxml = payload.get("resolve_fcpxml")
                premiere_xml = payload.get("premiere_xml")
                clean_file = payload.get("clean_file")
            else:
                fcpxml = None
                premiere_xml = None
                clean_file = str(payload) if payload else None
            return editor_integrator.auto_load_exported_files(
                resolve_fcpxml=fcpxml,
                premiere_xml=premiere_xml,
                clean_file=clean_file
            )
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_filmcraft(self, fcproj_path=""):
        try:
            fcproj_p = Path(fcproj_path).resolve() if fcproj_path else None
            filmcraft_bin = filmcraft_builder.get_filmcraft_app()
            if filmcraft_bin and fcproj_p and fcproj_p.exists():
                subprocess.Popen([filmcraft_bin, str(fcproj_p)])
                return {"status": "success", "message": "Project opened in FilmCraft"}
            elif fcproj_p and fcproj_p.exists():
                _native_reveal(fcproj_p)
                return {"status": "success", "message": "Revealed FilmCraft project"}
            else:
                self.open_folder("cuts")
                return {"status": "success", "message": "Export folder opened"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_davinci(self, fcpxml_path=""):
        try:
            editors = editor_integrator.detect_open_editors()
            davinci_running = any(e['type'] == 'davinci' for e in editors)

            if davinci_running and fcpxml_path and Path(fcpxml_path).exists():
                res = editor_integrator.import_to_davinci_resolve(Path(fcpxml_path), is_timeline=True)
                if res.get("status") == "success":
                    return res

            resolve_candidates = [
                Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"),
                Path(r"C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\Resolve.exe")
            ]
            resolve_bin = next((c for c in resolve_candidates if c.exists()), None)
            
            if resolve_bin and not davinci_running:
                subprocess.Popen([str(resolve_bin)])

            # Highlight FCPXML in file manager
            if fcpxml_path and Path(fcpxml_path).exists():
                _native_reveal(Path(fcpxml_path).resolve())
            else:
                self.open_folder("cuts")

            msg = "Timeline ready! In DaVinci Resolve, press Ctrl+Shift+I to import this timeline."
            return {"status": "success", "message": msg}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_premiere(self, xml_path=""):
        try:
            editors = editor_integrator.detect_open_editors()
            premiere_running = any(e['type'] == 'premiere' for e in editors)

            if premiere_running and xml_path and Path(xml_path).exists():
                res = editor_integrator.import_to_premiere_pro(Path(xml_path), is_timeline=True)
                if res.get("status") == "success":
                    return res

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
            if premiere_bin and not premiere_running:
                subprocess.Popen([str(premiere_bin)])

            if xml_path and Path(xml_path).exists():
                _native_reveal(Path(xml_path).resolve())
            else:
                self.open_folder("cuts")

            msg = "Premiere Pro XML ready! In Premiere Pro, choose File > Import to import this sequence."
            return {"status": "success", "message": msg}
        except Exception as e:
            return {"status": "error", "message": str(e)}


def is_port_open(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.1)
        return s.connect_ex((host, port)) == 0


def find_free_port(start_port=8586, host="127.0.0.1"):
    port = start_port
    while port < start_port + 50:
        if not is_port_open(host, port):
            return port
        port += 1
    return start_port


def start_backend(port):
    config = uvicorn.Config(
        server.app,
        host=SERVER_HOST,
        port=port,
        log_level="warning",
        access_log=False
    )
    s = uvicorn.Server(config)
    s.run()


def find_existing_fastcut_window():
    """Finds any existing FastCut window using EnumWindows."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        user32 = ctypes.windll.user32
        found_hwnd = [None]

        def enum_windows_callback(hwnd, lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.lower()
                    if "fastcut" in title:
                        found_hwnd[0] = hwnd
                        return False
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        user32.EnumWindows(WNDENUMPROC(enum_windows_callback), 0)
        return found_hwnd[0]
    except Exception:
        return None


SINGLE_INSTANCE_MUTEX_NAME = "Local\\FastCutPro_SingleInstance_Mutex"
_app_mutex = None


def enforce_single_instance():
    """Ensures only 1 instance of FastCut Pro runs at a time.
    If another instance is active, brings it to foreground.
    If a zombie background process is stuck without a window, cleans it up so the user can launch."""
    global _app_mutex
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        ERROR_ALREADY_EXISTS = 183

        _app_mutex = kernel32.CreateMutexW(None, True, SINGLE_INSTANCE_MUTEX_NAME)
        last_error = kernel32.GetLastError()
        if last_error == ERROR_ALREADY_EXISTS:
            hwnd = find_existing_fastcut_window()
            if hwnd:
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
                sys.exit(0)

            # If no visible window was found, terminate orphaned zombie processes
            current_pid = os.getpid()
            import psutil
            killed_any = False
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    pname = (proc.info['name'] or '').lower()
                    if proc.info['pid'] != current_pid and ('fastcut' in pname):
                        proc.kill()
                        killed_any = True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            if killed_any:
                time.sleep(0.3)
                _app_mutex = kernel32.CreateMutexW(None, True, SINGLE_INSTANCE_MUTEX_NAME)
    except Exception as e:
        log_message(f"enforce_single_instance warning: {e}")


def _run_app():
    log_message("Starting FastCut Pro...")
    # Enforce single application instance with automatic zombie cleanup
    enforce_single_instance()

    # Detect or reserve port
    active_port = DEFAULT_SERVER_PORT
    if not is_port_open(SERVER_HOST, active_port):
        t = threading.Thread(target=start_backend, args=(active_port,), daemon=True)
        t.start()
        for _ in range(240):
            if is_port_open(SERVER_HOST, active_port):
                break
            time.sleep(0.025)
    else:
        # Check if another instance of FastCut is running or find free port
        free_port = find_free_port(active_port + 1)
        t = threading.Thread(target=start_backend, args=(free_port,), daemon=True)
        t.start()
        active_port = free_port
        for _ in range(240):
            if is_port_open(SERVER_HOST, active_port):
                break
            time.sleep(0.025)

    log_message(f"Backend listening on port {active_port}")

    # Determine initial URL
    url = f"http://{SERVER_HOST}:{active_port}"

    # Check if a video file was passed via command line (or dragged onto .exe)
    if len(sys.argv) > 1:
        target_file = Path(sys.argv[1]).resolve()
        if target_file.exists() and target_file.is_file():
            quoted = urllib.parse.quote(str(target_file))
            url = f"{url}?file={quoted}"
            log_message(f"Opening with file argument: {target_file}")

    # Icon path
    icon_candidate = BUNDLE_DIR / "static" / "icon.ico"
    if not icon_candidate.exists():
        icon_candidate = APP_DIR / "static" / "icon.ico"
    icon_path = str(icon_candidate) if icon_candidate.exists() else None

    # Create native Edge WebView2 window
    api_instance = DesktopAPI(None)
    window = webview.create_window(
        title="FastCut Pro",
        url=url,
        width=860,
        height=590,
        min_size=(780, 520),
        background_color="#08090d",
        text_select=False,
        js_api=api_instance
    )
    api_instance._window = window

    def on_window_closed():
        log_message("Main window closed. Cleaning up processes and exiting...")
        try:
            server.cleanup_subprocesses()
        except Exception:
            pass
        os._exit(0)

    window.events.closed += on_window_closed

    log_message("Starting WebView2 / QtWebEngine event loop...")
    webview.start(gui="qt", debug=False)
    on_window_closed()


def main():
    try:
        _run_app()
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        log_message(f"FATAL EXCEPTION in main:\n{tb}")
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"FastCut Pro encountered an unexpected startup error:\n\n{e}\n\nPlease check the log file:\n{LOG_FILE}",
                    "FastCut Pro — Startup Error",
                    0x10  # MB_ICONERROR
                )
            except Exception:
                pass
        sys.exit(1)


if __name__ == "__main__":
    main()
