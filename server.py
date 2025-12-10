import cv2
import mediapipe as mp
import numpy as np
import threading
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import time
from collections import deque, Counter

# --- CONFIGURATION ---
# UPDATE THIS IP IF IT CHANGED!
IP_WEBCAM_URL = "http://172.16.44.109:8080/video"

# --- GLOBAL STATE ---
output_frame = None
state_lock = threading.Lock()

current_mode = "idle" 
target_reps = 0
current_reps = 0
calories_burned = 0.0
current_form = "Select Exercise"
session_active = False
form_history = [] 

def calculate_angle(a, b, c):
    a = np.array(a); b = np.array(b); c = np.array(c)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180.0: angle = 360 - angle
    return angle

class WorkoutLogic:
    def __init__(self):
        self.stage = None
        self.counter = 0
        self.start_time = None
    
    def reset(self):
        self.stage = None
        self.counter = 0
        self.start_time = None

workout = WorkoutLogic()

def video_processing_loop():
    global output_frame, current_reps, current_form, calories_burned, session_active
    
    cap = cv2.VideoCapture(IP_WEBCAM_URL)
    mp_pose = mp.solutions.pose
    mp_drawing = mp.solutions.drawing_utils

    # Buffers for plank stability
    spread_history = deque(maxlen=10)
    mean_y_history = deque(maxlen=10)

    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while True:
            try:
                if not cap.isOpened():
                    cap.open(IP_WEBCAM_URL)
                    time.sleep(1)
                    continue

                ret, frame = cap.read()
                if not ret: continue

                # Optional: Rotate if camera is sideways
                # frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)

                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image.flags.writeable = False
                results = pose.process(image)
                image.flags.writeable = True
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

                if session_active and results.pose_landmarks:
                    is_completed = (target_reps > 0 and current_reps >= target_reps)

                    if not is_completed:
                        landmarks = results.pose_landmarks.landmark
                        
                        # Indices
                        sh = [landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].x, landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].y]
                        el = [landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].y]
                        wr = [landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
                        hi = [landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].x, landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].y]
                        kn = [landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value].x, landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value].y]
                        an = [landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].y]
                        
                        # --- EXERCISE SWITCHER ---
                        if current_mode == "pushups":
                            elbow_angle = calculate_angle(sh, el, wr)
                            body_angle = calculate_angle(sh, hi, an)
                            if 150 <= body_angle <= 210:
                                if elbow_angle > 160: workout.stage = "up"
                                if elbow_angle < 90 and workout.stage == "up":
                                    workout.stage = "down"
                                    workout.counter += 1
                                    calories_burned += 0.4
                                if elbow_angle < 70: current_form = "Perfect Form"
                                else: current_form = "Good Form"
                            else: current_form = "Straighten Back"

                        elif current_mode == "squats":
                            knee_angle = calculate_angle(hi, kn, an)
                            if knee_angle > 165: 
                                workout.stage = "up"
                                current_form = "Go Lower"
                            elif knee_angle < 90 and workout.stage == "up":
                                workout.stage = "down"
                                workout.counter += 1
                                calories_burned += 0.5
                            if workout.stage == "down":
                                if 80 <= knee_angle <= 110: current_form = "Perfect Depth"
                                else: current_form = "Watch Form"

                        elif current_mode == "lunges":
                            knee_angle = calculate_angle(hi, kn, an)
                            if hi[1] > 0.5:
                                if knee_angle > 170: 
                                    workout.stage = "up"
                                    current_form = "Step Back"
                                elif knee_angle < 100 and workout.stage == "up":
                                    workout.stage = "down"
                                    workout.counter += 1
                                    calories_burned += 0.3
                                    current_form = "Good Lunge"

                        elif current_mode == "plank":
                            ys = np.array([sh[1], hi[1], kn[1], an[1]])
                            spread_history.append(ys.max() - ys.min())
                            mean_y_history.append(ys.mean())
                            if np.mean(spread_history) < 0.15 and np.mean(mean_y_history) > 0.50:
                                if workout.start_time is None: workout.start_time = time.time()
                                elapsed = time.time() - workout.start_time
                                workout.counter = int(elapsed)
                                calories_burned = elapsed * 0.08
                                current_form = "Holding Strong"
                            else:
                                workout.start_time = None
                                current_form = "Get Low & Flat"

                        current_reps = workout.counter
                        form_history.append(current_form)
                    else:
                        current_form = "COMPLETE!"

                if results.pose_landmarks:
                    mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)

                with state_lock:
                    output_frame = image.copy()
            except Exception:
                pass

# --- API ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    t = threading.Thread(target=video_processing_loop, daemon=True)
    t.start()
    print("🚀 FitForm Brain Live (No Wave Reset)...")
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/video_feed")
def video_feed():
    def iter_frame():
        while True:
            with state_lock:
                if output_frame is None: continue
                _, encoded = cv2.imencode('.jpg', output_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + encoded.tobytes() + b'\r\n')
            time.sleep(0.04)
    return StreamingResponse(iter_frame(), media_type="multipart/x-mixed-replace;boundary=frame")

@app.get("/stats")
def get_stats():
    done = (target_reps > 0 and current_reps >= target_reps)
    return { "reps": current_reps, "target": target_reps, "form": current_form, "calories": int(calories_burned), "completed": done }

@app.post("/set_mode")
async def set_mode(request: Request):
    global current_mode, target_reps, session_active, calories_burned, form_history, current_reps
    data = await request.json()
    current_mode = data.get("mode", "idle")
    target_reps = data.get("target", 10)
    workout.reset()
    current_reps = 0; calories_burned = 0; form_history = []; session_active = True
    return {"status": "ok"}

@app.get("/summary")
def get_summary():
    avg_form = "N/A"
    if form_history:
        valid = [f for f in form_history if f not in ["Waiting...", "Select Exercise", "COMPLETE!"]]
        if valid: avg_form = Counter(valid).most_common(1)[0][0]
    return { "reps": current_reps, "calories": int(calories_burned), "avg_form": avg_form }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5000)