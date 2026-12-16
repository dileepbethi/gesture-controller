"""
Module 4 - Landmark Processing Module
Responsibilities: extract x/y/z, normalize, calculate distances and angles.

MediaPipe hand landmark indices (0-20):
0 WRIST, 1-4 THUMB (CMC,MCP,IP,TIP), 5-8 INDEX, 9-12 MIDDLE,
13-16 RING, 17-20 PINKY. Each finger: MCP, PIP, DIP, TIP order
except thumb (CMC, MCP, IP, TIP).
"""
import math

WRIST = 0
THUMB_TIP, THUMB_IP, THUMB_MCP = 4, 3, 2
INDEX_TIP, INDEX_PIP, INDEX_MCP = 8, 6, 5
MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP = 12, 10, 9
RING_TIP, RING_PIP, RING_MCP = 16, 14, 13
PINKY_TIP, PINKY_PIP, PINKY_MCP = 20, 18, 17

FINGER_TIPS = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP]
FINGER_PIPS = [THUMB_IP, INDEX_PIP, MIDDLE_PIP, RING_PIP, PINKY_PIP]
FINGER_MCPS = [THUMB_MCP, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]


def distance(p1, p2):
    return math.dist(p1[:2], p2[:2])


def distance_3d(p1, p2):
    return math.dist(p1, p2)


def angle_between(a, b, c):
    """Angle at point b formed by points a-b-c, in degrees."""
    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])
    dot = ba[0] * bc[0] + ba[1] * bc[1]
    mag_ba = math.hypot(*ba)
    mag_bc = math.hypot(*bc)
    if mag_ba * mag_bc == 0:
        return 0.0
    cos_angle = max(-1.0, min(1.0, dot / (mag_ba * mag_bc)))
    return math.degrees(math.acos(cos_angle))


def palm_center(landmarks):
    idx = [WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
    xs = [landmarks[i][0] for i in idx]
    ys = [landmarks[i][1] for i in idx]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def hand_size(landmarks):
    """Wrist-to-middle-MCP distance; used to normalize thresholds across
    distance-from-camera variation."""
    return max(distance(landmarks[WRIST], landmarks[MIDDLE_MCP]), 1e-6)


def hand_orientation(landmarks):
    """Rough orientation: 'up', 'down', 'left', 'right' based on wrist->middle-MCP vector."""
    wx, wy, _ = landmarks[WRIST]
    mx, my, _ = landmarks[MIDDLE_MCP]
    dx, dy = mx - wx, my - wy
    if abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"
