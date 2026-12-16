"""
Module 1 - Camera Module
Responsibilities: detect camera, open webcam, read frames, adjust resolution,
handle errors, close camera properly.
"""
import cv2
from core.logger import Logger


class CameraError(Exception):
    pass


class Camera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480):
        self.index = index
        self.width = width
        self.height = height
        self._cap = None

    def open(self):
        self._cap = cv2.VideoCapture(self.index, cv2.CAP_DSHOW if _is_windows() else 0)
        if not self._cap or not self._cap.isOpened():
            Logger.camera(f"FAILED to open index {self.index}")
            raise CameraError(f"Could not open webcam at index {self.index}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        Logger.camera(f"Opened index {self.index} at {self.width}x{self.height}")
        return self

    def read(self):
        if self._cap is None:
            raise CameraError("Camera not opened. Call open() first.")
        ok, frame = self._cap.read()
        if not ok:
            Logger.camera("Frame read failed")
            return None
        return frame

    def is_available(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    def close(self):
        if self._cap is not None:
            self._cap.release()
            Logger.camera("Closed")
            self._cap = None

    def __enter__(self):
        return self.open()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def _is_windows():
    import platform
    return platform.system() == "Windows"
