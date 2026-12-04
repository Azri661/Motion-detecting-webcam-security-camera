import cv2
import time
import os
import requests
from datetime import datetime

# Ctrl + C

# ========= CONFIG =========
BOT_TOKEN = "8346979002:AAGj1jWbeQKDYLMGBZxCnbMdXGfkWHVzNDk"
CHAT_ID = "8340867718"

CAMERA_INDEX = 0

# Motion sensitivity / stability
MIN_AREA = 20              # increase if too many triggers '1000'
MOTION_CONFIRM_FRAMES = 3    # require motion across N frames
COOLDOWN_SECONDS = 20        # wait after a trigger before allowing another trigger

# Photo burst settings
BURST_DURATION_SECONDS = 20  # how long to keep taking photos after motion
PHOTO_INTERVAL_SECONDS = 2   # take a photo every N seconds during burst

OUTPUT_DIR = "snapshots"
# ==========================

os.makedirs(OUTPUT_DIR, exist_ok=True)

ARMED = True
LAST_UPDATE_ID = None
LAST_CMD_CHECK_TIME = 0.0
CMD_CHECK_INTERVAL = 1.0  # seconds (don’t hammer Telegram)

def tg_send_message(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    r = requests.post(url, data={"chat_id": CHAT_ID, "text": text}, timeout=15)
    r.raise_for_status()

def tg_send_photo(filepath: str, caption: str = ""):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    with open(filepath, "rb") as f:
        r = requests.post(
            url,
            data={"chat_id": CHAT_ID, "caption": caption},
            files={"photo": f},
            timeout=45
        )
    r.raise_for_status()

def save_snapshot(frame):
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = os.path.join(OUTPUT_DIR, f"motion_{ts}.jpg")
    ok = cv2.imwrite(path, frame)
    if not ok:
        raise RuntimeError("Failed to write image to disk.")
    return path, ts

# Bot text commands

def check_for_commands():
    global ARMED, LAST_UPDATE_ID, LAST_CMD_CHECK_TIME

    now = time.time()
    if now - LAST_CMD_CHECK_TIME < CMD_CHECK_INTERVAL:
        return
    LAST_CMD_CHECK_TIME = now

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
    params = {}
    if LAST_UPDATE_ID is not None:
        params["offset"] = LAST_UPDATE_ID + 1

    try:
        r = requests.get(url, params=params, timeout=10)
        data = r.json()
    except Exception:
        return  # don’t crash if Telegram temporarily fails

    if not data.get("ok"):
        return

    for update in data.get("result", []):
        LAST_UPDATE_ID = update.get("update_id", LAST_UPDATE_ID)

        msg = update.get("message")
        if not msg:
            continue

        # Only accept commands from YOUR chat
        chat = msg.get("chat", {})
        if str(chat.get("id")) != str(CHAT_ID):
            continue

        text = (msg.get("text") or "").strip().lower()  # <-- handles ON/On/on etc.
        if text == "off":
            ARMED = False
            tg_send_message("🔴 Deactivated (OFF).")
        elif text == "on":
            ARMED = True
            tg_send_message("🟢 Activated (ON).")
        elif text == "status":
            tg_send_message(f"Status: {'🟢 ON (armed)' if ARMED else '🔴 OFF (disarmed)'}")
# Bot text End


def main():
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam. Try CAMERA_INDEX=1.")
    
    # Delay 
    ARM_DELAY_SECONDS = 20

    print(f"Arming in {ARM_DELAY_SECONDS} seconds...")
    tg_send_message(f"⏳ Arming in {ARM_DELAY_SECONDS} seconds...")

    time.sleep(ARM_DELAY_SECONDS)


    # Delay End

    time.sleep(1)

    prev_gray = None
    motion_streak = 0
    last_trigger_time = 0.0

    # Burst state
    in_burst = False
    burst_end_time = 0.0
    next_photo_time = 0.0

    tg_send_message("🟢 Motion Security Cam Activated.")

    while True:
        check_for_commands()
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.2)
            continue

        now = time.time()

        # If we're in burst mode, take photos on schedule
        if in_burst:
            if now >= next_photo_time:
                try:
                    path, ts = save_snapshot(frame)
                    tg_send_photo(path, caption=f"📸 Motion snapshot {ts}")
                except Exception as e:
                    # Don't crash the whole system over one failed upload
                    try:
                        tg_send_message(f"⚠️ Snapshot/upload failed: {e}")
                    except:
                        pass
                next_photo_time = now + PHOTO_INTERVAL_SECONDS

            if now >= burst_end_time:
                in_burst = False
            # Keep looping (still reading frames) even during burst
            # so the camera stays alive and frames are fresh.

        # Motion detection (only if not in cooldown)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if prev_gray is None:
            prev_gray = gray
            continue

        delta = cv2.absdiff(prev_gray, gray)
        thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        motion_found = any(cv2.contourArea(c) >= MIN_AREA for c in contours)

        # Respect cooldown after a trigger
        if now - last_trigger_time < COOLDOWN_SECONDS:
            motion_streak = 0
        else:
            motion_streak = motion_streak + 1 if motion_found else 0

        # Trigger burst
        if ARMED and (not in_burst) and (motion_streak >= MOTION_CONFIRM_FRAMES):
            last_trigger_time = now
            motion_streak = 0

            in_burst = True
            burst_end_time = now + BURST_DURATION_SECONDS
            next_photo_time = now  # take one immediately

            ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            tg_send_message(f"🚨 Motion detected at {ts}. Sending photos every {PHOTO_INTERVAL_SECONDS}s for {BURST_DURATION_SECONDS}s.")

        prev_gray = gray

        # Stop with Ctrl+C in terminal (recommended)
        # Optional preview + quit with q:
        # cv2.imshow("Security Cam", frame)
        # if cv2.waitKey(1) & 0xFF == ord("q"):
        #     break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()