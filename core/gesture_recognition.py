"""
Module 6 - Gesture Recognition Module (hold-to-confirm version)
"""
from __future__ import annotations
import math
import time

from core.finger_recognition import finger_states
from core.landmark_processing import (
    distance, hand_size,
    WRIST, THUMB_TIP, THUMB_MCP,
    INDEX_TIP, INDEX_PIP, MIDDLE_TIP, MIDDLE_PIP,
    RING_TIP, RING_PIP, PINKY_TIP, PINKY_PIP,
)
from core.gesture_database import (
    LEFT_GESTURES, RIGHT_GESTURES, LEFT_ROTATION_POSE,
    AMBIGUOUS_BY_ORIENTATION, AMBIGUOUS_BY_SPACING, match_patterns,
)


class Recognition:
    def __init__(self, name, confidence, hand_label):
        self.name = name
        self.confidence = confidence
        self.hand_label = hand_label


def resolve_left_candidate(states, landmarks, size, settings):
    matches = match_patterns(states, LEFT_GESTURES)
    matches = [m for m in matches if m != "L_PALM_TOGGLE"]
    if not matches:
        return None

    name = matches[0]

    if name in AMBIGUOUS_BY_ORIENTATION:
        name = "L_THUMBS_UP" if landmarks[THUMB_TIP][1] < landmarks[THUMB_MCP][1] else "L_THUMBS_DOWN"

    if name in AMBIGUOUS_BY_SPACING:
        tip_gap = distance(landmarks[INDEX_TIP], landmarks[MIDDLE_TIP]) / size
        together_ratio = settings.get("finger_together_ratio", 0.35)
        name = "L_INDEX_MIDDLE_TOGETHER" if tip_gap < together_ratio else "L_PEACE"

    return name


def resolve_right_candidate(states):
    matches = match_patterns(states, RIGHT_GESTURES)
    return matches[0] if matches else None


def is_palm_toggle_pose(states) -> bool:
    return states == LEFT_GESTURES["L_PALM_TOGGLE"]


def is_rotation_pose(states, landmarks=None) -> bool:
    if landmarks is None:
        return states == LEFT_ROTATION_POSE
    # Index extended in any direction (up, sideways, down) while middle/ring/pinky stay curled
    index_ext = distance(landmarks[INDEX_TIP], landmarks[WRIST]) > distance(landmarks[INDEX_PIP], landmarks[WRIST]) * 1.15
    others_curled = all(
        distance(landmarks[tip], landmarks[WRIST]) < distance(landmarks[pip], landmarks[WRIST]) * 1.12
        for tip, pip in ((MIDDLE_TIP, MIDDLE_PIP), (RING_TIP, RING_PIP), (PINKY_TIP, PINKY_PIP))
    )
    thumb_closed = abs(landmarks[THUMB_TIP][0] - landmarks[WRIST][0]) <= abs(landmarks[THUMB_MCP][0] - landmarks[WRIST][0]) * 1.15
    return index_ext and others_curled and thumb_closed


class HoldTracker:
    def __init__(self, settings):
        self.cfg = settings
        self._candidate = None
        self._since = None
        self._fired = False
        self._seen = 0.0

    def update(self, candidate_name, hand_label, confidence=0.9) -> Recognition | None:
        now = time.time()

        if candidate_name is None:
            if now - self._seen >= 0.2:
                self.reset()
            return None
        self._seen = now

        if candidate_name != self._candidate:
            self._candidate = candidate_name
            self._since = now
            self._fired = False
        self._seen = 0.0
            return None

        if self._fired:
            return None

        hold_needed = self.cfg.get("gesture_hold_ms", 600) / 1000.0
        if now - self._since >= hold_needed:
            self._fired = True
            return Recognition(candidate_name, confidence, hand_label)
        return None

    def progress(self) -> float:
        if self._candidate is None or self._since is None:
            return 0.0
        hold_needed = self.cfg.get("gesture_hold_ms", 600) / 1000.0
        return min(1.0, (time.time() - self._since) / hold_needed)

    def current_candidate(self):
        return self._candidate

    def reset(self):
        self._candidate = None
        self._since = None
        self._fired = False
        self._seen = 0.0


class RotationTracker:
    def __init__(self, settings):
        self.cfg = settings
        self._prev_angle = None
        self._cumulative = 0.0
        self._window_start = None

    def update(self, landmarks) -> str | None:
        now = time.time()
        wx, wy, _ = landmarks[WRIST]
        ix, iy, _ = landmarks[INDEX_TIP]
        angle = math.degrees(math.atan2(iy - wy, ix - wx))

        if self._prev_angle is None:
            self._prev_angle = angle
            self._window_start = now
            self._cumulative = 0.0
            return None

        delta = angle - self._prev_angle
        if delta > 180:
            delta -= 360
        elif delta < -180:
            delta += 360
        self._prev_angle = angle
        self._cumulative += delta

        window_s = self.cfg.get("rotation_window_s", 2.0)
        if now - self._window_start > window_s:
            self._cumulative = delta
            self._window_start = now

        threshold = self.cfg.get("rotation_degree_threshold", 120)
        if self._cumulative >= threshold:
            self.reset()
            return "CW"
        if self._cumulative <= -threshold:
            self.reset()
            return "CCW"
        return None

    def reset(self):
        self._prev_angle = None
        self._cumulative = 0.0
        self._window_start = None
