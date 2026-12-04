import cv2
import time
import os
import requests
from datetime import datetime

# ========= CONFIG =========
BOT_TOKEN = "8346979002:AAGj1jWbeQKDYLMGBZxCnbMdXGfkWHVzNDk"
CHAT_ID = "8340867718"

CAMERA_INDEX = 0
MIN_AREA = 6000
MOTION_CONFIRM_FRAMES = 3
COOLDOWN_SECONDS = 15

RECORD_SECONDS = 8
FPS = 20
OUTPUT_DIR = "recordings"
# ==========================

os.makedirs(OUTPUT_DIR, exist_ok=True)

def send_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": text}, timeout=15)

def send_video(path):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo"
    with open(path, "rb") as f:
        requests.post(url, data={"chat_id": CHAT_ID}, files={"video": f}, timeout=90)

def record_clip(cap, filename):
    ret, frame = cap.read()
    if not ret:
        return

    h, w = frame.shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(filename, fourcc, FPS, (w, h))

    start = time.time()
    while time.time() - start < RECORD_SECONDS:
        ret, frame = cap.read()
        if not ret:
            break
        out.write(frame)

    out.release()

def main():
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Camera not opening")

    prev_gray = None
    motion_streak = 0
    last_trigger = 0

    send_message("🟢 Security cam started.")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if prev_gray is None:
            prev_gray = gray
            continue

        delta = cv2.absdiff(prev_gray, gray)
        thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        motion_found = any(cv2.contourArea(c) > MIN_AREA for c in contours)

        now = time.time()

        if now - last_trigger > COOLDOWN_SECONDS:
            if motion_found:
                motion_streak += 1
            else:
                motion_streak = 0

            if motion_streak >= MOTION_CONFIRM_FRAMES:
                last_trigger = now
                motion_streak = 0

                timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                filename = os.path.join(OUTPUT_DIR, f"motion_{timestamp}.mp4")

                send_message(f"🚨 Motion detected at {timestamp}")
                record_clip(cap, filename)
                send_video(filename)

        prev_gray = gray

if __name__ == "__main__":
    main()