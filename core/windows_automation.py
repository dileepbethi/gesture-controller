"""
Module 9 - Windows Automation Module
Libraries: pyautogui, pywin32, keyboard, mouse.

This module is written to run on Windows. On other platforms the calls are
no-ops (logged) so the rest of the app can still be developed/tested.
"""
import os
import platform
import shutil
import subprocess
import webbrowser
from datetime import datetime

from core.logger import Logger

IS_WINDOWS = platform.system() == "Windows"

if IS_WINDOWS:
    import pyautogui
    import keyboard as kb
    try:
        import win32gui
        import win32con
        import win32process
    except ImportError:
        win32gui = win32con = win32process = None


class WindowsAutomation:
    def __init__(self, settings):
        self.settings = settings
        self.screenshot_dir = os.path.join(
            os.path.expanduser("~"), "Pictures", "GestureController"
        )
        os.makedirs(self.screenshot_dir, exist_ok=True)

    # ---------- Applications ----------
    def launch_app(self, app_key: str):
        paths = self.settings.get("app_paths", {})
        target = paths.get(app_key, app_key)
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would launch: {target}")
            return
        try:
            os.startfile(target)
        except OSError:`n            subprocess.Popen([shutil.which(target) or target])

    def close_active_window(self):
        self.press_hotkey(["alt", "f4"])

    # ---------- Keyboard ----------
    def press_hotkey(self, keys):
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would press hotkey: {keys}")
            return
        kb.send("+".join(keys))

    # ---------- Volume ----------
    def adjust_volume(self, direction: str, steps: int = 2):
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would adjust volume: {direction}")
            return
        key = "volume up" if direction == "up" else "volume down"
        for _ in range(steps):
            kb.send(key)

    # ---------- Brightness (requires WMI on most laptops) ----------
    def adjust_brightness(self, direction: str, delta: int = 10):
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would adjust brightness: {direction}")
            return
        try:
            import wmi  # optional dependency; not in requirements.txt by default
            c = wmi.WMI(namespace="wmi")
            methods = c.WmiMonitorBrightnessMethods()[0]
            current = c.WmiMonitorBrightness()[0].CurrentBrightness
            new_val = max(0, min(100, current + (delta if direction == "up" else -delta)))
            methods.WmiSetBrightness(new_val, 0)
        except Exception as e:
            Logger.error(f"Brightness control unavailable: {e}")

    # ---------- Screenshot ----------
    def take_screenshot(self):
        filename = os.path.join(
            self.screenshot_dir, f"shot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        )
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would save screenshot to: {filename}")
            return
        img = pyautogui.screenshot()
        img.save(filename)

    # ---------- Media ----------
    def media_control(self, action: str):
        mapping = {
            "play_pause": "play/pause media",
            "next": "next track",
            "previous": "previous track",
            "volume_up": "volume up",
            "volume_down": "volume down",
            "mute": "volume mute",
        }
        key = mapping.get(action)
        if not key:
            return
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would send media key: {key}")
            return
        kb.send(key)

    # ---------- Mouse (used by pinch-to-click / cursor tracking) ----------
    def move_cursor(self, x_ratio: float, y_ratio: float, screen_w: int, screen_h: int):
        if not IS_WINDOWS:
            return
        pyautogui.moveTo(x_ratio * screen_w, y_ratio * screen_h, duration=0)

    def left_click(self):
        if not IS_WINDOWS:
            Logger.error("[non-Windows] would left-click")
            return
        pyautogui.click()

    def scroll(self, amount: int):
        if not IS_WINDOWS:
            return
        pyautogui.scroll(amount)

    # ---------- Files / Web ----------
    def open_folder(self, path: str):
        if not IS_WINDOWS:
            Logger.error(f"[non-Windows] would open folder: {path}")
            return
        os.startfile(path)

    def open_url(self, url: str):
        if not url.lower().startswith("https://"):
            Logger.error(f"Blocked non-https URL: {url}")
            return
        webbrowser.open(url)
