"""
Module 7 - Gesture Database Module
Order: [thumb, index, middle, ring, pinky]
"""
LEFT_GESTURES = {
    "L_PALM_TOGGLE":        [1, 1, 1, 1, 1],
    "L_THUMBS_UP":          [1, 0, 0, 0, 0],
    "L_THUMBS_DOWN":        [1, 0, 0, 0, 0],
    "L_INDEX_ONLY":         [0, 1, 0, 0, 0],
    "L_PEACE":              [0, 1, 1, 0, 0],
    "L_MIDDLE_RING_PINKY":  [0, 0, 1, 1, 1],
    "L_RING_PINKY":         [0, 0, 0, 1, 1],
    "L_PINKY_ONLY":         [0, 0, 0, 0, 1],
}

LEFT_ROTATION_POSE = [0, 1, 0, 0, 0]
AMBIGUOUS_BY_ORIENTATION = {"L_THUMBS_UP", "L_THUMBS_DOWN"}
AMBIGUOUS_BY_SPACING = set()

RIGHT_GESTURES = {
    "R_OPEN_ALL":       [1, 1, 1, 1, 1],
    "R_THUMB_ONLY":     [1, 0, 0, 0, 0],
    "R_THUMB_PINKY":    [1, 0, 0, 0, 1],
    "R_INDEX_ONLY":     [0, 1, 0, 0, 0],
    "R_MIDDLE_ONLY":    [0, 0, 1, 0, 0],
    "R_RING_PINKY":     [0, 0, 0, 1, 1],
    "R_PINKY_ONLY":     [0, 0, 0, 0, 1],
}


def match_patterns(states, gesture_dict):
    return [name for name, pattern in gesture_dict.items() if pattern == states]
