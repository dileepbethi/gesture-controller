import csv
import os
import time
from collections import Counter, defaultdict
from datetime import datetime
import cv2

from core.camera import Camera
from core.finger_recognition import finger_states
from core.gesture_recognition import (
    HoldTracker, RotationTracker, is_palm_toggle_pose, is_rotation_pose,
    resolve_left_candidate, resolve_right_candidate,
)
from core.hand_detection import HandDetector
from core.image_processing import preprocess
from core.landmark_processing import hand_size
from core.settings import Settings
from core.state_machine import Mode, SessionState


def main():
    cfg = Settings()
    print("Opening camera...")
    cam = Camera(
        index=cfg.get("camera_index", 0),
        width=cfg.get("frame_width", 640),
        height=cfg.get("frame_height", 480),
    ).open()
    detector = HandDetector(
        max_num_hands=cfg.get("max_num_hands", 2),
        min_detection_confidence=cfg.get("min_detection_confidence", 0.7),
        min_tracking_confidence=cfg.get("min_tracking_confidence", 0.6),
    )

    state = SessionState(cfg)
    left_hold = HoldTracker(cfg)
    right_hold = HoldTracker(cfg)
    rotation = RotationTracker(cfg)

    latencies_ms = []
    events = []
    last_fired = "--"
    start_t = time.time()
    first_frame = True

    try:
        while True:
            t0 = time.perf_counter()
            frame = cam.read()
            if frame is None:
                continue
            if first_frame:
                print("Camera window live! Press Q in the window (or Ctrl+C here) to finish.")
                first_frame = False

            bgr, rgb = preprocess(frame, flip_horizontal=cfg.get("flip_horizontal", True))
            results, hands = detector.process(rgb)
            bgr = detector.draw(bgr, results)

            left_hand = next((h for h in hands if h.label == "Left"), None)
            right_hand = next((h for h in hands if h.label == "Right"), None)

            left_states = finger_states(left_hand.landmarks) if left_hand else None
            is_palm = left_hand is not None and is_palm_toggle_pose(left_states)
            if state.observe_palm(is_palm):
                left_hold.reset()
                right_hold.reset()
                rotation.reset()
                last_fired = f"MODE -> {state.mode.value}"

            candidate_txt = "--"
            if state.is_on() and not is_palm:
                if left_hand is not None:
                    if is_rotation_pose(left_states):
                        left_hold.reset()
                        candidate_txt = "L_ROTATION_POSE"
                        d = rotation.update(left_hand.landmarks)
                        if d:
                            name = "L_ROTATE_CW" if d == "CW" else "L_ROTATE_CCW"
                            events.append((time.time() - start_t, "Left", name, 0.80))
                            last_fired = f"{name} [Left]"
                    else:
                        rotation.reset()
                        cand = resolve_left_candidate(
                            left_states, left_hand.landmarks, hand_size(left_hand.landmarks), cfg
                        )
                        if cand:
                            candidate_txt = f"{cand} ({left_hold.progress()*100:.0f}%)"
                        rec = left_hold.update(cand, "Left", left_hand.score)
                        if rec:
                            events.append((time.time() - start_t, "Left", rec.name, rec.confidence))
                            last_fired = f"{rec.name} [Left]"
                else:
                    left_hold.reset()
                    rotation.reset()

                if right_hand is not None:
                    r_states = finger_states(right_hand.landmarks)
                    cand = resolve_right_candidate(r_states)
                    if cand:
                        candidate_txt = f"{cand} ({right_hold.progress()*100:.0f}%)"
                    rec = right_hold.update(cand, "Right", right_hand.score)
                    if rec:
                        events.append((time.time() - start_t, "Right", rec.name, rec.confidence))
                        last_fired = f"{rec.name} [Right]"
                else:
                    right_hold.reset()

            dt_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(dt_ms)
            fps = 1000.0 / max(dt_ms, 1e-3)

            cv2.putText(bgr, f"MODE: {state.mode.value} | FPS: {fps:.1f} ({dt_ms:.1f} ms)",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2)
            hands_dbg = " | ".join(f"{h.label[0]}:{finger_states(h.landmarks)}" for h in hands) or "No hand"
            cv2.putText(bgr, f"Hands: {hands_dbg}", (10, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 200, 0), 2)
            cv2.putText(bgr, f"Candidate: {candidate_txt}",
                        (10, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(bgr, f"Dry-Run Fired: {last_fired}",
                        (10, 84), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(bgr, "Q = Quit & Report | Space = Toggle ON/OFF",
                        (10, bgr.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

            cv2.imshow("Gesture Controller - Dry-Run Benchmark", bgr)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord(" "):
                state.mode = Mode.ON if state.mode == Mode.OFF else Mode.OFF
    except KeyboardInterrupt:
        pass
    finally:
        detector.close()
        cam.close()
        cv2.destroyAllWindows()

        total_s = time.time() - start_t
        os.makedirs("logs", exist_ok=True)
        csv_path = os.path.join("logs", f"benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["time_s", "hand", "gesture", "confidence"])
            w.writerows(events)

        print("\n=== BENCHMARK SUMMARY ===")
        print(f"Duration: {total_s:.1f}s | Frames: {len(latencies_ms)}")
        if latencies_ms:
            lat_sorted = sorted(latencies_ms)
            avg_ms = sum(lat_sorted) / len(lat_sorted)
            p95_ms = lat_sorted[int(0.95 * (len(lat_sorted) - 1))]
            print(f"Avg FPS: {1000.0/avg_ms:.1f} | Avg Latency: {avg_ms:.1f} ms | P95 Latency: {p95_ms:.1f} ms")
        print(f"Total Dry-Run Triggers: {len(events)}")
        counts = Counter((h, g) for _, h, g, _ in events)
        confs = defaultdict(list)
        for _, h, g, c in events:
            confs[(h, g)].append(c)
        for (h, g), cnt in counts.most_common():
            avg_c = sum(confs[(h, g)]) / len(confs[(h, g)])
            print(f"  [{h}] {g}: {cnt}x (avg conf {avg_c:.2f})")
        print(f"Saved CSV: {csv_path}")


if __name__ == "__main__":
    main()

