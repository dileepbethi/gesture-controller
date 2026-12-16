"""
Module 12 - Logging Module
Stores: detected gesture, time, executed action, errors, FPS, camera status.
"""
import logging
import os
from datetime import datetime
from collections import deque

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

_console_buffer = deque(maxlen=200)  # for the GUI's live log panel


class Logger:
    """Thin wrapper so the GUI can read recent events without re-parsing the log file."""

    @staticmethod
    def _record(level: str, message: str):
        entry = f"{datetime.now().strftime('%H:%M:%S')} | {level} | {message}"
        _console_buffer.append(entry)
        return entry

    @staticmethod
    def gesture(name: str, confidence: float, hand_label: str):
        msg = f"Gesture={name} confidence={confidence:.2f} hand={hand_label}"
        logging.info(msg)
        Logger._record("GESTURE", msg)

    @staticmethod
    def action(action_type: str, value):
        msg = f"Action executed: type={action_type} value={value}"
        logging.info(msg)
        Logger._record("ACTION", msg)

    @staticmethod
    def error(message: str):
        logging.error(message)
        Logger._record("ERROR", message)

    @staticmethod
    def camera(status: str):
        logging.info(f"Camera status: {status}")
        Logger._record("CAMERA", status)

    @staticmethod
    def fps(value: float):
        logging.debug(f"FPS={value:.1f}")

    @staticmethod
    def recent(n: int = 50):
        return list(_console_buffer)[-n:]
