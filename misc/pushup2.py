import cv2
import mediapipe as mp
import numpy as np
import threading
import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import time

# --- 1. CONFIGURATION ---
IP_WEBCAM_URL = "http://172.16.44.109:8080/video"

# --- 2. GLOBAL STATE ---
mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose

pushup_state = {
    "reps": 0,
    "stage": None,
    "form": "No person detected",
    "angle": 0
}
state_lock = threading.Lock()
output_frame = None 

# NEW: A flag to control resetting
should_reset = False

# --- 3. HELPER FUNCTIONS ---
def calculate_angle(a, b, c):
    a = np.array(a); b = np.array(b); c = np.array(c)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180.0: angle = 360 - angle
    return angle

# --- 4. CORE LOOP ---
def pushup_loop():
    global output_frame, should_reset
    
    cap = cv2.VideoCapture(IP_WEBCAM_URL)
    
    counter = 0
    stage = None
    form_label = "Waiting..."

    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                cap.open(IP_WEBCAM_URL)
                time.sleep(1)
                continue

            # NEW: Check if reset was requested by the App
            if should_reset:
                counter = 0
                stage = None
                should_reset = False # Turn off flag after resetting
                print("⚠️ Counter Reset via App!")

            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image.flags.writeable = False
            results = pose.process(image)
            image.flags.writeable = True
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

            try:
                landmarks = results.pose_landmarks.landmark
                
                shoulder = [landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].x, landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].y]
                elbow = [landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].y]
                wrist = [landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
                hip = [landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].x, landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].y]
                ankle = [landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].y]
                
                elbow_angle = calculate_angle(shoulder, elbow, wrist)
                body_angle = calculate_angle(shoulder, hip, ankle)
                
                plank_like = 150 <= body_angle <= 210
                
                if plank_like:
                    if elbow_angle > 160: stage = "up"
                    if elbow_angle < 90 and stage == "up":
                        stage = "down"
                        counter += 1
                        print(f"Rep counted: {counter}")
                    
                    if elbow_angle < 70: form_label = "Good form"
                    else: form_label = "Decent form"
                else:
                    form_label = "Fix Posture"

                with state_lock:
                    pushup_state["reps"] = counter
                    pushup_state["stage"] = stage
                    pushup_state["form"] = form_label
                    pushup_state["angle"] = int(elbow_angle)

            except Exception:
                pass

            mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
            with state_lock: output_frame = image.copy()
            if cv2.waitKey(10) & 0xFF == ord("q"): break

    cap.release()
    cv2.destroyAllWindows()

# --- 5. API SETUP ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    t = threading.Thread(target=pushup_loop, daemon=True)
    t.start()
    print("🚀 AI Brain Started (With Reset Feature)...")
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/pushups")
def get_pushups():
    with state_lock: return pushup_state

@app.get("/video_feed")
def video_feed():
    def iter_file():
        while True:
            with state_lock:
                if output_frame is None: continue
                _, encoded = cv2.imencode('.jpg', output_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + encoded.tobytes() + b'\r\n')
            time.sleep(0.04)
    return StreamingResponse(iter_file(), media_type="multipart/x-mixed-replace;boundary=frame")

# NEW: The Reset Endpoint
@app.post("/reset")
def reset_counter_api():
    global should_reset
    should_reset = True
    return {"status": "reset requested"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5000)