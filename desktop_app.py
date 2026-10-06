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

DEFAULT_SERVER_PORT = 8586
SERVER_HOST = "127.0.0.1"


class DesktopAPI:
    """API exposed to JavaScript inside WebView2"""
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
        server.cleanup_subprocesses()
        if self._window:
            self._window.destroy()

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
            os.startfile(str(target))
            return {"status": "success", "folder": str(target)}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_file_location(self, file_path=""):
        try:
            if not file_path:
                return self.open_folder()
            p = Path(file_path).resolve()
            if p.exists() and p.is_file():
                subprocess.Popen(["explorer.exe", f"/select,{str(p)}"])
            elif p.exists():
                os.startfile(str(p))
            else:
                if p.parent.exists():
                    os.startfile(str(p.parent))
                else:
                    return self.open_folder()
            return {"status": "success"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_davinci(self, fcpxml_path=""):
        try:
            resolve_candidates = [
                Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"),
                Path(r"C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\Resolve.exe")
            ]
            resolve_bin = next((c for c in resolve_candidates if c.exists()), None)
            
            if resolve_bin:
                task_check = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe"], capture_output=True, text=True)
                if "Resolve.exe" not in task_check.stdout:
                    subprocess.Popen([str(resolve_bin)])

            # Highlight FCPXML in Windows Explorer
            if fcpxml_path and Path(fcpxml_path).exists():
                subprocess.Popen(["explorer.exe", f"/select,{str(Path(fcpxml_path).resolve())}"])
            else:
                self.open_folder("cuts")

            msg = "Timeline ready! In DaVinci Resolve, press Ctrl+Shift+I to import this timeline."
            return {"status": "success", "message": msg}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_premiere(self, xml_path=""):
        try:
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
            if premiere_bin:
                task_check = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Adobe Premiere Pro.exe"], capture_output=True, text=True)
                if "Adobe Premiere Pro.exe" not in task_check.stdout:
                    subprocess.Popen([str(premiere_bin)])

            if xml_path and Path(xml_path).exists():
                subprocess.Popen(["explorer.exe", f"/select,{str(Path(xml_path).resolve())}"])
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


def main():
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
        # Check if another instance of Fast Cutter is running or find free port
        free_port = find_free_port(active_port + 1)
        t = threading.Thread(target=start_backend, args=(free_port,), daemon=True)
        t.start()
        active_port = free_port
        for _ in range(240):
            if is_port_open(SERVER_HOST, active_port):
                break
            time.sleep(0.025)

    # Determine initial URL
    url = f"http://{SERVER_HOST}:{active_port}"
    
    # Check if a video file was passed via command line (or dragged onto .exe)
    if len(sys.argv) > 1:
        target_file = Path(sys.argv[1]).resolve()
        if target_file.exists() and target_file.is_file():
            quoted = urllib.parse.quote(str(target_file))
            url = f"{url}?file={quoted}"

    # Icon path
    icon_candidate = BUNDLE_DIR / "static" / "icon.ico"
    if not icon_candidate.exists():
        icon_candidate = APP_DIR / "static" / "icon.ico"
    icon_path = str(icon_candidate) if icon_candidate.exists() else None

    # Create native Edge WebView2 window
    api_instance = DesktopAPI(None)
    window = webview.create_window(
        title="FastCut",
        url=url,
        width=840,
        height=680,
        min_size=(680, 520),
        background_color="#0e0f12",
        text_select=False,
        js_api=api_instance
    )
    api_instance._window = window

    webview.start(debug=False)


if __name__ == "__main__":
    main()
