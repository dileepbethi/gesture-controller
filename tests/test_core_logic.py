import math
import time
import unittest

from core.finger_recognition import finger_states
from core.gesture_recognition import (
    HoldTracker,
    RotationTracker,
    is_palm_toggle_pose,
    is_rotation_pose,
    resolve_left_candidate,
    resolve_right_candidate,
)
from core.landmark_processing import (
    INDEX_PIP, INDEX_TIP, MIDDLE_PIP, MIDDLE_TIP,
    PINKY_PIP, PINKY_TIP, RING_PIP, RING_TIP,
    THUMB_MCP, THUMB_TIP, WRIST, MIDDLE_MCP, hand_size,
)
from core.state_machine import Mode, SessionState


class DictSettings:
    def __init__(self, data=None):
        self.data = data or {}

    def get(self, key, default=None):
        return self.data.get(key, default)


def make_landmarks(open_fingers=None, thumb_open=False, wrist=(0.5, 0.8, 0.0),
                   middle_mcp=(0.5, 0.6, 0.0), tip_gap=0.10):
    open_fingers = open_fingers or set()
    lms = [(0.5, 0.7, 0.0)] * 21
    lms[WRIST] = wrist
    lms[MIDDLE_MCP] = middle_mcp

    lms[THUMB_MCP] = (0.45, 0.7, 0.0)
    lms[THUMB_TIP] = (0.35, 0.65, 0.0) if thumb_open else (0.48, 0.68, 0.0)

    finger_pairs = [
        ("index", INDEX_PIP, INDEX_TIP, 0.45),
        ("middle", MIDDLE_PIP, MIDDLE_TIP, 0.45 + tip_gap),
        ("ring", RING_PIP, RING_TIP, 0.58),
        ("pinky", PINKY_PIP, PINKY_TIP, 0.63),
    ]
    for name, pip_i, tip_i, x in finger_pairs:
        lms[pip_i] = (x, 0.50, 0.0)
        lms[tip_i] = (x, 0.35, 0.0) if name in open_fingers else (x, 0.55, 0.0)
    return lms


class TestCoreLogic(unittest.TestCase):
    def test_finger_states_peace(self):
        lms = make_landmarks(open_fingers={"index", "middle"}, thumb_open=False)
        self.assertEqual(finger_states(lms), [0, 1, 1, 0, 0])

    def test_finger_states_open_palm(self):
        lms = make_landmarks(open_fingers={"index", "middle", "ring", "pinky"}, thumb_open=True)
        self.assertEqual(finger_states(lms), [1, 1, 1, 1, 1])
        self.assertTrue(is_palm_toggle_pose([1, 1, 1, 1, 1]))

    def test_peace_vs_alt_tab_spacing(self):
        cfg = DictSettings({"finger_together_ratio": 0.35})
        lms_together = make_landmarks(open_fingers={"index", "middle"}, tip_gap=0.04)
        size = hand_size(lms_together)
        self.assertEqual(
            resolve_left_candidate([0, 1, 1, 0, 0], lms_together, size, cfg),
            "L_PEACE",
        )
        lms_spread = make_landmarks(open_fingers={"index", "middle"}, tip_gap=0.12)
        self.assertEqual(
            resolve_left_candidate([0, 1, 1, 0, 0], lms_spread, size, cfg),
            "L_PEACE",
        )

    def test_thumbs_up_vs_down(self):
        cfg = DictSettings()
        lms_up = make_landmarks(thumb_open=True, wrist=(0.5, 0.8, 0.0), middle_mcp=(0.5, 0.6, 0.0))
        lms_down = make_landmarks(thumb_open=True, wrist=(0.5, 0.4, 0.0), middle_mcp=(0.5, 0.6, 0.0))
        lms_down[THUMB_TIP] = (0.35, 0.80, 0.0)
        self.assertEqual(resolve_left_candidate([1, 0, 0, 0, 0], lms_up, 0.2, cfg), "L_THUMBS_UP")
        self.assertEqual(resolve_left_candidate([1, 0, 0, 0, 0], lms_down, 0.2, cfg), "L_THUMBS_DOWN")

    def test_right_hand_mapping(self):
        self.assertEqual(resolve_right_candidate([1, 0, 0, 0, 0]), "R_THUMB_ONLY")
        self.assertEqual(resolve_right_candidate([1, 1, 1, 1, 1]), "R_OPEN_ALL")

    def test_state_machine_toggle_and_debounce(self):
        cfg = DictSettings({"palm_toggle_hold_ms": 50})
        sm = SessionState(cfg)
        self.assertEqual(sm.mode, Mode.OFF)

        self.assertFalse(sm.observe_palm(True))
        time.sleep(0.07)
        self.assertTrue(sm.observe_palm(True))
        self.assertTrue(sm.is_on())

        time.sleep(0.07)
        self.assertFalse(sm.observe_palm(True))
        self.assertTrue(sm.is_on())

        self.assertFalse(sm.observe_palm(False))
        self.assertFalse(sm.observe_palm(True))
        time.sleep(0.07)
        self.assertTrue(sm.observe_palm(True))
        self.assertFalse(sm.is_on())

    def test_hold_tracker_fires_once(self):
        cfg = DictSettings({"gesture_hold_ms": 50})
        tracker = HoldTracker(cfg)
        self.assertIsNone(tracker.update("L_PEACE", "Left"))
        time.sleep(0.07)
        rec = tracker.update("L_PEACE", "Left")
        self.assertIsNotNone(rec)
        self.assertEqual(rec.name, "L_PEACE")
        self.assertIsNone(tracker.update("L_PEACE", "Left"))

    def test_rotation_tracker_cw(self):
        cfg = DictSettings({"rotation_degree_threshold": 180, "rotation_window_s": 2.0})
        rt = RotationTracker(cfg)
        self.assertTrue(is_rotation_pose([0, 1, 0, 0, 0]))
        fired = None
        for deg in range(0, 220, 30):
            rad = math.radians(deg)
            lms = [(0.5, 0.5, 0.0)] * 21
            lms[WRIST] = (0.5, 0.5, 0.0)
            lms[INDEX_TIP] = (0.5 + 0.2 * math.cos(rad), 0.5 + 0.2 * math.sin(rad), 0.0)
            res = rt.update(lms)
            if res:
                fired = res
                break
        self.assertEqual(fired, "CW")


if __name__ == "__main__":
    unittest.main()


