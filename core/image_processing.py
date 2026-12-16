"""
Module 2 - Image Processing Module
Responsibilities: flip image, BGR->RGB, resize, brighten, denoise.
"""
import cv2
import numpy as np


def preprocess(frame: np.ndarray, flip_horizontal: bool = True,
                target_width: int = None, denoise: bool = False,
                brighten: float = 1.0):
    if flip_horizontal:
        frame = cv2.flip(frame, 1)

    if target_width and frame.shape[1] != target_width:
        scale = target_width / frame.shape[1]
        frame = cv2.resize(frame, (target_width, int(frame.shape[0] * scale)))

    if brighten != 1.0:
        frame = cv2.convertScaleAbs(frame, alpha=brighten, beta=0)

    if denoise:
        frame = cv2.fastNlMeansDenoisingColored(frame, None, 3, 3, 7, 21)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return frame, rgb
