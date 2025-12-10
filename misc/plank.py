import cv2
import mediapipe as mp
import numpy as np
import time
from collections import deque

mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose


def main():
    cap = cv2.VideoCapture(0)

    in_plank = False
    start_time = None
    elapsed = 0.0
    status_text = "Get into plank"

    # For smoothing
    spread_history = deque(maxlen=10)   # last ~10 frames
    mean_y_history = deque(maxlen=10)

    # For stability (debounce)
    last_plank_ok_change_time = time.time()
    last_plank_ok = False

    with mp_pose.Pose(
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6
    ) as pose:

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image.flags.writeable = False
            results = pose.process(image)

            image.flags.writeable = True
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

            # Default: assume not plank this frame
            raw_plank_ok = False

            try:
                landmarks = results.pose_landmarks.landmark

                # Left side joints
                s = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
                h = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
                k = landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value]
                a = landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value]

                s_y, h_y, k_y, a_y = s.y, h.y, k.y, a.y

                # Right side for reset gesture
                rs = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
                rw = landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value]

                # Reset gesture
                if rw.y + 0.03 < rs.y:
                    in_plank = False
                    start_time = None
                    elapsed = 0.0
                    status_text = "Timer reset"

                # --- Base features for plank detection ---
                ys = np.array([s_y, h_y, k_y, a_y])
                vertical_spread = ys.max() - ys.min()
                mean_y = ys.mean()

                spread_history.append(vertical_spread)
                mean_y_history.append(mean_y)

                # Use smoothed values
                smooth_spread = np.mean(spread_history)
                smooth_mean_y = np.mean(mean_y_history)

                # Horizontal & low (looser thresholds but smoothed)
                # adjust these two numbers for your setup
                horizontal = smooth_spread < 0.10   # how "flat" the body is
                low_overall = smooth_mean_y > 0.55  # how low in frame

                raw_plank_ok = horizontal and low_overall

            except Exception:
                pass

            # --- Stability / debounce: require condition to hold for some time ---
            now = time.time()
            if raw_plank_ok != last_plank_ok:
                last_plank_ok_change_time = now
                last_plank_ok = raw_plank_ok

            # Require 0.7s stable signal to change state
            stable = (now - last_plank_ok_change_time) > 0.7
            plank_ok = raw_plank_ok and stable

            # Timer state machine with debounced plank_ok
            if plank_ok:
                if not in_plank:
                    in_plank = True
                    start_time = time.time()
                else:
                    elapsed = time.time() - start_time
                status_text = "Holding plank"
            else:
                if in_plank and stable:
                    in_plank = False
                    status_text = "Hold broken"
                else:
                    if elapsed == 0.0 and status_text not in ("Timer reset", "Hold broken"):
                        status_text = "Get into plank"

            # UI box
            cv2.rectangle(image, (0, 0), (360, 120), (245, 117, 16), -1)

            # Title
            cv2.putText(
                image, "PLANK", (15, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA
            )

            # Time
            cv2.putText(
                image, "TIME (s)", (15, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA
            )
            cv2.putText(
                image, f"{elapsed:.1f}", (15, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 2, cv2.LINE_AA
            )

            # Status
            color = (
                (0, 255, 0) if status_text == "Holding plank"
                else (0, 255, 255) if status_text in ("Hold broken", "Timer reset")
                else (0, 0, 255)
            )
            cv2.putText(
                image, status_text, (15, 115),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA
            )

            # Draw pose
            if results.pose_landmarks:
                mp_drawing.draw_landmarks(
                    image,
                    results.pose_landmarks,
                    mp_pose.POSE_CONNECTIONS,
                    mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2),
                    mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2),
                )

            cv2.imshow("Plank Timer", image)

            if cv2.waitKey(10) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
