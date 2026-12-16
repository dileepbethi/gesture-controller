"""
Module 5 - Finger Recognition Module
Order: [thumb, index, middle, ring, pinky]
"""
from core.landmark_processing import (
    FINGER_TIPS, FINGER_PIPS, FINGER_MCPS, WRIST, PINKY_MCP, INDEX_MCP,
    distance, hand_size,
)


def finger_states(landmarks):
    states = []
    size = hand_size(landmarks)

    # Angle-invariant thumb check: tip far from both pinky_mcp and index_mcp
    thumb_tip = landmarks[FINGER_TIPS[0]]
    thumb_mcp = landmarks[FINGER_MCPS[0]]
    pinky_mcp = landmarks[PINKY_MCP]
    index_mcp = landmarks[INDEX_MCP]
    thumb_open = (
        distance(thumb_tip, pinky_mcp) > distance(thumb_mcp, pinky_mcp) * 1.15
        and distance(thumb_tip, index_mcp) > size * 0.42
    )
    states.append(1 if thumb_open else 0)

    # Index..Pinky: open if tip is above (smaller y) the pip joint by a margin
    for tip_idx, pip_idx in zip(FINGER_TIPS[1:], FINGER_PIPS[1:]):
        tip_y = landmarks[tip_idx][1]
        pip_y = landmarks[pip_idx][1]
        states.append(1 if tip_y < pip_y - size * 0.1 else 0)

    return states


def count_open(states):
    return sum(states)

