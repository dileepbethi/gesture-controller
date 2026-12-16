"""
Module 10 - GUI Module
Contains: live camera preview, FPS counter, current gesture, current action,
settings panel, theme, logs panel.
"""
import time
import cv2
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QTabWidget, QFormLayout, QSpinBox, QDoubleSpinBox,
    QCheckBox, QComboBox,
)

from core.camera import Camera, CameraError
from core.image_processing import preprocess
from core.hand_detection import HandDetector
from core.finger_recognition import finger_states
from core.gesture_recognition import (
    HoldTracker, RotationTracker, resolve_left_candidate, resolve_right_candidate,
    is_palm_toggle_pose, is_rotation_pose,
)
from core.state_machine import SessionState
from core.action_mapping import ActionMapper
from core.settings import Settings
from core.logger import Logger


class CaptureThread(QThread):
    frame_ready = pyqtSignal(object)     # BGR frame (with landmarks drawn)
    gesture_detected = pyqtSignal(str, float, str)
    fps_updated = pyqtSignal(float)
    mode_changed = pyqtSignal(str, float)   # mode name, hold/armed progress 0-1
    error_occurred = pyqtSignal(str)

    def __init__(self, settings: Settings, action_mapper: ActionMapper):
        super().__init__()
        self.settings = settings
        self.action_mapper = action_mapper
        self.state = None
        self._running = False

    def run(self):
        self._running = True
        cam = Camera(
            index=self.settings.get("camera_index", 0),
            width=self.settings.get("frame_width", 640),
            height=self.settings.get("frame_height", 480),
        )
        try:
            cam.open()
        except CameraError as e:
            self.error_occurred.emit(str(e))
            return

        detector = HandDetector(
            max_num_hands=self.settings.get("max_num_hands", 2),
            min_detection_confidence=self.settings.get("min_detection_confidence", 0.7),
            min_tracking_confidence=self.settings.get("min_tracking_confidence", 0.6),
        )

        state = SessionState(self.settings)
        self.state = state  # exposed so the GUI thread can force a switch-off
        left_hold = HoldTracker(self.settings)
        right_hold = HoldTracker(self.settings)
        rotation = RotationTracker(self.settings)

        prev_t = time.time()
        while self._running:
            frame = cam.read()
            if frame is None:
                continue

            bgr, rgb = preprocess(
                frame,
                flip_horizontal=self.settings.get("flip_horizontal", True),
            )
            results, hands = detector.process(rgb)
            bgr = detector.draw(bgr, results)

            left_hand = next((h for h in hands if h.label == "Left"), None)
            right_hand = next((h for h in hands if h.label == "Right"), None)

            # --- Palm toggle check runs every frame regardless of current mode ---
            left_states = finger_states(left_hand.landmarks) if left_hand else None
            is_palm = left_hand is not None and is_palm_toggle_pose(left_states)
            toggled = state.observe_palm(is_palm)
            if toggled:
                left_hold.reset()
                right_hold.reset()
                rotation.reset()
                self.mode_changed.emit(state.mode.value, 0.0)
                Logger.action("mode_toggle", state.mode.value)

            # --- Gesture firing only happens while ON, and only for poses that
            #     aren't the palm-toggle pose itself ---
            if state.is_on() and not is_palm:
                self._process_on(left_hand, right_hand, left_states, left_hold, right_hold, rotation)

            if not toggled:
                progress = state.palm_hold_progress() if not state.is_on() else max(
                    left_hold.progress(), right_hold.progress()
                )
                self.mode_changed.emit(state.mode.value, progress)

            now = time.time()
            fps = 1.0 / max(now - prev_t, 1e-6)
            prev_t = now
            self.fps_updated.emit(fps)
            self.frame_ready.emit(bgr)

        detector.close()
        cam.close()

    def _process_on(self, left_hand, right_hand, left_states, left_hold, right_hold, rotation):
        """Called every frame while the system is ON. Fires at most one
        action per frame; each hand's gesture just needs its own hold."""
        # --- left hand: static gestures + rotation ---
        if left_hand is not None:
            if False:
                left_hold.reset()
                direction = rotation.update(left_hand.landmarks)
                if direction:
                    name = "L_ROTATE_CW" if direction == "CW" else "L_ROTATE_CCW"
                    self._fire(name, "Left", 0.8)
                    return True
                return False
            else:
                rotation.reset()
                size = _hand_size(left_hand.landmarks)
                candidate = resolve_left_candidate(
                    left_states, left_hand.landmarks, size, self.settings
                )
                recognition = left_hold.update(candidate, "Left", left_hand.score)
                if recognition:
                    self._fire(recognition.name, "Left", recognition.confidence)
                    return True
        else:
            left_hold.reset()
            rotation.reset()

        # --- right hand: static gestures only, independent of left hand ---
        if right_hand is not None:
            right_states = finger_states(right_hand.landmarks)
            candidate = resolve_right_candidate(right_states)
            recognition = right_hold.update(candidate, "Right", right_hand.score)
            if recognition:
                self._fire(recognition.name, "Right", recognition.confidence)
                return True
        else:
            right_hold.reset()

        return False

    def _fire(self, gesture_name, hand_label, confidence):
        self.gesture_detected.emit(gesture_name, confidence, hand_label)
        Logger.gesture(gesture_name, confidence, hand_label)
        self.action_mapper.dispatch(gesture_name, hand_label)

    def stop(self):
        self._running = False
        self.wait(2000)


