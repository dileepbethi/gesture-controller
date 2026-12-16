"""
Session state machine — left open palm is a toggle switch, not a per-action
arming step.

Flow:
  OFF -> hold LEFT open palm for `palm_toggle_hold_ms`  -> ON
  ON  -> hold LEFT open palm for `palm_toggle_hold_ms`  -> OFF
  ON  -> any other mapped gesture just needs its own hold (`gesture_hold_ms`)
         to fire — no re-arming between actions, and the left hand does not
         need to stay in frame between gestures.

The palm pose only toggles once per continuous hold: you must release the
open-palm pose (or let the hand leave frame) before it can toggle again,
otherwise it would flip ON/OFF/ON/OFF every `palm_toggle_hold_ms` while you
just happen to be resting with your hand open.
"""
import time
from enum import Enum


class Mode(Enum):
    OFF = "OFF"
    ON = "ON"


class SessionState:
    def __init__(self, settings):
        self.cfg = settings
        self.mode = Mode.OFF
        self._palm_hold_since = None   # time.time() when open-palm pose first seen continuously
        self._toggle_armed = True      # False while palm is held past the toggle point, until released

    def observe_palm(self, is_palm_pose: bool) -> bool:
        """Call every frame with whether the left hand currently shows the
        open-palm toggle pose. Returns True the instant a toggle fires."""
        now = time.time()

        if not is_palm_pose:
            self._palm_hold_since = None
            self._toggle_armed = True
            return False

        if not self._toggle_armed:
            return False  # already toggled on this hold; wait for release

        if self._palm_hold_since is None:
            self._palm_hold_since = now
            return False

        hold_needed = self.cfg.get("palm_toggle_hold_ms", 500) / 1000.0
        if now - self._palm_hold_since >= hold_needed:
            self.mode = Mode.ON if self.mode == Mode.OFF else Mode.OFF
            self._toggle_armed = False
            self._palm_hold_since = None
            return True
        return False

    def palm_hold_progress(self) -> float:
        """0.0-1.0 fraction of the toggle hold completed, for UI feedback."""
        if self._palm_hold_since is None:
            return 0.0
        hold_needed = self.cfg.get("palm_toggle_hold_ms", 500) / 1000.0
        return min(1.0, (time.time() - self._palm_hold_since) / hold_needed)

    def is_on(self) -> bool:
        return self.mode == Mode.ON

    def turn_off(self):
        """Explicit external off-switch (e.g. GUI button), independent of the
        palm-hold debounce state."""
        self.mode = Mode.OFF
        self._palm_hold_since = None
        self._toggle_armed = True
