"""
Gesture-Based Windows Application Controller
Entry point. Wires config -> settings -> GUI -> capture thread.
Run with: python main.py
Package with: pyinstaller --onefile --windowed main.py
"""
from gui.main_window import run_app

if __name__ == "__main__":
    run_app()