def _hand_size(landmarks):
    from core.landmark_processing import hand_size
    return hand_size(landmarks)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = Settings()
        self.action_mapper = ActionMapper(self.settings)
        self.capture_thread = None

        self.setWindowTitle("Gesture-Based Windows Application Controller")
        self.resize(980, 620)
        self._build_ui()
        self._apply_theme(self.settings.get("theme", "dark"))
        self.start_capture()

    # ---------- UI construction ----------
    def _build_ui(self):
        tabs = QTabWidget()
        tabs.addTab(self._build_live_tab(), "Live")
        tabs.addTab(self._build_settings_tab(), "Settings")
        tabs.addTab(self._build_logs_tab(), "Logs")
        self.setCentralWidget(tabs)

    def _build_live_tab(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)

        self.video_label = QLabel("Starting camera...")
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_label, stretch=3)

        side = QVBoxLayout()
        self.mode_label = QLabel("Mode: OFF (hold left open palm to switch on)")
        self.fps_label = QLabel("FPS: --")
        self.gesture_label = QLabel("Gesture: --")
        self.action_label = QLabel("Last action: --")
        for lbl in (self.mode_label, self.fps_label, self.gesture_label, self.action_label):
            lbl.setStyleSheet("font-size: 16px; padding: 6px;")
            side.addWidget(lbl)

        self.toggle_btn = QPushButton("Pause")
        self.toggle_btn.clicked.connect(self.toggle_capture)
        side.addWidget(self.toggle_btn)

        self.switch_off_btn = QPushButton("Switch ON / OFF")
        self.switch_off_btn.clicked.connect(self.force_switch_off)
        side.addWidget(self.switch_off_btn)

        guide = QLabel(
            "<b>Gesture Guide</b><br>"
            "<b>LEFT (System):</b><br>"
            "Palm (5): ON / OFF<br>"
            "Thumb Up/Dn: Volume +/-<br>"
            "Index: Screenshot<br>"
            "Peace (2): Alt+Tab<br>"
            "3 Fingers: Explorer<br>"
            "Pinky: Show Desktop<br><br>"
            "<b>RIGHT (Apps):</b><br>"
            "Thumb: Chrome<br>"
            "Index: WhatsApp<br>"
            "Middle: YouTube<br>"
            "Ring+Pinky: Spotify<br>"
            "Pinky: Discord<br>"
            "All 5: Open All Apps"
        )
        guide.setStyleSheet("font-size: 12px; padding: 8px; background-color: #252525; border-radius: 6px;")
        side.addWidget(guide)
        side.addStretch()
        layout.addLayout(side, stretch=1)
        return widget

    def _build_settings_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)

        self.camera_index_spin = QSpinBox()
        self.camera_index_spin.setRange(0, 10)
        self.camera_index_spin.setValue(self.settings.get("camera_index", 0))
        form.addRow("Camera index", self.camera_index_spin)

        self.palm_toggle_spin = QSpinBox()
        self.palm_toggle_spin.setRange(150, 3000)
        self.palm_toggle_spin.setSingleStep(50)
        self.palm_toggle_spin.setValue(self.settings.get("palm_toggle_hold_ms", 500))
        form.addRow("Left open-palm hold to switch ON/OFF (ms)", self.palm_toggle_spin)

        self.gesture_hold_spin = QSpinBox()
        self.gesture_hold_spin.setRange(150, 3000)
        self.gesture_hold_spin.setSingleStep(50)
        self.gesture_hold_spin.setValue(self.settings.get("gesture_hold_ms", 600))
        form.addRow("Gesture hold to fire (ms)", self.gesture_hold_spin)

        self.together_ratio_spin = QDoubleSpinBox()
        self.together_ratio_spin.setRange(0.05, 1.0)
        self.together_ratio_spin.setSingleStep(0.05)
        self.together_ratio_spin.setValue(self.settings.get("finger_together_ratio", 0.35))
        form.addRow("Index/middle 'together' ratio (peace vs alt-tab)", self.together_ratio_spin)

        self.rotation_threshold_spin = QSpinBox()
        self.rotation_threshold_spin.setRange(60, 720)
        self.rotation_threshold_spin.setSingleStep(10)
        self.rotation_threshold_spin.setValue(self.settings.get("rotation_degree_threshold", 200))
        form.addRow("Rotation degrees per brightness step", self.rotation_threshold_spin)

        self.flip_checkbox = QCheckBox()
        self.flip_checkbox.setChecked(self.settings.get("flip_horizontal", True))
        form.addRow("Flip camera horizontally", self.flip_checkbox)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.setCurrentText(self.settings.get("theme", "dark"))
        self.theme_combo.currentTextChanged.connect(self._apply_theme)
        form.addRow("Theme", self.theme_combo)

        save_btn = QPushButton("Save && Restart Capture")
        save_btn.clicked.connect(self._save_settings)
        form.addRow(save_btn)
        return widget

    def _build_logs_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.log_list = QListWidget()
        layout.addWidget(self.log_list)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_logs)
        layout.addWidget(refresh_btn)
        self._refresh_logs()
        return widget

    def _refresh_logs(self):
        self.log_list.clear()
        self.log_list.addItems(Logger.recent(200))

    def _apply_theme(self, theme: str):
        if theme == "dark":
            self.setStyleSheet(
                "QMainWindow, QWidget { background-color: #1e1e1e; color: #e0e0e0; }"
                "QPushButton { background-color: #333; padding: 6px; border-radius: 4px; }"
                "QListWidget { background-color: #252525; }"
            )
        else:
            self.setStyleSheet("")

    def _save_settings(self):
        self.settings.set("camera_index", self.camera_index_spin.value())
        self.settings.set("palm_toggle_hold_ms", self.palm_toggle_spin.value())
        self.settings.set("gesture_hold_ms", self.gesture_hold_spin.value())
        self.settings.set("finger_together_ratio", self.together_ratio_spin.value())
        self.settings.set("rotation_degree_threshold", self.rotation_threshold_spin.value())
        self.settings.set("flip_horizontal", self.flip_checkbox.isChecked())
        self.settings.set("theme", self.theme_combo.currentText())
        self.settings.save()
        self.restart_capture()

    # ---------- Capture lifecycle ----------
    def start_capture(self):
        self.capture_thread = CaptureThread(self.settings, self.action_mapper)
        self.capture_thread.frame_ready.connect(self._on_frame)
        self.capture_thread.gesture_detected.connect(self._on_gesture)
        self.capture_thread.fps_updated.connect(self._on_fps)
        self.capture_thread.mode_changed.connect(self._on_mode)
        self.capture_thread.error_occurred.connect(self._on_error)
        self.capture_thread.start()

    def restart_capture(self):
        if self.capture_thread:
            self.capture_thread.stop()
        self.start_capture()

    def toggle_capture(self):
        if self.capture_thread and self.capture_thread.isRunning():
            self.capture_thread.stop()
            self.toggle_btn.setText("Resume")
        else:
            self.start_capture()
            self.toggle_btn.setText("Pause")

    def force_switch_off(self):
        if self.capture_thread and self.capture_thread.state:
            from core.state_machine import Mode
            st = self.capture_thread.state
            if st.is_on():
                st.turn_off()
                self.mode_label.setText("Mode: OFF (hold left open palm to switch on)")
                Logger.action("mode_toggle_forced_off", None)
            else:
                st.mode = Mode.ON
                self.mode_label.setText("Mode: ON (manual toggle)")
                Logger.action("mode_toggle_forced_on", None)

    # ---------- Signal handlers ----------
    def _on_frame(self, bgr_frame):
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        self.video_label.setPixmap(
            QPixmap.fromImage(qimg).scaled(
                self.video_label.width(), self.video_label.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
            )
        )

    def _on_gesture(self, name, confidence, hand_label):
        self.gesture_label.setText(f"Gesture: {name} ({confidence:.2f}) [{hand_label}]")
        self.action_label.setText(f"Last action: {name}")
        self._refresh_logs()

    def _on_fps(self, fps):
        self.fps_label.setText(f"FPS: {fps:.1f}")

    def _on_mode(self, mode, progress):
        if mode == "OFF":
            self.mode_label.setText(
                f"Mode: OFF (hold left open palm to switch on â€” {progress*100:.0f}%)"
                if progress > 0 else "Mode: OFF (hold left open palm to switch on)"
            )
        else:
            self.mode_label.setText(f"Mode: ON â€” gesture hold {progress*100:.0f}%")

    def _on_error(self, message):
        self.video_label.setText(f"Camera error: {message}")
        Logger.error(message)

    def closeEvent(self, event):
        if self.capture_thread:
            self.capture_thread.stop()
        event.accept()


def run_app():
    import sys
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


