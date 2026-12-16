"""
Module 8 - Action Mapping Module
Looks up gesture name in the hand-appropriate action map from settings and
delegates execution to WindowsAutomation.
"""
from core.windows_automation import WindowsAutomation
from core.logger import Logger


class ActionMapper:
    def __init__(self, settings):
        self.settings = settings
        self.automation = WindowsAutomation(settings)

    def dispatch(self, gesture_name: str, hand_label: str):
        map_key = "left_hand_action_map" if hand_label == "Left" else "right_hand_action_map"
        mapping = self.settings.get(map_key, {})
        action = mapping.get(gesture_name)
        if not action:
            Logger.error(f"No action mapped for {gesture_name} ({hand_label})")
            return False

        return self._execute(action)

    def _execute(self, action: dict) -> bool:
        action_type = action.get("type")
        value = action.get("value")
        try:
            if action_type == "bundle":
                for sub_action in value:
                    self._execute(sub_action)
            elif action_type == "launch_app":
                self.automation.launch_app(value)
            elif action_type == "open_url":
                self.automation.open_url(value)
            elif action_type == "open_multiple_urls":
                for url in value:
                    self.automation.open_url(url)
            elif action_type == "hotkey":
                self.automation.press_hotkey(value)
            elif action_type == "hotkey_sequence":
                for combo in value:
                    self.automation.press_hotkey(combo)
            elif action_type == "volume":
                self.automation.adjust_volume(value)
            elif action_type == "brightness":
                self.automation.adjust_brightness(value)
            elif action_type == "screenshot":
                self.automation.take_screenshot()
            elif action_type == "media":
                self.automation.media_control(value)
            elif action_type == "open_folder":
                self.automation.open_folder(value)
            elif action_type == "open_explorer":
                self.automation.press_hotkey(["win", "e"])
            elif action_type == "open_cmd":
                self.automation.launch_app("cmd")
            elif action_type == "show_start_menu":
                self.automation.press_hotkey(["win"])
            elif action_type == "show_desktop":
                self.automation.press_hotkey(["win", "d"])
            elif action_type == "lock":
                self.automation.press_hotkey(["win", "l"])
            else:
                Logger.error(f"Unknown action type: {action_type}")
                return False
        except Exception as e:
            Logger.error(f"Action '{action_type}' failed: {e}")
            return False

        Logger.action(action_type, value)
        return True
