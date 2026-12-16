"""
Module 3 - Hand Detection Module
Technology: MediaPipe Hands.
Responsibilities: detect left/right hand(s), generate 21 landmarks + confidence.
"""
import mediapipe as mp


class DetectedHand:
    __slots__ = ("landmarks", "label", "score")

    def __init__(self, landmarks, label, score):
        self.landmarks = landmarks  # list of (x, y, z) normalized coords
        self.label = label          # "Left" or "Right"
        self.score = score          # handedness confidence


class HandDetector:
    def __init__(self, max_num_hands=2, min_detection_confidence=0.7,
                 min_tracking_confidence=0.6):
        self._mp_hands = mp.solutions.hands
        self._hands = self._mp_hands.Hands(
            static_image_mode=False,
            model_complexity=0,
            max_num_hands=max_num_hands,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles

    def process(self, rgb_frame):
        """Returns (results, list[DetectedHand])."""
        results = self._hands.process(rgb_frame)
        hands_out = []
        if results.multi_hand_landmarks and results.multi_handedness:
            for hand_landmarks, handedness in zip(
                results.multi_hand_landmarks, results.multi_handedness
            ):
                coords = [(lm.x, lm.y, lm.z) for lm in hand_landmarks.landmark]
                label = handedness.classification[0].label
                score = handedness.classification[0].score
                hands_out.append(DetectedHand(coords, label, score))
        return results, hands_out

    def draw(self, frame_bgr, mp_results):
        if mp_results.multi_hand_landmarks:
            for hand_landmarks in mp_results.multi_hand_landmarks:
                self.mp_drawing.draw_landmarks(
                    frame_bgr,
                    hand_landmarks,
                    self._mp_hands.HAND_CONNECTIONS,
                    self.mp_drawing_styles.get_default_hand_landmarks_style(),
                    self.mp_drawing_styles.get_default_hand_connections_style(),
                )
        return frame_bgr

    def close(self):
        self._hands.close()

