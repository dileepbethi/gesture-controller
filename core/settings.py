"""
Module 11 - Settings Module
Loads and persists: camera index, sensitivity, confidence threshold,
assigned actions, theme, hotkeys.
"""
import json
import os
import copy
import sys
from core.logger import Logger

_DEFAULT_CONFIG_PATH = os.path.join(
    getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "config.json"
)


class Settings:
    def __init__(self, path: str = _DEFAULT_CONFIG_PATH):
        self.path = path
        self._data = {}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8-sig") as f:
                self._data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            Logger.error(f"Failed to load settings ({e}); using empty defaults")
            self._data = {}
        return self._data

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
        except OSError as e:
            Logger.error(f"Failed to save settings: {e}")

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value

    def update_gesture_mapping(self, gesture_name: str, action: dict):
        mapping = self._data.setdefault("gesture_action_map", {})
        mapping[gesture_name] = action

    def snapshot(self):
        return copy.deepcopy(self._data)

