"""
launch.py — One-click launcher for FastCut
Starts the native desktop application. If pywebview is not installed or GUI fails,
automatically opens in the default web browser.
"""

import sys
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

try:
    import desktop_app
    desktop_app.main()
except Exception as e:
    print(f"Native desktop runner notice: {e}")
    print("Launching via FastAPI web service...")
    import uvicorn
    import server

    # Open default browser after short delay
    import threading
    import time
    def open_browser():
        time.sleep(1.2)
        webbrowser.open("http://127.0.0.1:8586")
    threading.Thread(target=open_browser, daemon=True).start()

    uvicorn.run(server.app, host="127.0.0.1", port=8586)
