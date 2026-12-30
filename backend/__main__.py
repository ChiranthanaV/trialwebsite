"""Run with: python -m backend"""
import threading
import webbrowser

import uvicorn

URL = "http://127.0.0.1:8000"

if __name__ == "__main__":
    print(f"Store: {URL}\nAPI documentation: {URL}/docs\nPress Ctrl+C to stop.")
    threading.Timer(1.5, webbrowser.open, [URL]).start()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, log_level="warning")
