import cv2
import mediapipe as mp
import numpy as np

mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose


def torso_angle_deg(hip, shoulder):
    """
    Angle of torso line (hip -> shoulder) with respect to horizontal (x-axis).
    0° = lying flat, 90° = sitting/standing straight up.
    """
    x1, y1 = hip
    x2, y2 = shoulder
    dx = x2 - x1
    dy = y2 - y1
    angle_rad = np.arctan2(-dy, dx)  # -dy because image y grows downward
    angle_deg = np.degrees(angle_rad)
    angle_deg = abs(angle_deg)
    if angle_deg > 90:
        angle_deg = 180 - angle_deg
    return angle_deg


def main():
    cap = cv2.VideoCapture(0)

    counter = 0
    stage = "down"          # "down" = back on ground, "up" = crunched
    status_text = "Lie down and crunch up"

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

            try:
                landmarks = results.pose_landmarks.landmark

                # Use midpoints of left/right shoulders and hips for a more stable torso line
                ls = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
                rs = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
                lh = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
                rh = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]

                shoulder = [ (ls.x + rs.x) / 2.0, (ls.y + rs.y) / 2.0 ]
                hip      = [ (lh.x + rh.x) / 2.0, (lh.y + rh.y) / 2.0 ]

                # Right side for reset gesture
                r_shoulder = [
                    rs.x,
                    rs.y,
                ]
                r_wrist = [
                    landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].x,
                    landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].y,
                ]

                # Reset gesture: right hand clearly above right shoulder
                if r_wrist[1] + 0.03 < r_shoulder[1]:
                    counter = 0
                    stage = "down"
                    status_text = "Counter reset"

                # Compute torso angle relative to ground
                angle = torso_angle_deg(hip, shoulder)

                # Visualize angle near torso
                h, w, _ = image.shape
                hip_px = (int(hip[0] * w), int(hip[1] * h))
                cv2.putText(
                    image,
                    f"{int(angle)}",
                    hip_px,
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA,
                )

                # Ensure person is lying on the ground: hip and shoulder fairly low in frame
                hip_y = hip[1]
                shoulder_y = shoulder[1]
                lying = hip_y > 0.5 and shoulder_y > 0.5

                # Thresholds (tune as needed):
                # - "flat" when angle < 15°
                # - "crunched" when angle > 30°
                flat_threshold = 15
                up_threshold = 30

                if lying:
                    if angle < flat_threshold:
                        stage = "down"
                        status_text = "Crunch up"
                    elif angle > up_threshold and stage == "down":
                        stage = "up"
                        counter += 1
                        status_text = "Go back down"
                else:
                    status_text = "Lie down straight"

            except Exception:
                pass

            # UI box
            cv2.rectangle(image, (0, 0), (340, 120), (245, 117, 16), -1)

            # Title
            cv2.putText(
                image, "CRUNCHES", (15, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA
            )

            # Reps
            cv2.putText(
                image, "REPS", (15, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA
            )
            cv2.putText(
                image, str(counter), (15, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 2, cv2.LINE_AA
            )

            # Stage
            cv2.putText(
                image, "STAGE", (140, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA
            )
            cv2.putText(
                image, stage, (140, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 2, cv2.LINE_AA
            )

            # Hint/status
            cv2.putText(
                image, status_text, (15, 115),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA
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

            cv2.imshow("Crunch Counter", image)

            if cv2.waitKey(10) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
