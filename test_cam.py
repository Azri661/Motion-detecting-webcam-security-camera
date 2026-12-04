import cv2

cap = cv2.VideoCapture(0)  # if this fails, change to 1

if not cap.isOpened():
    raise RuntimeError("Camera not opening. Try VideoCapture(1).")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    cv2.imshow("Webcam Test - Press Q to quit", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()